import asyncio
import hashlib
import json
import os
import secrets
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import BackgroundTasks, Depends, FastAPI, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import gateway, media
<<<<<<< HEAD
from .agents import REGISTRY, agent_states, twin
=======
from .agents import REGISTRY, twin
from .portal_guides import attach_guides, business_example
>>>>>>> origin/Ai-ka-aloo-paratha
from .rules import FIELDS, validate
from .store import (
    db,
    dump,
    event,
    fail,
    init,
    now,
    one,
    record,
    records,
    rows,
    save,
    seal,
    snapshot,
    tick,
    uid,
    unseal,
    withdraw,
)
from .workflow import invalidate, pack, run
from .twin import state as twin_state, compare as compare_states


@asynccontextmanager
async def lifespan(app):
    init()
    tick()

    async def loop():
        while True:
            await asyncio.sleep(15)
            await asyncio.to_thread(tick)

    task = asyncio.create_task(loop())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
origins = [
    o.strip().rstrip("/")
    for o in os.getenv(
        "SAMVAY_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if o.strip()
] or ["http://localhost:3000", "http://127.0.0.1:3000"]


@app.middleware("http")
async def guard(req: Request, call_next):
    origin = req.headers.get("origin", origins[0]).rstrip("/")
    if req.method not in ("GET", "OPTIONS") and (
        req.headers.get("x-samvay") != "1" or origin not in origins
    ):
        return JSONResponse({"detail": "forbidden"}, 403)
    if req.method not in ("GET", "OPTIONS") and (
        (req.headers.get("transfer-encoding") and not req.headers.get("content-length"))
        or not req.headers.get("content-length", "0").isdigit()
        or int(req.headers.get("content-length", "0")) > 9_000_000
    ):
        return JSONResponse({"detail": "too_large"}, 413)
    res = await call_next(req)
    res.headers["Cache-Control"] = "private, no-store"
    res.headers["X-Content-Type-Options"] = "nosniff"
    return res


app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    errors = [
        {
            "field": ".".join(str(p) for p in err.get("loc", []) if p != "body"),
            "message": err.get("msg", ""),
        }
        for err in exc.errors()
    ]
    return JSONResponse({"detail": "invalid_input", "errors": errors}, 422)


def token(req):
    return hashlib.sha256(req.cookies.get("samvay", "").encode()).hexdigest()


def auth(req: Request):
    with db() as d:
        s = one(
            d, "select * from sessions where token=? and expires>?", token(req), now()
        )
        if req.headers.get("x-business", s["business"]) != s["business"]:
            fail("business_changed", 409)
        return s


AUTH = Depends(auth)


def active(s=AUTH):
    return s["business"]


B = Depends(active)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Account(Input):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    login: str = Field(pattern=r"^[a-zA-Z0-9_.@-]{3,80}$")
    password: str = Field(min_length=10, max_length=200)
    create: bool = Field(False, alias="register")

    @field_validator("login", mode="before")
    @classmethod
    def strip_login(cls, value):
        return value.strip() if isinstance(value, str) else value


class Profile(Input):
    name: str = Field(max_length=80)
    remember: bool


class Label(Input):
    label: str = Field(min_length=1, max_length=90)


class Change(Input):
    scenario_id: str | None = None
    preview: str | None = None
    version: int
    key: str = Field(min_length=8, max_length=80)
    changes: dict
    proposal: str | None = None
    evidence: str | None = None
    reason: Literal["correction", "move", "extra", "manual", "adoption"] = "manual"


class Chat(Input):
    client: str = Field(min_length=8, max_length=80)
    conversation: str | None = None
    text: str = Field(max_length=4500, default="")
    attachments: list[str] = Field(max_length=4, default=[])
    agent: str | None = None
    source: Literal["text", "voice", "attachment"] = "text"
    locale: Literal["en", "hi"] = "en"
    think: bool = False


class History(Input):
    title: str = Field(min_length=1, max_length=90)
    pinned: bool
    archived: bool


class Consent(Input):
    name: str = Field(min_length=1, max_length=100)
    scope: Literal["vault", "premises"]
    expires: date | None = None


class Scenario(Input):
    version: int
    changes: dict


class Pair(Input):
    left: int | str
    right: int | str


class Reminder(Input):
    label: str = Field(min_length=1, max_length=150)
    due: int = Field(gt=0, lt=4102444800)
    lang: Literal["hi", "en"] = "en"


class Voice(Input):
    text: str = Field(min_length=1, max_length=3000)
    lang: Literal["hi", "en"]


class Draft(Input):
    revision: int = 0
    version: int
    fields: dict


@app.get("/api/health")
def health():
    from importlib.util import find_spec

    with db() as d:
        return {
            "storage": d.execute("pragma quick_check").fetchone()[0],
            "migration": d.execute("pragma user_version").fetchone()[0],
            "ocr": bool(find_spec("rapidocr_onnxruntime")),
            "tts": bool(find_spec("espeakng_loader")),
            "whisper": "local" if Path(media.model_path()).exists() else "check cache",
            "ollama": bool(gateway.ollama()),
            "providers": {p: gateway.state(p) for p in gateway.MODELS},
        }


@app.post("/api/session")
def login(data: Account, req: Request, res: Response):
    hasher = PasswordHasher()
    name = data.login.lower()
    with db() as d:
        user = d.execute("select * from users where login=?", (name,)).fetchone()
        if data.create:
            if user:
                fail("login_taken", 409)
            u = uid()
            b = uid()
            d.execute(
                "insert into users(id,login,hash) values(?,?,?)",
                (u, name, hasher.hash(data.password)),
            )
            d.execute(
                "insert into businesses(id,owner,label) values(?,?,?)",
                (b, u, "My business"),
            )
        else:
            if not user:
                fail("invalid_login", 401)
            try:
                hasher.verify(user["hash"], data.password)
            except VerificationError:
                fail("invalid_login", 401)
            u = user["id"]
            b = one(d, "select id from businesses where owner=? order by rowid", u)[
                "id"
            ]
        raw = secrets.token_urlsafe(32)
        d.execute("delete from sessions where token=?", (token(req),))
        d.execute(
            "insert into sessions values(?,?,?,?)",
            (hashlib.sha256(raw.encode()).hexdigest(), u, b, now() + 86400),
        )
        res.set_cookie(
            "samvay",
            raw,
            max_age=86400,
            httponly=True,
            samesite="strict",
            secure=req.headers.get("origin", "").startswith("https:"),
        )
        return {"business": b}


@app.delete("/api/session")
def logout(res: Response, s=AUTH):
    with db(True) as d:
        d.execute("delete from sessions where token=?", (s["token"],))
    res.delete_cookie("samvay")
    return {}


@app.patch("/api/profile")
def profile(x: Profile, s=AUTH):
    with db(True) as d:
        d.execute(
            "update users set profile=? where id=?",
            (seal(x.model_dump() if x.remember else {}), s["owner"]),
        )
    return {}


@app.get("/api/bootstrap")
def bootstrap(req: Request):
    with db() as d:
        if not d.execute(
            "select 1 from sessions where token=? and expires>?", (token(req), now())
        ).fetchone():
            return None
    return workspace(auth(req))


@app.get("/api/session")
@app.get("/api/businesses")
def workspace(s=AUTH):
    with db() as d:
        user = one(d, "select login,profile from users where id=?", s["owner"])
        b = s["business"]
        cur_snap = snapshot(d, b)
        return {
            "login": user["login"],
            "profile": unseal(user["profile"]),
            "business": b,
            "businesses": rows(
                d, "select id,label,version from businesses where owner=?", s["owner"]
            ),
<<<<<<< HEAD
            "snapshot": cur_snap,
=======
            "snapshot": snapshot(d, b),
            "outlets": records(d, b, "outlet"),
>>>>>>> origin/Ai-ka-aloo-paratha
            "fields": FIELDS,
            "proposals": [
                p for p in records(d, b, "proposal") if p.get("version") == cur_snap["version"]
            ],
            "versions": [
                snapshot(d, b, x[0])
                for x in d.execute(
                    "select version from snapshots where b=? order by version desc",
                    (b,),
                )
            ],
            "conversations": history(b),
            "reminders": notifications(b),
        }


@app.post("/api/businesses")
def new_business(x: Label, s=AUTH):
    b = uid()
    with db(True) as d:
        d.execute(
            "insert into businesses(id,owner,label) values(?,?,?)",
            (b, s["owner"], x.label),
        )
        d.execute("update sessions set business=? where token=?", (b, s["token"]))
    return {"business": b}


@app.post("/api/businesses/{id}/select")
def switch(id: str, s=AUTH):
    with db(True) as d:
        one(d, "select id from businesses where id=? and owner=?", id, s["owner"])
        d.execute("update sessions set business=? where token=?", (id, s["token"]))
    return {}


@app.post("/api/businesses/{id}/confirm")
def confirm(id: str, x: Change, b=B):
    if id != b:
        fail("forbidden", 403)
    with db(True) as d:
        prior = d.execute(
            "select version from snapshots where b=? and request=?", (b, x.key)
        ).fetchone()
        if prior:
            return snapshot(d, b, prior[0])
        snap = snapshot(d, b)
        if x.version != snap["version"]:
            fail("stale_version", 409)
        changes = validate(x.changes)
        if not changes:
            fail("empty_changes")
        if x.reason == "adoption":
            if not x.scenario_id or not x.preview:
                fail("review_scenario_first", 409)
            review = adoption_preview(d, b, x.scenario_id)
            if review["preview"] != x.preview or changes != review["changes"]:
                fail("refresh_scenario_preview", 409)
        proposal = record(d, b, "proposal", x.proposal) if x.proposal else {}
        if x.proposal and proposal.get("version") != snap["version"]:
            fail("stale_version", 409)
        if x.evidence:
            one(
                d,
                "select id from files where b=? and id=? and scope!='task'",
                b,
                x.evidence,
            )
        refs = snap["refs"]
        if x.reason == "adoption" and "additional_city" in changes:
            # Keep each confirmed outlet separately. The profile fields summarise the latest.
            outlet_id = save(d, b, "outlet", {
                "version": x.version + 1, "scenario_id": x.scenario_id,
                "facts": {k.removeprefix("additional_"): v for k, v in changes.items()},
            })
            for field in ("additional_city", "additional_address", "additional_state"):
                snap["facts"].pop(field, None)
                refs.pop(field, None)
        for k, v in changes.items():
            ref = proposal.get("refs", {}).get(k, {})
            refs[k] = dict(
                ref if ref.get("value") == v else {},
                value=v,
                source="confirmed edit" if ref.get("value") != v else "user",
                reason=x.reason,
                evidence=x.evidence,
                status="user-reported",
            )
            if x.reason == "adoption":
                refs[k]["scenario_id"] = x.scenario_id
                if "additional_city" in changes:
                    refs[k]["outlet_id"] = outlet_id
        v = x.version + 1
        d.execute(
            "insert into snapshots values(?,?,?,?,?,?)",
            (b, v, seal(snap["facts"] | changes), seal(refs), now(), x.key),
        )
        d.execute(
            "update businesses set version=?,label=coalesce(?,label) where id=?",
            (v, changes.get("name"), b),
        )
        if x.proposal:
            d.execute(
                "delete from records where b=? and kind='proposal' and id=?",
                (b, x.proposal),
            )
            conv_id = proposal.get("conversation", x.proposal)
            current = d.execute(
                "select checkpoint from conversations where id=? and b=?",
                (conv_id, b),
            ).fetchone()
            if current:
                step = unseal(current["checkpoint"])
                for k in ("refs", "checks", "inputs", "pending", "pending_tasks", "artifacts", "docs_sig", "docs_facts"):
                    step.pop(k, None)
                step["version"] = v
                d.execute(
                    "update conversations set checkpoint=? where id=? and b=?",
                    (seal(step), conv_id, b),
                )
        invalidate(d, b, changes)
        return snapshot(d, b)


@app.delete("/api/proposals/{id}")
def reject(id: str, b=B):
    with db(True) as d:
        row = d.execute(
            "select body from records where b=? and id=? and kind='proposal'",
            (b, id),
        ).fetchone()
        conv_id = (unseal(row["body"]).get("conversation") if row else None) or id
        d.execute("delete from records where b=? and id=? and kind='proposal'", (b, id))
        current = d.execute(
            "select checkpoint from conversations where id=? and b=?", (conv_id, b)
        ).fetchone()
        if not row and not current:
            fail("forbidden", 403)
        if current:
            step = unseal(current["checkpoint"])
            prop_body = unseal(row["body"]) if row else {}
            old_pending = step.get("pending")
            summary = step.get("semantic_summary")
            old_last_q = (
                summary.get("last_question_field") if isinstance(summary, dict) else None
            )
            if isinstance(summary, dict):
                summary["pending_confirmation"] = False
                summary["last_question_field"] = None
            step["pending_confirmation"] = False
            prop_ver = prop_body.get("version")
            if isinstance(step.get("provisional_refs"), dict):
                drop_keys = set((prop_body.get("changes") or {}).keys())
                if old_pending:
                    drop_keys.add(old_pending)
                if old_last_q:
                    drop_keys.add(old_last_q)
                if prop_ver is None or step.get("provisional_version") == prop_ver:
                    step.pop("provisional_refs", None)
                    step.pop("provisional_version", None)
                else:
                    for dk in drop_keys:
                        step["provisional_refs"].pop(dk, None)
                    if not step["provisional_refs"]:
                        step.pop("provisional_refs", None)
                        step.pop("provisional_version", None)
            for k in ("refs", "checks", "inputs", "pending", "pending_tasks", "artifacts", "docs_sig", "docs_facts"):
                step.pop(k, None)
            d.execute(
                "update conversations set checkpoint=? where id=? and b=?",
                (seal(step), conv_id, b),
            )
    return {}


@app.get("/api/conversations")
def history(b=B):
    with db() as d:
        return [
            dict(x, pinned=bool(x["pinned"]), archived=bool(x["archived"]))
            for x in rows(
                d,
                "select id,title,pinned,archived,stamp from conversations where b=? order by pinned desc,stamp desc,rowid desc",
                b,
            )
        ]


@app.patch("/api/conversations/{id}")
def rename(id: str, x: History, b=B):
    with db(True) as d:
        if not d.execute(
            "update conversations set title=?,pinned=?,archived=? where b=? and id=?",
            (x.title, x.pinned, x.archived, b, id),
        ).rowcount:
            fail("forbidden", 403)
    return {}


@app.delete("/api/conversations/{id}")
def delete_thread(id: str, b=B):
    with db(True) as d:
        d.execute(
            "update runs set status='cancelled' where c=? and b=? and status in ('queued','running')",
            (id, b),
        )
        d.execute("delete from conversations where b=? and id=?", (b, id))
        d.execute("delete from records where b=? and id=? and kind='proposal'", (b, id))
    return {}


@app.get("/api/conversations/{id}/messages")
def messages(id: str, b=B):
    with db() as d:
        one(d, "select id from conversations where b=? and id=?", b, id)
        turns = [
            {
                "id": r["id"],
                "conversation": id,
                "status": r["status"],
                "input": unseal(r["input"]),
                "result": unseal(r["result"] or "null"),
            }
            for r in rows(
                d, "select * from runs where c=? and b=? order by rowid", id, b
            )
        ]
    # Add navigation to older messages without modifying stored advice.
    seen = set()
    for turn in turns:
        result = turn["result"] or {}
        checks = result.get("checks", [])
        if checks and not any("guide" in check for check in checks) and not turn["input"].get("attachments"):
            facts = (result.get("proposal") or {}).get("changes", {})
            text = turn["input"].get("text", "")
            example = business_example(text, facts.get("activity", "retail"))
            attach_guides(checks, facts, example if example != "retail" or facts else "business",
                          result.get("lang") == "hi", seen)
        seen.update(check["agent"] for check in checks)
    return turns


@app.post("/api/chat/turns")
def chat(x: Chat, tasks: BackgroundTasks, b=B):
    x.text = x.text.strip()
    if not x.text and not x.attachments:
        fail("empty_turn")
    if x.agent and x.agent not in REGISTRY:
        fail("unknown_agent")
    with db(True) as d:
        old = d.execute(
            "select * from runs where client=? and b=?", (x.client, b)
        ).fetchone()
        if old and old["status"] != "failed":
            return {"id": old["id"], "conversation": old["c"], "status": old["status"]}
        for file in x.attachments:
            one(
                d,
                "select id from files where b=? and id=? and (expires='' or expires>=date('now'))",
                b,
                file,
            )
        c = old["c"] if old else x.conversation or uid()
        if x.conversation or old:
            one(d, "select id from conversations where id=? and b=?", c, b)
        else:
            d.execute(
                "insert into conversations(id,b,title,stamp) values(?,?,?,?)",
                (c, b, x.text[:60] or "Document review", now()),
            )
        if d.execute(
            "select 1 from runs where c=? and status in ('running','queued')", (c,)
        ).fetchone():
            fail("busy", 409)
        r = old["id"] if old else uid()
        if old:
            d.execute("delete from events where r=?", (r,))
            d.execute("update runs set status='queued' where id=?", (r,))
        else:
            d.execute(
                "insert into runs values(?,?,?,?,'queued',?,null,?)",
                (r, c, x.client, b, seal(x.model_dump()), now()),
            )
        event(d, r, "queued", {})
    tasks.add_task(run, r)
    return {"id": r, "conversation": c, "status": "queued"}


@app.post("/api/agents/{id}/runs")
def focus(id: str, x: Chat, tasks: BackgroundTasks, b=B):
    x.agent = id
    return chat(x, tasks, b)


@app.get("/api/runs/{id}/events")
def stream(id: str, req: Request, s=AUTH):
    with db() as d:
        one(d, "select id from runs where b=? and id=?", s["business"], id)

    async def generate():
        seq = int(req.headers.get("last-event-id") or 0)
        for _ in range(700):
            with db() as d:
                if not d.execute(
                    "select 1 from sessions where token=? and business=? and expires>?",
                    (s["token"], s["business"], now()),
                ).fetchone():
                    return
                data = rows(
                    d, "select * from events where r=? and seq>? order by seq", id, seq
                )
                row = d.execute("select status from runs where id=?", (id,)).fetchone()
            for item in data:
                seq = item["seq"]
                yield (
                    f"id: {seq}\ndata: "
                    + dump({"stage": item["stage"], "payload": unseal(item["payload"])})
                    + "\n\n"
                )
            if not row or row["status"] not in ("running", "queued"):
                if row and not data:
                    yield (
                        "data: "
                        + dump({"stage": row["status"], "payload": {}})
                        + "\n\n"
                    )
                return
            await asyncio.sleep(0.05 if data else 0.2)

    return StreamingResponse(
        generate(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.post("/api/runs/{id}/cancel")
def cancel(id: str, b=B):
    with db(True) as d:
        if d.execute(
            "update runs set status='cancelled' where id=? and b=? and status in ('running','queued')",
            (id, b),
        ).rowcount:
            event(d, id, "cancelled", {})
        return one(d, "select status from runs where id=? and b=?", id, b)


@app.get("/api/agents")
def registry(b=B):
    with db() as d:
        activity = rows(
            d,
            "select payload,stamp from events join runs on r=id where b=? and stage='agent' order by seq desc limit 100",
            b,
        )
        return {
            "agents": [
                {k: v for k, v in a.items() if k not in ("fn", "params")}
                for a in REGISTRY.values()
            ],
            "states": agent_states(),
            "activity": [
                dict(unseal(x["payload"]), stamp=x["stamp"]) for x in activity
            ],
            "evaluations": records(d, b, "evaluation"),
            "health": health(),
        }


@app.post("/api/evidence")
def add(
    file: UploadFile,
    scope: Literal["task", "vault"] = "task",
    replace: str | None = None,
    b=B,
):
    raw = file.file.read(8000001)
    if len(raw) > 8000000:
        fail("too_large")
    analysis = media.isolate(raw)
    with db(True) as d:
        result = media.upload(
            d, b, file.filename or "document", raw, scope, analysis, replace
        )
        if replace:
            withdraw(d, b, replace)
            invalidate(d, b, ["evidence"])
        return result


@app.get("/api/evidence")
def vault(b=B):
    with db() as d:
        return media.files(d, b)


@app.get("/api/evidence/{id}")
def preview(id: str, revision: int, b=B):
    with db() as d:
        row = one(
            d,
            "select content from files where b=? and id=? and revision=? and scope!='task' and (expires='' or expires>=date('now'))",
            b,
            id,
            revision,
        )
        raw = media.cipher().decrypt(row["content"])
        mime = (
            "application/pdf"
            if raw.startswith(b"%PDF")
            else "image/png"
            if raw.startswith(b"\x89")
            else "image/jpeg"
        )
        return Response(
            raw,
            media_type=mime,
            headers={"Content-Security-Policy": "sandbox; default-src 'none'"},
        )


@app.patch("/api/evidence/{id}")
def permission(id: str, x: Consent, b=B):
    with db(True) as d:
        address = media.premises(snapshot(d, b)["facts"])
        if x.scope == "premises" and not address:
            fail("confirm_address_first")
        if not d.execute(
            "update files set scope=?,name=?,expires=?,address=?,revision=revision+1 where id=? and b=? and scope!='task'",
            (x.scope, x.name, str(x.expires or ""), address, id, b),
        ).rowcount:
            fail("forbidden", 403)
        if x.scope == "vault":
            withdraw(d, b, id)
        return invalidate(d, b, ["evidence"])["audit"]


@app.delete("/api/evidence/{id}")
def delete_file(id: str, b=B):
    with db(True) as d:
        withdraw(d, b, id)
        d.execute("delete from files where b=? and id=?", (b, id))
        return invalidate(d, b, ["evidence"])["audit"]


@app.post("/api/voice/transcribe")
def transcribe(file: UploadFile, hint: Literal["hi", "en", "auto"] = "auto", b=B):
    return media.transcribe(file.file.read(), None if hint == "auto" else hint)


@app.post("/api/voice/speak")
def speak(x: Voice, b=B):
    return Response(media.speak(x.text, x.lang), media_type="audio/wav")


@app.get("/api/scenarios")
def scenarios(b=B):
    with db() as d:
        return records(d, b, "scenario")


@app.post("/api/scenarios")
def scenario(x: Scenario, b=B):
    with db(True) as d:
        if not x.changes:
            fail("empty_changes")
        result = twin(snapshot(d, b, x.version), validate(x.changes), media.files(d, b))
        result["id"] = save(d, b, "scenario", result)
        return result


@app.get("/api/scenarios/{id}/compare")
def comparison(id: str, b=B):
    with db() as d:
        saved = record(d, b, "scenario", id)
        return dict(twin(snapshot(d, b, saved["version"]), saved["changes"], media.files(d, b)), id=id)


@app.post("/api/scenarios/compare")
def compare_pair(pair: Pair, b=B):
    with db() as d:
        def resolve(ref):
            if isinstance(ref, int):
                return twin_state(snapshot(d, b, ref))
            saved = record(d, b, "scenario", ref)
            return twin_state(snapshot(d, b, saved["version"]), saved["changes"])
        return compare_states(resolve(pair.left), resolve(pair.right), media.files(d, b))


def adoption_preview(d, b, id):
    saved = record(d, b, "scenario", id)
    live = snapshot(d, b)
    changes = validate(saved["changes"])
    if "additional_city" in changes and any(not k.startswith("additional_") for k in changes):
        fail("separate_branch_changes")
    if "additional_city" in changes and any(outlet["scenario_id"] == id for outlet in records(d, b, "outlet")):
        fail("already_applied", 409)
    if "turnover" in changes and saved["baseline"].get("period") != live["facts"].get("period"):
        fail("turnover_period_changed", 409)
    if all(live["facts"].get(k) == v for k, v in changes.items()):
        fail("already_applied", 409)
    result = twin(live, changes, media.files(d, b))
    if result["dependencies"]["cycle"]:
        fail("review_dependency_cycle", 409)
    result["preview"] = hashlib.sha256(json.dumps([id, result], sort_keys=True).encode()).hexdigest()
    return result


@app.get("/api/scenarios/{id}/preview")
def preview_scenario(id: str, b=B):
    with db() as d:
        return adoption_preview(d, b, id)


@app.delete("/api/scenarios/{id}")
def discard(id: str, b=B):
    with db(True) as d:
        d.execute("delete from records where id=? and b=? and kind='scenario'", (id, b))
    return {}


@app.post("/api/drafts")
def edit(x: Draft, b=B):
    from .agents import FORM

    with db(True) as d:
        if x.version != snapshot(d, b)["version"]:
            fail("stale_version", 409)
        if set(x.fields) - set(FORM):
            fail("invalid_fields")
        current = pack(d, b)["draft"]
        if x.revision != current["revision"]:
            fail("stale_version", 409)
        edits = {
            k: v
            for k, v in validate(x.fields).items()
            if snapshot(d, b)["facts"].get(k) != v
        }
        save(
            d,
            b,
            "draft",
            {"version": x.version, "revision": x.revision + 1, "edits": edits},
            "draft-" + b,
        )
        return pack(d, b)


@app.post("/api/journeys/evaluate")
def evaluate(b=B):
    with db(True) as d:
        return invalidate(d, b, snapshot(d, b)["facts"])


@app.get("/api/journeys/current/readiness")
@app.get("/api/journeys/current/pack")
def export(format: Literal["pdf", "json", "view"] = "view", b=B):
    with db() as d:
        data = pack(d, b)
    if format == "view":
        return data
    headers = {"Content-Disposition": f'attachment; filename="SAMVAY-mock.{format}"'}
    if format == "json":
        return Response(
            json.dumps(data, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers=headers,
        )
    from .report import render

    return Response(render(data), media_type="application/pdf", headers=headers)


@app.get("/api/notifications")
def notifications(b=B):
    with db() as d:
        return rows(
            d,
            "select * from reminders where b=? and state!='cancelled' order by due",
            b,
        )


@app.post("/api/reminders")
def schedule(x: Reminder, b=B):
    with db(True) as d:
        d.execute(
            "insert into reminders values(?,?,?,?,'scheduled',?) on conflict(b,label,due) do update set state='scheduled' where state='cancelled'",
            (uid(), b, x.label, x.due, x.lang),
        )
    return {}


@app.post("/api/reminders/{id}/{action}")
def modify(
    id: str,
    action: Literal["read", "snooze", "cancel", "reschedule"],
    due: int = 0,
    b=B,
):
    with db(True) as d:
        row = one(d, "select * from reminders where id=? and b=?", id, b)
        state = {"read": "read", "cancel": "cancelled"}.get(action, "scheduled")
        if action == "reschedule" and not now() < due < 4102444800:
            fail("invalid_date")
        value = (
            now() + 3600
            if action == "snooze"
            else due
            if action == "reschedule"
            else row["due"]
        )
        d.execute(
            "update reminders set state=?,due=? where b=? and id=?",
            (state, value, b, id),
        )
    return {}
