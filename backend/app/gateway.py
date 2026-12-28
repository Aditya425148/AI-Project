"""Only categorical and pre-approved public context can cross this boundary."""

import json
import os
import re
import threading
import time
from datetime import date
from email.utils import parsedate_to_datetime

import httpx
from pydantic import BaseModel, ConfigDict

from .store import ROOT, db, dump, now, one

MODELS = {"groq": "openai/gpt-oss-20b", "gemini": "gemini-3.1-flash-lite"}
FLAGS = {"groq": "GROQ_FREE_PLAN_CONFIRMED", "gemini": "GEMINI_FREE_PROJECT_CONFIRMED"}
PROMPT = json.loads((ROOT / "prompts.json").read_text())


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str | None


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

    def choose(self, agent, missing, category, final=False):
        from .agents import REGISTRY
        from .rules import FIELDS, SOURCES

        spec = REGISTRY[agent]
        p = spec["provider"]
        fields = [k for k in FIELDS if k in missing]
        if not fields:
            return None, "local"
        prompt = dump(
            {
                "version": PROMPT["version"],
                "instruction": PROMPT["instruction"],
                "task": PROMPT["roles"][agent],
                "role": spec["tool"],
                "fields": fields,
                "activity": category
                if category in ("bakery", "food", "manufacturing", "retail", "services")
                else "other",
                "source": SOURCES.get(agent, {}).get("excerpt", ""),
            }
        )
        if prompt in self.cache:
            return self.cache[prompt]
        local = ollama()
        if configured(p) != "configured" and not local:
            return None, state(p)
        remote = configured(p) == "configured"
        for attempt in range(2 if remote else 1):
            if remote:
                with self.lock:
                    if self.remaining <= int(not final):
                        return None, "budget_local"
                    if not reserve(p, attempt):
                        return None, state(p)
                    self.remaining -= 1
            try:
                if not remote:
                    url = local + "/api/generate"
                    headers = {}
                    body = {
                        "model": os.environ["OLLAMA_MODEL"],
                        "prompt": prompt,
                        "format": "json",
                        "stream": False,
                        "options": {"num_predict": 96},
                    }
                elif p == "groq":
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    headers = {"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]}
                    body = {
                        "model": MODELS[p],
                        "messages": [{"role": "user", "content": prompt}],
                        "response_format": {"type": "json_object"},
                        "max_completion_tokens": 384,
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
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "responseMimeType": "application/json",
                            "maxOutputTokens": 384,
                        },
                    }
                with httpx.Client(
                    timeout=6, trust_env=False, transport=self.transport
                ) as client:
                    response = client.post(url, headers=headers, json=body)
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
                if not remote:
                    value = data["response"]
                elif p == "groq":
                    value = data["choices"][0]["message"]["content"]
                else:
                    value = data["candidates"][0]["content"]["parts"][0]["text"]
                field = Choice.model_validate_json(value).field
                if field not in fields:
                    raise ValueError()
                if remote:
                    settle(
                        p,
                        "configured",
                        int(
                            data.get("usage", {}).get(
                                "total_tokens",
                                data.get("usageMetadata", {}).get(
                                    "totalTokenCount", 1200
                                ),
                            )
                        ),
                    )
                self.cache[prompt] = (field, p if remote else "ollama")
                return self.cache[prompt]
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
            except (
                httpx.HTTPError,
                KeyError,
                IndexError,
                TypeError,
                ValueError,
                AttributeError,
            ):
                break
        if remote:
            settle(p, "unavailable", delay=30)
        return None, "unavailable"
