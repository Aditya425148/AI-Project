import socket
import time

from test_app import confirm, put, readiness, send

from app import store
from app.agents import eligibility, intake, language


def test_offline_private_state(c, monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Network disabled")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    msg = send(c, "I run a bakery called PrivateName in Meerut. Shop 12", think=True)
    p = msg["result"]["proposal"]
    confirm(c, 0, p["changes"], proposal=p["id"])
    with store.db() as d:
        for table, fields in [
            ("runs", "input,result"),
            ("conversations", "checkpoint"),
            ("snapshots", "facts,refs"),
            ("events", "payload"),
        ]:
            rows = d.execute("select " + fields + " from " + table).fetchall()
            assert all(
                "PrivateName" not in str(v) and v.startswith("vault:")
                for row in rows
                for v in row
            )
    assert c.get("/api/session").json()["snapshot"]["facts"]["name"] == "PrivateName"


def test_draft_revision(c):
    confirm(c, 0, {"name": "A", "activity": "bakery"})
    data = {"version": 1, "revision": 0, "fields": {"name": "B"}}
    assert c.post("/api/drafts", json=data).json()["draft"]["revision"] == 1
    assert c.post("/api/drafts", json=data).status_code == 409
    assert "unconfirmed draft edits" in readiness(c)["audit"]["blockers"]
    assert (
        c.post("/api/drafts", json=dict(data, revision=1, fields={"name": "A"})).json()[
            "draft"
        ]["provenance"]["name"]
        == "confirmed edit"
    )


def test_cancel_stream_and_cleanup(c, monkeypatch):
    import app.main

    monkeypatch.setattr(app.main, "run", lambda _: None)
    response = c.post(
        "/api/chat/turns", json={"client": "cancellation", "text": "hello"}
    )
    run = response.json()["id"]
    assert c.post("/api/runs/" + run + "/cancel").json()["status"] == "cancelled"
    stream = c.get("/api/runs/" + run + "/events").text
    assert "cancelled" in stream and "queued" in stream
    seq = stream.splitlines()[0].split(": ")[1]
    assert (
        "queued"
        not in c.get(
            "/api/runs/" + run + "/events", headers={"last-event-id": seq}
        ).text
    )
    c.delete("/api/conversations/" + response.json()["conversation"])
    assert c.get("/api/runs/" + run + "/events").status_code == 403


def test_evidence_withdrawal(c):
    confirm(c, 0, {"address": "Shop 21", "occupancy": "rented", "city": "Meerut"})
    file = put(c)
    path = "/api/evidence/" + file["id"]
    c.patch(path, json={"name": "proof", "scope": "premises"})
    turn = send(c, "", attachments=[file["id"]])
    url = "/api/conversations/" + turn["conversation"] + "/messages"
    assert "Shop 21" in str(
        c.get(url).json()[0]["result"]["artifacts"]["DocumentIntelligenceAgent"]
    )
    c.delete(path)
    assert (
        c.get(url).json()[0]["result"]["artifacts"]["DocumentIntelligenceAgent"][
            "documents"
        ]
        == []
    )
    assert not readiness(c)["draft"]["evidence"]


def test_pending_period_language():
    assert language("What about my main office?", "hi") == "en"
    assert intake("15 lakh", "hi", "turnover")["changes"] == {"turnover": 1500000}
    assert eligibility(
        [
            {"kind": "conditional", "missing": ["period"]},
            {"kind": "optional", "missing": ["period"]},
        ]
    )["missing"] == ["period"]


def test_schedule_restart(c):
    due = int(time.time()) - 60
    c.post("/api/reminders", json={"label": "Test only", "due": due})
    store.init()
    store.tick()
    reminder = c.get("/api/notifications").json()[0]
    path = "/api/reminders/" + reminder["id"]
    c.post(path + "/reschedule?due=" + str(due + 600))
    assert c.get("/api/notifications").json()[0]["state"] == "scheduled"
