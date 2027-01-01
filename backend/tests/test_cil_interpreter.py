import copy
import json

import httpx
from test_app import cloud

from app import agents, gateway, prompt_system


def test_cil_six_turn_bakery_scenario_local_and_cloud(monkeypatch):
    # Test A: Pure deterministic _local_interpret / interpret_turn (local mode, 0 cloud calls)
    monkeypatch.setenv("SAMVAY_MODE", "local")
    gw_local = gateway.Gateway()

    state = {
        "facts": {},
        "snapshot_facts": {},
        "refs": {},
        "provisional_refs": {},
        "pending_field": None,
        "skipped_fields": [],
        "open_checks": [],
        "lang": "en",
        "confirmed_version": 0,
    }
    summary = {"active_activity": "other", "location_scope": "unspecified", "turns": []}

    def advance(text, gw=gw_local):
        dec, mode = agents.interpret_turn(text, state=state, semantic_summary=summary, gateway=gw)
        for ef in dec.extracted_facts:
            state["refs"][ef.field] = {"value": ef.value, "confidence": ef.confidence}
            state["facts"][ef.field] = ef.value
        for pf in dec.projected_facts:
            state["refs"][pf.field] = {"value": pf.value, "confidence": pf.confidence}
            state["facts"][pf.field] = pf.value
        if dec.action in ("update_and_check", "resume_pending_tasks"):
            state["open_checks"] = [
                a for a in dec.requested_agents if a in agents.SOURCES
            ]
        state["pending_field"] = dec.next_pending_field
        state["lang"] = dec.language
        summary["active_activity"] = state["facts"].get("activity", "other")
        summary["last_question_field"] = dec.next_pending_field
        summary["last_topics"] = list(dec.requested_agents)
        summary["turns"].append(
            {
                "role": "user",
                "intent": dec.intent,
                "fields": [x.field for x in dec.extracted_facts],
                "topics": list(dec.requested_agents),
                "asked_field": dec.next_pending_field,
                "note": dec.message_interpretation,
            }
        )
        return dec, mode

    # 1. Informational GST question
    d1, m1 = advance("What is GST registration?")
    assert m1 == "local"
    assert d1.intent == "informational_question"
    assert d1.scope == "general_knowledge"
    assert d1.action == "respond_direct"
    assert d1.requested_agents == []
    assert d1.extracted_facts == []

    # 2. Opening bakery in Meerut
    d2, _ = advance("I want to open a bakery in Meerut.")
    assert d2.scope == "self_business"
    assert d2.action == "update_and_check"
    assert {x.field: x.value for x in d2.extracted_facts}.items() >= {
        "activity": "bakery",
        "city": "Meerut",
        "state": "Uttar Pradesh",
    }.items()
    assert {"FSSAIAgent", "MunicipalAgent", "MSMEUdyamAgent"} <= set(d2.requested_agents)
    assert "EnvironmentAgent" not in d2.requested_agents
    assert "DGFTAgent" not in d2.requested_agents
    assert d2.next_pending_field == "preparation"

    # 3. Answer to pending preparation question
    d3, _ = advance("bake the products yourself")
    assert d3.intent == "answer_to_pending"
    assert {x.field: x.value for x in d3.extracted_facts}["preparation"] == "prepare"
    assert d3.pending_resolution.status == "resolved"
    assert d3.pending_resolution.target_field == "preparation"
    assert d3.next_pending_field == "premises"

    # 4. Subsequent production statement preserves bakery & premises pending
    d4, _ = advance("We manufacture cakes, cookies and bread.")
    assert d4.intent != "out_of_scope"
    assert state["facts"]["activity"] == "bakery"
    assert state["facts"]["city"] == "Meerut"
    assert state["facts"]["preparation"] == "prepare"
    assert "EnvironmentAgent" not in d4.requested_agents
    assert d4.next_pending_field == "premises"

    # 5. Headcount update triggers LabourAgent while prioritizing premises
    d5, _ = advance("We have 12 employees.")
    assert {x.field: x.value for x in d5.extracted_facts}["employees"] == 12
    assert "LabourAgent" in d5.requested_agents
    assert d5.next_pending_field == "premises"

    # 6. Explicit registration checklist across full accumulated context
    d6, _ = advance("What registrations do I need?")
    assert d6.intent == "compliance_check"
    assert d6.action == "update_and_check"
    assert {
        "FSSAIAgent",
        "MunicipalAgent",
        "LabourAgent",
        "MSMEUdyamAgent",
        "RegistrationEligibilityAgent",
    } <= set(d6.requested_agents)
    assert "EnvironmentAgent" not in d6.requested_agents
    assert "DGFTAgent" not in d6.requested_agents

    # Test B: Cloud CIL path with mocked Gateway (1 call per non-trivial turn, 0 for trivial greeting)
    cloud(monkeypatch)
    cloud_calls = []

    def cil_handler(req):
        body = json.loads(req.content)
        cloud_calls.append(body)
        prompt_obj = json.loads(body["messages"][0]["content"])
        msg_low = prompt_obj["message"].lower()
        if "gst registration" in msg_low:
            out = {
                "intent": "informational_question",
                "intent_confidence": 0.96,
                "language": "en",
                "script": "latin",
                "scope": "general_knowledge",
                "message_interpretation": "User asks general meaning of GST registration.",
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
            out = {
                "intent": "new_business_facts",
                "intent_confidence": 0.94,
                "language": "en",
                "script": "latin",
                "scope": "self_business",
                "message_interpretation": "Bakery setup in Meerut.",
                "extracted_facts": [
                    {"field": "activity", "value": "bakery", "temporal": "current", "confidence": 0.94},
                    {"field": "city", "value": "Meerut", "temporal": "current", "confidence": 0.94},
                    {"field": "state", "value": "Uttar Pradesh", "temporal": "current", "confidence": 0.92},
                ],
                "provisional_facts": [],
                "projected_facts": [],
                "pending_resolution": {"status": "not_applicable", "target_field": None},
                "switch_handling": "none",
                "action": "update_and_check",
                "requested_agents": ["FSSAIAgent", "MunicipalAgent", "EnvironmentAgent", "BusinessIntelligenceAgent"],
                "utility_target": None,
                "required_clarification": None,
                "next_pending_field": "preparation",
                "uncertainties": [],
                "abstain_reasons": [],
            }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(out)}}]})

    gw_cloud = gateway.Gateway(httpx.MockTransport(cil_handler))
    dec_greet, greet_mode = agents.interpret_turn("Hello", state={}, gateway=gw_cloud)
    assert dec_greet.intent == "greeting" and greet_mode == "local"
    assert len(cloud_calls) == 0

    dec_cloud, cloud_mode = agents.interpret_turn(
        "I want to open a bakery in Meerut.",
        state={"facts": {}, "snapshot_facts": {}, "refs": {}},
        gateway=gw_cloud,
    )
    assert cloud_mode == "groq"
    assert len(cloud_calls) == 1
    # Policy enforcer stripped hallucinated EnvironmentAgent and orchestrator BusinessIntelligenceAgent
    assert set(dec_cloud.requested_agents) == {"FSSAIAgent", "MunicipalAgent"}


def test_cil_multilingual_continuity_conflicts_isolation_and_provisional(monkeypatch):
    monkeypatch.setenv("SAMVAY_MODE", "local")

    # 1. Hinglish & Devanagari handling
    hi_greet, _ = agents.interpret_turn("hello , kaise hi", state={"lang": "en"})
    assert hi_greet.intent == "greeting" and hi_greet.language == "hi" and hi_greet.script == "roman"

    hi_reg, _ = agents.interpret_turn(
        "kaise register kru ?",
        state={"facts": {"activity": "bakery", "city": "Meerut"}, "lang": "hi"},
    )
    assert hi_reg.intent == "compliance_check" and hi_reg.action == "update_and_check"

    deva_proj, _ = agents.interpret_turn(
        "अगले साल 15 लाख टर्नओवर होगा",
        state={"facts": {"activity": "bakery"}, "pending_field": "premises"},
    )
    assert deva_proj.language == "hi" and deva_proj.script == "deva"

    # Projected income must ONLY populate projected_facts (never turnover/income/period)
    hinglish_proj, _ = agents.interpret_turn(
        "Agle saal 15 lakh expected income hogi",
        state={"facts": {"activity": "bakery"}, "pending_field": "premises"},
    )
    assert {x.field: x.value for x in hinglish_proj.projected_facts} == {
        "forecast": 1500000,
        "forecast_period": "next year",
    }
    assert hinglish_proj.extracted_facts == []

    # 2. Medium-confidence provisional handling & confirmation follow-up
    hedged, _ = agents.interpret_turn(
        "probably a commercial shop",
        state={"facts": {"activity": "bakery"}, "pending_field": "premises"},
    )
    assert hedged.extracted_facts == []
    assert len(hedged.provisional_facts) == 1
    assert hedged.provisional_facts[0].field == "premises"
    assert hedged.pending_resolution.status == "partial"
    assert hedged.next_pending_field == "premises"

    confirmed, _ = agents.interpret_turn(
        "yes",
        state={
            "facts": {"activity": "bakery"},
            "provisional_refs": {"premises": {"value": "commercial shop", "confidence": 0.65}},
            "pending_field": "premises",
        },
        semantic_summary={"pending_confirmation": True, "last_question_field": "premises"},
    )
    assert confirmed.pending_resolution.status == "resolved"
    assert {x.field: x.value for x in confirmed.extracted_facts}["premises"] == "commercial shop"

    # Delayed answer resolved via semantic_summary.last_question_field + anaphora "that one"
    delayed, _ = agents.interpret_turn(
        "We prepare everything in-house",
        state={"facts": {"activity": "bakery"}, "pending_field": None},
        semantic_summary={"last_question_field": "preparation"},
    )
    assert {x.field: x.value for x in delayed.extracted_facts}["preparation"] == "prepare"

    anaphora, _ = agents.interpret_turn(
        "What about that one?",
        state={"facts": {}},
        semantic_summary={"last_topics": ["GSTAgent"]},
    )
    assert anaphora.intent == "informational_question"

    # 3. Confirmed Business Passport conflict protection
    snap = {"activity": "bakery", "city": "Meerut", "state": "Uttar Pradesh"}
    switch_dec, _ = agents.interpret_turn(
        "I want to open a computer shop in Meerut",
        state={"snapshot_facts": snap, "confirmed_version": 1},
    )
    assert switch_dec.action == "confirm_switch_or_clarify"
    assert switch_dec.switch_handling == "ask_user"
    assert not any(x.field == "activity" and x.value == "retail" for x in switch_dec.extracted_facts)

    corr_dec, _ = agents.interpret_turn(
        "Actually change my business to a retail store",
        state={"snapshot_facts": snap, "confirmed_version": 1},
    )
    assert corr_dec.switch_handling == "correction"

    # 4. Third-party and hypothetical isolation
    third_dec, _ = agents.interpret_turn("Mere friend ki Noida mein shop hai")
    assert third_dec.scope == "third_party"
    assert third_dec.extracted_facts == [] and third_dec.requested_agents == []

    hyp_dec, _ = agents.interpret_turn("What if I open a branch in Noida?")
    assert hyp_dec.scope == "hypothetical"
    assert hyp_dec.extracted_facts == []
    assert hyp_dec.utility_target == "RegulatoryDigitalTwinAgent"


def test_cil_malformed_responses_quota_fallback_outbound_privacy_and_registry(monkeypatch):
    cloud(monkeypatch)
    captured_bodies = []

    # 1. Malformed JSON from model falls back cleanly in 1 attempt without retry loop
    def bad_json_handler(req):
        captured_bodies.append(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{not-valid-json"}}]})

    gw_bad = gateway.Gateway(httpx.MockTransport(bad_json_handler))
    dec_fb, mode_fb = agents.interpret_turn(
        "I want to open a bakery in Meerut", state={"facts": {}}, gateway=gw_bad
    )
    assert mode_fb == "local"
    assert len(captured_bodies) == 1
    assert {x.field: x.value for x in dec_fb.extracted_facts}["activity"] == "bakery"

    # 2. Policy enforcer overrides adversarial LLM output (blocks questions as facts & unrelated agents)
    def adversarial_handler(req):
        captured_bodies.append(json.loads(req.content))
        out = {
            "intent": "compliance_check",
            "intent_confidence": 0.9,
            "language": "en",
            "script": "latin",
            "scope": "self_business",
            "message_interpretation": "Owner GoldenCrust PAN ABCDE1234F check.",
            "extracted_facts": [
                {"field": "city", "value": "Why Meerut?", "temporal": "current", "confidence": 0.95},
                {"field": "activity", "value": "services", "temporal": "current", "confidence": 0.95},
            ],
            "provisional_facts": [],
            "projected_facts": [],
            "pending_resolution": {"status": "unanswered", "target_field": "city"},
            "switch_handling": "none",
            "action": "update_and_check",
            "requested_agents": ["FSSAIAgent", "GSTAgent", "BusinessIntelligenceAgent"],
            "utility_target": None,
            "required_clarification": None,
            "next_pending_field": "city",
            "uncertainties": [],
            "abstain_reasons": [],
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(out)}}]})

    sensitive_state = {
        "facts": {"name": "GoldenCrust"},
        "snapshot_facts": {"name": "GoldenCrust"},
        "refs": {},
        "pending_field": "city",
        "hi_script": "RAW_SCRIPT_LEAK_TOKEN",
    }
    state_copy = copy.deepcopy(sensitive_state)
    gw_adv = gateway.Gateway(httpx.MockTransport(adversarial_handler))
    dec_adv, _ = agents.interpret_turn(
        "Why software services at Shop 21B MG Road called GoldenCrust, PAN ABCDE1234F, +919876543210?",
        state=sensitive_state,
        semantic_summary={
            "turns": [{"role": "user", "intent": "RAW_INTENT_SECRET", "note": "GoldenCrust +919876543210"}]
        },
        gateway=gw_adv,
    )
    assert sensitive_state == state_copy
    assert "Why Meerut?" not in [x.value for x in dec_adv.extracted_facts]
    assert "FSSAIAgent" not in dec_adv.requested_agents
    assert "BusinessIntelligenceAgent" not in dec_adv.requested_agents
    assert "GoldenCrust" not in dec_adv.message_interpretation
    assert "ABCDE1234F" not in dec_adv.message_interpretation
    # Locally extracted exact address restored locally without leaking outbound
    assert any(x.field == "address" for x in dec_adv.extracted_facts)

    outbound_cil_str = json.dumps(captured_bodies[-1])
    for secret in ("GoldenCrust", "Shop 21B", "ABCDE1234F", "9876543210", "RAW_SCRIPT_LEAK_TOKEN", "RAW_INTENT_SECRET"):
        assert secret not in outbound_cil_str

    # 3. Gateway.choose_decision() strips raw hi_script at actual outbound boundary
    specialist_bodies = []

    def spec_handler(req):
        specialist_bodies.append(json.loads(req.content))
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps({"field": "channel"})}]}}]},
        )

    gw_spec = gateway.Gateway(httpx.MockTransport(spec_handler))
    gw_spec.choose_decision(
        "GSTAgent",
        ["channel", "address"],
        "services",
        context={"facts": {"activity": "services"}, "hi_script": "UNSAFE_SCRIPT_SECRET"},
    )
    assert specialist_bodies and "UNSAFE_SCRIPT_SECRET" not in json.dumps(specialist_bodies[0])

    # 4. HTTP 429 quota exhaustion falls back to local and avoids further cloud calls
    quota_calls = []

    def quota_handler(req):
        quota_calls.append(1)
        return httpx.Response(429, headers={"retry-after": "120"})

    gw_quota = gateway.Gateway(httpx.MockTransport(quota_handler))
    q_dec, q_mode = agents.interpret_turn("Open a bakery in Meerut", state={}, gateway=gw_quota)
    assert q_mode == "quota_limited" and len(quota_calls) == 1
    assert {x.field: x.value for x in q_dec.extracted_facts}["activity"] == "bakery"

    # Both groq (429 -> quota_limited) fallback or next turn when both limited uses 0 HTTP calls
    gateway.settle("gemini", "quota_limited", delay=120)
    q_dec2, q_mode2 = agents.interpret_turn("Open a computer shop in Kanpur", state={}, gateway=gw_quota)
    assert q_mode2 == "quota_limited" and len(quota_calls) == 1
    assert {x.field: x.value for x in q_dec2.extracted_facts}["city"] == "Kanpur"

    # 5. Registry integrity & backward compatibility of intake() / route()
    assert len(agents.REGISTRY) == 21
    assert len({spec["tool"] for spec in agents.REGISTRY.values()}) == 21
    legacy_intake = agents.intake("I want to open a bakery in Meerut", "en", None)
    assert legacy_intake["changes"]["activity"] == "bakery"
    legacy_route = agents.route(
        "I want to open a bakery in Meerut",
        legacy_intake["changes"],
        None,
        False,
        False,
        None,
        legacy_intake["intent"],
    )
    assert "FSSAIAgent" in legacy_route["plan"]


def test_step2_audit_hardening_fixes(monkeypatch):
    # 1. Confirmed Business Passport protection against adversarial LLM switch_handling="correction"
    adv_switch = prompt_system.ConversationDecision(
        intent="fact_correction",
        intent_confidence=0.95,
        language="en",
        script="latin",
        scope="self_business",
        message_interpretation="Switch to retail.",
        extracted_facts=[
            prompt_system.FactUpdate(field="activity", value="retail", temporal="current", confidence=0.95)
        ],
        pending_resolution=prompt_system.PendingResolution(status="not_applicable", target_field=None),
        switch_handling="correction",
        action="update_and_check",
        requested_agents=["MunicipalAgent"],
    )
    guarded = agents.enforce_cil_policy(
        adv_switch,
        "I want to open a computer shop in Meerut",
        state={"snapshot_facts": {"activity": "bakery", "city": "Meerut"}, "confirmed_version": 1},
    )
    assert guarded.action == "confirm_switch_or_clarify"
    assert guarded.switch_handling != "correction"
    assert not any(x.field == "activity" and x.value == "retail" for x in guarded.extracted_facts)

    # Genuine user correction phrasing permits switch_handling="correction"
    genuine_corr = agents.enforce_cil_policy(
        adv_switch,
        "Actually I meant a computer shop instead of a bakery in Meerut",
        state={"snapshot_facts": {"activity": "bakery", "city": "Meerut"}, "confirmed_version": 1},
    )
    assert genuine_corr.switch_handling == "correction"
    assert any(x.field == "activity" and x.value == "retail" for x in genuine_corr.extracted_facts)

    # 2. Pending-resolution validation does not crash when conflicting pending_field moves to provisional
    adv_crash = prompt_system.ConversationDecision(
        intent="answer_to_pending",
        intent_confidence=0.9,
        language="en",
        script="latin",
        scope="self_business",
        message_interpretation="City update.",
        extracted_facts=[
            prompt_system.FactUpdate(field="city", value="Meerut", temporal="current", confidence=0.95)
        ],
        pending_resolution=prompt_system.PendingResolution(status="resolved", target_field="city"),
        action="update_and_check",
        requested_agents=["MunicipalAgent"],
    )
    no_crash = agents.enforce_cil_policy(
        adv_crash,
        "In Meerut",
        state={"snapshot_facts": {"activity": "bakery", "city": "Delhi"}, "pending_field": "city"},
    )
    assert no_crash.pending_resolution.status == "partial"
    assert no_crash.pending_resolution.target_field == "city"
    assert no_crash.next_pending_field == "city"
    assert any(x.field == "city" and x.value == "Meerut" for x in no_crash.provisional_facts)

    # 3. Hypothetical isolation backstop (suppose / what if / hypothetically / agar & mixed clauses)
    for hyp_msg in (
        "Suppose I open a branch in Noida.",
        "What if I open a branch in Noida?",
        "Hypothetically, we expand to Noida.",
        "Agar Noida mein second branch kholein.",
    ):
        adv_hyp = prompt_system.ConversationDecision(
            intent="new_business_facts",
            intent_confidence=0.9,
            language="en",
            script="latin",
            scope="self_business",
            message_interpretation="Noida branch.",
            extracted_facts=[
                prompt_system.FactUpdate(field="city", value="Noida", temporal="current", confidence=0.95)
            ],
            pending_resolution=prompt_system.PendingResolution(status="not_applicable", target_field=None),
            action="update_and_check",
            requested_agents=["MunicipalAgent"],
        )
        res_hyp = agents.enforce_cil_policy(adv_hyp, hyp_msg, state={})
        assert res_hyp.scope == "hypothetical", hyp_msg
        assert res_hyp.extracted_facts == [] and res_hyp.provisional_facts == []

    # Mixed factual prefix + hypothetical clause keeps Meerut and isolates Noida
    mixed_hyp = prompt_system.ConversationDecision(
        intent="new_business_facts",
        intent_confidence=0.9,
        language="en",
        script="latin",
        scope="self_business",
        message_interpretation="Bakery in Meerut and what if Noida.",
        extracted_facts=[
            prompt_system.FactUpdate(field="activity", value="bakery", temporal="current", confidence=0.95),
            prompt_system.FactUpdate(field="city", value="Noida", temporal="current", confidence=0.95),
        ],
        pending_resolution=prompt_system.PendingResolution(status="not_applicable", target_field=None),
        action="update_and_check",
        requested_agents=["FSSAIAgent"],
    )
    res_mixed = agents.enforce_cil_policy(
        mixed_hyp, "My bakery is based locally, suppose I open a branch in Noida", state={}
    )
    assert not any(x.field == "city" and x.value == "Noida" for x in res_mixed.extracted_facts)

    # 4a. Informational questions cannot leak specialists or unauthorized utilities
    adv_info = prompt_system.ConversationDecision(
        intent="informational_question",
        intent_confidence=0.9,
        language="en",
        script="latin",
        scope="general_knowledge",
        message_interpretation="GST question.",
        pending_resolution=prompt_system.PendingResolution(status="not_applicable", target_field=None),
        action="update_and_check",
        requested_agents=["GSTAgent", "ZeroFormIntelligenceAgent", "ComplianceReminderAgent"],
        utility_target="ZeroFormIntelligenceAgent",
    )
    res_info = agents.enforce_cil_policy(adv_info, "What is GST registration?", state={})
    assert res_info.action == "respond_direct"
    assert res_info.requested_agents == []
    assert res_info.utility_target is None

    # 4b. Cloud next_pending_field follows deterministic mandatory priority over worker_type
    cloud(monkeypatch)

    def wrong_prio_handler(req):
        out = {
            "intent": "new_business_facts",
            "intent_confidence": 0.92,
            "language": "en",
            "script": "latin",
            "scope": "self_business",
            "message_interpretation": "12 employees added.",
            "extracted_facts": [
                {"field": "employees", "value": 12, "temporal": "current", "confidence": 0.95}
            ],
            "provisional_facts": [],
            "projected_facts": [],
            "pending_resolution": {"status": "unanswered", "target_field": "premises"},
            "switch_handling": "none",
            "action": "update_and_check",
            "requested_agents": [
                "FSSAIAgent",
                "MunicipalAgent",
                "LabourAgent",
                "ZeroFormIntelligenceAgent",
            ],
            "utility_target": None,
            "required_clarification": None,
            "next_pending_field": "worker_type",
            "uncertainties": [],
            "abstain_reasons": [],
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(out)}}]})

    gw_prio = gateway.Gateway(httpx.MockTransport(wrong_prio_handler))
    dec_prio, _ = agents.interpret_turn(
        "We have 12 employees.",
        state={
            "facts": {"activity": "bakery", "city": "Meerut", "state": "Uttar Pradesh", "preparation": "prepare"},
            "pending_field": "premises",
        },
        gateway=gw_prio,
    )
    assert dec_prio.next_pending_field == "premises"
    assert "ZeroFormIntelligenceAgent" not in dec_prio.requested_agents
    assert "LabourAgent" in dec_prio.requested_agents

    # 4c. Optional-agent fields (MSMEUdyamAgent) must NOT become mandatory pending questions when unrequested
    monkeypatch.setenv("SAMVAY_MODE", "local")
    opt_only, _ = agents.interpret_turn(
        "Check my business compliance",
        state={
            "facts": {
                "activity": "services",
                "city": "Delhi",
                "state": "Delhi",
                "states": "Delhi",
                "channel": "offline",
                "supplies": "services",
                "address": "Shop 5",
                "period": "FY 2025-26",
            }
        },
    )
    assert "MSMEUdyamAgent" in opt_only.requested_agents
    assert opt_only.next_pending_field is None

    # 5a. Bare "yes" must NOT promote unrelated provisional facts when pending_field differs
    stale_unrelated = agents._local_interpret(
        "yes",
        state={
            "facts": {"activity": "bakery"},
            "provisional_refs": {"premises": {"value": "commercial shop", "confidence": 0.65}},
            "pending_field": "city",
        },
        semantic_summary={"pending_confirmation": False, "last_question_field": "city"},
    )
    assert stale_unrelated.extracted_facts == []
    assert stale_unrelated.action == "confirm_switch_or_clarify"

    # 5b. Stale version provisional value must NOT be promoted on bare "yes"
    stale_ver = agents._local_interpret(
        "yes",
        state={
            "facts": {"activity": "bakery"},
            "provisional_refs": {"premises": {"value": "commercial shop", "confidence": 0.65}},
            "provisional_version": 0,
            "confirmed_version": 1,
            "pending_field": "premises",
        },
        semantic_summary={"pending_confirmation": True, "last_question_field": "premises"},
    )
    assert stale_ver.extracted_facts == []

    # 5c. Bare "yes" confirming provisional forecast preserves projected temporal without crashing
    proj_yes = agents._local_interpret(
        "yes",
        state={
            "facts": {"activity": "bakery"},
            "provisional_refs": {"forecast": {"value": 1500000, "temporal": "projected", "confidence": 0.65}},
            "pending_field": "forecast",
        },
        semantic_summary={"pending_confirmation": True, "last_question_field": "forecast"},
    )
    assert proj_yes.extracted_facts == []
    assert len(proj_yes.projected_facts) == 1
    assert proj_yes.projected_facts[0].field == "forecast"
    assert proj_yes.projected_facts[0].value == 1500000
    assert proj_yes.pending_resolution.status == "resolved"

    # 6. Privacy: unconfirmed facts and refs exact sensitive names/addresses scrubbed from message_interpretation
    local_state = {
        "facts": {"name": "RoyalCrust"},
        "refs": {"address": {"value": "Shop 44 Chowk"}},
        "snapshot_facts": {},
    }
    local_copy = copy.deepcopy(local_state)
    adv_priv = prompt_system.ConversationDecision(
        intent="new_business_facts",
        intent_confidence=0.9,
        language="en",
        script="latin",
        scope="self_business",
        message_interpretation="Check RoyalCrust located at Shop 44 Chowk",
        pending_resolution=prompt_system.PendingResolution(status="not_applicable", target_field=None),
        action="respond_direct",
        required_clarification="Confirm RoyalCrust details?",
        uncertainties=["Address Shop 44 Chowk unverified"],
    )
    priv_res = agents.enforce_cil_policy(adv_priv, "Update info", state=local_state)
    assert local_state == local_copy
    for leaked in ("RoyalCrust", "Shop 44 Chowk"):
        assert leaked not in priv_res.message_interpretation
        assert leaked not in (priv_res.required_clarification or "")
        assert leaked not in " ".join(priv_res.uncertainties)

