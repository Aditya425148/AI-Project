import json
import os
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv
from fastapi import HTTPException

ROOT = Path(__file__).parent
load_dotenv(ROOT.parent / ".env")
HOME = Path(os.getenv("SAMVAY_HOME") or Path.home() / ".samvay").resolve()


def uid():
    return uuid.uuid4().hex


def now():
    return int(time.time())


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def fail(code, status=400):
    raise HTTPException(status, code)


@contextmanager
def db(write=False):
    with closing(sqlite3.connect(HOME / "workspace.db", timeout=10)) as conn, conn:
        conn.row_factory = sqlite3.Row
        conn.execute("pragma foreign_keys=on")
        if write:
            conn.execute("begin immediate")
        yield conn


def one(d, sql, *args):
    row = d.execute(sql, args).fetchone()
    if row is None:
        fail("forbidden", 403)
    return dict(row)


def rows(d, sql, *args):
    return [dict(v) for v in d.execute(sql, args)]


_CIPHERS = {}


def cipher():
    key = _CIPHERS.get(HOME)
    if key is None:
        key = Fernet((HOME / "vault.key").read_bytes())
        _CIPHERS[HOME] = key
    return key


def seal(value):
    return "vault:" + cipher().encrypt(dump(value).encode()).decode()


def unseal(value):
    if value.startswith("vault:"):
        return json.loads(cipher().decrypt(value[6:].encode()))
    return json.loads(value)


def init():
    _CIPHERS.pop(HOME, None)
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = HOME / "vault.key"
    if not key.exists():
        if (HOME / "workspace.db").exists():
            raise RuntimeError("Restore vault.key before reopening this workspace")
        with os.fdopen(
            os.open(key, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
        ) as f:
            f.write(Fernet.generate_key())
    with db() as d:
        d.executescript((ROOT / "001.sql").read_text())
        d.execute(
            "update runs set status='failed' where status in ('running','queued')"
        )
        d.execute("delete from knowledge")
        from .rules import SOURCES

        for code, s in SOURCES.items():
            d.execute(
                "insert into knowledge values(?,?,?)", (code, s["excerpt"], dump(s))
            )


def snapshot(d, b, v=None):
    if v is None:
        v = one(d, "select version from businesses where id=?", b)["version"]
    if not v:
        return {"version": 0, "facts": {}, "refs": {}}
    r = one(d, "select * from snapshots where b=? and version=?", b, v)
    return {
        "version": v,
        "facts": unseal(r["facts"]),
        "refs": unseal(r["refs"]),
        "stamp": r["stamp"],
    }


def save(d, b, kind, data, id=None):
    id = id or uid()
    d.execute(
        "insert into records values(?,?,?,?,?) on conflict(id) do update set body=excluded.body, stamp=excluded.stamp where b=excluded.b and kind=excluded.kind",
        (id, b, kind, seal(data), now()),
    )
    return id


def records(d, b, kind):
    return [
        dict(unseal(r["body"]), id=r["id"], stamp=r["stamp"])
        for r in rows(
            d, "select * from records where b=? and kind=? order by rowid desc", b, kind
        )
    ]


def record(d, b, kind, id):
    return unseal(
        one(d, "select body from records where b=? and kind=? and id=?", b, kind, id)[
            "body"
        ]
    )


def event(d, r, stage, payload):
    d.execute(
        "insert into events(r,stage,payload) values(?,?,?)", (r, stage, seal(payload))
    )


def withdraw(d, b, file_id):
    # Remove historical document cards and derived links. Confirmed snapshots stay immutable.
    def scrub(value):
        if isinstance(value, dict):
            return {k: scrub(v) for k, v in value.items()}
        if isinstance(value, list):
            return [
                scrub(x)
                for x in value
                if not (isinstance(x, dict) and x.get("id") == file_id)
            ]
        return value

    for r in rows(d, "select id,result from runs where b=? and result is not null", b):
        before = unseal(r["result"])
        if file_id not in dump(before):
            continue
        after = scrub(before)
        d.execute("update runs set result=? where id=?", (seal(after), r["id"]))
        d.execute(
            "update events set payload=? where r=? and stage='completed'",
            (seal(after), r["id"]),
        )
    for r in records(d, b, "scenario"):
        if file_id in dump(r):
            save(d, b, "scenario", scrub(r), r["id"])


def tick():
    with db(True) as d:
        d.execute(
            "update reminders set state='unread' where state='scheduled' and due<=?",
            (now(),),
        )
        d.execute("delete from sessions where expires<=?", (now(),))
        d.execute("delete from files where scope='task' and created<?", (now() - 3600,))
        for item in rows(
            d, "select id,b from files where expires!='' and expires<date('now')"
        ):
            withdraw(d, item["b"], item["id"])
            d.execute("delete from files where id=?", (item["id"],))
