import copy
import json

import pytest
from pydantic import ValidationError

from app import agents, prompt_system


def test_cil_pydantic_models_strict_validation():
    # Valid accepted + projected decision
    dec = prompt_system.ConversationDecision(
        intent="answer_to_pending",
        intent_confidence=0.94,
        language="en",
        script="latin",
        scope="self_business",
        message_interpretation="In-house bakery preparation confirmed with projected revenue.",
        extracted_facts=[
            prompt_system.FactUpdate(
                field="preparation",
                value="prepare",
                temporal="current",
                confidence=0.94,
            ),
            prompt_system.FactUpdate(
                field="employees",
                value="12",
                temporal="current",
                confidence=0.95,
            ),
        ],
        projected_facts=[
            prompt_system.FactUpdate(
                field="forecast",
                value=1500000,
                temporal="projected",
                confidence=0.9,
            ),
            prompt_system.FactUpdate(
                field="forecast_period",
                value="next year",
                temporal="projected",
                confidence=0.85,
            ),
        ],
        pending_resolution=prompt_system.PendingResolution(
            status="resolved",
            target_field="preparation",
        ),
        switch_handling="none",
        action="update_and_check",
        requested_agents=["FSSAIAgent", "MunicipalAgent"],
        next_pending_field="premises",
    )
    assert dec.extracted_facts[1].value == 12
    assert dec.projected_facts[0].field == "forecast"

    # Extra keys forbidden on all three models
    with pytest.raises(ValidationError):
        prompt_system.FactUpdate(
            field="city", value="Meerut", confidence=0.9, extra_key="nope"
        )
    with pytest.raises(ValidationError):
        prompt_system.PendingResolution(
            status="unanswered", target_field="city", bogus=True
        )
    with pytest.raises(ValidationError):
        prompt_system.ConversationDecision(
            **dec.model_dump(), unknown_field="forbidden"
        )

    # Numeric, boolean, unknown field, and confidence bounds checks
    with pytest.raises(ValidationError):
        prompt_system.FactUpdate(field="unknown_field", value="x", confidence=0.9)
    with pytest.raises(ValidationError):
        prompt_system.FactUpdate(field="employees", value=True, confidence=0.9)
    with pytest.raises(ValidationError):
        prompt_system.FactUpdate(field="employees", value="12.5", confidence=0.9)
    with pytest.raises(ValidationError):
        prompt_system.FactUpdate(field="city", value="Meerut", confidence=1.2)

    # PendingResolution target consistency
    with pytest.raises(ValidationError):
        prompt_system.PendingResolution(status="not_applicable", target_field="city")
    with pytest.raises(ValidationError):
        prompt_system.PendingResolution(status="resolved", target_field=None)


def test_canonical_projected_facts_and_provisional_contracts():
    base = {
        "intent": "new_business_facts",
        "intent_confidence": 0.9,
        "language": "en",
        "script": "latin",
        "scope": "self_business",
        "message_interpretation": "Testing temporal and provisional constraints.",
        "pending_resolution": {"status": "not_applicable", "target_field": None},
        "action": "update_and_check",
    }

    # Projected values CANNOT use actual turnover, income, or period
    for bad_field in ("turnover", "income", "period"):
        with pytest.raises(ValidationError):
            prompt_system.ConversationDecision(
                **base,
                projected_facts=[
                    {
                        "field": bad_field,
                        "value": 1500000 if bad_field != "period" else "next year",
                        "temporal": "projected",
                        "confidence": 0.9,
                    }
                ],
            )
        with pytest.raises(ValidationError):
            prompt_system.ConversationDecision(
                **base,
                provisional_facts=[
                    {
                        "field": bad_field,
                        "value": 1500000 if bad_field != "period" else "next year",
                        "temporal": "projected",
                        "confidence": 0.65,
                    }
                ],
            )

    # forecast/forecast_period CANNOT be placed in extracted_facts as current facts
    with pytest.raises(ValidationError):
        prompt_system.ConversationDecision(
            **base,
            extracted_facts=[
                {
                    "field": "forecast",
                    "value": 1500000,
                    "temporal": "current",
                    "confidence": 0.9,
                }
            ],
        )

    # Non-self scope cannot emit accepted extracted_facts
    with pytest.raises(ValidationError):
        prompt_system.ConversationDecision(
            **{**base, "scope": "third_party"},
            extracted_facts=[
                {
                    "field": "city",
                    "value": "Noida",
                    "temporal": "current",
                    "confidence": 0.95,
                }
            ],
        )

    # Medium-confidence provisional facts must stay 0.50 <= c < 0.80 and cannot resolve pending
    with pytest.raises(ValidationError):
        prompt_system.ConversationDecision(
            **base,
            extracted_facts=[
                {
                    "field": "city",
                    "value": "Meerut",
                    "temporal": "current",
                    "confidence": 0.7,
                }
            ],
        )
    with pytest.raises(ValidationError):
        prompt_system.ConversationDecision(
            **base,
            provisional_facts=[
                {
                    "field": "premises",
                    "value": "commercial shop",
                    "temporal": "current",
                    "confidence": 0.45,
                }
            ],
        )
    with pytest.raises(ValidationError):
        prompt_system.ConversationDecision(
            **{
                **base,
                "pending_resolution": {"status": "resolved", "target_field": "premises"},
            },
            provisional_facts=[
                {
                    "field": "premises",
                    "value": "commercial shop",
                    "temporal": "current",
                    "confidence": 0.65,
                }
            ],
        )

    # Valid provisional decision stays separate from accepted facts and keeps pending open
    prov_dec = prompt_system.ConversationDecision(
        **{
            **base,
            "pending_resolution": {"status": "partial", "target_field": "premises"},
            "action": "confirm_switch_or_clarify",
            "required_clarification": "Confirm whether you operate from a commercial shop or home.",
            "next_pending_field": "premises",
        },
        provisional_facts=[
            {
                "field": "premises",
                "value": "commercial shop",
                "temporal": "current",
                "confidence": 0.68,
            }
        ],
    )
    assert prov_dec.extracted_facts == []
    assert prov_dec.provisional_facts[0].field == "premises"
    assert prov_dec.pending_resolution.status == "partial"


def test_compile_cil_prompt_and_outbound_privacy_contract():
    lib = prompt_system.load_prompt_library()
    assert lib.cil is not None
    assert set(lib.agents) == set(agents.REGISTRY)

    local_state = {
        "facts": {
            "activity": "bakery",
            "city": "Meerut",
            "state": "Uttar Pradesh",
            "name": "GoldenCrust",
            "address": "12/4 MG Road",
            "turnover": 2400000,
        },
        "snapshot_facts": {
            "activity": "bakery",
            "city": "Meerut",
            "name": "GoldenCrust",
        },
        "refs": {"address": {"value": "12/4 MG Road"}},
        "provisional_refs": {"premises": {"value": "commercial shop"}},
        "confirmed_version": 1,
        "pending_field": "preparation",
        "skipped_fields": ["turnover"],
        "open_checks": ["FSSAIAgent", "MunicipalAgent"],
        "lang": "en",
        "docs_count": 1,
        "evidence_kinds": ["rent"],
    }
    raw_summary = {
        "active_activity": "bakery",
        "location_scope": "non_delhi",
        "last_question_field": "preparation",
        "last_topics": ["GSTAgent", "FSSAIAgent", "InvalidAgent"],
        "pending_confirmation": False,
        "turns": [
            {
                "role": "user",
                "intent": "new_business_facts",
                "fields": ["activity", "city", "not_a_field"],
                "topics": ["FSSAIAgent"],
                "note": "GoldenCrust at Shop 21B, 12/4 MG Road, PAN ABCDE1234F, email owner@goldencrust.in, +91 9876543210, Aadhaar 1234 5678 9012, PIN 250001, ref 9988776655.",
            }
        ],
    }
    local_state_before = copy.deepcopy(local_state)
    raw_summary_before = copy.deepcopy(raw_summary)

    raw_msg = (
        "My name is Rajesh Sharma for M/s GoldenCrust (Delight naam ki bakery), "
        "GSTIN 09ABCDE1234F1Z5, PAN ABCDE1234F, Aadhaar 1234 5678 9012, "
        "phone 98765 43210, email owner@goldencrust.in, address Shop 21B, "
        "12/4 MG Road, Meerut 250001, account 998877665544 — we bake cakes, cookies and bread for 12 employees."
    )

    compiled = prompt_system.compile_cil_prompt(
        raw_msg,
        state=local_state,
        semantic_summary=raw_summary,
    )

    # Local dicts and exact locally retained values remain untouched
    assert local_state == local_state_before
    assert raw_summary == raw_summary_before
    assert local_state["facts"]["name"] == "GoldenCrust"
    assert local_state["facts"]["address"] == "12/4 MG Road"
    assert local_state["facts"]["turnover"] == 2400000

    serialized = json.dumps(compiled)
    for secret in (
        "GoldenCrust",
        "Rajesh Sharma",
        "Delight",
        "09ABCDE1234F1Z5",
        "ABCDE1234F",
        "1234 5678 9012",
        "9876543210",
        "98765 43210",
        "owner@goldencrust.in",
        "Shop 21B",
        "12/4 MG Road",
        "250001",
        "998877665544",
        "9988776655",
        "2400000",
        "InvalidAgent",
        "not_a_field",
    ):
        assert secret not in serialized

    # Safe operational & domain signals remain preserved
    assert "bake cakes, cookies and bread" in compiled["message"]
    assert "12 employees" in compiled["message"]
    assert compiled["state"]["activity"] == "bakery"
    assert compiled["state"]["location_scope"] == "non_delhi"
    assert compiled["state"]["provisional_fields"] == ["premises"]
    assert compiled["semantic_summary"]["last_topics"] == ["GSTAgent", "FSSAIAgent"]
    assert "propose" in " ".join(compiled["boundaries"]).lower()


def test_sanitizer_hardening_false_positives_and_negatives():
    # 1. Lowercase prose after called/named must not be over-redacted
    low_prose = prompt_system.sanitize_public_text(
        "A bakery called sweet treats in Meerut, named after family traditions"
    )
    assert low_prose == "A bakery called sweet treats in Meerut, named after family traditions"

    # Title-case named entities are redacted
    named = prompt_system.sanitize_public_text(
        "My name is Rajesh Sharma for M/s GoldenCrust called Delight Foods"
    )
    assert "Rajesh Sharma" not in named
    assert "GoldenCrust" not in named
    assert "Delight Foods" not in named

    # 2. Six-digit financial figures stay intact without PIN context; PINs are redacted
    fin = prompt_system.sanitize_public_text("My turnover was 500000 and budget is 250000 INR")
    assert "500000" in fin and "250000" in fin
    pin = prompt_system.sanitize_public_text("Deliver to Meerut 250001 with PIN 110001")
    assert "250001" not in pin and "110001" not in pin
    assert "[redacted-pin]" in pin

    # 3. Partial premises match cannot leak remainder of stored business name
    part = prompt_system.sanitize_outbound_text(
        "Shop 21 BakeHouse in Meerut", ("Shop 21 BakeHouse",)
    )
    assert "BakeHouse" not in part and "Shop 21" not in part

    # 4. Short business names require boundaries and do not corrupt unrelated words
    bounded = prompt_system.sanitize_outbound_text(
        "We run Tea house and Teaching classes in Rajasthan", ("Tea", "Raj")
    )
    assert "[redacted] house" in bounded
    assert "Teaching" in bounded and "Rajasthan" in bounded

    # 5. Phone numbers with leading 0 + separator and unspaced +91 are redacted as phone
    ph1 = prompt_system.sanitize_public_text("Call 098765-43210 for details")
    assert "098765-43210" not in ph1 and "[redacted-phone]" in ph1
    ph2 = prompt_system.sanitize_public_text("WhatsApp +919876543210 now")
    assert "9876543210" not in ph2 and ph2 == "WhatsApp [redacted-phone] now"


def test_contracts_defensive_inputs_and_21_agent_compatibility():
    base = {
        "intent": "new_business_facts",
        "intent_confidence": 0.9,
        "language": "en",
        "script": "latin",
        "scope": "self_business",
        "message_interpretation": "Validation boundary test.",
        "pending_resolution": {"status": "not_applicable", "target_field": None},
        "action": "update_and_check",
    }

    # 6. Reject projected and provisional facts outside self_business
    for bad_scope in ("third_party", "general_knowledge", "hypothetical", "non_business"):
        with pytest.raises(ValidationError):
            prompt_system.ConversationDecision(
                **{**base, "scope": bad_scope},
                projected_facts=[
                    {"field": "forecast", "value": 1500000, "temporal": "projected", "confidence": 0.9}
                ],
            )
        with pytest.raises(ValidationError):
            prompt_system.ConversationDecision(
                **{**base, "scope": bad_scope},
                provisional_facts=[
                    {"field": "city", "value": "Noida", "temporal": "current", "confidence": 0.65}
                ],
            )

    # 7. Enforce temporal="projected" in provisional_facts allows only forecast / forecast_period
    with pytest.raises(ValidationError):
        prompt_system.ConversationDecision(
            **base,
            provisional_facts=[
                {"field": "activity", "value": "bakery", "temporal": "projected", "confidence": 0.65}
            ],
        )
    ok_proj_prov = prompt_system.ConversationDecision(
        **base,
        provisional_facts=[
            {"field": "forecast", "value": 1500000, "temporal": "projected", "confidence": 0.65}
        ],
    )
    assert ok_proj_prov.provisional_facts[0].field == "forecast"

    # 8. Resolved pending_resolution requires supporting accepted fact or confirmed_fields context
    unsupported = {
        **base,
        "intent": "answer_to_pending",
        "pending_resolution": {"status": "resolved", "target_field": "preparation"},
    }
    with pytest.raises(ValidationError):
        prompt_system.ConversationDecision(**unsupported)

    # Supported via already-confirmed state context
    ok_confirmed = prompt_system.ConversationDecision.model_validate(
        unsupported, context={"confirmed_fields": ["preparation"]}
    )
    assert ok_confirmed.pending_resolution.status == "resolved"

    # 9 & 10. Malformed state/summary inputs never raise and strip unvalidated hi_script & turn intent
    malformed_cases = [
        ("hello", "not_a_dict", "also_not_a_dict"),
        (
            "Check bakery in Meerut",
            {
                "facts": "bad",
                "snapshot_facts": 123,
                "refs": ["x"],
                "provisional_refs": None,
                "pending_field": ["city"],
                "confirmed_version": "abc",
                "docs_count": True,
                "evidence_kinds": "rent",
                "hi_script": "RAW_PII_ABCDE1234F",
            },
            {
                "turns": [
                    "not_a_dict",
                    {
                        "role": "user",
                        "intent": "PAN_ABCDE1234F",
                        "topics": 123,
                        "fields": "city",
                        "asked_field": ["city"],
                        "note": "Owner PAN ABCDE1234F",
                    },
                ]
            },
        ),
        ("hello", {}, {"turns": 123, "last_question_field": ["bad"]}),
    ]
    for msg, st, sm in malformed_cases:
        out = prompt_system.compile_cil_prompt(msg, st, sm)
        assert out["state"]["hi_script"] in (None, "latin", "roman", "deva")
        assert out["state"]["confirmed_version"] == 0
        for turn in out["semantic_summary"]["turns"]:
            assert turn["intent"] in prompt_system.SAFE_TURN_INTENTS
            assert "ABCDE1234F" not in turn["note"]

    # Preserve backward compatibility across all 21 registered agents
    lib = prompt_system.load_prompt_library()
    assert len(lib.agents) == 21 and set(lib.agents) == set(agents.REGISTRY)
    for aid in agents.REGISTRY:
        compiled_agent = prompt_system.compile_agent_prompt(
            aid, ["city"], "bakery", context={"facts": {"activity": "bakery", "city": "Meerut"}}
        )
        assert compiled_agent["agent"] == aid

