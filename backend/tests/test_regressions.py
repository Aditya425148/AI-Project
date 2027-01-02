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


def test_session_validation_and_cors():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, headers={"X-Samvay": "1"}) as client:
        assert (
            client.post(
                "/api/session",
                json={
                    "login": "  trimmed_user  ",
                    "password": "demo-secret-123",
                    "create": True,
                },
            ).status_code
            == 200
        )
        bad = client.post(
            "/api/session",
            json={"login": "bad user", "password": "secret-password-123"},
        )
        assert bad.status_code == 422
        payload = bad.json()
        assert payload["detail"] == "invalid_input"
        assert any(e["field"] == "login" for e in payload["errors"])
        assert "secret-password-123" not in str(payload)

        preflight = client.options(
            "/api/session",
            headers={
                "Origin": "http://127.0.0.1:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-samvay",
            },
        )
        assert preflight.status_code == 200
        assert (
            preflight.headers.get("access-control-allow-origin")
            == "http://127.0.0.1:3000"
        )


def test_step1_master_agent_routing_and_synthesis(c):
    # 1. Sorted department results and all mandatory/conditional checks preserved
    confirm(
        c,
        0,
        {
            "activity": "food",
            "trade": "export",
            "supplies": "goods",
            "exemption": "no",
            "employees": 25,
            "innovation": "yes",
        },
    )
    multi = send(c, "What checks apply to my business?")["result"]
    kinds = [x["kind"] for x in multi["checks"]]
    rank = {"mandatory": 0, "conditional": 1, "optional": 2, "unresolved": 3}
    assert kinds == sorted(kinds, key=rank.__getitem__)
    for chk in multi["checks"]:
        if chk["kind"] in ("mandatory", "conditional"):
            assert chk["message"] in multi["answer"]

    # 2. Activity-aware follow-up questions (not hardcoded to bakery)
    en_food = send(c, "I run a restaurant in Meerut. What should I prepare?")["result"]
    assert "Do you bake" not in en_food["answer"]
    assert "prepare the food products" in en_food["answer"]
    hi_food = send(c, "Main Meerut mein restaurant khol raha hun.")["result"]
    assert "Aap bakery" not in hi_food["answer"]
    assert "food ka kaam" in hi_food["answer"]

    # 3. Focused utility-agent routing avoids unnecessary executions
    focused = send(
        c,
        "Explain show cause FSSAI notice",
        agent="GovernmentLanguageTranslatorAgent",
    )["result"]
    executed = {x["agent"] for x in focused["activity"]}
    assert executed == {
        "BusinessIntelligenceAgent",
        "MasterMediatorAgent",
        "GovernmentLanguageTranslatorAgent",
    }

    # 4. RegistrationEligibilityAgent results included in final response when requested
    elig = send(c, "Show eligibility", agent="RegistrationEligibilityAgent")["result"]
    assert "1. " in elig["answer"]
    assert "FSSAI" in elig["answer"] and "DGFT" in elig["answer"]
    assert "Agent" not in elig["answer"]


def test_step2_memory_and_checkpoint_correctness(c, monkeypatch):
    # 1. Invalidate cached department checks when city/state changes
    confirm(
        c,
        0,
        {
            "activity": "bakery",
            "preparation": "prepare",
            "premises": "commercial shop",
            "turnover": 1000000,
            "period": "FY 2025-26",
            "city": "Delhi",
            "state": "Delhi",
            "authority": "MCD",
        },
    )
    t1 = send(c, "Check MCD and FSSAI for Delhi")
    cid = t1["conversation"]
    assert any(
        x["agent"] == "MunicipalAgent" and x["status"] == "conditional"
        for x in t1["result"]["checks"]
    )
    # Change city to Noida -> cached Delhi MunicipalAgent check must invalidate
    t2 = send(c, "My city is Noida in Uttar Pradesh", cid)
    assert any(
        x["agent"] == "MunicipalAgent" and x["status"] == "unresolved"
        for x in t2["result"]["checks"]
    )

    # 2. Prevent stale pending proposals & stale pending field reuse after confirm()
    p = t2["result"]["proposal"]
    assert p is not None
    confirm(c, 1, p["changes"], proposal=p["id"])
    assert c.get("/api/session").json()["proposals"] == []
    # A short reply after confirmation must not bind to an old pending prompt
    t3 = send(c, "hello", cid)
    assert t3["result"]["proposal"] is None

    # 3. Manual confirm without proposal ID invalidates stale v2 checks & proposals
    t4 = send(c, "My turnover is 20 lakh for FY 2025-26", cid)
    assert t4["result"]["proposal"] is not None
    with store.db() as d:
        ckpt_before = store.unseal(
            d.execute("select checkpoint from conversations where id=?", (cid,)).fetchone()[0]
        )
    assert ckpt_before["version"] == 2 and ckpt_before["checks"]

    confirm(c, 2, {"name": "NewName"})
    assert c.get("/api/session").json()["proposals"] == []
    from app import agents

    calls = []
    orig_screen = agents.screen

    def spy_screen(agent, f, hi=False, day=None):
        calls.append(agent)
        return orig_screen(agent, f, hi, day)

    monkeypatch.setattr("app.agents.screen", spy_screen)
    t5 = send(c, "yes", cid)
    # Older v2 checks were NOT reused at v3; FSSAIAgent re-evaluated cleanly
    assert "FSSAIAgent" in calls and t5["result"]["proposal"] is None

    # 4. Preserve conversation language context & confirmed facts across sessions
    t_hi = send(c, "मैं मेरठ में बेकरी खोलना चाहता हूँ।")
    hi_cid = t_hi["conversation"]
    c.delete("/api/session")
    r = c.post(
        "/api/session",
        json={"login": "demo", "password": "demo-secret-123", "register": False},
    )
    assert r.status_code == 200
    store.init()
    session_data = c.get("/api/session").json()
    assert session_data["snapshot"]["facts"]["name"] == "NewName"
    resumed_turn = send(c, "yes", hi_cid)
    assert resumed_turn["result"]["lang"] == "hi"


def test_step3_parallel_pause_resume_and_recovery(c, monkeypatch):
    from app import workflow

    # 1. Completed specialist vs blocked specialist -> waiting_for_input -> resume only blocked
    confirm(
        c,
        0,
        {
            "activity": "bakery",
            "preparation": "prepare",
            "premises": "commercial shop",
            "city": "Delhi",
            "state": "Delhi",
            "authority": "MCD",
            "address": "Shop 12",
            "channel": "offline",
            "states": "Delhi",
            "investment": 500000,
            "trade": "export",
            "supplies": "goods",
            "exemption": "no",
            "entity": "LLP",
            "innovation": "yes",
            "formation": "new entity",
        },
    )
    t1 = send(c, "Check my registration and export eligibility")
    cid = t1["conversation"]
    r1 = t1["result"]
    assert r1["task_status"] == "waiting_for_input"
    assert r1["pending_tasks"]["FSSAIAgent"]["status"] == "waiting_for_input"
    assert "DGFTAgent" not in r1["pending_tasks"]
    assert "MunicipalAgent" not in r1["pending_tasks"]

    # Track which agents execute in Wave 1/Wave 2 and verify dependency ordering
    executed = []
    orig_execute = workflow.execute

    def spy_execute(agent, ctx, deadline, tool=None):
        executed.append(agent)
        return orig_execute(agent, ctx, deadline, tool)

    monkeypatch.setattr(workflow, "execute", spy_execute)

    # User supplies only the missing turnover & period -> completed specialists must NOT rerun
    t2 = send(c, "My turnover is 10 lakh for FY 2025-26", cid)
    r2 = t2["result"]
    assert "DGFTAgent" not in executed and "MunicipalAgent" not in executed
    assert "FSSAIAgent" in executed and "MSMEUdyamAgent" in executed
    assert "FSSAIAgent" not in r2["pending_tasks"]
    assert r2["task_status"] == "waiting_for_confirmation"
    assert r2["proposal"] is not None

    # Confirm proposal -> turn reaches completed state with empty pending_tasks
    p = r2["proposal"]
    confirm(c, 1, p["changes"], proposal=p["id"])
    executed.clear()
    t3 = send(c, "Check schemes and audit", cid, think=True)
    assert t3["result"]["task_status"] == "completed"
    assert t3["result"]["pending_tasks"] == {}
    # Dependency order: Wave 1 independent agents ran before Wave 2 dependent agents
    reg_idx = executed.index("RegistrationEligibilityAgent")
    audit_idx = executed.index("IndependentAuditAgent")
    assert executed.index("SchemeDiscoveryAgent") < reg_idx < audit_idx

    # 2. Mid-run cancellation aborts cleanly during Wave 1 flush without overwriting cancelled status
    with store.db(True) as d:
        run_id = "cancel-mid-wave"
        d.execute(
            "insert into runs values(?,?,?,?,'queued',?,null,?)",
            (
                run_id,
                cid,
                "mid-wave-cancel",
                c.get("/api/session").json()["business"],
                store.seal(
                    {
                        "client": "mid-wave-cancel",
                        "conversation": cid,
                        "text": "Check schemes and audit",
                        "attachments": [],
                        "agent": None,
                        "source": "text",
                        "locale": "en",
                        "think": True,
                    }
                ),
                store.now(),
            ),
        )
    orig_exec2 = workflow.execute

    def cancel_during_wave1(agent, ctx, deadline, tool=None):
        if agent == "SchemeDiscoveryAgent":
            with store.db(True) as d:
                d.execute("update runs set status='cancelled' where id=?", (run_id,))
                store.event(d, run_id, "cancelled", {})
        return orig_exec2(agent, ctx, deadline, tool)

    monkeypatch.setattr(workflow, "execute", cancel_during_wave1)
    workflow.run(run_id)
    with store.db() as d:
        assert (
            d.execute("select status from runs where id=?", (run_id,)).fetchone()[0]
            == "cancelled"
        )
    stream = c.get("/api/runs/" + run_id + "/events").text
    assert '"stage":"cancelled"' in stream and '"stage":"completed"' not in stream
    # SSE Last-Event-ID recovery replays only events after the given sequence id
    first_seq = stream.splitlines()[0].split(": ")[1]
    resumed_stream = c.get(
        "/api/runs/" + run_id + "/events", headers={"last-event-id": first_seq}
    ).text
    assert '"stage":"cancelled"' in resumed_stream and "Checking saved documents" not in resumed_stream


def test_step4_restart_recovery_and_optimizations(c, monkeypatch):
    import httpx
    from fastapi.testclient import TestClient
    from test_app import cloud

    from app import gateway, workflow
    from app.main import app

    # 1. Gateway reuses one HTTP client across calls and closes on exit
    cloud(monkeypatch)
    clients = []
    seen_hosts = []

    def handler(req):
        seen_hosts.append(req.url.host)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"field":"turnover"}'}}],
                "candidates": [{"content": {"parts": [{"text": '{"field":"turnover"}'}]}}],
            },
        )

    with gateway.Gateway(httpx.MockTransport(handler)) as gw:
        c1 = gw._http()
        gw.choose("FSSAIAgent", ["turnover", "period"], "bakery")
        c2 = gw._http()
        gw.choose("MSMEUdyamAgent", ["investment", "turnover"], "bakery")
        assert c1 is c2 and not c1.is_closed
        clients.append(c1)
    assert clients[0].is_closed and len(seen_hosts) == 2

    # 2. Avoid redundant pack() on audit/pending turns and skip Gateway when <= 1 missing field
    cloud_calls = []
    monkeypatch.setattr(
        workflow,
        "Gateway",
        lambda: gateway.Gateway(
            httpx.MockTransport(lambda r: (cloud_calls.append(r), handler(r))[1])
        ),
    )
    confirm(
        c,
        0,
        {
            "activity": "bakery",
            "preparation": "prepare",
            "premises": "commercial shop",
            "city": "Delhi",
            "state": "Delhi",
            "authority": "MCD",
            "address": "Shop 12",
            "channel": "offline",
            "states": "Delhi",
            "investment": 500000,
            "turnover": 1000000,
            "trade": "export",
            "supplies": "goods",
            "exemption": "no",
        },
    )
    # Only 1 field missing across checks ("period"): 0 cloud calls should be made
    one_missing = send(c, "Check FSSAI")
    assert len(cloud_calls) == 0 and one_missing["result"]["pending"] == "period"

    monkeypatch.setenv("SAMVAY_MODE", "local")
    monkeypatch.setattr(workflow, "Gateway", gateway.Gateway)
    # Re-apply pack spy in local mode
    orig_pack = workflow.pack
    monkeypatch.setattr(
        workflow,
        "pack",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("redundant pack")),
    )
    audit_turn = send(c, "Check audit and pending readiness", think=True)
    assert audit_turn["result"]["artifacts"]["IndependentAuditAgent"]["status"] in (
        "blocked",
        "ready for manual review",
    )
    monkeypatch.setattr(workflow, "pack", orig_pack)

    # 3. Pause/resume & SSE recovery across simulated backend restart (store.init + fresh client)
    b2 = c.post("/api/businesses", json={"label": "RestartCo"}).json()["business"]
    c.post(
        "/api/businesses/" + b2 + "/confirm",
        json={
            "key": "restart-init",
            "version": 0,
            "changes": {
                "activity": "bakery",
                "preparation": "prepare",
                "premises": "commercial shop",
                "city": "Delhi",
                "state": "Delhi",
                "authority": "MCD",
                "address": "Shop 12",
                "channel": "offline",
                "states": "Delhi",
                "investment": 500000,
                "trade": "export",
                "supplies": "goods",
                "exemption": "no",
            },
        },
    )
    paused = send(c, "Check my registration and export eligibility")
    cid = paused["conversation"]
    rid = paused["id"]
    assert paused["result"]["task_status"] == "waiting_for_input"

    store.init()
    with TestClient(app, headers={"X-Samvay": "1"}) as fresh:
        assert (
            fresh.post(
                "/api/session",
                json={"login": "demo", "password": "demo-secret-123", "register": False},
            ).status_code
            == 200
        )
        assert fresh.post("/api/businesses/" + b2 + "/select").status_code == 200
        sse_full = fresh.get("/api/runs/" + rid + "/events").text
        assert '"stage":"completed"' in sse_full
        first_seq = sse_full.splitlines()[0].split(": ")[1]
        sse_tail = fresh.get(
            "/api/runs/" + rid + "/events", headers={"last-event-id": first_seq}
        ).text
        assert '"stage":"completed"' in sse_tail and '"stage":"queued"' not in sse_tail

        resumed_exec = []
        orig_exec = workflow.execute

        def spy_exec(agent, ctx, deadline, tool=None):
            resumed_exec.append(agent)
            return orig_exec(agent, ctx, deadline, tool)

        monkeypatch.setattr(workflow, "execute", spy_exec)
        resumed = send(fresh, "My turnover is 10 lakh for FY 2025-26", cid)
        assert "DGFTAgent" not in resumed_exec
        assert "FSSAIAgent" in resumed_exec
        assert resumed["result"]["task_status"] == "waiting_for_confirmation"


def test_orchestration_intelligence_failures_and_chat_isolation(c, monkeypatch):
    import threading

    from app import workflow

    # 1. Zero-fact helpful response + natural non-robotic follow-up questions
    general = send(c, "What licenses do I need?")["result"]
    assert "GST" in general["answer"] and "What does your business do?" in general["answer"]

    labour_q = send(c, "I have 25 employees for client billing work in Delhi")["result"]
    # "client billing work" must NOT trigger false-positive third-party blocking
    assert labour_q["proposal"] is not None
    assert "worker_type" not in labour_q["answer"]
    assert "permanent, contract, or part-time" in labour_q["answer"]

    # 2. Multi-intent synthesis includes SchemeDiscoveryAgent findings
    scheme_turn = send(c, "What schemes apply to my business?")["result"]
    assert "DPIIT" in scheme_turn["answer"] or "Udyam" in scheme_turn["answer"]

    # 3. Non-blocking progressive Wave 1 + graceful per-agent failure (never fabricate)
    confirm(
        c,
        0,
        {
            "activity": "bakery",
            "preparation": "prepare",
            "premises": "commercial shop",
            "city": "Delhi",
            "state": "Delhi",
            "authority": "MCD",
            "trade": "export",
            "supplies": "goods",
            "exemption": "no",
        },
    )
    timestamps = {}
    orig_exec = workflow.execute
    slow_started = threading.Event()

    def progressive_and_failing(agent, ctx, deadline, tool=None):
        if agent == "DGFTAgent":
            slow_started.wait(timeout=0.5)
            timestamps["DGFTAgent_done"] = time.monotonic()
            return orig_exec(agent, ctx, deadline, tool)
        if agent == "FSSAIAgent":
            slow_started.set()
            time.sleep(0.2)
            raise RuntimeError("simulated specialist failure")
        return orig_exec(agent, ctx, deadline, tool)

    monkeypatch.setattr(workflow, "execute", progressive_and_failing)
    partial = send(c, "Check FSSAI and DGFT")
    pr = partial["result"]
    # DGFTAgent completed successfully while FSSAIAgent failed cleanly
    assert any(x["agent"] == "DGFTAgent" and x["status"] == "applicable" for x in pr["checks"])
    assert not any(x["agent"] == "FSSAIAgent" for x in pr["checks"])
    assert pr["pending_tasks"]["FSSAIAgent"]["status"] == "failed"
    assert "FSSAI" in pr["answer"] and "no assumptions were made" in pr["answer"]
    assert "FSSAIAgent" not in pr["answer"]
    monkeypatch.setattr(workflow, "execute", orig_exec)

    # 4. Independent chats: separate conversation IDs, messages, checkpoints, and proposals
    c.post("/api/businesses", json={"label": "ChatIsolation"})
    chat_a = send(c, "My business is named AlphaBake in Noida")
    cid_a = chat_a["conversation"]
    chat_b = send(c, "Main Meerut mein BetaTech factory khol raha hun")
    cid_b = chat_b["conversation"]
    assert cid_a != cid_b

    # Interleave turn on chat_a -> must stay English and keep AlphaBake/Noida without leaking BetaTech/Meerut
    a2 = send(c, "yes", cid_a)
    assert a2["result"]["lang"] == "en"
    assert a2["result"]["proposal"]["changes"]["city"] == "Noida"
    assert "BetaTech" not in str(a2)

    # Interleave turn on chat_b -> must stay Hindi and keep manufacturing/Meerut without leaking AlphaBake/Noida
    b2 = send(c, "yes", cid_b)
    assert b2["result"]["lang"] == "hi"
    assert b2["result"]["proposal"]["changes"]["city"] == "Meerut"
    assert "AlphaBake" not in str(b2)

    msgs_a = c.get(f"/api/conversations/{cid_a}/messages").json()
    msgs_b = c.get(f"/api/conversations/{cid_b}/messages").json()
    assert len(msgs_a) == 2 and len(msgs_b) == 2
    assert all(m["conversation"] == cid_a for m in msgs_a)
    assert all(m["conversation"] == cid_b for m in msgs_b)


def test_dynamic_orchestration_business_types_and_agent_lifecycle(c, monkeypatch):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from app import agents, workflow

    # 1. Computer shop (retail) -> never invokes FSSAI, Environment, or DGFT
    comp = send(c, "I want to open a computer shop in Bengaluru. What licenses do I need?")
    comp_res = comp["result"]
    comp_agents = {x["agent"] for x in comp_res["checks"]}
    assert "FSSAIAgent" not in comp_agents
    assert "EnvironmentAgent" not in comp_agents
    assert "DGFTAgent" not in comp_agents
    assert {"GSTAgent", "MunicipalAgent", "MSMEUdyamAgent"} <= comp_agents
    assert "computer shop" in comp_res["answer"].lower()
    assert "Bengaluru" in comp_res["answer"]

    # Explicit irrelevant question: "Do I need FSSAI for my computer shop?" -> inapplicable
    fssai_q = send(c, "Do I need FSSAI for my computer shop?", comp["conversation"])["result"]
    assert any(
        x["agent"] == "FSSAIAgent" and x["status"] == "inapplicable"
        for x in fssai_q["checks"]
    )
    assert "food businesses" in fssai_q["answer"].lower()

    # Follow-up preserves computer shop + Bengaluru context
    comp_fup = send(c, "offline", comp["conversation"])["result"]
    assert comp_fup["proposal"]["changes"]["channel"] == "offline"
    assert comp_fup["proposal"]["changes"]["city"] == "Bengaluru"

    # 2. Restaurant -> FSSAI + Municipal + Labour + GST
    rest = send(c, "I want to open a restaurant in Delhi with 15 staff")["result"]
    rest_agents = {x["agent"] for x in rest["checks"]}
    assert {"FSSAIAgent", "MunicipalAgent", "LabourAgent", "GSTAgent"} <= rest_agents
    assert "restaurant" in rest["answer"].lower()

    # 3. Manufacturing -> Environment + Labour + GST + Municipal (no FSSAI)
    mfg = send(
        c,
        "Setting up a manufacturing factory in Noida with 30 employees and printing process",
    )["result"]
    mfg_agents = {x["agent"] for x in mfg["checks"]}
    assert "FSSAIAgent" not in mfg_agents
    assert {"EnvironmentAgent", "LabourAgent", "GSTAgent", "MunicipalAgent"} <= mfg_agents
    assert "State Pollution Control Board" in mfg["answer"]

    # 4. Consultancy -> GST + Labour + Udyam (no FSSAI, no Environment, no DGFT)
    cons = send(c, "Starting a software consultancy in Pune with 8 employees")["result"]
    cons_agents = {x["agent"] for x in cons["checks"]}
    assert "FSSAIAgent" not in cons_agents
    assert "EnvironmentAgent" not in cons_agents
    assert "DGFTAgent" not in cons_agents
    assert {"GSTAgent", "LabourAgent", "MSMEUdyamAgent"} <= cons_agents
    assert cons["proposal"]["changes"]["supplies"] == "services"
    assert cons["proposal"]["changes"]["city"] == "Pune"

    # 5. Dynamic registry states: auto-init, unavailable agent, busy queuing, retry, concurrent chats
    states = c.get("/api/agents").json()["states"]
    assert states["GSTAgent"]["initialized"] and states["GSTAgent"]["status"] == "available"

    # Unavailable agent (fn=None) -> marked failed, never crashes turn or fabricates result
    orig_fn = agents.REGISTRY["GSTAgent"]["fn"]
    monkeypatch.setitem(agents.REGISTRY["GSTAgent"], "fn", None)
    with agents._STATE_LOCK:
        agents._AGENT_RUNTIME["GSTAgent"]["initialized"] = False
    unavail = send(c, "Check GST for my software consultancy in Pune")["result"]
    assert unavail["pending_tasks"]["GSTAgent"]["status"] == "failed"
    assert not any(x["agent"] == "GSTAgent" for x in unavail["checks"])
    assert "GST" in unavail["answer"] and "no assumptions were made" in unavail["answer"]
    assert "GSTAgent" not in unavail["answer"]
    # Restore GSTAgent -> auto-recovers on next use
    monkeypatch.setitem(agents.REGISTRY["GSTAgent"], "fn", orig_fn)
    recovered = send(c, "Check GST for my software consultancy in Pune")["result"]
    assert any(x["agent"] == "GSTAgent" for x in recovered["checks"])

    # Busy non-concurrency-safe agent queues and executes once slot frees
    monkeypatch.setitem(agents.REGISTRY["StartupIndiaAgent"], "concurrency_safe", False)
    with agents._STATE_LOCK:
        agents._AGENT_RUNTIME["StartupIndiaAgent"]["active"] = 1
        agents._AGENT_RUNTIME["StartupIndiaAgent"]["status"] = "busy"

    def release_later():
        time.sleep(0.15)
        agents.release_agent("StartupIndiaAgent")

    t = threading.Thread(target=release_later)
    t.start()
    ok, _ = agents.acquire_agent("StartupIndiaAgent", time.monotonic() + 2)
    assert ok
    agents.release_agent("StartupIndiaAgent")
    t.join()

    # Transient retryable failure retries once automatically and succeeds
    calls = {"n": 0}
    orig_exec = workflow.execute

    def flaky_exec(name, ctx, deadline, tool=None):
        if name == "MSMEUdyamAgent" and calls["n"] == 0:
            calls["n"] += 1
            return agents.AgentResult(
                agent_id=name, task_id="t1", task_status="failed", retryable=True
            )
        return orig_exec(name, ctx, deadline, tool)

    monkeypatch.setattr(workflow, "execute", flaky_exec)
    retried = send(c, "Check Udyam for my consultancy in Pune")["result"]
    assert calls["n"] == 1 and any(x["agent"] == "MSMEUdyamAgent" for x in retried["checks"])
    monkeypatch.setattr(workflow, "execute", orig_exec)

    # Concurrent independent chats execute simultaneously without cross-chat interference
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(
            send, c, "I run a bakery named SunBake in Meerut"
        )
        f2 = pool.submit(
            send, c, "I run a consultancy named MindCorp in Hyderabad"
        )
        r1, r2 = f1.result(), f2.result()
    assert r1["conversation"] != r2["conversation"]
    assert r1["result"]["proposal"]["changes"]["name"] == "SunBake"
    assert r2["result"]["proposal"]["changes"]["name"] == "MindCorp"
    assert "MindCorp" not in str(r1) and "SunBake" not in str(r2)


def test_audit_fixes_intent_startup_followup_jurisdiction_gateway_and_prose(
    c, monkeypatch
):
    import re
    from pathlib import Path

    from app import agents, gateway

    # 1. Intent extraction: contract workers, exporting components, postfix forecast
    ext = agents.extract(
        "We run a software consultancy in Bengaluru with 22 contract workers, exporting components, 12 lakh expected"
    )
    assert ext["employees"]["value"] == "22"
    assert ext["worker_type"]["value"].lower() == "contract"
    assert ext["trade"]["value"].lower() == "export"
    assert ext["forecast"]["value"] == 1200000
    assert "turnover" not in ext

    # Preserves existing extraction contracts
    assert agents.extract("expected turnover 15 lakh")["forecast"]["value"] == 1500000
    assert "turnover" not in agents.extract("expected turnover 15 lakh")
    assert agents.intake("My address is Shop 24. What if I open in Noida?", "en", None)[
        "changes"
    ] == {"address": "Shop 24"}

    # 2. Explicit agent outputs + Jurisdiction awareness (Bengaluru)
    t1 = send(
        c,
        "We are starting a software consultancy in Bengaluru with 22 contract workers, exporting components. Also check Startup India recognition.",
    )
    r1 = t1["result"]
    assert "Startup India —" in r1["answer"]
    assert "MCD in Delhi" not in r1["answer"]
    assert r1["pending"] != "authority"
    agent_ids = {x["agent"] for x in r1["checks"]}
    assert {"GSTAgent", "LabourAgent", "DGFTAgent", "StartupIndiaAgent"} <= agent_ids

    # Non-Delhi Municipal check clearly discloses Delhi-only verified scope & local guidance
    retail = send(c, "Opening a computer shop in Bengaluru")["result"]
    assert "currently only Delhi MCD is covered" in retail["answer"]
    assert "MCD in Delhi" not in retail["answer"]
    assert retail["pending"] != "authority"

    # 3. Follow-up intelligence: updates context, skips uncertain field, avoids repeating Turn 1 verbatim
    t2 = send(
        c,
        "not sure about turnover yet, maybe 12 lakh expected",
        t1["conversation"],
    )
    r2 = t2["result"]
    assert r2["proposal"]["changes"]["forecast"] == 1200000
    assert "turnover" not in r2["proposal"]["changes"]
    assert "1,200,000 INR" in r2["answer"]
    assert "Guidance for your software consultancy (Bengaluru):" not in r2["answer"]
    assert r2["pending"] != "turnover"

    # 4 & 5. Model warning suppressed for local/unverified/budget_local + zero internal agent leaks in think=True
    think_turn = send(
        c,
        "Simulate what if we open a branch in Chennai for our software consultancy with Startup India recognition",
        think=True,
    )["result"]
    ans = think_turn["answer"]
    assert not re.search(r"\b\w+Agent\b", ans), f"Internal agent ID leaked: {ans}"
    assert "(conditional ·" not in ans
    assert "Some model steps were unavailable" not in ans

    # Verify .env model configuration matches gateway.MODELS
    env_text = Path("app").resolve().parent.joinpath(".env").read_text()
    for p, model_id in gateway.MODELS.items():
        assert f"{p.upper()}_MODEL={model_id}" in env_text

    # Budget exhaustion -> budget_local must not trigger unavailability warning
    monkeypatch.setenv("SAMVAY_MODE", "free-cloud")
    monkeypatch.setenv("FREE_ONLY", "true")
    monkeypatch.setenv("MAX_CLOUD_CALLS_PER_TURN", "0")
    for p, m in gateway.MODELS.items():
        monkeypatch.setenv(p.upper() + "_MODEL", m)
        monkeypatch.setenv(p.upper() + "_API_KEY", "test-only")
        monkeypatch.setenv(gateway.FLAGS[p], "true")
    budget_turn = send(c, "Bakery in Delhi")["result"]
    assert "Some model steps were unavailable" not in budget_turn["answer"]

    # 7. Gateway performance: local or unverified without Ollama skips SQLite reserve/state calls
    monkeypatch.setenv("SAMVAY_MODE", "local")
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    calls = {"state": 0, "reserve": 0}
    monkeypatch.setattr(gateway, "state", lambda p: (calls.__setitem__("state", calls["state"] + 1) or "local"))
    monkeypatch.setattr(gateway, "reserve", lambda p, r: (calls.__setitem__("reserve", calls["reserve"] + 1) or False))
    with gateway.Gateway() as gw:
        field, mode = gw.choose("GSTAgent", ["city", "address"], "retail")
    assert (field, mode) == (None, "local")
    assert calls == {"state": 0, "reserve": 0}

    monkeypatch.setenv("SAMVAY_MODE", "free-cloud")
    monkeypatch.setenv("MAX_CLOUD_CALLS_PER_TURN", "5")
    monkeypatch.setenv("GEMINI_MODEL", "mismatch-model")
    with gateway.Gateway() as gw:
        field2, mode2 = gw.choose("GSTAgent", ["city", "address"], "retail")
    assert (field2, mode2) == (None, "unverified")
    assert calls == {"state": 0, "reserve": 0}


def test_centralized_prompt_engineering_system_and_instruction_adherence(
    c, monkeypatch
):
    import json

    import httpx
    from test_app import cloud

    from app import agents, gateway, prompt_system, store, workflow

    # 1. All 21 registered agents have modular specs, boundaries, output contract & examples
    lib = prompt_system.load_prompt_library()
    assert set(lib.agents) == set(agents.REGISTRY)
    assert lib.version >= 3
    assert len(lib.global_boundaries) >= 4
    assert len(lib.followup_rubric) >= 3
    for name, spec in lib.agents.items():
        assert spec.role and spec.expertise and spec.objective
        assert spec.responsibilities and spec.boundaries and spec.context_keys
        assert spec.examples, f"{name} missing few-shot examples"
        for ex in spec.examples:
            assert isinstance(ex.output, prompt_system.StructuredAgentDecision)

    # 2. Selective context scoping & strict PII exclusion in compiled prompts
    raw_sensitive = {
        "facts": {
            "name": "SecretBakery",
            "address": "Shop 99B",
            "city": "Bengaluru",
            "state": "Karnataka",
            "trade": "export",
            "supplies": "goods",
            "turnover": 9876543,
        },
        "subtype": "software consultancy",
        "skipped_fields": ["turnover"],
        "conflicts": ["address"],
        "open_checks": ["DGFTAgent", "GSTAgent"],
        "explicit_topics": ["StartupIndiaAgent"],
        "is_followup": True,
    }
    dgft_prompt = prompt_system.compile_agent_prompt(
        "DGFTAgent", ["exemption"], "services", context=raw_sensitive
    )
    docv_prompt = prompt_system.compile_agent_prompt(
        "DocumentVerificationAgent", ["address"], "services", context=raw_sensitive
    )
    assert dgft_prompt["context"]["trade"] == "export"
    assert "conflicts" not in dgft_prompt["context"]
    assert docv_prompt["context"]["conflicts"] == ["address"]
    assert "trade" not in docv_prompt["context"]
    dumped_dgft = store.dump(dgft_prompt)
    for secret in ("SecretBakery", "Shop 99B", "9876543"):
        assert secret not in dumped_dgft
    assert len(dumped_dgft) < 3500  # compact token footprint

    # Non-Delhi vs Delhi jurisdiction scoping in Master/Municipal brief
    mun_non_delhi = prompt_system.compile_agent_prompt(
        "MunicipalAgent",
        ["authority", "premises"],
        "retail",
        context={"facts": {"city": "Bengaluru", "activity": "retail"}},
    )
    assert mun_non_delhi["context"]["location_scope"] == "non_delhi"
    mun_delhi = prompt_system.compile_agent_prompt(
        "MunicipalAgent",
        ["authority", "premises"],
        "bakery",
        context={"facts": {"city": "Delhi", "activity": "bakery"}},
    )
    assert mun_delhi["context"]["location_scope"] == "delhi"
    assert mun_delhi["context"]["verified_source"]["jurisdiction"] == "Delhi"

    # 3. Structured Gateway parsing + Master Agent contextual prompt workflow end-to-end
    cloud(monkeypatch)
    captured_prompts = []

    def structured_handler(req):
        payload = json.loads(req.content)
        msgs = payload.get("messages") or []
        if msgs and msgs[0].get("role") == "system":
            reply = "Software consultancy in Bengaluru exporting components. Confirm your operating states next."
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": reply}}],
                    "candidates": [{"content": {"parts": [{"text": reply}]}}],
                },
            )
        text_prompt = (
            msgs[0]["content"]
            if "groq" in req.url.host
            else payload["contents"][0]["parts"][0]["text"]
        )
        parsed = json.loads(text_prompt)
        captured_prompts.append(parsed)
        if parsed.get("component") == "ConversationIntelligenceLayer":
            body = json.dumps(
                {
                    "intent": "new_business_facts",
                    "intent_confidence": 0.94,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Software consultancy in Bengaluru exporting components with forecast.",
                    "extracted_facts": [
                        {"field": "activity", "value": "services", "temporal": "current", "confidence": 0.95},
                        {"field": "city", "value": "Bengaluru", "temporal": "current", "confidence": 0.95},
                        {"field": "state", "value": "Karnataka", "temporal": "current", "confidence": 0.95},
                        {"field": "trade", "value": "export", "temporal": "current", "confidence": 0.95},
                        {"field": "supplies", "value": "goods", "temporal": "current", "confidence": 0.95},
                    ],
                    "provisional_facts": [],
                    "projected_facts": [
                        {"field": "forecast", "value": 1200000, "temporal": "projected", "confidence": 0.92}
                    ],
                    "pending_resolution": {"status": "not_applicable", "target_field": None},
                    "switch_handling": "none",
                    "action": "update_and_check",
                    "requested_agents": ["DGFTAgent", "GSTAgent", "MunicipalAgent", "MSMEUdyamAgent"],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "states",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            )
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": body}}],
                    "candidates": [{"content": {"parts": [{"text": body}]}}],
                },
            )
        chosen = parsed["fields"][0]
        if parsed["agent"] == "GSTAgent" and "channel" in parsed["fields"]:
            chosen = "channel"
        if parsed["agent"] == "MasterMediatorAgent" and "states" in parsed["fields"]:
            chosen = "states"
        body = json.dumps(
            {
                "field": chosen,
                "findings": [f"Scoped review for {parsed['agent']}"],
                "evidence": [f"scope={parsed['context'].get('location_scope', 'n/a')}"],
                "uncertainties": ["Pending user confirmation"],
                "missing_information": parsed["fields"],
                "recommendations": [f"Confirm {chosen} next"],
                "follow_up_question": None,
                "reasoning": f"Selected {chosen} using rubric and {parsed['role']}",
            }
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": body}}],
                "candidates": [{"content": {"parts": [{"text": body}]}}],
            },
        )

    monkeypatch.setattr(
        workflow, "Gateway", lambda: gateway.Gateway(httpx.MockTransport(structured_handler))
    )
    run_res = send(
        c,
        "Starting a software consultancy called PrivateName in Bengaluru exporting components, expected turnover 12 lakh",
    )["result"]
    assert captured_prompts
    for p_sent in captured_prompts:
        assert "PrivateName" not in json.dumps(p_sent)
        if p_sent.get("component") == "ConversationIntelligenceLayer":
            continue
        assert p_sent["version"] >= 3
        assert p_sent["examples"] and p_sent["boundaries"] and p_sent["output_contract"]
        if p_sent["agent"] in ("GSTAgent", "MasterMediatorAgent"):
            assert p_sent["context"]["location_scope"] == "non_delhi"
        elif p_sent["agent"] == "MSMEUdyamAgent":
            assert "location_scope" not in p_sent["context"]
    assert run_res["pending"] == "channel"
    assert all("reasoning" not in a for a in run_res["activity"])
    assert all("structured" not in chk and "reasoning" not in chk for chk in run_res["checks"])

    # Boundary adherence: FSSAI inapplicable for software consultancy, forecast != turnover
    assert not any(x["agent"] == "FSSAIAgent" for x in run_res["checks"])
    assert run_res["proposal"]["changes"]["forecast"] == 1200000
    assert "turnover" not in run_res["proposal"]["changes"]
    assert "MCD in Delhi" not in run_res["answer"]


def test_context_management_deletion_hindi_and_corrections(c):
    import re

    from app import agents

    # 1. Hindi & Hinglish city extraction (including Kanpur in Devanagari and English)
    hi_ext = agents.extract("मैं कानपुर में बेकरी खोलना चाहता हूँ।")
    assert hi_ext["activity"]["value"] == "bakery"
    assert hi_ext["city"]["value"] == "Kanpur"
    assert hi_ext["state"]["value"] == "Uttar Pradesh"

    # Inline city correction ("not Kanpur, Lucknow" / "Kanpur, not Delhi")
    corr1 = agents.extract("Opening a shop in Delhi, sorry not Delhi, Kanpur")
    assert corr1["city"]["value"] == "Kanpur"
    assert corr1["state"]["value"] == "Uttar Pradesh"
    corr2 = agents.extract("Bakery in Kanpur, not Delhi")
    assert corr2["city"]["value"] == "Kanpur"

    # Filler / uncertain words must never overwrite pending fields
    uncertain_reply = agents.intake("not sure", "en", "city")
    assert "city" not in uncertain_reply["changes"]

    # 2. Deleted chat must vanish completely and never leak into new conversations
    old_chat = send(c, "I want to open a factory in Jaipur with 40 staff printing cloth")
    old_cid = old_chat["conversation"]
    assert old_chat["result"]["proposal"]
    assert c.delete(f"/api/conversations/{old_cid}").status_code == 200
    assert c.get(f"/api/conversations/{old_cid}/messages").status_code == 403
    assert c.get("/api/session").json()["proposals"] == []

    fresh_chat = send(c, "Starting a bakery in Kanpur")
    fresh_cid = fresh_chat["conversation"]
    assert fresh_cid != old_cid
    fr = fresh_chat["result"]
    assert fr["proposal"]["changes"] == {"activity": "bakery", "city": "Kanpur", "state": "Uttar Pradesh"}
    assert "jaipur" not in fr["answer"].lower() and "40" not in fr["answer"]
    assert fr["pending"] != "city"  # Already provided Kanpur; never re-asks city
    assert "Which city" not in fr["answer"]

    # 3. Natural Devanagari Hindi + language persistence across short replies + follow-up non-repetition
    hi_chat = send(c, "मैं कानपुर में बेकरी खोलना चाहता हूँ।")
    hi_cid = hi_chat["conversation"]
    hr1 = hi_chat["result"]
    assert hr1["lang"] == "hi"
    assert re.search(r"[\u0900-\u097f]", hr1["answer"])  # Natural Devanagari Hindi, not Roman Hinglish
    assert "Aap bakery" not in hr1["answer"]
    assert hr1["pending"] != "city"
    assert hr1["proposal"]["changes"]["city"] == "Kanpur"

    # Short English/Hindi follow-up preserves Devanagari Hindi context and never repeats boilerplate disclaimers
    hi_fup = send(c, "commercial shop", hi_cid)
    hr2 = hi_fup["result"]
    assert hr2["lang"] == "hi"
    assert re.search(r"[\u0900-\u097f]", hr2["answer"])
    assert hr2["proposal"]["changes"]["premises"] == "commercial shop"
    assert hr2["proposal"]["changes"]["activity"] == "bakery"
    assert hr2["pending"] != "premises" and hr2["pending"] != "city"
    assert "प्रस्तावित विवरण पर आधारित" not in hr2["answer"]

    # 4. Correct previously supplied city (Delhi MCD -> Kanpur) drops stale MCD authority cleanly
    city_fix_1 = send(c, "Opening a bakery in Delhi under MCD")
    cf_cid = city_fix_1["conversation"]
    assert city_fix_1["result"]["proposal"]["changes"]["authority"] == "MCD"
    city_fix_2 = send(c, "Actually my bakery is in Kanpur", cf_cid)["result"]
    assert city_fix_2["proposal"]["changes"]["city"] == "Kanpur"
    assert city_fix_2["proposal"]["changes"]["state"] == "Uttar Pradesh"
    assert "authority" not in city_fix_2["proposal"]["changes"]
    assert "Updated city from Delhi to Kanpur" in city_fix_2["answer"]
    assert "MCD in Delhi" not in city_fix_2["answer"]
    assert "Based on proposed details" not in city_fix_2["answer"]
    assert "Udyam and recognition checks" not in city_fix_2["answer"]

    # 5. Interleaved independent chats preserve separate language & business context
    en_chat = send(c, "Starting a software consultancy in Pune")
    en_cid = en_chat["conversation"]
    hi_next = send(c, "खुद बनाते हैं", hi_cid)["result"]
    en_next = send(c, "online", en_cid)["result"]
    assert hi_next["lang"] == "hi" and re.search(r"[\u0900-\u097f]", hi_next["answer"])
    assert "Pune" not in str(hi_next)
    assert en_next["lang"] == "en"
    assert en_next["proposal"]["changes"]["channel"] == "online"
    assert "Kanpur" not in str(en_next)


def test_v1_plan_alignment_and_bakehouse_walkthrough(c):
    from test_app import confirm, put, readiness

    # 1. Greetings & capability questions stay natural & business-focused without compliance checklists
    for msg in (
        "hello",
        "Hey SAMVAY, how are you?",
        "What can you do?",
        "How can SAMVAY help?",
        "आप क्या कर सकते हैं?",
    ):
        res = send(c, msg)["result"]
        assert res["checks"] == [], f"Unexpected compliance checks for {msg!r}"
        assert res["proposal"] is None
        assert res["pending"] is None
        assert {x["agent"] for x in res["activity"]} == {
            "BusinessIntelligenceAgent",
            "MasterMediatorAgent",
        }
    cap = send(c, "What can you do?")["result"]
    assert "never files government applications" in cap["answer"]

    # 2. Out-of-scope prompts politely enforce SAMVAY's business compliance boundary
    for off in (
        "Write a Python binary search function",
        "What is the capital of France?",
        "Brainstorm 5 catchy names for a smart home gadget",
    ):
        out = send(c, off)["result"]
        assert out["checks"] == []
        assert out["proposal"] is None
        assert "Indian business registration" in out["answer"]

    # 3. Intent vs business activity separation & selective documented specialist activation
    comp = send(c, "I want to open a computer shop in Bengaluru. What licenses do I need?")
    fssai_only = send(
        c, "Do I need FSSAI for my computer shop?", comp["conversation"]
    )["result"]
    assert [x["agent"] for x in fssai_only["checks"]] == ["FSSAIAgent"]
    assert fssai_only["checks"][0]["status"] == "inapplicable"

    # 4. End-to-end BakeHouse Meerut walkthrough acceptance criteria
    t1 = send(
        c,
        "Bhai, main Meerut mein BakeHouse naam ki bakery khol raha hun. Kya registration chahiye?",
    )
    cid = t1["conversation"]
    assert "Aap bakery" in t1["result"]["answer"]
    assert t1["result"]["lang"] == "hi"
    assert t1["result"]["proposal"]["changes"]["name"] == "BakeHouse"

    t2 = send(
        c,
        "Khud banata hun, commercial shop hai, Shop 12. Pehle saal ka expected turnover 15 lakh hai.",
        cid,
    )
    p = t2["result"]["proposal"]
    assert p["changes"]["forecast"] == 1500000
    assert "turnover" not in p["changes"]
    v1 = confirm(c, 0, p["changes"], proposal=p["id"]).json()
    assert v1["version"] == 1

    ev = put(c)
    t3 = send(c, "", cid, attachments=[ev["id"]], think=True)["result"]
    assert t3["artifacts"]["DocumentVerificationAgent"]["conflicts"][0]["old"] == "Shop 12"
    v2 = confirm(
        c, 1, {"address": "Shop 21", "occupancy": "rented"}, evidence=ev["id"], reason="correction"
    ).json()
    assert v2["version"] == 2
    assert c.patch(f"/api/evidence/{ev['id']}", json={"name": "lease", "scope": "premises"}).status_code == 200
    assert readiness(c)["draft"]["evidence"]

    pending = send(c, "What is pending?", cid)["result"]
    assert pending["lang"] == "en" and "Reused" in pending["answer"]

    sc = send(c, "Agar Noida mein second branch kholun toh?", cid)["result"]
    assert sc["lang"] == "hi" and not sc["proposal"]
    assert sc["artifacts"]["RegulatoryDigitalTwinAgent"]["scenario"]["city"] == "Noida"

    pack_pdf = c.get("/api/journeys/current/pack?format=pdf").content
    assert pack_pdf.startswith(b"%PDF")


def test_example_library_dynamic_prompts_and_unseen_scenarios(c):
    import re
    from concurrent.futures import ThreadPoolExecutor

    from app import agents, prompt_system, store

    # 1. Verify comprehensive example library covers all 21 agents (15-30 examples each) & categories
    ex_lib = prompt_system.load_example_library()
    assert set(ex_lib) == set(agents.REGISTRY)
    required_tags = {"hindi", "hinglish", "conflict", "do_not_activate", "non_delhi"}
    for name, items in ex_lib.items():
        assert 15 <= len(items) <= 30, f"{name} has {len(items)} examples"
        all_tags = {t for item in items for t in item.tags}
        assert required_tags <= all_tags, f"{name} missing category tags: {required_tags - all_tags}"

    # 2. Verify dynamic task-aware prompt construction selects relevant examples without token bloat
    p_hi = prompt_system.compile_agent_prompt(
        "FSSAIAgent",
        ["preparation", "premises"],
        "food",
        context={
            "facts": {"activity": "food", "city": "Lucknow"},
            "lang": "hi",
            "hi_script": "deva",
            "confirmed_version": 1,
            "confirmed_fields": ["activity"],
        },
    )
    assert 1 <= len(p_hi["examples"]) <= 3
    assert any(
        re.search(r"[\u0900-\u097f]", str(ex)) for ex in p_hi["examples"]
    )
    assert p_hi["context"]["confirmed_version"] == 1
    assert p_hi["context"]["location_scope"] == "non_delhi"
    assert len(store.dump(p_hi)) < 4800

    p_conflict = prompt_system.compile_agent_prompt(
        "DocumentVerificationAgent",
        ["address"],
        "bakery",
        context={
            "facts": {"activity": "bakery", "address": "Shop 12"},
            "conflicts": ["address"],
            "docs_count": 1,
            "evidence_kinds": ["rent"],
        },
    )
    assert any("conflict" in str(ex).lower() for ex in p_conflict["examples"])
    assert p_conflict["context"]["evidence_kinds"] == ["rent"]

    # 3. Business exploration & planning must NOT activate specialists or invent a business activity
    for explore_msg in (
        "Should I start a cafe or a software agency? Comparing pros and cons",
        "I am thinking about business ideas in food or retail profitability",
        "How should I structure a business plan and pricing strategy?",
    ):
        res = send(c, explore_msg)["result"]
        assert res["checks"] == [], f"Specialists wrongly ran on {explore_msg!r}"
        assert res["proposal"] is None
        assert "What does your business do" not in res["answer"]

    # 4. Unseen complex Hindi scenario: cloud kitchen + inline Devanagari city correction + followup
    t1 = send(c, "मैं लखनऊ में क्लाउड किचन शुरू करना चाहता हूँ, क्या लाइसेंस चाहिए?")
    cid_hi = t1["conversation"]
    r1 = t1["result"]
    assert r1["lang"] == "hi" and re.search(r"[\u0900-\u097f]", r1["answer"])
    assert r1["proposal"]["changes"]["activity"] == "food"
    assert r1["proposal"]["changes"]["city"] == "Lucknow"
    assert "FSSAIAgent" in {x["agent"] for x in r1["checks"]}

    t2 = send(c, "नहीं, वाराणसी में, घर से चलाएंगे", cid_hi)["result"]
    assert t2["lang"] == "hi" and re.search(r"[\u0900-\u097f]", t2["answer"])
    assert t2["proposal"]["changes"]["city"] == "Varanasi"
    assert t2["proposal"]["changes"]["premises"] == "home"
    assert "वाराणसी" in t2["answer"] or "Varanasi" in t2["answer"]

    # 5. Unseen threshold edge case: 19 workers manufacturing in Pune (below 20 EPF, SPCB, no FSSAI/DGFT)
    mfg19 = send(c, "Starting a metal fabrication workshop in Pune with 19 contract workers")["result"]
    mfg_agents = {x["agent"] for x in mfg19["checks"]}
    assert {"MunicipalAgent", "EnvironmentAgent", "LabourAgent", "GSTAgent"} <= mfg_agents
    assert "FSSAIAgent" not in mfg_agents and "DGFTAgent" not in mfg_agents
    assert "headcount screen reached" not in mfg19["answer"].lower()
    assert "State Pollution Control Board" in mfg19["answer"]

    # 6. Parallel independent unseen conversations remain strictly isolated
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_a = pool.submit(send, c, "मैं कानपुर में बेकरी खोलना चाहता हूँ।")
        f_b = pool.submit(send, c, "Opening a diagnostics clinic in Hyderabad with 24 permanent workers")
        ra, rb = f_a.result(), f_b.result()
    assert ra["conversation"] != rb["conversation"]
    assert ra["result"]["lang"] == "hi" and rb["result"]["lang"] == "en"
    assert "Hyderabad" not in str(ra) and "Kanpur" not in str(rb)


def test_latest_screenshot_behavioral_cases(c):
    from test_app import confirm

    # 1. Business onboarding: opening a computer shop starts structured intake without dumping GST/Municipal/Udyam reports
    shop = send(c, "I want to open a computer shop")
    sr1 = shop["result"]
    assert sr1["checks"] == []
    assert sr1["proposal"]["changes"]["activity"] == "retail"
    assert sr1["pending"] == "city"
    assert "computer shop" in sr1["answer"].lower()
    assert "Which city" in sr1["answer"]
    assert "Udyam —" not in sr1["answer"] and "GST —" not in sr1["answer"]

    # 2 & 6. Standalone "80 lakhs budget" retained, acknowledged, and advances follow-up without generic text
    budget = send(c, "80 lakhs budget", shop["conversation"])["result"]
    assert budget["proposal"]["changes"]["investment"] == 8000000
    assert budget["proposal"]["changes"]["activity"] == "retail"
    assert "8,000,000 INR" in budget["answer"]
    assert "What does your business do?" not in budget["answer"]
    assert "Share your business activity and city to begin" not in budget["answer"]
    assert budget["pending"] == "city"

    # Standalone "80 lakhs budget" in a fresh thread is also understood and retained cleanly
    solo_budget = send(c, "80 lakhs budget")["result"]
    assert solo_budget["proposal"]["changes"]["investment"] == 8000000
    assert "8,000,000 INR" in solo_budget["answer"]
    assert solo_budget["pending"] == "activity"

    # 3. Business knowledge question receives clear domain comparison without treating it as missing activity
    entity_q = send(
        c, "What's the difference between a proprietorship and a private limited company?"
    )["result"]
    assert entity_q["checks"] == [] and entity_q["proposal"] is None
    assert "Sole Proprietorship" in entity_q["answer"]
    assert "Private Limited" in entity_q["answer"]
    assert "limited liability" in entity_q["answer"].lower()
    assert "What does your business do?" not in entity_q["answer"]
    assert "not general coding" not in entity_q["answer"]

    # 5. Progressive activation with city + helpful "why & what happens next" synthesis (not raw unresolved dump)
    prog = send(c, "Bengaluru", shop["conversation"])["result"]
    assert {x["agent"] for x in prog["checks"]} >= {"MunicipalAgent", "GSTAgent"}
    assert "currently only Delhi MCD is covered" in prog["answer"]
    assert "Why this matters & what happens next:" in prog["answer"]

    # 4a. Switching activity in unconfirmed draft ("actually a bakery") resets retail supplies & activates FSSAI
    corr = send(c, "Actually make it a bakery", shop["conversation"])["result"]
    assert corr["proposal"]["changes"]["activity"] == "bakery"
    assert "supplies" not in corr["proposal"]["changes"]
    assert "FSSAIAgent" in {x["agent"] for x in corr["checks"]}
    assert "Updated activity from retail to bakery" in corr["answer"]

    # 4b & 4c. Confirmed business protection: switching computer shop -> bakery never silently overwrites confirmed v1
    confirm(c, 0, {"activity": "retail", "city": "Bengaluru", "supplies": "goods"})
    add_biz = send(c, "I am also opening a second business, a bakery in Meerut")["result"]
    assert add_biz["proposal"] is None
    assert "Confirmed business protection" in add_biz["answer"]
    assert c.get("/api/session").json()["snapshot"]["facts"]["activity"] == "retail"

    ambig_biz = send(c, "I want to open a bakery")["result"]
    assert ambig_biz["proposal"] is None
    assert "Confirmed profile notice" in ambig_biz["answer"]
    assert c.get("/api/session").json()["snapshot"]["facts"]["activity"] == "retail"


def test_round2_intent_knowledge_exploration_and_ai_synthesis(c, monkeypatch):
    from test_app import confirm

    # Confirm an earlier bakery business in the workspace to verify new chats / conceptual questions NEVER inherit bakery
    confirm(
        c,
        0,
        {"activity": "bakery", "city": "Meerut", "state": "Uttar Pradesh"},
    )

    # 1. Greetings should not return repetitive onboarding disclaimers or trigger checks/proposals
    for g in ("hello", "Hello SAMVAY", "Good morning", "Namaste! How are you?"):
        res = send(c, g)["result"]
        assert res["checks"] == [] and res["proposal"] is None
        assert "upload a document to verify" not in res["answer"].lower()
        assert "bakery" not in res["answer"].lower()

    # 2. Pre-start factors question must be answered as business knowledge without assuming bakery
    factors = send(c, "What factors should I consider before starting a business?")["result"]
    assert factors["checks"] == [] and factors["proposal"] is None
    assert "bakery" not in factors["answer"].lower()
    assert "meerut" not in factors["answer"].lower()
    assert "Legal Entity Structure" in factors["answer"]
    assert "What does your business do?" not in factors["answer"]

    # 3. General business knowledge comparison (startup vs traditional small business) works without hitting generic coding/trivia fallback
    startup_vs = send(
        c, "What's the difference between a startup and a traditional small business?"
    )["result"]
    assert startup_vs["checks"] == [] and startup_vs["proposal"] is None
    assert "not general coding" not in startup_vs["answer"].lower()
    assert "startup" in startup_vs["answer"].lower()
    assert "traditional small business" in startup_vs["answer"].lower()
    assert "bakery" not in startup_vs["answer"].lower()

    # Unseen Hindi & entity variations stay conversational with zero compliance activation or bakery leakage
    hi_factors = send(
        c, "नया व्यवसाय शुरू करने से पहले किन बातों का ध्यान रखना चाहिए?"
    )["result"]
    assert hi_factors["checks"] == [] and hi_factors["proposal"] is None
    assert "bakery" not in hi_factors["answer"].lower()
    assert hi_factors["lang"] == "hi"

    # 4. Business exploration triggers discovery questions instead of bakery or compliance dump
    explore = send(
        c, "I'm exploring business options right now and haven't decided what business to start yet"
    )["result"]
    assert explore["checks"] == [] and explore["proposal"] is None
    assert "bakery" not in explore["answer"].lower()
    assert "retail/trading" in explore["answer"].lower() or "operating model" in explore["answer"].lower()
    assert "Once you settle" not in explore["answer"]

    # 5. When Gateway.respond returns a live AI answer, it is NOT overridden by generic templates and never leaks confirmed bakery context
    seen_prompts = []

    def fake_respond(self, messages, system_prompt, max_tokens=650):
        seen_prompts.append((messages, system_prompt))
        return (
            "A startup focuses on scalable innovation, while a traditional small business targets steady local cash flow.",
            "groq",
        )

    from app import gateway

    monkeypatch.setattr(gateway.Gateway, "respond", fake_respond)
    ai_res = send(
        c, "Compare launching an LLP vs a Sole Proprietorship before I decide"
    )["result"]
    assert ai_res["checks"] == [] and ai_res["proposal"] is None
    assert (
        ai_res["answer"]
        == "A startup focuses on scalable innovation, while a traditional small business targets steady local cash flow."
    )
    assert ai_res["mode"] == "assisted"
    assert ai_res["activity"][-1]["mode"] == "groq"
    assert all("bakery" not in str(p).lower() and "meerut" not in str(p).lower() for p in seen_prompts)


def test_stage1_privacy_sse_and_multichat_proposal_isolation(c, monkeypatch):
    import json

    import httpx
    from test_app import cloud, confirm

    from app import gateway, store, workflow

    # 1. Cloud Privacy: historical sensitive turns & PII must never reach external LLMs verbatim
    cloud(monkeypatch)
    sent_bodies = []

    def inspect_cloud(req):
        body = json.loads(req.content)
        sent_bodies.append(json.dumps(body))
        content = '{"field": null, "reasoning": "SECRET_INTERNAL_MODEL_REASONING"}'
        if "messages" in body and body["messages"][0].get("role") == "system":
            content = "General business guidance without exposing your private records."
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "candidates": [{"content": {"parts": [{"text": content}]}}],
            },
        )

    monkeypatch.setattr(
        workflow, "Gateway", lambda: gateway.Gateway(httpx.MockTransport(inspect_cloud))
    )

    priv_turn = send(
        c,
        "My name is SecretOwner, BakeHouse naam ki bakery at Shop 21 in Meerut, PAN ABCDE1234F, email secret@private.in, phone +91 9876543210",
    )
    priv_cid = priv_turn["conversation"]
    send(c, "What factors should I consider before starting a business?", priv_cid)
    gw_direct = gateway.Gateway(httpx.MockTransport(inspect_cloud))
    gw_direct.respond(
        [
            {
                "role": "user",
                "content": "My name is SecretOwner, BakeHouse naam ki bakery at Shop 21, PAN ABCDE1234F, phone 9876543210, secret@private.in",
            }
        ],
        "System prompt with Shop 21",
    )
    joined_outbound = "\n".join(sent_bodies)
    for sensitive in (
        "SecretOwner",
        "ABCDE1234F",
        "secret@private.in",
        "9876543210",
        "Shop 21",
        "BakeHouse",
    ):
        assert sensitive not in joined_outbound, f"Leaked {sensitive!r} in outbound payload"

    # 2. SSE Activity Privacy: internal reasoning never leaks in SSE stream or activity/checks
    r_sse = c.post(
        "/api/chat/turns",
        json={
            "client": "stage1-sse-check",
            "text": "Starting a software consultancy in Pune with 25 workers",
        },
    )
    assert r_sse.status_code == 200
    run_id = r_sse.json()["id"]
    sse_raw = c.get(f"/api/runs/{run_id}/events").text
    assert "SECRET_INTERNAL_MODEL_REASONING" not in sse_raw
    assert '"reasoning"' not in sse_raw

    # 3 & 4 & 5. Proposal Isolation, Stale Conflict Rejection (409), & Independent Chat State
    monkeypatch.setenv("SAMVAY_MODE", "local")
    monkeypatch.setattr(workflow, "Gateway", gateway.Gateway)
    biz_id = c.get("/api/session").json()["business"]

    chat_a = send(c, "I want to open a bakery in Meerut")
    cid_a = chat_a["conversation"]
    prop_a = chat_a["result"]["proposal"]

    chat_b = send(c, "I want to open a computer shop in Bengaluru")
    cid_b = chat_b["conversation"]
    prop_b = chat_b["result"]["proposal"]

    assert cid_a != cid_b
    assert prop_a and prop_b and prop_a["id"] == cid_a and prop_b["id"] == cid_b

    # Rejecting Chat B's proposal must NOT delete or clear Chat A's proposal
    assert c.delete(f"/api/proposals/{prop_b['id']}").status_code == 200
    active_ids = {p["id"] for p in c.get("/api/session").json()["proposals"]}
    assert prop_a["id"] in active_ids and prop_b["id"] not in active_ids

    # Re-create proposal in Chat B at v0, then confirm Chat A (v0 -> v1)
    chat_b2 = send(c, "I want to open a computer shop in Bengaluru", cid_b)
    prop_b2 = chat_b2["result"]["proposal"]
    assert prop_b2 and prop_b2["version"] == 0

    conf_a = confirm(c, 0, prop_a["changes"], proposal=prop_a["id"])
    assert conf_a.status_code == 200 and conf_a.json()["version"] == 1

    # Confirming Chat A must NOT delete Chat B's stored proposal record in DB
    with store.db() as d:
        rem_b = d.execute(
            "select id from records where b=? and kind='proposal' and id=?",
            (biz_id, prop_b2["id"]),
        ).fetchone()
    assert rem_b is not None

    # Active session proposals hides stale v0 proposals cleanly
    assert c.get("/api/session").json()["proposals"] == []

    # Stale confirmation attempts (old version=0 OR spoofed version=1 with stale proposal ID) fail 409 without touching v1
    assert (
        c.post(
            f"/api/businesses/{biz_id}/confirm",
            json={
                "key": "stale-v0-prop-b",
                "version": 0,
                "changes": prop_b2["changes"],
                "proposal": prop_b2["id"],
            },
        ).status_code
        == 409
    )
    spoof_key = {
        "key": "spoof-v1-stale-prop",
        "version": 1,
        "changes": prop_b2["changes"],
        "proposal": prop_b2["id"],
    }
    assert c.post(f"/api/businesses/{biz_id}/confirm", json=spoof_key).status_code == 409
    assert c.get("/api/session").json()["snapshot"]["facts"]["activity"] == "bakery"

    # Rejecting stale Chat B proposal cleans ONLY Chat B without disturbing v1 or Chat A
    assert c.delete(f"/api/proposals/{prop_b2['id']}").status_code == 200
    assert c.get("/api/session").json()["snapshot"]["facts"]["activity"] == "bakery"
    assert c.get(f"/api/conversations/{cid_a}/messages").status_code == 200
    assert c.get(f"/api/conversations/{cid_b}/messages").status_code == 200


def test_stage2_extraction_language_and_intake_safety(c):
    from app import agents, store

    # 1. "22 contract workers" standalone extraction & LabourAgent scoping without guessing activity/city
    w = send(c, "22 contract workers")["result"]
    assert w["proposal"]["changes"]["employees"] == 22
    assert w["proposal"]["changes"]["worker_type"] == "contract"
    assert "activity" not in w["proposal"]["changes"]
    assert "LabourAgent" in {x["agent"] for x in w["checks"]}

    # 2. "We are exporting components" extracts export + goods supplies without inventing activity
    exp = send(c, "We are exporting components")["result"]
    assert exp["proposal"]["changes"]["trade"] == "export"
    assert exp["proposal"]["changes"]["supplies"] == "goods"
    assert "activity" not in exp["proposal"]["changes"]
    assert "DGFTAgent" in {x["agent"] for x in exp["checks"]}

    # 3. "Agle saal 15 lakh income hogi" + Plan p.14 sample isolate future forecast from actual turnover
    fut = send(c, "Agle saal 15 lakh income hogi")["result"]
    assert fut["proposal"]["changes"]["forecast"] == 1500000
    assert fut["proposal"]["changes"]["forecast_period"] == "next year"
    assert "turnover" not in fut["proposal"]["changes"]
    assert "not general coding" not in fut["answer"].lower()

    p14 = send(
        c,
        "Meerut mein meri bakery hai. Agle saal 15 lakh income expected hai. Registration ke liye kya karun?",
    )["result"]
    assert p14["proposal"]["changes"]["activity"] == "bakery"
    assert p14["proposal"]["changes"]["city"] == "Meerut"
    assert p14["proposal"]["changes"]["forecast"] == 1500000
    assert p14["proposal"]["changes"]["forecast_period"] == "next year"
    assert "turnover" not in p14["proposal"]["changes"]

    # 4. "Hinglish mein samjhana" sets and persists Roman Hinglish preference without boilerplate or checks
    lp = send(c, "Hinglish mein samjhana")
    lp_res = lp["result"]
    assert lp_res["lang"] == "hi" and lp_res["checks"] == [] and lp_res["proposal"] is None
    assert "Hinglish" in lp_res["answer"]
    assert "general coding" not in lp_res["answer"].lower()
    with store.db() as d:
        ckpt = store.unseal(
            d.execute("select checkpoint from conversations where id=?", (lp["conversation"],)).fetchone()[0]
        )
    assert ckpt["lang"] == "hi" and ckpt["hi_script"] == "roman"

    # 5. Third-party statements keep friend's city/shop out of user's passport and checkpoints
    third = send(c, "Mere friend ki Noida mein shop hai")
    tr_res = third["result"]
    assert tr_res["checks"] == [] and tr_res["proposal"] is None
    assert "profile mein save nahi hua" in tr_res["answer"]
    assert "Noida" not in tr_res["answer"]
    assert c.get("/api/session").json()["proposals"] == [
        p for p in c.get("/api/session").json()["proposals"] if "Noida" not in str(p)
    ]

    # 6. English "main factor" and "main reason" must not trigger Hindi language detection
    for en_phrase in (
        "What is the main factor before starting a business?",
        "What is the main reason for GST registration?",
    ):
        assert agents.language(en_phrase) == "en"
        assert send(c, en_phrase)["result"]["lang"] == "en"

    # 7. Clarifying question while pending=="city" ("why FSSAI") must never be stored as city
    shop = send(c, "I want to open a computer shop")
    assert shop["result"]["pending"] == "city"
    clarify = send(c, "why FSSAI", shop["conversation"])["result"]
    assert clarify["proposal"]["changes"].get("city") is None
    assert clarify["proposal"]["changes"]["activity"] == "retail"
    # Valid non-dictionary city during pending=="city" still captures cleanly
    city_ans = send(c, "Madurai", shop["conversation"])["result"]
    assert city_ans["proposal"]["changes"]["city"] == "Madurai"


def test_stage3_master_routing_dependencies_and_focus(c):
    from test_app import confirm

    # 1. Knowledge vs Action: informational department questions must not run checks or reconciliation
    for q, kw in (
        ("GST registration kya hota hai?", "gst"),
        ("FSSAI kya hai?", "fssai"),
        ("I need FSSAI info", "fssai"),
    ):
        res = send(c, q)["result"]
        assert res["checks"] == [], f"Unexpected specialist checks on {q!r}"
        assert res["proposal"] is None
        assert kw in res["answer"].lower()
        assert "reconcil" not in res["answer"].lower()
        assert "not general coding" not in res["answer"].lower()

    # 2. Ambiguous short requests ask focused clarification without triggering specialists
    for ambig in ("Help me", "Check this"):
        amb_res = send(c, ambig)["result"]
        assert amb_res["checks"] == [] and amb_res["proposal"] is None
        assert "business activity" in amb_res["answer"].lower()

    # Confirm multi-department profile for focused-agent, pending-preservation, and draft tests
    confirm(
        c,
        0,
        {
            "activity": "food",
            "preparation": "prepare",
            "premises": "commercial shop",
            "city": "Delhi",
            "state": "Delhi",
            "authority": "MCD",
            "employees": 25,
            "worker_type": "permanent",
            "trade": "export",
            "supplies": "goods",
            "exemption": "no",
        },
    )

    # 3a. Focused single-department request in a fresh chat executes ONLY DGFTAgent (no unrelated departments)
    dgft_fresh = send(c, "Check my DGFT IEC eligibility")["result"]
    assert [x["agent"] for x in dgft_fresh["checks"]] == ["DGFTAgent"]
    assert {x["agent"] for x in dgft_fresh["activity"]} == {
        "BusinessIntelligenceAgent",
        "MasterMediatorAgent",
        "DGFTAgent",
    }

    # 3b. Same focused follow-up inside an ongoing chat preserves prior pending_tasks & reuses completed DGFT check without re-running
    multi = send(c, "What registrations do I need?")
    cid = multi["conversation"]
    assert "FSSAIAgent" in multi["result"]["pending_tasks"]

    dgft_only = send(c, "Check my DGFT IEC eligibility", cid)["result"]
    assert [x["agent"] for x in dgft_only["checks"]] == ["DGFTAgent"]
    assert "FSSAIAgent" in dgft_only["pending_tasks"]
    executed = {x["agent"] for x in dgft_only["activity"]}
    assert executed == {
        "BusinessIntelligenceAgent",
        "MasterMediatorAgent",
    }

    # 4. Form-filling ("Mera form bhar do" / "Fill my draft") executes strict dependency order without scheme/twin agents
    for draft_cmd in ("Mera form bhar do", "Fill my draft"):
        dr = send(c, draft_cmd)["result"]
        assert dr["checks"] == []
        assert dr["proposal"] is None
        assert set(dr["artifacts"]) == {
            "DocumentVerificationAgent",
            "ZeroFormIntelligenceAgent",
            "IndependentAuditAgent",
        }
        order = [x["agent"] for x in dr["activity"]]
        assert "SchemeDiscoveryAgent" not in order
        assert "RegulatoryDigitalTwinAgent" not in order
        assert (
            order.index("DocumentVerificationAgent")
            < order.index("ZeroFormIntelligenceAgent")
            < order.index("IndependentAuditAgent")
        )
        assert "mock draft" in dr["answer"].lower()


def test_stage4_specialist_intelligence_and_master_synthesis(c, monkeypatch):
    import json

    import httpx
    from test_app import cloud, confirm, put

    from app import gateway, workflow

    # Seed confirmed business + authorized premises evidence for reference preservation
    confirm(
        c,
        0,
        {
            "activity": "bakery",
            "name": "SecretBakeryName",
            "address": "Shop 21",
            "city": "Delhi",
            "state": "Delhi",
            "authority": "MCD",
            "occupancy": "rented",
            "employees": 25,
            "worker_type": "permanent",
        },
    )
    doc = put(c)
    assert c.patch(
        f"/api/evidence/{doc['id']}", json={"name": "lease", "scope": "premises"}
    ).status_code == 200

    # Configure cloud transport that handles both structured JSON decisions AND conversational synthesis
    cloud(monkeypatch)
    outbound_payloads = []
    synth_prompts = []

    def dual_handler(req):
        body = json.loads(req.content)
        outbound_payloads.append(json.dumps(body))
        msgs = body.get("messages") or []
        if msgs and msgs[0].get("role") == "system":
            # Synthesis call
            user_ctx = msgs[-1]["content"]
            synth_prompts.append(user_ctx)
            is_hi = "Hinglish" in msgs[0]["content"] or "Hindi" in msgs[0]["content"]
            text_reply = (
                "Satyapit jaankari: FSSAI aur Labour EPF zaroori checks hain; Udyam optional hai. Reused authorised premises evidence (lease). Kya aap online bechte hain ya offline?"
                if is_hi
                else "Verified priorities: FSSAI Food registration and Labour EPF apply (sources: FSSAI, Ministry of Labour); MSME Udyam remains optional. Premises lease evidence was reused. Confirmation needed on selling channel: do you sell online or offline?"
            )
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": text_reply}}],
                    "candidates": [{"content": {"parts": [{"text": text_reply}]}}],
                },
            )
        raw_prompt = (
            msgs[0]["content"]
            if msgs
            else body["contents"][0]["parts"][0]["text"]
        )
        parsed = json.loads(raw_prompt)
        if parsed.get("component") == "ConversationIntelligenceLayer":
            cur_low = str(parsed.get("message", "")).lower()
            is_hi_cil = "hinglish" in cur_low
            is_labour_only = "epf" in cur_low or "workers" in cur_low
            cil_body = json.dumps(
                {
                    "intent": "compliance_check",
                    "intent_confidence": 0.94,
                    "language": "hi" if is_hi_cil else "en",
                    "script": "roman" if is_hi_cil else "latin",
                    "scope": "self_business",
                    "message_interpretation": "Owner asks compliance status.",
                    "extracted_facts": [],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "not_applicable", "target_field": None},
                    "switch_handling": "none",
                    "action": "update_and_check",
                    "requested_agents": ["LabourAgent"]
                    if is_labour_only
                    else [
                        "FSSAIAgent",
                        "LabourAgent",
                        "MunicipalAgent",
                        "GSTAgent",
                        "MSMEUdyamAgent",
                        "RegistrationEligibilityAgent",
                    ],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "channel" if not is_labour_only else None,
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            )
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": cil_body}}],
                    "candidates": [{"content": {"parts": [{"text": cil_body}]}}],
                },
            )
        fields = parsed["fields"]
        agent_id = parsed["agent"]
        chosen = "channel" if "channel" in fields else fields[0]
        rec_shared = "Confirm operating channel and principal place details"
        body_json = json.dumps(
            {
                "field": chosen,
                "findings": [
                    f"{agent_id} checked active headcount and channel thresholds"
                ],
                "evidence": [f"activity={parsed['context'].get('activity', 'other')}"],
                "uncertainties": [
                    "E-commerce trigger depends on confirmed sales channel"
                ],
                "missing_information": fields,
                "recommendations": [
                    rec_shared,
                    f"Prioritize {chosen} before optional schemes",
                ],
                "follow_up_question": (
                    f"Tailored {chosen}: do you sell via online marketplaces or offline store?"
                    if chosen == "channel"
                    else f"Tailored {chosen}: please specify {chosen} for registration?"
                ),
                "reasoning": "INTERNAL_ONLY_REASONING_TOKEN",
            }
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": body_json}}],
                "candidates": [{"content": {"parts": [{"text": body_json}]}}],
            },
        )

    monkeypatch.setattr(
        workflow, "Gateway", lambda: gateway.Gateway(httpx.MockTransport(dual_handler))
    )

    # 1, 2, 3, 5, 6, 7. Multi-specialist synthesis preserves references, reused evidence, follow-up, and sanitizes outbound payloads & SSE
    r_multi = c.post(
        "/api/chat/turns",
        json={
            "client": "stage4-multi-synth",
            "text": "What compliance registrations do I need for SecretBakeryName, PAN ABCDE1234F, email owner@secret.in?",
        },
    )
    assert r_multi.status_code == 200
    cid = r_multi.json()["conversation"]
    run_id = r_multi.json()["id"]
    sse_text = c.get(f"/api/runs/{run_id}/events").text
    multi_res = c.get(f"/api/conversations/{cid}/messages").json()[-1]["result"]

    assert "INTERNAL_ONLY_REASONING_TOKEN" not in sse_text
    assert '"reasoning"' not in sse_text
    assert "INTERNAL_ONLY_REASONING_TOKEN" not in json.dumps(multi_res)
    assert all("structured" not in chk and "reasoning" not in chk for chk in multi_res["checks"])
    assert synth_prompts and "FSSAI" in synth_prompts[0] and "Labour" in synth_prompts[0]
    assert "Reused premises evidence: yes" in synth_prompts[0]
    assert synth_prompts[0].count("Confirm operating channel and principal place details") == 1
    assert "FSSAI" in multi_res["answer"] and "lease" in multi_res["answer"].lower()
    assert not any(
        leak in "\n".join(outbound_payloads)
        for leak in ("SecretBakeryName", "ABCDE1234F", "owner@secret.in", "Shop 21")
    )
    assert len(multi_res["checks"]) >= 2 and all(chk["source"] is not None or chk["agent"] == "MunicipalAgent" for chk in multi_res["checks"])

    # 10. Hindi / Hinglish multi-specialist synthesis preserves language
    r_hi = send(
        c, "Hinglish mein batayein mere bakery ke sabhi registrations ke kya checks hain?"
    )["result"]
    assert r_hi["lang"] == "hi"
    assert "Satyapit jaankari" in r_hi["answer"]

    # 9. Zero unnecessary model calls on greetings and simple single-resolved checks
    before_count = len(outbound_payloads)
    greet = send(c, "Hello SAMVAY")["result"]
    assert greet["checks"] == [] and greet["proposal"] is None
    assert len(outbound_payloads) - before_count <= 1
    before_single = len(outbound_payloads)
    labour_only = send(
        c, "Hinglish mein batayein mere workers ke EPF check ka status kya hai?"
    )["result"]
    assert labour_only["lang"] == "hi"
    assert [x["agent"] for x in labour_only["checks"]] == ["LabourAgent"]
    assert len(outbound_payloads) == before_single

    # 1, 3, 4, 8. Deterministic fallback preserves structured findings, deduplicates recommendations, surfaces tailored follow-up & uncertainties when respond fails
    def fallback_only_handler(req):
        body = json.loads(req.content)
        msgs = body.get("messages") or []
        if msgs and msgs[0].get("role") == "system":
            return httpx.Response(503)
        return dual_handler(req)

    monkeypatch.setattr(
        workflow,
        "Gateway",
        lambda: gateway.Gateway(httpx.MockTransport(fallback_only_handler)),
    )
    fb_res = send(c, "Check GST details only for my business")["result"]
    assert [x["agent"] for x in fb_res["checks"]] == ["GSTAgent"]
    assert "Key findings:" in fb_res["answer"]
    assert "Recommended next steps:" in fb_res["answer"]
    assert "Needs confirmation / open gaps:" in fb_res["answer"]
    assert "Tailored channel:" in fb_res["answer"]
    assert "Agent" not in fb_res["answer"]
    assert "INTERNAL_ONLY_REASONING_TOKEN" not in fb_res["answer"]
    # Duplicate recommendation deduplicated cleanly
    assert (
        fb_res["answer"].count("Confirm operating channel and principal place details") == 1
    )


def test_live_conversation_sequence_gst_bakery_preparation_and_fallback(c, monkeypatch):
    import json

    import httpx
    from test_app import cloud

    from app import agents, gateway, workflow

    def assert_sequence(mode_label):
        # 1. Informational GST question -> beginner-friendly explanation, zero GSTAgent execution
        t1 = send(c, "What is GST registration?")
        cid = t1["conversation"]
        r1 = t1["result"]
        assert r1["checks"] == []
        assert r1["proposal"] is None
        assert "Goods and Services Tax" in r1["answer"] or "GST" in r1["answer"]
        assert "Normal taxpayer registration" not in r1["answer"]
        assert "Principal Place of Business:" not in r1["answer"]
        assert "not general coding" not in r1["answer"].lower()

        # 2. Opening a bakery in Meerut -> bakery & Meerut persisted, follow-up asks preparation
        t2 = send(c, "I want to open a bakery in Meerut.", cid)
        r2 = t2["result"]
        assert r2["proposal"]["changes"]["activity"] == "bakery"
        assert r2["proposal"]["changes"]["city"] == "Meerut"
        assert r2["proposal"]["changes"]["state"] == "Uttar Pradesh"
        assert r2["pending"] == "preparation"
        assert r2["task_status"] == "waiting_for_input"
        assert "bake" in r2["answer"].lower() or "resell" in r2["answer"].lower()
        assert {"FSSAIAgent", "MunicipalAgent"} <= {x["agent"] for x in r2["checks"]}
        assert not ({"EnvironmentAgent", "DGFTAgent", "LabourAgent"} & {x["agent"] for x in r2["checks"]})

        # 3. "bake the products yourself" -> preparation="prepare" extracted, pending advances to premises
        t3 = send(c, "bake the products yourself", cid)
        r3 = t3["result"]
        assert r3["proposal"]["changes"]["activity"] == "bakery"
        assert r3["proposal"]["changes"]["city"] == "Meerut"
        assert r3["proposal"]["changes"]["preparation"] == "prepare"
        assert r3["pending"] == "premises"
        assert "not general coding" not in r3["answer"].lower()
        assert "premises" in r3["answer"].lower() or "commercial" in r3["answer"].lower()

        # 4. "We manufacture cakes, cookies and bread." -> updates context cleanly, never out-of-scope boilerplate
        t4 = send(c, "We manufacture cakes, cookies and bread.", cid)
        r4 = t4["result"]
        assert r4["proposal"]["changes"]["activity"] == "bakery"
        assert r4["proposal"]["changes"]["city"] == "Meerut"
        assert r4["proposal"]["changes"]["preparation"] == "prepare"
        assert r4["pending"] == "premises"
        assert "not general coding" not in r4["answer"].lower()
        assert "EnvironmentAgent" not in {x["agent"] for x in r4["checks"]}

        # Unrelated conversational remark preserves prior context without out-of-scope boilerplate
        t5 = send(c, "Okay, sounds helpful, thanks for the update.", cid)
        r5 = t5["result"]
        assert "not general coding" not in r5["answer"].lower()
        assert "home" in r5["answer"].lower() or "commercial" in r5["answer"].lower() or "saved" in r5["answer"].lower()
        msgs = c.get(f"/api/conversations/{cid}/messages").json()
        assert len(msgs) == 5, mode_label
        # Existing proposal and checkpoint remain intact
        proposals = c.get("/api/session").json()["proposals"]
        assert any(
            p["conversation"] == cid
            and p["changes"].get("activity") == "bakery"
            and p["changes"].get("city") == "Meerut"
            and p["changes"].get("preparation") == "prepare"
            for p in proposals
        )

    # Test A: SAMVAY_MODE=local deterministic fallback
    monkeypatch.setenv("SAMVAY_MODE", "local")
    assert_sequence("local")

    # Test B: SAMVAY_MODE=free-cloud with mocked gateway responses
    cloud(monkeypatch)

    def mock_cloud_handler(req):
        body = json.loads(req.content)
        msgs = body.get("messages") or []
        if msgs and msgs[0].get("role") == "system":
            user_txt = msgs[-1]["content"].lower()
            if "gst" in user_txt and "bakery" not in user_txt:
                reply = "GST (Goods and Services Tax) registration is required in India when your turnover or supply model triggers liability."
            elif "helpful" in user_txt or "thanks" in user_txt:
                reply = "Understood — your Meerut bakery details are saved. Whenever ready, tell me if premises are home or commercial."
            else:
                reply = "Your bakery in Meerut uses in-house preparation. Next step: confirm home or commercial premises."
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": reply}}],
                    "candidates": [{"content": {"parts": [{"text": reply}]}}],
                },
            )
        raw_prompt = msgs[0]["content"] if msgs else body["contents"][0]["parts"][0]["text"]
        parsed_mc = json.loads(raw_prompt)
        if parsed_mc.get("component") == "ConversationIntelligenceLayer":
            cm = str(parsed_mc.get("message", "")).lower()
            if "what is gst" in cm:
                mc_dec = {
                    "intent": "informational_question",
                    "intent_confidence": 0.95,
                    "language": "en",
                    "script": "latin",
                    "scope": "general_knowledge",
                    "message_interpretation": "Informational question on GST registration.",
                    "extracted_facts": [],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "not_applicable", "target_field": None},
                    "switch_handling": "none",
                    "action": "respond_direct",
                    "requested_agents": [],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": None,
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            elif "bakery" in cm and "meerut" in cm:
                mc_dec = {
                    "intent": "new_business_facts",
                    "intent_confidence": 0.95,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Opening bakery in Meerut.",
                    "extracted_facts": [
                        {"field": "activity", "value": "bakery", "temporal": "current", "confidence": 0.95},
                        {"field": "city", "value": "Meerut", "temporal": "current", "confidence": 0.95},
                        {"field": "state", "value": "Uttar Pradesh", "temporal": "current", "confidence": 0.92},
                    ],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "not_applicable", "target_field": None},
                    "switch_handling": "none",
                    "action": "update_and_check",
                    "requested_agents": ["FSSAIAgent", "MunicipalAgent", "GSTAgent", "MSMEUdyamAgent"],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "preparation",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            elif "bake" in cm or "cakes" in cm or "manufacture" in cm:
                mc_dec = {
                    "intent": "answer_to_pending" if "bake" in cm else "new_business_facts",
                    "intent_confidence": 0.95,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Prepares bakery products in-house.",
                    "extracted_facts": [
                        {"field": "preparation", "value": "prepare", "temporal": "current", "confidence": 0.95}
                    ],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "resolved", "target_field": "preparation"}
                    if "bake" in cm
                    else {"status": "unanswered", "target_field": "premises"},
                    "switch_handling": "none",
                    "action": "update_and_check",
                    "requested_agents": ["FSSAIAgent", "MunicipalAgent", "GSTAgent", "MSMEUdyamAgent"],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "premises",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            else:
                mc_dec = {
                    "intent": "ambiguous",
                    "intent_confidence": 0.7,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Conversational acknowledgment keeping context.",
                    "extracted_facts": [],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "unanswered", "target_field": "premises"},
                    "switch_handling": "none",
                    "action": "confirm_switch_or_clarify",
                    "requested_agents": [],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "premises",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": json.dumps(mc_dec)}}],
                    "candidates": [{"content": {"parts": [{"text": json.dumps(mc_dec)}]}}]
                },
            )
        fields = parsed_mc["fields"]
        chosen = "preparation" if "preparation" in fields else "premises" if "premises" in fields else fields[0]
        dec = json.dumps(
            {
                "field": chosen,
                "findings": [f"Checked {chosen} requirement"],
                "follow_up_question": (
                    "Do you bake the products yourself or resell them?"
                    if chosen == "preparation"
                    else "Is your bakery operating from home or commercial premises?"
                ),
            }
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": dec}}],
                "candidates": [{"content": {"parts": [{"text": dec}]}}],
            },
        )

    monkeypatch.setattr(
        workflow, "Gateway", lambda: gateway.Gateway(httpx.MockTransport(mock_cloud_handler))
    )
    assert_sequence("free-cloud")

    # Preparation extraction variants against active pending="preparation" (manufacturing != resale)
    for phrase, expected in (
        ("bake the products yourself", "prepare"),
        ("We manufacture cakes, cookies and bread", "prepare"),
        ("We prepare everything in-house", "prepare"),
        ("We make our own bakery products", "prepare"),
        ("We purchase and resell finished products", "resale"),
    ):
        parsed = agents.intake(phrase, "en", "preparation", has_prior_checks=True)
        assert parsed["changes"].get("preparation") == expected, phrase
        assert parsed["changes"].get("activity") != "manufacturing", phrase
        assert parsed["intent"]["mode"] == "specialist", phrase

    # Questions remain ignored as pending field values
    q_res = agents.intake("Why FSSAI?", "en", "city", has_prior_checks=True)
    assert "city" not in q_res["changes"]

    # Out-of-scope coding prompt still receives scope notice in local fallback
    monkeypatch.setenv("SAMVAY_MODE", "local")
    oos = send(c, "Write Python binary search")["result"]
    assert "not general coding" in oos["answer"].lower()

