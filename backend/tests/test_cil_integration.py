import json

import httpx
from test_app import cloud, confirm, put, send

from app import gateway, store, workflow


def test_cil_six_turn_bakery_sequence_local_and_cloud(c, monkeypatch):
    def assert_six_turns(mode_label):
        # 1. Informational GST question -> zero specialists, no proposal
        t1 = send(c, "What is GST registration?")
        cid = t1["conversation"]
        r1 = t1["result"]
        assert r1["checks"] == [], mode_label
        assert r1["proposal"] is None, mode_label
        assert "gst" in r1["answer"].lower() or "goods and services tax" in r1["answer"].lower()

        # 2. Opening a bakery in Meerut -> bakery + Meerut extracted, asks preparation
        t2 = send(c, "I want to open a bakery in Meerut.", cid)
        r2 = t2["result"]
        assert r2["proposal"]["changes"]["activity"] == "bakery", mode_label
        assert r2["proposal"]["changes"]["city"] == "Meerut", mode_label
        assert r2["pending"] == "preparation", mode_label
        assert {"FSSAIAgent", "MunicipalAgent"} <= {x["agent"] for x in r2["checks"]}

        # 3. Answering pending preparation -> resolves preparation, advances to premises
        t3 = send(c, "bake the products yourself", cid)
        r3 = t3["result"]
        assert r3["proposal"]["changes"]["preparation"] == "prepare", mode_label
        assert r3["pending"] == "premises", mode_label

        # 4. Adding product detail -> preserves prior context, never triggers EnvironmentAgent
        t4 = send(c, "We manufacture cakes, cookies and bread.", cid)
        r4 = t4["result"]
        assert r4["proposal"]["changes"]["activity"] == "bakery", mode_label
        assert r4["proposal"]["changes"]["preparation"] == "prepare", mode_label
        assert "EnvironmentAgent" not in {x["agent"] for x in r4["checks"]}

        # 5. Headcount update -> extracts employees=12 and runs LabourAgent
        t5 = send(c, "We have 12 employees.", cid)
        r5 = t5["result"]
        assert r5["proposal"]["changes"]["employees"] == 12, mode_label
        assert "LabourAgent" in {x["agent"] for x in r5["checks"]}

        # 6. Full checklist request -> activates all applicable specialists + eligibility
        t6 = send(c, "What registrations do I need?", cid)
        r6 = t6["result"]
        agents_ran = {x["agent"] for x in r6["checks"]}
        assert {"FSSAIAgent", "MunicipalAgent", "LabourAgent", "MSMEUdyamAgent"} <= agents_ran
        assert "RegistrationEligibilityAgent" in r6["artifacts"]

        # Encrypted checkpoint stores semantic_summary without schema changes
        with store.db() as conn:
            ckpt = store.unseal(
                conn.execute(
                    "select checkpoint from conversations where id=?", (cid,)
                ).fetchone()[0]
            )
        assert isinstance(ckpt.get("semantic_summary"), dict)
        assert len(ckpt["semantic_summary"].get("turns") or []) >= 6
        assert ckpt["semantic_summary"].get("active_activity") == "bakery"

    monkeypatch.setenv("SAMVAY_MODE", "local")
    assert_six_turns("local")

    # Mocked cloud mode verifying CIL single-call + multi-agent synthesis
    cloud(monkeypatch)
    seen_payloads = []

    def cloud_handler(req):
        body = json.loads(req.content)
        seen_payloads.append(json.dumps(body))
        msgs = body.get("messages") or []
        if msgs and msgs[0].get("role") == "system":
            user_ctx = msgs[-1]["content"].lower()
            if "gst" in user_ctx and "bakery" not in user_ctx:
                reply = "GST registration is India's indirect tax registration triggered by turnover or taxable supply rules."
            else:
                reply = "Synthesized guidance for your Meerut bakery (sources: FSSAI, GSTN, Ministry of Labour): FSSAI and Municipal checks apply; do you bake products yourself or operate from home/commercial premises?"
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": reply}}]},
            )
        prompt_obj = json.loads(msgs[0]["content"])
        if prompt_obj.get("component") == "ConversationIntelligenceLayer":
            cm = str(prompt_obj.get("message", "")).lower()
            if "what is gst" in cm:
                dec = {
                    "intent": "informational_question",
                    "intent_confidence": 0.95,
                    "language": "en",
                    "script": "latin",
                    "scope": "general_knowledge",
                    "message_interpretation": "Informational GST query.",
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
            elif "bakery in meerut" in cm:
                dec = {
                    "intent": "new_business_facts",
                    "intent_confidence": 0.95,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Bakery setup in Meerut.",
                    "extracted_facts": [
                        {"field": "activity", "value": "bakery", "temporal": "current", "confidence": 0.95},
                        {"field": "city", "value": "Meerut", "temporal": "current", "confidence": 0.95},
                        {"field": "state", "value": "Uttar Pradesh", "temporal": "current", "confidence": 0.9},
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
            elif "bake the products" in cm or "cakes, cookies" in cm:
                dec = {
                    "intent": "answer_to_pending" if "bake" in cm else "new_business_facts",
                    "intent_confidence": 0.94,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Preparation confirmed as prepare.",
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
            elif "12 employees" in cm:
                dec = {
                    "intent": "new_business_facts",
                    "intent_confidence": 0.95,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Employee headcount is 12.",
                    "extracted_facts": [
                        {"field": "employees", "value": 12, "temporal": "current", "confidence": 0.95}
                    ],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "unanswered", "target_field": "premises"},
                    "switch_handling": "none",
                    "action": "update_and_check",
                    "requested_agents": ["FSSAIAgent", "LabourAgent", "MunicipalAgent", "GSTAgent"],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "premises",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            else:
                dec = {
                    "intent": "compliance_check",
                    "intent_confidence": 0.95,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Requests full registration checklist.",
                    "extracted_facts": [],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "unanswered", "target_field": "premises"},
                    "switch_handling": "none",
                    "action": "update_and_check",
                    "requested_agents": [
                        "FSSAIAgent",
                        "GSTAgent",
                        "MunicipalAgent",
                        "LabourAgent",
                        "MSMEUdyamAgent",
                        "RegistrationEligibilityAgent",
                    ],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "premises",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(dec)}}]})

        fields = prompt_obj["fields"]
        chosen = "preparation" if "preparation" in fields else "premises" if "premises" in fields else fields[0]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "field": chosen,
                                    "findings": [f"{prompt_obj['agent']} assessed {chosen}"],
                                    "recommendations": [f"Provide {chosen} details"],
                                    "reasoning": "INTERNAL_ONLY_CLOUD_REASONING",
                                }
                            )
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(
        workflow, "Gateway", lambda: gateway.Gateway(httpx.MockTransport(cloud_handler))
    )
    assert_six_turns("free-cloud")
    assert all("INTERNAL_ONLY_CLOUD_REASONING" not in p for p in seen_payloads)


def test_cil_workflow_provisional_conflicts_hypothetical_third_party_and_isolation(c):
    # 1. Hinglish + Devanagari conversations maintain independent script preferences
    deva_turn = send(c, "मैं कानपुर में बेकरी खोलना चाहता हूँ।")
    deva_res = deva_turn["result"]
    assert deva_res["lang"] == "hi"
    assert deva_res["proposal"]["changes"]["activity"] == "bakery"
    assert deva_res["proposal"]["changes"]["city"] == "Kanpur"

    hinglish_turn = send(c, "Hinglish mein samjhana")
    assert hinglish_turn["result"]["lang"] == "hi"
    assert hinglish_turn["result"]["checks"] == []

    # 2. Informational questions do NOT run specialists
    for q in (
        "FSSAI kya hai?",
        "What's the difference between a proprietorship and a private limited company?",
    ):
        q_res = send(c, q)["result"]
        assert q_res["checks"] == [] and q_res["proposal"] is None

    # 3. Third-party & projected turnover isolation
    third = send(c, "Mere friend ki Noida mein bakery hai, kya license chahiye?")["result"]
    assert third["checks"] == [] and third["proposal"] is None

    proj = send(c, "Agle saal 15 lakh income hogi")["result"]
    assert proj["proposal"]["changes"]["forecast"] == 1500000
    assert proj["proposal"]["changes"]["forecast_period"] == "next year"
    assert "turnover" not in proj["proposal"]["changes"]
    assert "period" not in proj["proposal"]["changes"]

    # 4. Provisional fact confirmation & stale provisional rejection across snapshot confirm
    hedged = send(c, "I run a bakery in Meerut and maybe around 20 lakh turnover")
    hedged_cid = hedged["conversation"]
    assert "turnover" not in (hedged["result"]["proposal"] or {}).get("changes", {})
    with store.db() as conn:
        ckpt_h = store.unseal(
            conn.execute(
                "select checkpoint from conversations where id=?", (hedged_cid,)
            ).fetchone()[0]
        )
    assert ckpt_h["provisional_refs"]["turnover"]["value"] == 2000000
    assert ckpt_h["provisional_version"] == 0

    # Confirm base activity/city v0 -> v1 (without turnover), making v0 provisional turnover stale
    confirm(c, 0, {"activity": "bakery", "city": "Meerut", "state": "Uttar Pradesh"})
    after_confirm_yes = send(c, "yes", hedged_cid)["result"]
    assert "turnover" not in (after_confirm_yes["proposal"] or {}).get("changes", {})

    # Advance mandatory checks so pending lands unconditionally on "turnover", then test hedged -> "yes" promotion
    confirm(
        c,
        1,
        {
            "preparation": "prepare",
            "premises": "commercial shop",
            "channel": "offline",
            "supplies": "goods",
            "address": "Shop 12",
            "states": "Uttar Pradesh",
        },
    )
    hedged_v2 = send(c, "Maybe around 15 lakh turnover", hedged_cid)
    assert hedged_v2["result"]["pending"] == "turnover"
    assert "turnover" not in (hedged_v2["result"]["proposal"] or {}).get("changes", {})
    with store.db() as conn:
        ckpt_v2 = store.unseal(
            conn.execute(
                "select checkpoint from conversations where id=?", (hedged_cid,)
            ).fetchone()[0]
        )
    assert ckpt_v2["provisional_refs"]["turnover"]["value"] == 1500000
    assert ckpt_v2["provisional_version"] == 2
    assert ckpt_v2["pending"] == "turnover"

    # Unconditionally verify "yes" promotes the matching provisional value
    promo = send(c, "yes", hedged_cid)["result"]
    assert promo["proposal"]["changes"]["turnover"] == 1500000
    assert promo["pending"] != "turnover"

    # 5. Confirmed Passport protection: hypothetical, additional business, switch ask, and explicit correction
    hyp = send(c, "What if I open a branch in Noida?")["result"]
    assert hyp["proposal"] is None
    assert "RegulatoryDigitalTwinAgent" in hyp["artifacts"]

    add_biz = send(c, "I am also opening a second business, a computer shop in Bengaluru")["result"]
    assert add_biz["proposal"] is None
    assert "Confirmed business protection" in add_biz["answer"]

    ask_sw = send(c, "I want to open a computer shop in Bengaluru")["result"]
    assert ask_sw["proposal"] is None

    corr_sw = send(c, "Actually change my business to a retail computer shop in Bengaluru")["result"]
    assert corr_sw["proposal"]["changes"]["activity"] == "retail"
    assert c.get("/api/session").json()["snapshot"]["facts"]["activity"] == "bakery"

    # 6. Multi-conversation isolation: independent proposals and checkpoints across parallel chats
    chat_a = send(c, "We have 15 permanent employees")
    chat_b = send(c, "We have 25 contract workers and sell offline")
    p_a = chat_a["result"]["proposal"]
    p_b = chat_b["result"]["proposal"]
    assert p_a and p_b and p_a["id"] != p_b["id"]
    c.delete(f"/api/proposals/{p_a['id']}")
    remaining_ids = {p["id"] for p in c.get("/api/session").json()["proposals"]}
    assert p_b["id"] in remaining_ids and p_a["id"] not in remaining_ids


def test_cil_docs_walkthrough_privacy_sse_and_outage_fallback(c, monkeypatch):
    # 1. BakeHouse Walkthrough + document upload + Wave 0/1/2 + pause/resume
    walk = send(
        c,
        "Bhai, main Meerut mein BakeHouse naam ki bakery khol raha hun. Kya registration chahiye?",
    )
    cid = walk["conversation"]
    assert walk["result"]["proposal"]["changes"]["name"] == "BakeHouse"
    assert walk["result"]["proposal"]["changes"]["activity"] == "bakery"
    confirm(
        c,
        0,
        {
            "name": "BakeHouse",
            "activity": "bakery",
            "city": "Meerut",
            "state": "Uttar Pradesh",
            "address": "Shop 12",
            "occupancy": "rented",
            "preparation": "prepare",
            "premises": "commercial shop",
        },
        proposal=walk["result"]["proposal"]["id"],
    )
    doc = put(c)
    assert c.patch(
        f"/api/evidence/{doc['id']}", json={"name": "lease", "scope": "premises"}
    ).status_code == 200
    doc_turn = send(c, "Verify my premises document and prepare compliance draft", cid, attachments=[doc["id"]])
    res_doc = doc_turn["result"]
    assert "DocumentVerificationAgent" in res_doc["artifacts"]

    # 2. Cloud privacy & SSE sanitization: local sensitive values never reach Gateway.respond or SSE
    cloud(monkeypatch)
    outbound_text = []

    def inspecting_handler(req):
        raw = req.content.decode("utf-8", errors="ignore")
        outbound_text.append(raw)
        body = json.loads(raw)
        msgs = body.get("messages") or []
        if msgs and msgs[0].get("role") == "system":
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "Verified Meerut bakery checklist ready for review."}}]},
            )
        p = json.loads(msgs[0]["content"])
        if p.get("component") == "ConversationIntelligenceLayer":
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "intent": "compliance_check",
                                        "intent_confidence": 0.95,
                                        "language": "en",
                                        "script": "latin",
                                        "scope": "self_business",
                                        "message_interpretation": "Owner BakeHouse Shop 12 PAN ABCDE1234F check.",
                                        "extracted_facts": [],
                                        "provisional_facts": [],
                                        "projected_facts": [],
                                        "pending_resolution": {"status": "not_applicable", "target_field": None},
                                        "switch_handling": "none",
                                        "action": "update_and_check",
                                        "requested_agents": ["FSSAIAgent", "GSTAgent", "MSMEUdyamAgent"],
                                        "utility_target": None,
                                        "required_clarification": None,
                                        "next_pending_field": "channel",
                                        "uncertainties": [],
                                        "abstain_reasons": [],
                                    }
                                )
                            }
                        }
                    ]
                },
            )
        chosen = p["fields"][0]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "field": chosen,
                                    "findings": ["FSSAI check evaluated"],
                                    "recommendations": ["Confirm channel"],
                                    "reasoning": "SECRET_TRACE_REASONING_NEVER_EXPOSE",
                                }
                            )
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(
        workflow, "Gateway", lambda: gateway.Gateway(httpx.MockTransport(inspecting_handler))
    )
    priv_turn = c.post(
        "/api/chat/turns",
        json={
            "client": "cil-priv",
            "conversation": cid,
            "text": "Check registrations for BakeHouse at Shop 12, PAN ABCDE1234F, email owner@bake.in",
        },
    )
    assert priv_turn.status_code == 200
    run_id = priv_turn.json()["id"]
    sse_raw = c.get(f"/api/runs/{run_id}/events").text
    joined_out = "\n".join(outbound_text)
    for secret in ("BakeHouse", "Shop 12", "ABCDE1234F", "owner@bake.in"):
        assert secret not in joined_out
    assert "SECRET_TRACE_REASONING_NEVER_EXPOSE" not in sse_raw
    assert '"message_interpretation"' not in sse_raw
    assert '"reasoning"' not in sse_raw

    # 3. Quota exhaustion fallback still completes safely via local CIL + rules on a clean business
    assert c.post("/api/businesses", json={"label": "QuotaBiz"}).status_code == 200
    monkeypatch.setattr(
        workflow,
        "Gateway",
        lambda: gateway.Gateway(
            httpx.MockTransport(lambda req: httpx.Response(429, headers={"Retry-After": "15"}))
        ),
    )
    fb = send(c, "I want to open a computer shop in Jaipur")["result"]
    assert fb["proposal"]["changes"]["activity"] == "retail"
    assert fb["proposal"]["changes"]["city"] == "Jaipur"
    assert fb["mode"] == "limited local"


def test_cil_step3_hardening_fixes(c, monkeypatch):
    # 2. Optional-agent pending question exclusion (unrequested MSMEUdyamAgent != pending; explicit asks it)
    confirm(
        c,
        0,
        {
            "activity": "services",
            "city": "Delhi",
            "state": "Delhi",
            "authority": "MCD",
            "premises": "commercial shop",
            "address": "Shop 5",
            "channel": "offline",
            "supplies": "services",
            "states": "Delhi",
            "turnover": 1000000,
            "period": "FY 2025-26",
        },
    )
    comp_res = send(c, "Check my business compliance")["result"]
    assert "MSMEUdyamAgent" in {x["agent"] for x in comp_res["checks"]}
    assert comp_res["pending"] is None
    assert comp_res["task_status"] != "waiting_for_input"

    explicit_udyam = send(c, "Check MSME Udyam")["result"]
    assert [x["agent"] for x in explicit_udyam["checks"]] == ["MSMEUdyamAgent"]
    assert explicit_udyam["pending"] == "investment"

    # 3. Focused single-department "license" vs broad "registrations and licenses"
    confirm(c, 1, {"activity": "bakery", "city": "Meerut", "state": "Uttar Pradesh"})
    fssai_q = send(c, "Do I need an FSSAI license?")["result"]
    assert [x["agent"] for x in fssai_q["checks"]] == ["FSSAIAgent"]
    assert "RegistrationEligibilityAgent" not in fssai_q["artifacts"]

    broad_q = send(c, "What registrations and licenses do I need?")["result"]
    broad_agents = {x["agent"] for x in broad_q["checks"]}
    assert {"FSSAIAgent", "MunicipalAgent", "GSTAgent"} <= broad_agents
    assert "RegistrationEligibilityAgent" in broad_q["artifacts"]

    # 5. Proposal rejection cleanup clears/invalidates own provisional state while preserving turns & other chats
    assert c.post("/api/businesses", json={"label": "RejectCo"}).status_code == 200
    t_a = send(c, "I want to open a bakery in Meerut")
    cid_a = t_a["conversation"]
    p_a = t_a["result"]["proposal"]
    assert p_a is not None
    send(c, "Maybe around 20 lakh turnover", cid_a)

    t_b = send(c, "We have 25 permanent workers")
    cid_b = t_b["conversation"]
    send(c, "Maybe turnover 15 lakh", cid_b)
    with store.db() as conn:
        ckpt_b_before = store.unseal(
            conn.execute(
                "select checkpoint from conversations where id=?", (cid_b,)
            ).fetchone()[0]
        )
    assert ckpt_b_before["provisional_refs"]["turnover"]["value"] == 1500000

    assert c.delete(f"/api/proposals/{p_a['id']}").status_code == 200
    with store.db() as conn:
        ckpt_a = store.unseal(
            conn.execute(
                "select checkpoint from conversations where id=?", (cid_a,)
            ).fetchone()[0]
        )
        ckpt_b_after = store.unseal(
            conn.execute(
                "select checkpoint from conversations where id=?", (cid_b,)
            ).fetchone()[0]
        )
    assert ckpt_a["pending_confirmation"] is False
    assert ckpt_a["semantic_summary"]["pending_confirmation"] is False
    assert ckpt_a["semantic_summary"]["last_question_field"] is None
    assert len(ckpt_a["semantic_summary"]["turns"]) >= 2
    assert not ckpt_a.get("provisional_refs")
    # Unrelated conversation's provisional fact remains completely intact
    assert ckpt_b_after["provisional_refs"]["turnover"]["value"] == 1500000
    # After rejection in chat A, bare "yes" cannot promote old provisional turnover
    after_rej_yes = send(c, "yes", cid_a)["result"]
    assert "turnover" not in (after_rej_yes["proposal"] or {}).get("changes", {})

    # 1, 4, 6, 7. Cloud provisional confirmation, tightened trivial_dept_check, provisional PII scrubbing, & no competing Master decision
    assert c.post("/api/businesses", json={"label": "CloudProvCo"}).status_code == 200
    confirm(
        c,
        0,
        {
            "activity": "bakery",
            "preparation": "prepare",
            "premises": "commercial shop",
            "city": "Meerut",
            "state": "Uttar Pradesh",
            "channel": "offline",
            "supplies": "goods",
            "address": "Shop 12",
            "states": "Uttar Pradesh",
        },
    )

    cloud(monkeypatch)
    seen_cil_messages = []
    seen_agent_calls = []
    outbound_raw = []

    def hardening_handler(req):
        raw_str = req.content.decode("utf-8", errors="ignore")
        outbound_raw.append(raw_str)
        body = json.loads(raw_str)
        msgs = body.get("messages") or []
        if msgs and msgs[0].get("role") == "system":
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "Cloud synthesis verified."}}]},
            )
        p = json.loads(msgs[0]["content"])
        if p.get("component") == "ConversationIntelligenceLayer":
            cm = str(p.get("message", ""))
            seen_cil_messages.append(cm)
            cm_low = cm.lower()
            if cm_low.strip() == "yes":
                dec = {
                    "intent": "ambiguous",
                    "intent_confidence": 0.6,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Short confirmation.",
                    "extracted_facts": [],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "unanswered", "target_field": "turnover"},
                    "switch_handling": "none",
                    "action": "confirm_switch_or_clarify",
                    "requested_agents": [],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "turnover",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            elif "forecast" in cm_low or "next year" in cm_low:
                dec = {
                    "intent": "new_business_facts",
                    "intent_confidence": 0.9,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Projected income next year.",
                    "extracted_facts": [],
                    "provisional_facts": [
                        {"field": "forecast", "value": 2500000, "temporal": "projected", "confidence": 0.65}
                    ],
                    "projected_facts": [],
                    "pending_resolution": {"status": "unanswered", "target_field": "turnover"},
                    "switch_handling": "none",
                    "action": "confirm_switch_or_clarify",
                    "requested_agents": ["GSTAgent"],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "turnover",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            elif "maybe" in cm_low and "turnover" in cm_low:
                dec = {
                    "intent": "new_business_facts",
                    "intent_confidence": 0.9,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": "Tentative turnover.",
                    "extracted_facts": [],
                    "provisional_facts": [
                        {"field": "turnover", "value": 1800000, "temporal": "current", "confidence": 0.65}
                    ],
                    "projected_facts": [],
                    "pending_resolution": {"status": "partial", "target_field": "turnover"},
                    "switch_handling": "none",
                    "action": "confirm_switch_or_clarify",
                    "requested_agents": ["GSTAgent"],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "turnover",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            elif "tell me more" in cm_low:
                dec = {
                    "intent": "informational_question",
                    "intent_confidence": 0.92,
                    "language": "en",
                    "script": "latin",
                    "scope": "general_knowledge",
                    "message_interpretation": "Asking FSSAI overview.",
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
            else:
                dec = {
                    "intent": "compliance_check",
                    "intent_confidence": 0.9,
                    "language": "en",
                    "script": "latin",
                    "scope": "self_business",
                    "message_interpretation": f"Interpret: {cm}",
                    "extracted_facts": [],
                    "provisional_facts": [],
                    "projected_facts": [],
                    "pending_resolution": {"status": "not_applicable", "target_field": None},
                    "switch_handling": "none",
                    "action": "update_and_check",
                    "requested_agents": ["FSSAIAgent", "GSTAgent"],
                    "utility_target": None,
                    "required_clarification": None,
                    "next_pending_field": "turnover",
                    "uncertainties": [],
                    "abstain_reasons": [],
                }
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(dec)}}]})

        seen_agent_calls.append(p["agent"])
        chosen = "period" if p["agent"] == "MasterMediatorAgent" and "period" in p["fields"] else p["fields"][0]
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"field": chosen})}}]})

    monkeypatch.setattr(
        workflow, "Gateway", lambda: gateway.Gateway(httpx.MockTransport(hardening_handler))
    )

    # 1a. Cloud provisional current turnover confirmed via "yes"
    t_cloud_prov = send(c, "Maybe around 18 lakh turnover")
    cid_cp = t_cloud_prov["conversation"]
    assert "turnover" not in (t_cloud_prov["result"]["proposal"] or {}).get("changes", {})
    t_cloud_yes = send(c, "yes", cid_cp)["result"]
    assert t_cloud_yes["proposal"]["changes"]["turnover"] == 1800000

    # 7. Competing MasterMediatorAgent cloud call was NOT invoked to overwrite CIL's pending
    assert "MasterMediatorAgent" not in seen_agent_calls

    # 1b. Cloud projected provisional ("forecast") confirmed via "yes" stays under "forecast", never "turnover"
    from app import agents as ag_mod

    proj_yes_dec, _ = ag_mod.interpret_turn(
        "yes",
        state={
            "facts": {"activity": "bakery"},
            "provisional_refs": {"forecast": {"value": 2500000, "temporal": "projected", "confidence": 0.65}},
            "provisional_version": 0,
            "confirmed_version": 0,
            "pending_field": "forecast",
        },
        gateway=gateway.Gateway(httpx.MockTransport(hardening_handler)),
    )
    assert proj_yes_dec.extracted_facts == []
    assert len(proj_yes_dec.projected_facts) == 1
    assert proj_yes_dec.projected_facts[0].field == "forecast"
    assert proj_yes_dec.projected_facts[0].value == 2500000

    # 1c. Unrelated or stale provisional fact is NOT promoted by cloud "yes"
    stale_cloud_yes, _ = ag_mod.interpret_turn(
        "yes",
        state={
            "facts": {"activity": "bakery"},
            "provisional_refs": {"turnover": {"value": 1800000, "temporal": "current", "confidence": 0.65}},
            "provisional_version": 0,
            "confirmed_version": 1,
            "pending_field": "turnover",
        },
        gateway=gateway.Gateway(httpx.MockTransport(hardening_handler)),
    )
    assert stale_cloud_yes.extracted_facts == []

    # 4. Tightened trivial_dept_check: nuanced queries reach Cloud CIL, simple status stays local
    before_cil = len(seen_cil_messages)
    simple_fssai = send(c, "Check FSSAI")["result"]
    assert len(seen_cil_messages) == before_cil
    assert [x["agent"] for x in simple_fssai["checks"]] == ["FSSAIAgent"]

    for non_trivial in (
        "Tell me more about FSSAI",
        "Actually check GST instead",
        "What if I need FSSAI?",
        "Maybe check GST?",
    ):
        prev = len(seen_cil_messages)
        send(c, non_trivial)
        assert len(seen_cil_messages) == prev + 1, non_trivial

    # 6. Exact provisional sensitive values (name/address) cannot leak outbound or via SSE
    raw_prov_turn = c.post(
        "/api/chat/turns",
        json={
            "client": "prov-pii-test",
            "text": "Maybe business name is SecretProvisionalCafe at Shop 77 Chowk and maybe around 18 lakh turnover",
        },
    )
    assert raw_prov_turn.status_code == 200
    prov_rid = raw_prov_turn.json()["id"]
    sse_prov = c.get(f"/api/runs/{prov_rid}/events").text
    all_outbound = "\n".join(outbound_raw)
    for secret in ("SecretProvisionalCafe", "Shop 77 Chowk"):
        assert secret not in all_outbound
        assert secret not in sse_prov


def test_cil_p0_provisional_ambiguous_and_empty_attachment_no_crash(c):
    from app import agents as ag_mod

    # 1. Provisional fact turn completes without UnboundLocalError
    prov = send(c, "I run a bakery in Meerut and maybe around 20 lakh turnover")["result"]
    assert "turnover" not in (prov["proposal"] or {}).get("changes", {})
    assert "20" in prov["answer"] or "tentative" in prov["answer"].lower() or prov["pending"] is not None

    # 2. Ambiguous turn ("Help me") completes without UnboundLocalError
    amb = send(c, "Help me")["result"]
    assert amb["checks"] == []
    assert amb["proposal"] is None
    assert "business activity" in amb["answer"].lower() or "clarify" in amb["answer"].lower()

    # 3. Empty-text attachment turn reaches document handling (never confirm_switch_or_clarify / provisional_clarify)
    dec_att, _ = ag_mod.interpret_turn("", state={"facts": {}, "attached": True})
    assert dec_att.action != "confirm_switch_or_clarify"
    assert "DocumentIntelligenceAgent" in dec_att.requested_agents
    assert "DocumentVerificationAgent" in dec_att.requested_agents

    doc = put(c, "task")
    att_turn = send(c, "", attachments=[doc["id"]])["result"]
    ran_agents = {x["agent"] for x in att_turn["activity"]}
    assert {"DocumentIntelligenceAgent", "DocumentVerificationAgent", "IndependentAuditAgent"} <= ran_agents
    assert "local consistency check only" in att_turn["answer"].lower()


def test_cil_p1_single_semantic_authority_and_parity(c):
    from app import agents as ag_mod

    # 1. Capability query mentioning "SAMVAY" resolves directly without checks
    cap_dec, _ = ag_mod.interpret_turn("How can SAMVAY help?")
    assert cap_dec.intent == "capability"
    assert cap_dec.action == "respond_direct"
    assert cap_dec.requested_agents == []
    cap_turn = send(c, "How can SAMVAY help?")["result"]
    assert cap_turn["checks"] == []
    assert "FSSAI" in cap_turn["answer"]

    # 2. Food-family compatibility: confirmed 'food' passport accepts refined 'restaurant' queries
    confirm(c, 0, {"activity": "food"})
    food_dec, _ = ag_mod.interpret_turn(
        "I run a restaurant in Meerut. What should I prepare?",
        state={"snapshot_facts": {"activity": "food"}, "confirmed_version": 1},
    )
    assert food_dec.action == "update_and_check"
    assert food_dec.switch_handling == "none"
    assert "FSSAIAgent" in food_dec.requested_agents

    # 3. Cross-activity confirmed passport query protects proposal=None and gives read-only preview checks
    assert c.post("/api/businesses", json={"label": "BakeConfirmCo"}).status_code == 200
    confirm(c, 0, {"activity": "bakery", "city": "Meerut", "state": "Uttar Pradesh"})
    preview_dec, _ = ag_mod.interpret_turn(
        "i want to open a cloth house",
        state={"snapshot_facts": {"activity": "bakery", "city": "Meerut"}, "confirmed_version": 1},
    )
    assert preview_dec.action == "confirm_switch_or_clarify"
    assert preview_dec.switch_handling == "ask_user"
    assert not any(x.field == "activity" and x.value == "retail" for x in preview_dec.extracted_facts)
    assert {"GSTAgent", "MSMEUdyamAgent"} <= set(preview_dec.requested_agents)

    # 4. Digital Twin capacity follow-up routes cleanly via CIL and preserves semantic_summary turns
    cap_s1 = send(c, "What if production capacity increases?")
    assert cap_s1["result"]["pending"] == "twin_capacity"
    cap_s2 = send(c, "100 kg/day", cap_s1["conversation"])
    assert cap_s2["result"]["artifacts"]["RegulatoryDigitalTwinAgent"]["changes"] == {
        "capacity": 100,
        "capacity_unit": "kg/day",
    }
    with store.db() as conn:
        ckpt = store.unseal(
            conn.execute(
                "select checkpoint from conversations where id=?",
                (cap_s1["conversation"],),
            ).fetchone()[0]
        )
    assert len(ckpt.get("semantic_summary", {}).get("turns", [])) >= 2

    # 5. Advisor business follow-up ("why?" after expand/cost) stays direct with zero dept checks
    adv_dec, _ = ag_mod.interpret_turn(
        "why?",
        state={"facts": {"activity": "retail", "city": "Noida"}, "advisor_topic": "expand", "pending_field": "supplies"},
    )
    assert adv_dec.action == "respond_direct"
    assert adv_dec.requested_agents == []
