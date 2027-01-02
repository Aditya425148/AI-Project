"""Only categorical and pre-approved public context can cross this boundary."""

import os
import re
import threading
import time
from datetime import date
from email.utils import parsedate_to_datetime

import httpx
from pydantic import ValidationError

from .prompt_system import (
    SAFE_SCRIPTS,
    ConversationDecision,
    StructuredAgentDecision,
    compile_agent_prompt,
    compile_cil_prompt,
    load_prompt_library,
    sanitize_outbound_text,
)
from .store import db, dump, now, one

MODELS = {"groq": "openai/gpt-oss-20b", "gemini": "gemini-3.1-flash-lite"}
FLAGS = {"groq": "GROQ_FREE_PLAN_CONFIRMED", "gemini": "GEMINI_FREE_PROJECT_CONFIRMED"}
PROMPT = load_prompt_library().model_dump()
Choice = StructuredAgentDecision


def limit(k, n):
    try:
        return max(0, int(os.getenv(k, str(n))))
    except ValueError:
        return 0


def configured(p):
    if os.getenv("SAMVAY_MODE") != "free-cloud":
        return "local"
    if (
        os.getenv("FREE_ONLY") != "true"
        or os.getenv(FLAGS[p]) != "true"
        or os.getenv(p.upper() + "_MODEL") != MODELS[p]
    ):
        return "unverified"
    return "configured" if os.getenv(p.upper() + "_API_KEY") else "unavailable"


def usage(d, p):
    return (str(date.today()), p, MODELS[p])


def state(p):
    status = configured(p)
    if status != "configured":
        return status
    with db() as d:
        row = d.execute(
            "select * from usage where day=? and provider=? and model=?", usage(d, p)
        ).fetchone()
        return row["status"] if row and row["until"] > now() else status


def reserve(p, retry):
    with db(True) as d:
        key = usage(d, p)
        d.execute("insert or ignore into usage(day,provider,model) values(?,?,?)", key)
        r = one(d, "select * from usage where day=? and provider=? and model=?", *key)
        if r["until"] > now():
            return False
        if r["calls"] >= limit(p.upper() + "_DAILY_CALLS", 20) or r[
            "tokens"
        ] + 1200 > limit(p.upper() + "_DAILY_TOKENS", 25000):
            d.execute(
                "update usage set status='quota_limited',until=? where day=? and provider=? and model=?",
                (now() + 86400, *key),
            )
            return False
        d.execute(
            "update usage set calls=calls+1,tokens=tokens+1200,retries=retries+? where day=? and provider=? and model=?",
            (retry, *key),
        )
        return True


def settle(p, status, tokens=1200, delay=0):
    with db(True) as d:
        d.execute(
            "update usage set status=case when until>? then status else ? end,until=max(until,?),tokens=tokens-1200+? where day=? and provider=? and model=?",
            (now() + delay, status, now() + delay, max(0, tokens), *usage(d, p)),
        )


def ollama():
    url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    return (
        url
        if re.fullmatch(r"http://(?:127\.0\.0\.1|localhost|\[::1\]):\d{1,5}", url)
        and os.getenv("OLLAMA_MODEL")
        and "cloud" not in os.environ["OLLAMA_MODEL"].lower()
        else None
    )


def retry_delay(response):
    value = response.headers.get("retry-after", "60")
    try:
        return max(1, int(value))
    except ValueError:
        try:
            return max(1, int(parsedate_to_datetime(value).timestamp()) - now())
        except (ValueError, TypeError, OverflowError, AttributeError):
            return 60


class Gateway:
    def __init__(self, transport=None):
        self.remaining = min(5, limit("MAX_CLOUD_CALLS_PER_TURN", 5))
        self.transport = transport
        self.lock = threading.Lock()
        self.cache = {}
        self.decisions = {}
        self.cil_cache = {}
        self._client = None

    def _sanitize_outbound_context(self, context):
        if not isinstance(context, dict):
            return None
        safe_ctx = dict(context)
        raw_script = safe_ctx.get("hi_script")
        safe_ctx["hi_script"] = raw_script if raw_script in SAFE_SCRIPTS else None
        return safe_ctx

    def _build_json_request(self, p, local, prompt, max_tokens=512):
        if p == "ollama":
            return (
                local + "/api/generate",
                {},
                {
                    "model": os.environ["OLLAMA_MODEL"],
                    "prompt": prompt,
                    "format": "json",
                    "stream": False,
                    "options": {"num_predict": max_tokens if max_tokens <= 128 else 256},
                },
            )
        if p == "groq":
            return (
                "https://api.groq.com/openai/v1/chat/completions",
                {"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
                {
                    "model": MODELS[p],
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                    "max_completion_tokens": max_tokens,
                    "reasoning_effort": "low",
                },
            )
        return (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + MODELS[p]
            + ":generateContent",
            {"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "maxOutputTokens": max_tokens,
                },
            },
        )

    def _extract_json_content(self, p, data):
        if p == "ollama":
            return data["response"], 800
        if p == "groq":
            return data["choices"][0]["message"]["content"], int(
                data.get("usage", {}).get("total_tokens", 1200)
            )
        return data["candidates"][0]["content"]["parts"][0]["text"], int(
            data.get("usageMetadata", {}).get("totalTokenCount", 1200)
        )

    def _cil_confirmed_fields(self, state):
        if not isinstance(state, dict):
            return []
        snap_facts = state.get("snapshot_facts")
        if not isinstance(snap_facts, dict):
            return []
        return [str(k) for k in snap_facts if isinstance(k, str)]

    def interpret_turn(self, message, state=None, semantic_summary=None):
        """Request one sanitized structured ConversationDecision from an available model."""
        if not isinstance(message, str) or not message.strip():
            return None, "local"
        local = ollama()
        provider_state = globals()["state"]
        providers = [
            p
            for p in ("groq", "gemini")
            if configured(p) == "configured" and provider_state(p) == "configured"
        ]
        target = providers[0] if providers else ("ollama" if local else None)
        if not target:
            for p in ("groq", "gemini"):
                cfg = configured(p)
                if cfg != "local":
                    return None, provider_state(p) if cfg == "configured" else cfg
            return None, "local"

        prompt = dump(
            compile_cil_prompt(
                message,
                state=state,
                semantic_summary=semantic_summary,
            )
        )
        with self.lock:
            cached = self.cil_cache.get(prompt)
        if cached is not None:
            return cached

        remote = target != "ollama"
        if remote:
            with self.lock:
                if self.remaining <= 0:
                    return None, "budget_local"
                if not reserve(target, 0):
                    return None, provider_state(target)
                self.remaining -= 1

        try:
            url, headers, body = self._build_json_request(
                target, local, prompt, max_tokens=700
            )
            response = self._http().post(url, headers=headers, json=body)
            if remote and response.status_code in (401, 403, 429):
                status = (
                    "quota_limited" if response.status_code == 429 else "unavailable"
                )
                settle(target, status, delay=retry_delay(response))
                return None, status
            response.raise_for_status()
            data = response.json()
            value, used_tokens = self._extract_json_content(target, data)
            decision = ConversationDecision.model_validate_json(
                value,
                context={"confirmed_fields": self._cil_confirmed_fields(state)},
            )
            if remote:
                settle(target, "configured", used_tokens)
            mode = target if remote else "ollama"
            with self.lock:
                self.cil_cache[prompt] = (decision, mode)
            return decision, mode
        except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.NetworkError):
            if remote:
                settle(target, "unavailable", delay=30)
            return None, "unavailable"
        except httpx.HTTPError:
            if remote:
                settle(target, "unavailable", delay=30)
            return None, "unavailable"
        except (
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            AttributeError,
            ValidationError,
        ):
            if remote:
                settle(target, "configured")
            return None, "local"

    def _http(self):
        with self.lock:
            if self._client is None:
                self._client = httpx.Client(
                    timeout=10, trust_env=False, transport=self.transport
                )
            return self._client

    def close(self):
        with self.lock:
            if self._client is not None:
                self._client.close()
                self._client = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def choose_decision(self, agent, missing, category, final=False, context=None):
        from .agents import REGISTRY
        from .rules import FIELDS, SOURCES

        spec = REGISTRY[agent]
        p = spec["provider"]
        fields = [k for k in FIELDS if k in missing]
        if not fields:
            return None, "local"
        local = ollama()
        cfg = configured(p)
        if cfg != "configured" and not local:
            return None, cfg
        remote = cfg == "configured"
        if remote:
            with self.lock:
                if self.remaining <= int(not final):
                    return None, "budget_local"
            cur_state = state(p)
            if cur_state != "configured":
                return None, cur_state
        prompt = dump(
            compile_agent_prompt(
                agent,
                fields,
                category,
                context=self._sanitize_outbound_context(context),
                source_meta=SOURCES.get(agent),
            )
        )
        with self.lock:
            cached = self.cache.get(prompt)
            cached_decision = self.decisions.get(prompt)
        if cached is not None:
            return cached_decision, cached[1]
        for attempt in range(2 if remote else 1):
            if remote:
                with self.lock:
                    if self.remaining <= int(not final):
                        return None, "budget_local"
                    if not reserve(p, attempt):
                        return None, state(p)
                    self.remaining -= 1
            try:
                url, headers, body = self._build_json_request(
                    "ollama" if not remote else p, local, prompt, max_tokens=512
                )
                response = self._http().post(url, headers=headers, json=body)
                if remote and response.status_code in (401, 403, 429):
                    status = (
                        "quota_limited"
                        if response.status_code == 429
                        else "unavailable"
                    )
                    settle(p, status, delay=retry_delay(response))
                    return None, status
                response.raise_for_status()
                data = response.json()
                value, used_tokens = self._extract_json_content(
                    "ollama" if not remote else p, data
                )
                decision = Choice.model_validate_json(value)
                field = decision.field
                if field is not None and field not in fields:
                    raise ValueError()
                if remote:
                    settle(p, "configured", used_tokens)
                mode = p if remote else "ollama"
                result = (field, mode)
                with self.lock:
                    self.cache[prompt] = result
                    self.decisions[prompt] = decision
                return decision, mode
            except (
                httpx.TimeoutException,
                httpx.HTTPStatusError,
                httpx.NetworkError,
            ) as e:
                if (
                    remote
                    and not attempt
                    and (
                        not isinstance(e, httpx.HTTPStatusError)
                        or e.response.status_code >= 500
                    )
                ):
                    time.sleep(0.25)
                    continue
                break
            except httpx.HTTPError:
                break
            except (
                KeyError,
                IndexError,
                TypeError,
                ValueError,
                AttributeError,
            ):
                if remote:
                    settle(p, "configured")
                return None, "local"
        if remote:
            settle(p, "unavailable", delay=30)
        return None, "unavailable"

    def choose(self, agent, missing, category, final=False, context=None):
        decision, mode = self.choose_decision(
            agent, missing, category, final=final, context=context
        )
        return (decision.field if decision else None), mode

    def respond(self, messages, system_prompt, max_tokens=1400, sensitive_values=()):
        safe_system = sanitize_outbound_text(system_prompt, sensitive_values)
        safe_messages = [
            {
                "role": m.get("role", "user"),
                "content": sanitize_outbound_text(
                    str(m.get("content") or ""), sensitive_values
                ),
            }
            for m in messages
            if str(m.get("content") or "").strip()
        ]
        if not safe_messages:
            return None, "local"
        local = ollama()
        candidates = [
            p
            for p in ("groq", "gemini")
            if configured(p) == "configured" and state(p) == "configured"
        ]
        if not candidates and not local:
            for p in ("groq", "gemini"):
                cfg = configured(p)
                if cfg != "local":
                    return None, state(p) if cfg == "configured" else cfg
            return None, "local"
        providers = [*candidates, *(["ollama"] if local else [])]
        last_mode = "unavailable"
        for p in providers:
            remote = p != "ollama"
            if remote:
                with self.lock:
                    if self.remaining <= 0:
                        return None, "budget_local"
                    if not reserve(p, 0):
                        last_mode = state(p)
                        continue
                    self.remaining -= 1
            try:
                if not remote:
                    url = local + "/api/chat"
                    headers = {}
                    body = {
                        "model": os.environ["OLLAMA_MODEL"],
                        "messages": [
                            {"role": "system", "content": safe_system},
                            *safe_messages,
                        ],
                        "stream": False,
                        "options": {"num_predict": max_tokens},
                    }
                elif p == "groq":
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    headers = {"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]}
                    body = {
                        "model": MODELS[p],
                        "messages": [
                            {"role": "system", "content": safe_system},
                            *safe_messages,
                        ],
                        "max_completion_tokens": max_tokens,
                        "reasoning_effort": "low",
                    }
                else:
                    url = (
                        "https://generativelanguage.googleapis.com/v1beta/models/"
                        + MODELS[p]
                        + ":generateContent"
                    )
                    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}
                    body = {
                        "systemInstruction": {"parts": [{"text": safe_system}]},
                        "contents": [
                            {
                                "role": "model"
                                if m["role"] == "assistant"
                                else "user",
                                "parts": [{"text": m["content"]}],
                            }
                            for m in safe_messages
                        ],
                        "generationConfig": {"maxOutputTokens": max_tokens},
                    }
                response = self._http().post(url, headers=headers, json=body)
                if remote and response.status_code in (401, 403, 429):
                    status = (
                        "quota_limited"
                        if response.status_code == 429
                        else "unavailable"
                    )
                    settle(p, status, delay=retry_delay(response))
                    last_mode = status
                    continue
                response.raise_for_status()
                data = response.json()
                if not remote:
                    reply = (data.get("message") or {}).get("content", "")
                elif p == "groq":
                    reply = data["choices"][0]["message"]["content"]
                else:
                    reply = data["candidates"][0]["content"]["parts"][0]["text"]
                reply = (reply or "").strip()
                if not reply:
                    if remote:
                        settle(p, "configured")
                    continue
                if remote:
                    settle(
                        p,
                        "configured",
                        int(
                            data.get("usage", {}).get(
                                "total_tokens",
                                data.get("usageMetadata", {}).get(
                                    "totalTokenCount", 800
                                ),
                            )
                        ),
                    )
                return reply, p
            except (
                httpx.HTTPError,
                KeyError,
                IndexError,
                TypeError,
                ValueError,
                AttributeError,
            ):
                if remote:
                    settle(p, "configured")
                last_mode = "unavailable"
                continue
        return None, last_mode
