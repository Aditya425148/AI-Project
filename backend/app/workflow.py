import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

<<<<<<< HEAD
from .agents import (
    REGISTRY,
    UTILITY_FOCUSED,
    AgentResult,
    TurnContext,
    _cil_explicit_topics,
    acquire_agent,
    analyze_intent,
    audit,
    eligibility,
    execute,
    extract,
    form,
    interpret_turn,
    release_agent,
)
=======
from .agents import REGISTRY, AgentResult, TurnContext, audit, eligibility, execute, extract, form
from .advisor import BUSINESS_TOPICS, advice, continuation, intent, portal_reason
>>>>>>> origin/Ai-ka-aloo-paratha
from .gateway import Gateway, limit
from .portal_guides import attach_guides, business_example, asks_for_documents, document_list
from .media import files, verify
<<<<<<< HEAD
from .prompt_system import (
    SENSITIVE_LOCAL_KEYS,
    sanitize_outbound_text,
    sanitize_public_text,
    sanitize_semantic_summary,
)
from .rules import (
    FIELDS,
    SOURCES,
    departments,
    graph,
    retrieve,
    screen,
    search,
    validate,
)
from .store import db, event, now, one, records, save, seal, snapshot, uid, unseal
=======
from .orchestration import MasterAgentState, business_context, create_plan, ready_batches, requested_portals
from .rules import SOURCES, departments, graph, retrieve, screen, search
from .store import db, event, now, one, records, save, seal, snapshot, unseal
>>>>>>> origin/Ai-ka-aloo-paratha


def pack(d, b, edits=None):
    snap = snapshot(d, b)
    f = snap["facts"]
    evidence = verify(f, [doc for doc in files(d, b) if doc["scope"] == "premises"])
    existing = records(d, b, "draft")
    overrides = (
        edits
        if edits is not None
        else (
            existing[0]["edits"]
            if existing and existing[0]["version"] == snap["version"]
            else {}
        )
    )
    draft = form(snap, evidence, overrides)
    draft["revision"] = (
        existing[0].get("revision", 0)
        if existing and existing[0]["version"] == snap["version"]
        else 0
    )
    checks = [screen(a, f) for a in departments(f)]
    attach_guides(checks, f, f.get("activity", "business"), False)
    result = {
        "label": "MOCK READINESS â€¢ NOT FILED",
        "snapshot": snap,
        "plan": eligibility(checks),
        "draft": draft,
        "evidence": evidence,
        "audit": audit(snap, checks, evidence, draft),
        "dependencies": graph(f),
        "scenarios": records(d, b, "scenario"),
    }
    return result


def invalidate(d, b, changes):
    data = pack(d, b)
    save(
        d,
        b,
        "evaluation",
        {
            "version": data["snapshot"]["version"],
            "affected": graph(changes),
            "audit": data["audit"],
            "rules": [x["rule"] for x in data["plan"]["items"]],
        },
    )
    return data


def run(r):
    try:
        process(r)
    except InterruptedError:
        return
    except Exception:  # noqa: BLE001 - terminal boundary for background jobs, redact all failure details
        with db(True) as d:
            if d.execute(
                "update runs set status='failed' where id=? and status in ('queued','running')",
                (r,),
            ).rowcount:
                event(d, r, "failed", {"code": "processing_failed"})


def branch_details(text, info, last):
    """Keep proposed site details out of the current business profile."""
    branch = dict(last.get("branch", {}))
    marker = re.search(r"\b(?:branch|outlet)\b", text, re.I)
    pending = last.get("pending") or ""
    if not marker and not pending.startswith("branch_") and not (
        last.get("expansion") == "premises" and not branch
    ):
        return branch, False
    prefix = extract(text[:marker.start()]) if marker else {}
    suffix = extract(text[marker.end():]) if marker else info["refs"]
    city = suffix.get("city", {}).get("value")
    if marker and not city and "city" in prefix and re.search(
        r"\b(?:in|at|mein|me)\s*(?:another|second|new|ek aur|doosri)?\s*$", text[:marker.start()], re.I
    ):
        city = prefix["city"]["value"]
        prefix = extract(text[:prefix["city"]["start"]])
    if not city and marker:
        named = re.match(r"\s+(?:in|at)\s+([a-z]+(?: [a-z]+){0,2})[.! ]*$", text[marker.end():], re.I)
        if named:
            city = named[1]
    if not city and pending == "branch_city" and re.fullmatch(r"[a-zA-Z]{3,30}", text.strip()):
        if text.strip().lower() not in {"yes", "no", "unknown", "skip", "haan", "nahi"}:
            city = text.strip()
    if city and not marker and pending == "branch_preparation" and re.search(r"\bfrom\b", text, re.I):
        # A supply origin is not a correction to the destination.
        city = branch.get("city")
    if city:
        branch["city"] = city.title()
        for key in ("city", "state", "address", "authority"):
            if key in prefix:
                info["refs"][key] = prefix[key]
                info["changes"][key] = prefix[key]["value"]
            else:
                info["refs"].pop(key, None)
                info["changes"].pop(key, None)
    if re.search(r"\b(?:close|closing|relocate|shifting|move instead)\b", text, re.I):
        branch["keep"] = False
    elif re.search(r"\b(?:one more|another|second|additional|2nd|ek aur|dusri|doosri|keep|both)\b", text, re.I):
        branch["keep"] = True
    elif pending == "branch_keep" and re.fullmatch(r"(?:yes|no|haan|nahi)[.! ]*", text, re.I):
        branch["keep"] = text.lower().startswith(("yes", "haan"))
    if marker or pending == "branch_preparation":
        operations = text[marker.end():] if marker else text
        if re.search(r"\b(?:sell only|only sell|sales only|(?:supplied|delivered|shipped|brought|products|goods|cakes) from|supplied by|resell|no baking|sirf sales)\b", operations, re.I):
            branch["mode"] = "sales"
        elif re.search(r"\b(?:bake|baking|on[- ]site|khud)\b", operations, re.I):
            branch["mode"] = "baking"
        if "mode" in branch and "preparation" not in prefix:
            info["refs"].pop("preparation", None)
            info["changes"].pop("preparation", None)
    return branch, bool(marker or city or pending.startswith("branch_"))


def process(r):
    with db(True) as d:
        if not d.execute(
            "update runs set status='running' where id=? and status='queued'", (r,)
        ).rowcount:
            return
        row = one(d, "select * from runs where id=?", r)
        b, c = row["b"], row["c"]
        u = one(d, "select owner from businesses where id=?", b)["owner"]
        item = unseal(row["input"])
        text = item["text"]
        ids = item["attachments"]
        last = unseal(
            one(d, "select checkpoint from conversations where id=?", c)["checkpoint"]
        )
        snap = snapshot(d, b)
        docs = [
            x for x in files(d, b, ids) if x["scope"] == "premises" or x["id"] in ids
        ]
        event(d, r, "running", {"stage": "Checking saved documents"})
    deadline = time.monotonic() + 45
    stale = last.get("version") is not None and last.get("version") != snap["version"]
    with Gateway() as gateway:
        return _process_with_gateway(
            r, row, b, c, u, item, text, ids, last, snap, docs, deadline, stale, gateway
        )


def _process_with_gateway(
    r, row, b, c, u, item, text, ids, last, snap, docs, deadline, stale, gateway
):
    context = TurnContext(
        trace_id=r,
        user_id=u,
        business_id=b,
        conversation_id=c,
        client_message_id=row["client"],
        source=item["source"],
        reply_language=last.get("lang", item["locale"]),
        snapshot_id=snap["version"],
        task_checkpoint=last,
        consent_scope=[x["id"] for x in docs if x["scope"] == "premises"],
        mode="local",
        budget_remaining=gateway.remaining,
    )
    document_question = not ids and asks_for_documents(text)
    topic = intent(text) if not ids else None
    ctx = {
        "text": text,
        "prior": context.reply_language,
<<<<<<< HEAD
        "pending": None if stale else last.get("pending"),
        "has_prior_checks": bool(
            last.get("checks") or last.get("pending") or last.get("pending_tasks")
=======
        "pending": "twin_capacity" if last.get("awaiting_capacity") else (
            None if document_question or topic in ("why", "how", "plan") else last.get("pending")
>>>>>>> origin/Ai-ka-aloo-paratha
        ),
        "snapshot": snap,
        "docs": docs,
        "evidence": verify(snap["facts"], docs),
        "focus": item.get("agent"),
        "thinking": item["think"],
        "attached": bool(ids),
        "edits": {},
        "draft": None,
    }
    activity = []
<<<<<<< HEAD
    task_results = {}
    specialist_decisions = {}
    failed_agents = []
    emit_lock = threading.Lock()
    pending_events = []
    agents = []
=======
    execution_results = {}
    execution_errors = {}
    execution_plan = None
>>>>>>> origin/Ai-ka-aloo-paratha

    def emit(result, buffered=False):
        payload = result.model_dump(
            exclude={"findings", "proposed_changes", "conflicts"}
        )
        entry = {
            "agent": result.agent_id,
            "mode": result.execution_mode,
            "status": result.task_status,
            "priority": next(iter(result.next_actions), None),
        }
        if buffered:
            with emit_lock:
                task_results[result.agent_id] = result
                pending_events.append((payload, entry))
            return
        with db(True) as d:
            if one(d, "select status from runs where id=?", r)["status"] != "running":
                raise InterruptedError()
            event(d, r, "agent", payload)
        task_results[result.agent_id] = result
        activity.append(entry)

<<<<<<< HEAD
    def flush_events(d=None):
        if not pending_events:
            return
        batch = list(pending_events)
        pending_events.clear()
        if d is None:
            with db(True) as conn:
                if (
                    one(conn, "select status from runs where id=?", r)["status"]
                    != "running"
                ):
                    raise InterruptedError()
                for payload, entry in batch:
                    event(conn, r, "agent", payload)
                    activity.append(entry)
            return
        for payload, entry in batch:
            event(d, r, "agent", payload)
            activity.append(entry)

    def prompt_ctx(local_ctx, base_facts=None):
        snap_facts = (local_ctx.get("snapshot") or {}).get("facts") or {}
        snap_ver = (local_ctx.get("snapshot") or {}).get("version") or 0
        docs_list = local_ctx.get("docs") or []
        ev = local_ctx.get("evidence") or {}
        return {
            "facts": base_facts
            if base_facts is not None
            else (local_ctx.get("facts") or local_ctx.get("f") or {}),
            "subtype": (local_ctx.get("intent") or {}).get("subtype"),
            "goal": (local_ctx.get("intent") or {}).get("goal"),
            "confirmed_version": snap_ver,
            "confirmed_fields": list(snap_facts.keys()),
            "skipped_fields": local_ctx.get("skipped_fields") or [],
            "corrected_fields": local_ctx.get("corrected_fields") or [],
            "is_followup": bool(local_ctx.get("is_followup")),
            "open_checks": local_ctx.get("open_checks") or [],
            "explicit_topics": (local_ctx.get("intent") or {}).get("topics") or [],
            "changes": local_ctx.get("changes") or {},
            "scenario": local_ctx.get("scenario") or {},
            "conflicts": [
                x.get("field")
                for x in ev.get("conflicts", [])
                if x.get("field")
            ],
            "docs_count": len(docs_list),
            "unreadable_docs": any(x.get("unreadable") for x in docs_list),
            "evidence_kinds": [d.get("kind") for d in docs_list if d.get("kind")],
            "authorized_premises_reused": bool(ev.get("reused")),
            "lang": "hi" if local_ctx.get("hi") else "en",
            "hi_script": "deva"
            if local_ctx.get("deva")
            else ("roman" if local_ctx.get("hi") else None),
            "uncertain": bool((local_ctx.get("intent") or {}).get("uncertain")),
        }

    def call(name, ctx_override=None, buffered=False):
        local_ctx = ctx if ctx_override is None else (ctx | ctx_override)
        critical = name in ("BusinessIntelligenceAgent", "MasterMediatorAgent")
        res = None
        for attempt in range(2):
            ok, agent_status = acquire_agent(name, deadline)
            if not ok:
                if critical:
                    raise ValueError(name)
                res = AgentResult(
                    agent_id=name,
                    task_id=uid(),
                    task_status="failed",
                    retryable=(agent_status == "busy"),
                )
                break
            failed_run = False
            err_name = None
            try:
                res = execute(name, local_ctx, deadline)
                if res.task_status == "failed":
                    failed_run = True
                    err_name = "failed"
            except Exception as exc:
                if critical:
                    release_agent(name, failed=True, error=type(exc).__name__)
                    raise
                failed_run = True
                err_name = type(exc).__name__
                res = AgentResult(
                    agent_id=name,
                    task_id=uid(),
                    task_status="failed",
                    retryable=True,
                )
            finally:
                release_agent(name, failed=failed_run, error=err_name)
            if (
                res.task_status == "failed"
                and res.retryable
                and not critical
                and attempt == 0
                and time.monotonic() + 0.5 < deadline
            ):
                continue
            break
        if res.task_status == "failed":
            if critical:
                raise ValueError(name)
            res.execution_mode = "local"
            emit(res, buffered=buffered)
            return None
=======
    def call(name):
        res = execute(name, ctx, deadline)
        task = next(
            (x for x in execution_plan.tasks if x.agent_id == name), None
        ) if execution_plan else None
        if task:
            res.purpose = task.purpose
            res.dependencies = [
                next((x.agent_id for x in execution_plan.tasks if x.task_id == dep), dep)
                for dep in task.dependencies
            ]
            res.required_inputs = list(task.required_inputs)
        if res.task_status == "failed":
            res.error = "agent_execution_failed"
            execution_errors[name] = {
                "agent_id": name,
                "task_id": res.task_id,
                "status": "failed",
                "error": res.error,
                "retryable": res.retryable,
            }
>>>>>>> origin/Ai-ka-aloo-paratha
        if name != "MasterMediatorAgent":
            missing = list(res.missing_facts)
            if name == "DocumentVerificationAgent":
                missing = [x["field"] for x in res.conflicts]
            if name == "SchemeDiscoveryAgent":
                missing = eligibility(res.findings["opportunities"])["missing"]
            if name in ("ComplianceReminderAgent", "IndependentAuditAgent") and (
                item["think"] or item["agent"] == name
            ):
                missing = eligibility(local_ctx.get("checks", []))["missing"]
            if (
                name in ("RegulatoryDNAAgent", "ComplianceDominoAgent")
                and item["think"]
            ):
                missing = list(local_ctx["changes"])
            if name == "DocumentIntelligenceAgent" and not local_ctx["docs"]:
                missing = ["name", "address"]
            if name == "GovernmentLanguageTranslatorAgent":
                missing = [
                    k
                    for k in (
                        "turnover",
                        "investment",
                        "period",
                        "address",
                        "employees",
                    )
                    if k in text.lower()
                ]
            if name == "RegulatoryDigitalTwinAgent":
                missing = list(local_ctx["changes"])
            if (
                name == "BusinessIntelligenceAgent"
                and text.strip().lower() not in ("hi", "hello", "hey", "namaste")
                and res.findings["changes"]
            ):
                missing = [
                    k
                    for k in ["activity", "city", "premises"]
                    if k not in (snap["facts"] | res.findings["changes"])
                ]
<<<<<<< HEAD
            prioritized_fields = [k for k in FIELDS if k in missing]
            if len(prioritized_fields) > 1 and not (
                name in SOURCES
                and res.findings.get("kind") == "optional"
                and len(agents) > 1
            ):
                call_facts = local_ctx.get(
                    "facts", res.findings.get("changes", {})
                )
                decision, mode = gateway.choose_decision(
                    name,
                    prioritized_fields,
                    call_facts.get("activity"),
                    context=prompt_ctx(local_ctx, call_facts),
                )
                field = decision.field if decision else None
                if decision and any(
                    (
                        decision.findings,
                        decision.evidence,
                        decision.uncertainties,
                        decision.missing_information,
                        decision.recommendations,
                        decision.follow_up_question,
                        decision.reasoning,
                    )
                ):
                    with emit_lock:
                        specialist_decisions[name] = decision.model_dump(
                            exclude_none=True
                        )
            else:
                field, mode = None, "local"
            res.execution_mode = mode
            if field:
                res.next_actions = [field]
            if field:
                res.findings["priority"] = field
            if name in SOURCES and field:
                res.findings["missing"].sort(key=lambda k: k != field)
        emit(res, buffered=buffered)
        return res.findings

    last_refs = {} if stale else (last.get("refs") or {})
    last_prov_ver = None if stale else last.get("provisional_version")
    last_provisional = (
        dict(last.get("provisional_refs") or {})
        if not stale
        and (last_prov_ver is None or last_prov_ver == snap["version"])
        and isinstance(last.get("provisional_refs"), dict)
        else {}
    )
    last_pending_tasks = {} if stale else last.get("pending_tasks", {})
    last_semantic_summary = {} if stale else (last.get("semantic_summary") or {})
    prev_facts_map = snap["facts"] | {
        k: v["value"]
        for k, v in last_refs.items()
        if isinstance(v, dict) and "value" in v
    }
    cil_state = {
        "facts": prev_facts_map,
        "snapshot_facts": snap["facts"],
        "refs": last_refs,
        "provisional_refs": last_provisional,
        "provisional_version": last_prov_ver,
        "confirmed_version": snap["version"],
        "pending_field": None if stale else last.get("pending"),
        "skipped_fields": [] if stale else list(last.get("skipped_fields") or []),
        "open_checks": [] if stale else list((last.get("checks") or {}).keys()),
        "focus": item.get("agent"),
        "attached": bool(ids),
        "think": bool(item["think"]),
        "lang": last.get("lang", item["locale"]),
        "hi_script": None if stale else last.get("hi_script"),
        "docs_count": len(docs),
        "evidence_kinds": [d["kind"] for d in docs if d.get("kind")],
    }
    # Deterministic fast-path for simple explicit 1-department status checks (no pending, new facts, or nuanced cues)
    active_pending_pre = None if stale else last.get("pending")
    local_quick_intent = (
        analyze_intent(
            text,
            {},
            None,
            pending=active_pending_pre,
            has_prior_checks=bool(not stale and last.get("checks")),
            focus=item.get("agent"),
            attached=bool(ids),
        )
        if not ids and not item["think"] and not item.get("agent") and not active_pending_pre
        else {}
    )
    local_quick_topics = [
        a for a in local_quick_intent.get("topics", []) if a in SOURCES
    ]
    trivial_dept_check = bool(
        not ids
        and not item["think"]
        and not item.get("agent")
        and not active_pending_pre
        and local_quick_intent.get("goal") == "specific_compliance"
        and len(local_quick_topics) == 1
        and local_quick_intent.get("switch_mode") == "unspecified"
        and not local_quick_intent.get("uncertain")
        and not extract(text)
        and re.search(
            r"\b(?:check|verify|show|status|eligib\w*|applicable|needed)\b",
            text,
            re.IGNORECASE,
        )
        and not re.search(
            r"\b(?:what\s+if|suppose|hypothetical\w*|agar|imagine|scenario|tell\s+me|explain|why|how\s+does|meaning|about|instead|actually|change|switch|friend|dost|someone|if\s+i|maybe|probably|might|perhaps|possibly|shayad|lagbhag)\b|अगर|बताइए|समझा",
            text,
            re.IGNORECASE,
        )
    )
    cil_decision, cil_mode = interpret_turn(
        text,
        state=cil_state,
        semantic_summary=last_semantic_summary,
        gateway=None if trivial_dept_check else gateway,
    )

    accepted_map = {ef.field: ef.value for ef in cil_decision.extracted_facts} | {
        pf.field: pf.value for pf in cil_decision.projected_facts
    }
    raw_local_refs = extract(text) if cil_decision.scope == "self_business" else {}
    cil_refs = {}
    for ef in (*cil_decision.extracted_facts, *cil_decision.projected_facts):
        base_ref = (
            dict(raw_local_refs[ef.field])
            if ef.field in raw_local_refs
            and raw_local_refs[ef.field].get("value") == ef.value
            else {
                "value": ef.value,
                "span": str(ef.value),
                "source": "user",
                "confidence": ef.confidence,
                "unit": "INR"
                if ef.field in ("income", "forecast", "profit", "turnover", "investment")
                else None,
            }
        )
        base_ref["confidence"] = ef.confidence
        base_ref["value"] = ef.value
        cil_refs[ef.field] = base_ref
    for rf in cil_refs.values():
        rf["period"] = cil_refs.get(
            "forecast_period" if rf is cil_refs.get("forecast") else "period", {}
        ).get("value")

    info_scenario = None
=======
            if res.task_status != "failed":
                field, mode = gateway.choose(
                    name,
                    missing,
                    ctx.get("facts", res.findings.get("changes", {})).get("activity"),
                )
                res.execution_mode = mode
                if field:
                    res.next_actions = [field]
                    res.findings["priority"] = field
                if name in SOURCES and field:
                    res.findings["missing"].sort(key=lambda k: k != field)
        emit(res)
        execution_results[name] = res.model_dump()
        if res.task_status == "failed":
            return {
                "agent": name,
                "status": "unresolved",
                "kind": "unresolved",
                "message": "This specialist check did not complete.",
                "missing": [],
                "source": None,
                "rule": None,
            }
        return res.findings

    info = call("BusinessIntelligenceAgent")
    need_capacity = False
    if item.get("agent") == "RegulatoryDigitalTwinAgent" and info["scenario"] is None:
        info["scenario"] = info["changes"]
        info["changes"] = {}
        info["refs"] = {}
    if info["scenario"] is not None:
        hypothetical = info["scenario"]
        need_capacity = ("capacity" in text.lower() or last.get("awaiting_capacity")) and not (
            hypothetical.get("capacity") and hypothetical.get("capacity_unit")
        )
        if need_capacity:
            info["scenario"] = {}
    hi = info["lang"] == "hi"

    def tr(a, b):
        return b if hi else a

    refs = (
        dict(last.get("refs", {}))
        if last.get("version") == snap["version"] and not info["third"]
        else {}
    )
    personal = not info["third"] and info["scenario"] is None
    document_question = document_question and personal
    if not personal or document_question or item.get("agent") not in (None, *SOURCES):
        topic = None
    named = requested_portals(text)
    if named and topic in BUSINESS_TOPICS:
        topic = "how"
    branch, branch_turn = (branch_details(text, info, last) if personal and not document_question
                           else (last.get("branch", {}), False))
    signal, expand = business_context(text, snap["facts"] | info["changes"]) if personal else (None, False)
    if expand and re.search(r"\b(branch|outlet|location)\b", str(info["changes"].get("activity", "")), re.I):
        info["changes"].pop("activity")
        info["refs"].pop("activity", None)
    refs.update(info["refs"])
    changes = {
        k: v["value"] for k, v in refs.items() if v["value"] != snap["facts"].get(k)
    }
    launches_new_activity = (
        bool(re.search(r"\b(open(?:ing)?|start(?:ing)?|launch(?:ing)?|set up)\b", text, re.I))
        and signal != "existing"
        and bool(info["changes"].get("activity"))
        and info["changes"]["activity"] != snap["facts"].get("activity")
    )
    separate_business_activity = (
        changes.get("activity") if launches_new_activity else last.get("separate_business_activity")
    )
    if info["third"]:
        facts = {}
    elif separate_business_activity:
        facts = {"activity": separate_business_activity, **changes}
        # A new venture is scoped to this conversation; it must not rewrite the
        # currently selected business profile (for example, a saved bakery).
        changes = {}
    else:
        facts = snap["facts"] | changes
    opening = None if launches_new_activity else last.get("opening")
    stage = None if launches_new_activity else last.get("business_stage")
    expansion = False if launches_new_activity else last.get("expansion", False)
    if personal:
        if launches_new_activity:
            branch = {}
        if signal == "existing" or "turnover" in info["changes"]:
            stage = "existing"
            opening = None
            expansion = expansion or expand
        elif (info.get("opening") or signal == "planned") and not (
            stage == "existing" and re.search(r"\b(branch|outlet|online|location)\b", text, re.I)
        ):
            stage = "planned"
            opening = info.get("opening") or opening or "planned"
            expansion = False
        elif not stage and (facts.get("turnover") is not None or facts.get("period")):
            stage = "existing"
        if stage == "existing" and re.search(r"\b(online|e-commerce|branch|outlet|larger shop|bigger shop)\b", text, re.I):
            expansion = "online" if re.search(r"online|e-commerce", text, re.I) else "premises"
    example = business_example(text, facts.get("activity"), None if launches_new_activity else last.get("example"))
    wants_steps = personal and (topic == "how" or re.search(r"\b(steps?|guide|how to apply|kaise|portal|website)\b", text, re.I))
    planning = personal and opening and "turnover" not in facts
    previous_topic = None if launches_new_activity else last.get("advisor_topic")
    follow_business = (
        previous_topic in BUSINESS_TOPICS and topic in ("why", "how", "plan")
        and not named and not item.get("agent") and not info["changes"]
        and not re.search(r"register|licen[cs]e|approval|permit|tax|compliance|documents?", text, re.I)
    )
    contextual = []
    if topic in ("why", "how", "plan", "fees") and not follow_business and not named and not item.get("agent"):
        if not launches_new_activity:
            contextual = [a for a in last.get("checks", {}) if a in SOURCES]
        if not contextual and facts.get("activity") and (planning or re.search(r"register|licen[cs]e|approval|permit", text, re.I)):
            contextual = (["FSSAIAgent"] if "FSSAIAgent" in departments(facts)
                          else ["GSTAgent", "MSMEUdyamAgent"])
    ctx["contextual_portals"] = contextual
    defer_forecast = stage != "existing" and not launches_new_activity and last.get("defer_forecast", False)
    skipping = planning and last.get("pending") == "forecast" and re.fullmatch(
        r"\s*(?:skip|not sure|no idea|i don['’]?t know|unknown|pata nahi)(?: yet)?[.! ]*", text, re.I
    )
    if skipping:
        defer_forecast = True
    ctx.update(facts=facts, hi=hi, changes=changes, scenario=info["scenario"])
    plan = call("MasterMediatorAgent")
    execution_plan = create_plan(
        text=text,
        facts=facts,
        registry=set(REGISTRY),
        focus=item.get("agent"),
        thinking=item["think"],
        attached=bool(ids),
        scenario=info["scenario"],
        pending=last.get("pending"),
        snapshot_version=snap["version"],
        contextual_portals=contextual,
    )
    if plan.get("greeting") != execution_plan.greeting:
        execution_plan.greeting = bool(plan.get("greeting"))
    agents = list(execution_plan.selected_agents)
    # Accept only IDs registered by agents.py even when a planner implementation changes.
    agents = [agent for agent in agents if agent in REGISTRY]
    if document_question:
        targets = requested_portals(text)
        if not targets and item.get("agent") in SOURCES:
            targets = [item["agent"]]
        if not targets:
            targets = [a for a in last.get("checks", {}) if a in SOURCES]
        if not targets:
            targets = [a for a in agents if a in SOURCES]
            if not targets and "FSSAIAgent" in departments(facts):
                targets = ["FSSAIAgent"]
        agents = [a for a in agents if a not in SOURCES] + list(dict.fromkeys(targets))
    ready_batches(execution_plan)
>>>>>>> origin/Ai-ka-aloo-paratha
    if (
        cil_decision.scope == "hypothetical"
        or cil_decision.utility_target == "RegulatoryDigitalTwinAgent"
        or item.get("agent") == "RegulatoryDigitalTwinAgent"
    ):
        hyp_split = re.split(
            r"\b(?:what\s+if|suppose|hypothetically|hypothetical|agar|imagine|scenario)\b|अगर",
            text,
            maxsplit=1,
            flags=re.IGNORECASE,
        )
        scen_raw = hyp_split[1] if len(hyp_split) > 1 else text
        info_scenario = validate({k: v["value"] for k, v in extract(scen_raw).items()})
        if item.get("agent") == "RegulatoryDigitalTwinAgent":
            info_scenario = (info_scenario or {}) | accepted_map
            accepted_map = {}
            cil_refs = {}

    cil_goal_map = {
        "greeting": "greeting",
        "capability": "capability",
        "informational_question": "business_knowledge",
        "business_exploration": "business_exploration",
        "language_preference": "language_preference",
        "out_of_scope": "out_of_scope",
        "ambiguous": "conversation"
        if (
            not stale
            and (last.get("pending") or last_refs or snap["facts"])
            and analyze_intent(text, {"pending": last.get("pending")}, None).get("goal")
            == "conversation"
        )
        else "clarification",
        "compliance_check": "registration_checklist"
        if "RegistrationEligibilityAgent" in cil_decision.requested_agents
        or (
            not (
                len([a for a in cil_decision.requested_agents if a in SOURCES]) == 1
                and len([a for a in _cil_explicit_topics(text) if a in SOURCES]) == 1
                and not re.search(
                    r"\b(?:all\s+(?:registrations?|licen[cs]es?|checks?)|registrations|licen[cs]es|permits|checklist|all\s+checks)\b|\bregistration\b[^.!?\n]*\b(?:and|&|with)\b|sabhi\s+(?:registrations?|licen[cs]es?)",
                    text,
                    re.IGNORECASE,
                )
            )
            and re.search(
                r"\b(?:all\s+(?:registrations?|licen[cs]es?|checks?)|registrations?|licen[cs]es?|permits?|checklist)\b",
                text,
                re.IGNORECASE,
            )
        )
        else "specific_compliance",
        "utility_request": {
            "RegulatoryDigitalTwinAgent": "scenario_simulation",
            "GovernmentLanguageTranslatorAgent": "notice_translation",
            "ComplianceReminderAgent": "reminder",
            "IndependentAuditAgent": "audit_readiness",
            "ZeroFormIntelligenceAgent": "draft_prefill",
        }.get(cil_decision.utility_target or "", "general_guidance"),
        "new_business_facts": "business_onboarding"
        if (
            not item.get("agent")
            and not ids
            and not last_refs
            and not snap["facts"]
            and cil_decision.requested_agents == []
            and accepted_map.get("activity")
            and not accepted_map.get("city")
        )
        else "fact_update",
        "answer_to_pending": "fact_update",
        "fact_correction": "fact_update",
        "business_switch": "fact_update",
    }
    raw_sub = re.search(
        r"\b(computer shop|laptop shop|electronics shop|mobile shop|software consultancy|it consultancy|consultancy|restaurant|cafe|cloud kitchen|bakery|bakehouse|factory|manufacturing unit|manufacturing|retail store|store|agency|salon|clinic)\b",
        text,
        re.IGNORECASE,
    )
    turn_topics = list(cil_decision.requested_agents)
    turn_intent = {
        "mode": "conversation" if cil_decision.action == "respond_direct" else "specialist",
        "goal": cil_goal_map.get(cil_decision.intent, "general_guidance"),
        "subtype": raw_sub[1].lower() if raw_sub else None,
        "topics": turn_topics,
        "has_new_facts": bool(accepted_map) and cil_decision.scope == "self_business",
        "switch_mode": "correction"
        if cil_decision.switch_handling == "correction"
        else ("additional" if cil_decision.switch_handling == "additional_business" else "unspecified"),
        "uncertain": cil_decision.pending_resolution.status == "uncertain_skip",
    }
    info = {
        "lang": cil_decision.language,
        "third": cil_decision.scope == "third_party",
        "refs": cil_refs,
        "changes": dict(accepted_map),
        "scenario": info_scenario,
        "intent": turn_intent,
    }
    emit(
        AgentResult(
            agent_id="BusinessIntelligenceAgent",
            task_id=uid(),
            execution_mode=cil_mode,
            task_status="completed",
            findings=info,
            next_actions=[cil_decision.next_pending_field]
            if cil_decision.next_pending_field
            else [],
        )
    )
    hi = info["lang"] == "hi"
    hi_script = cil_decision.script if hi else None
    deva = bool(hi and hi_script == "deva")

    def tr(a, b, c=None):
        if not hi:
            return a
        return c if (deva and c) else b

    prior_intent = {} if stale else (last.get("intent") or {})
    new_act_input = (
        info["refs"].get("activity", {}).get("value")
        or raw_local_refs.get("activity", {}).get("value")
    )
    prior_act_known = (
        snap["facts"].get("activity")
        or (last_refs.get("activity", {}).get("value") if not stale else None)
    )
    if (
        not turn_intent.get("subtype")
        and prior_intent.get("subtype")
        and (not new_act_input or new_act_input == prior_act_known)
    ):
        turn_intent["subtype"] = prior_intent["subtype"]

    last_pending = ctx["pending"]
    skipped_fields = [] if stale else list(last.get("skipped_fields") or [])
    for k in info.get("changes", {}):
        if k in skipped_fields:
            skipped_fields.remove(k)
    if turn_intent.get("uncertain"):
        if last_pending and last_pending not in skipped_fields and last_pending not in info.get("changes", {}):
            skipped_fields.append(last_pending)
        for m_unc in re.finditer(
            r"\b(?:not sure|don't know|do not know|unsure|uncertain|no idea|pata nahi|decide nahi)\b[^.!?\n]*?\b(turnover|investment|employees|worker_type|period|address|category|discharge|authority|entity|innovation|formation|supplies|channel|states|trade|exemption|process|preparation|premises)\b",
            text,
            re.IGNORECASE,
        ):
            uf = m_unc[1].lower()
            if uf not in skipped_fields and uf not in info.get("changes", {}):
                skipped_fields.append(uf)
        if re.search(r"\b(?:not sure|don't know|do not know|unsure|uncertain)\b[^.!?\n]*\bturnover\b", text, re.IGNORECASE) and "period" not in skipped_fields:
            skipped_fields.append("period")

    old_facts = {} if stale else prev_facts_map
    confirmed_act = snap["facts"].get("activity")
    switch_mode = turn_intent.get("switch_mode", "unspecified")
    activity_conflict_mode = None
    if (
        confirmed_act
        and new_act_input
        and new_act_input != confirmed_act
        and info["scenario"] is None
        and not item.get("agent")
        and not info["third"]
        and switch_mode != "correction"
    ):
        activity_conflict_mode = (
            "additional" if switch_mode == "additional" else "ambiguous_confirmed"
        )
        refs = dict(last_refs)
        changes = {
            k: v["value"] for k, v in refs.items() if v["value"] != snap["facts"].get(k)
        }
        facts = {k: v["value"] for k, v in info["refs"].items()}
        if "activity" not in facts:
            facts["activity"] = new_act_input
        if "city" not in facts and snap["facts"].get("city") and activity_conflict_mode != "additional":
            facts["city"] = snap["facts"]["city"]
        corrected_keys = []
        added_keys = []
    else:
        refs = dict(last_refs) if not info["third"] else {}
        old_unconfirmed_act = refs.get("activity", {}).get("value")
        refs.update(info["refs"])
        if (
            old_unconfirmed_act
            and new_act_input
            and new_act_input != old_unconfirmed_act
            and "supplies" in refs
            and refs["supplies"].get("source") == "inferred"
            and "supplies" not in info.get("refs", {})
        ):
            refs.pop("supplies", None)
        new_city = refs.get("city", {}).get("value") or snap["facts"].get("city")
        if (
            new_city
            and new_city.lower() != "delhi"
            and "authority" in refs
            and refs["authority"].get("value", "").lower() == "mcd"
            and "authority" not in info.get("refs", {})
        ):
            refs.pop("authority", None)
        changes = {
            k: v["value"] for k, v in refs.items() if v["value"] != snap["facts"].get(k)
        }
        facts = {} if info["third"] else snap["facts"] | changes
        corrected_keys = [
            k
            for k in info.get("changes", {})
            if k in old_facts and old_facts[k] != facts.get(k) and k not in ("state", "supplies", "forecast_period")
        ]
        added_keys = [
            k
            for k in info.get("changes", {})
            if k not in old_facts and k not in ("state", "supplies", "forecast_period")
        ]

    # Maintain medium-confidence provisional facts strictly separate from refs / proposal / snapshot
    new_prov_refs = {
        k: v
        for k, v in last_provisional.items()
        if k not in accepted_map and k not in snap["facts"]
    }
    for pr in cil_decision.provisional_facts:
        new_prov_refs[pr.field] = {
            "value": pr.value,
            "temporal": pr.temporal,
            "confidence": pr.confidence,
        }
    prov_version = snap["version"]

    def _sensitive_local_values() -> tuple[str, ...]:
        vals: list[str] = []
        for bucket in (
            snap["facts"],
            facts,
            refs,
            last_refs,
            last_provisional,
            new_prov_refs,
        ):
            if not isinstance(bucket, dict):
                continue
            for k in SENSITIVE_LOCAL_KEYS:
                raw_v = bucket.get(k)
                if isinstance(raw_v, dict):
                    raw_v = raw_v.get("value")
                if raw_v is not None and str(raw_v).strip():
                    vals.append(str(raw_v).strip())
        return tuple(dict.fromkeys(vals))

    sensitive_local = _sensitive_local_values()

    ctx.update(
        facts=facts,
        hi=hi,
        deva=deva,
        changes=changes,
        corrected_fields=corrected_keys,
        scenario=info["scenario"],
        intent=turn_intent,
        skipped_fields=skipped_fields,
        is_followup=bool(
            not stale and last.get("checks") and not item.get("agent")
        ),
        open_checks=list(last.get("checks", {}).keys()) if not stale else [],
    )

    stale_resume_yes = bool(
        stale
        and last.get("checks")
        and facts
        and not item.get("agent")
        and not ids
        and not item["think"]
        and re.fullmatch(
            r"\s*(?:yes|haan|ha|ji|ok|okay|resume|continue)[.?!]*\s*",
            text,
            re.IGNORECASE,
        )
    )
    is_greeting = cil_decision.intent == "greeting" and not item.get("agent") and not ids and not item["think"]
    provisional_clarify = bool(
        (cil_decision.provisional_facts or cil_decision.action == "confirm_switch_or_clarify")
        and not activity_conflict_mode
        and not stale_resume_yes
        and not item.get("agent")
        and not ids
        and not item["think"]
        and cil_decision.intent != "ambiguous"
    )
    is_conv = (
        (
            cil_decision.action == "respond_direct"
            or (
                cil_decision.action == "confirm_switch_or_clarify"
                and cil_decision.intent == "ambiguous"
            )
        )
        and not stale_resume_yes
        and not provisional_clarify
        and not item.get("agent")
        and not ids
        and not item["think"]
        and not info["third"]
    )
    actually_new_or_changed = any(
        k not in last_refs or last_refs[k].get("value") != v.get("value")
        for k, v in info.get("refs", {}).items()
    )
    targeted_dept_only = (
        not is_conv
        and not provisional_clarify
        and turn_intent.get("goal") == "specific_compliance"
        and bool([a for a in turn_topics if a in SOURCES])
        and not actually_new_or_changed
        and not item.get("agent")
        and not ids
        and not item["think"]
    )

    # Deterministic prerequisite & Wave 0/1/2 agent expansion on top of CIL requested_agents
    focus_agent = item.get("agent")
    if is_conv or is_greeting or info["third"] or provisional_clarify:
        agents = []
    elif focus_agent in UTILITY_FOCUSED and not item["think"]:
        agents = [focus_agent]
        if ids:
            agents.extend(["DocumentIntelligenceAgent", "DocumentVerificationAgent"])
        if focus_agent == "SchemeDiscoveryAgent":
            agents.extend(["MSMEUdyamAgent", "StartupIndiaAgent"])
        elif focus_agent == "ZeroFormIntelligenceAgent":
            agents.append("DocumentVerificationAgent")
        elif focus_agent in ("RegistrationEligibilityAgent", "IndependentAuditAgent"):
            agents.extend(departments(facts))
    elif targeted_dept_only:
        agents = [a for a in turn_topics if a in SOURCES and a in REGISTRY]
    else:
        agents = [focus_agent] if focus_agent and focus_agent in REGISTRY else []
        agents.extend(
            a for a in cil_decision.requested_agents if a in REGISTRY and a in (set(SOURCES) | UTILITY_FOCUSED)
        )
        if cil_decision.utility_target and cil_decision.utility_target in UTILITY_FOCUSED:
            agents.append(cil_decision.utility_target)
        if info["scenario"] is not None:
            agents.append("RegulatoryDigitalTwinAgent")
        if ids:
            agents.extend(["DocumentIntelligenceAgent", "DocumentVerificationAgent", "IndependentAuditAgent"])
        if "SchemeDiscoveryAgent" in agents or turn_intent["goal"] == "scheme_discovery":
            agents.extend(["SchemeDiscoveryAgent", "MSMEUdyamAgent", "StartupIndiaAgent"])
        if "ZeroFormIntelligenceAgent" in agents or turn_intent["goal"] == "draft_prefill":
            agents.extend(["DocumentVerificationAgent", "ZeroFormIntelligenceAgent", "IndependentAuditAgent"])
        if turn_intent["goal"] == "notice_translation":
            agents.append("GovernmentLanguageTranslatorAgent")
        if turn_intent["goal"] == "reminder":
            agents.append("ComplianceReminderAgent")
        if turn_intent["goal"] == "audit_readiness":
            agents.append("IndependentAuditAgent")
        if turn_intent["goal"] == "registration_checklist":
            for dept in departments(facts):
                if dept not in agents:
                    agents.append(dept)
            if "RegistrationEligibilityAgent" not in agents and facts:
                agents.append("RegistrationEligibilityAgent")
        if stale_resume_yes:
            agents.extend(departments(facts))
        if info["changes"] and not is_greeting and not info["third"] and not focus_agent:
            agents.append("RegulatoryDNAAgent")
        if item["think"] and not is_greeting:
            agents.extend(
                [
                    "ComplianceDominoAgent",
                    "DocumentVerificationAgent",
                    "RegistrationEligibilityAgent",
                ]
            )
            if facts:
                agents.append("RegulatoryDNAAgent")
            agents.append("IndependentAuditAgent")
            agents.extend(
                a
                for a in search(text, facts)
                if a not in agents and a in departments(facts)
            )
            for dept in departments(facts):
                if dept not in agents:
                    agents.append(dept)

    emit(
        AgentResult(
            agent_id="MasterMediatorAgent",
            task_id=uid(),
            execution_mode=cil_mode if cil_mode in ("groq", "gemini", "ollama") else "local",
            task_status="completed",
            findings={"plan": list(dict.fromkeys(agents)), "greeting": is_greeting, "mode": turn_intent["mode"]},
            next_actions=[cil_decision.next_pending_field] if cil_decision.next_pending_field else [],
        )
    )

    docs_sig = [[x["id"], x["revision"], x["scope"], x["address"]] for x in docs]
    docs_facts = {
        k: snap["facts"].get(k) for k in ("name", "address", "city", "state")
    }
    if (
        not is_conv
        and not provisional_clarify
        and not targeted_dept_only
        and not is_greeting
        and not info["third"]
        and not info["scenario"]
<<<<<<< HEAD
        and not stale
        and (
            not item.get("agent")
            or item["think"]
            or item["agent"] in ("RegistrationEligibilityAgent", "IndependentAuditAgent")
        )
        and (
            info["changes"]
            or ids
            or cil_decision.action == "resume_pending_tasks"
=======
        and not branch_turn
        and not document_question
        and topic not in BUSINESS_TOPICS and topic != "approvals" and not follow_business and not named
        and (
            info["changes"]
            or signal
            or info.get("opening")
            or skipping
            or wants_steps
>>>>>>> origin/Ai-ka-aloo-paratha
            or re.search(r"\b(resume|continue|pending|haan|yes)\b", text, re.IGNORECASE)
        )
    ):
        agents.extend(
            a for a in last.get("checks", {}) if a in SOURCES and a not in agents
        )
        agents.extend(
            a
            for a, meta in last_pending_tasks.items()
            if a in REGISTRY
            and meta.get("status") in ("waiting_for_input", "blocked")
            and a not in agents
        )
    agents = list(dict.fromkeys(agents))
    resumed = {}
    cached_artifacts = {}
    if not stale:
        for a, previous in last.get("checks", {}).items():
            if (
                a not in agents
                or a not in SOURCES
                or previous["missing"]
                or last.get("lang") != info["lang"]
            ):
                continue
            if previous["source"] == retrieve(a, facts) and all(
                last.get("inputs", {}).get(k) == facts.get(k)
                for k in (*SOURCES[a]["fields"], "city", "state")
            ):
                resumed[a] = previous
        if last.get("lang") == info["lang"] and not item["think"]:
            saved_artifacts = last.get("artifacts", {})
            scheme_fields = (
                "investment",
                "turnover",
                "period",
                "entity",
                "innovation",
                "formation",
                "city",
                "state",
            )
            if (
                "SchemeDiscoveryAgent" in saved_artifacts
                and "SchemeDiscoveryAgent" not in last_pending_tasks
                and item.get("agent") != "SchemeDiscoveryAgent"
                and all(
                    last.get("inputs", {}).get(k) == facts.get(k)
                    for k in scheme_fields
                )
            ):
                cached_artifacts["SchemeDiscoveryAgent"] = saved_artifacts[
                    "SchemeDiscoveryAgent"
                ]
            if (
                "DocumentIntelligenceAgent" in saved_artifacts
                and "DocumentIntelligenceAgent" not in last_pending_tasks
                and item.get("agent") != "DocumentIntelligenceAgent"
                and not ids
                and last.get("docs_sig") == docs_sig
            ):
                cached_artifacts["DocumentIntelligenceAgent"] = saved_artifacts[
                    "DocumentIntelligenceAgent"
                ]
            if (
                "DocumentVerificationAgent" in saved_artifacts
                and "DocumentVerificationAgent" not in last_pending_tasks
                and item.get("agent") != "DocumentVerificationAgent"
                and not ids
                and last.get("docs_sig") == docs_sig
                and last.get("docs_facts") == docs_facts
            ):
                cached_artifacts["DocumentVerificationAgent"] = saved_artifacts[
                    "DocumentVerificationAgent"
                ]
            if (
                "ZeroFormIntelligenceAgent" in saved_artifacts
                and "ZeroFormIntelligenceAgent" not in last_pending_tasks
                and item.get("agent") != "ZeroFormIntelligenceAgent"
                and last.get("docs_sig") == docs_sig
            ):
                cached_artifacts["ZeroFormIntelligenceAgent"] = saved_artifacts[
                    "ZeroFormIntelligenceAgent"
                ]
    checks = []
    local_approvals = False
    artifacts = {}
    pending = None
    pending_tasks = {}
    turn_task_status = "completed"
    if is_conv:
        conv_goal = (
            "greeting"
            if is_greeting
            else (turn_intent.get("goal") or "conversation")
        )
        ai_text, ai_mode = None, "local"
        if conv_goal not in ("out_of_scope", "language_preference"):
            conv_msgs = []
            with db() as conn:
                prev_rows = conn.execute(
                    "select input, result from runs where b=? and c=? and id!=? and status='completed' order by rowid desc limit 4",
                    (b, c, r),
                ).fetchall()
            for pr in reversed(prev_rows):
                p_in = unseal(pr["input"])
                p_res = unseal(pr["result"]) if pr["result"] else {}
                # Never forward raw turns that involved business facts, uploads, proposals, or specialist checks
                had_sensitive_turn = bool(
                    p_in.get("attachments")
                    or p_res.get("checks")
                    or p_res.get("proposal")
                    or p_res.get("artifacts")
                )
                if had_sensitive_turn:
                    conv_msgs.append(
                        {
                            "role": "assistant",
                            "content": "Earlier in this conversation we reviewed business registration guidance.",
                        }
                    )
                    continue
                u_txt = sanitize_outbound_text(
                    (p_in.get("text") or "").strip(), sensitive_local
                )
                a_txt = sanitize_outbound_text(
                    (p_res.get("answer") or "").strip(), sensitive_local
                )
                if u_txt:
                    conv_msgs.append({"role": "user", "content": u_txt[:350]})
                if a_txt:
                    conv_msgs.append({"role": "assistant", "content": a_txt[:500]})
            conv_msgs.append(
                {
                    "role": "user",
                    "content": sanitize_outbound_text(text.strip(), sensitive_local),
                }
            )
            lang_hint = (
                "Respond in natural Devanagari Hindi."
                if deva
                else (
                    "Respond in natural conversational Hinglish matching the user."
                    if hi
                    else "Respond in clear, natural English."
                )
            )
            src_refs = [
                f"{s['authority']} ({s['title']}): {s['excerpt']}"
                for kw, aid in {
                    "fssai": "FSSAIAgent",
                    "gst": "GSTAgent",
                    "udyam": "MSMEUdyamAgent",
                    "msme": "MSMEUdyamAgent",
                    "dgft": "DGFTAgent",
                    "iec": "DGFTAgent",
                    "startup india": "StartupIndiaAgent",
                    "dpiit": "StartupIndiaAgent",
                    "dpcc": "EnvironmentAgent",
                    "epf": "LabourAgent",
                    "municipal": "MunicipalAgent",
                }.items()
                if kw in text.lower() and (s := SOURCES.get(aid))
            ]
            goal_guides = {
                "greeting": (
                    "Give a warm, brief 1-2 sentence greeting as SAMVAY, an Indian business registration and compliance assistant, and invite how you can help. Do not send a long onboarding disclaimer or list all modules unprompted."
                ),
                "capability": (
                    "Clearly explain what SAMVAY helps with under Plan v1.0: preparation across FSSAI, GST, MSME Udyam, Municipal trade licences, Labour/EPF, Environment consent, DGFT IEC, Startup India eligibility, local document verification, Business Passport (Regulatory DNA), Digital Twin what-if simulation, mock drafts, and reminders. Explicitly note the prototype boundary: SAMVAY prepares guidance and mock drafts locally for review only and never files government applications or grants approvals."
                ),
                "business_knowledge": (
                    "Answer the user's business concept, structure, pre-start planning, or regulatory question directly and practically for the Indian context (for example: startup vs. traditional small business, factors before starting a business, proprietorship vs. private limited/LLP, or verified registration rules). Do NOT invent any unstated user business activity (never assume an unstated industry or store type), city, or budget, and do NOT force compliance intake or dump generic onboarding text."
                ),
                "business_exploration": (
                    "Help the user explore early-stage business options naturally with 3-4 thoughtful discovery questions (such as industry/offering direction, city/state, physical vs. online model, or expected scale/budget) without assuming any specific business activity or dumping compliance checklists."
                ),
                "clarification": (
                    "The user's request is brief or ambiguous. Ask one focused clarifying question asking whether they want to describe a business activity and city, check a specific department (such as GST, FSSAI, or Udyam), upload a premises document, or prepare a mock draft."
                ),
            }
            system_prompt = (
                "You are SAMVAY, an Indian business registration, exploration, and compliance coordination assistant (Plan v1.0). "
                + goal_guides.get(conv_goal, goal_guides["business_knowledge"])
                + " Stay strictly within business planning, Indian entity options, and registration/compliance guidance; never claim government submission or expose internal agent names or system metadata. Keep your reply concise, clear, and complete so every bullet or section finishes cleanly. "
                + lang_hint
            )
            if src_refs:
                system_prompt += " Verified reference facts: " + " | ".join(
                    dict.fromkeys(src_refs)
                )
            safe_sys_prompt = sanitize_outbound_text(system_prompt, sensitive_local)
            safe_conv_msgs = [
                {
                    "role": m["role"],
                    "content": sanitize_outbound_text(m["content"], sensitive_local),
                }
                for m in conv_msgs
            ]
            ai_text, ai_mode = gateway.respond(safe_conv_msgs, safe_sys_prompt)
        if ai_text:
            answer = ai_text
            if activity:
                activity[-1]["mode"] = ai_mode
        elif conv_goal == "language_preference":
            answer = tr(
                "Got it — I'll respond in English. You can ask about Indian business planning, registration checks, or document verification whenever you're ready.",
                "Theek hai — ab main Hinglish mein hi samjhaunga. Aap apne business ya kisi registration ke baare mein pooch sakte hain.",
                "ठीक है — अब मैं हिन्दी में ही समझाऊँगा। आप अपने व्यवसाय या पंजीकरण के बारे में कभी भी पूछ सकते हैं।",
            )
        elif conv_goal == "clarification":
            if cil_decision.required_clarification and not hi:
                answer = sanitize_outbound_text(
                    cil_decision.required_clarification, sensitive_local
                )
            else:
                answer = tr(
                    "Could you clarify what you'd like help with? For example: share your business activity and city to scope registrations, name a specific check (like GST, FSSAI, or Startup India), upload a premises document, or ask me to prepare your mock compliance draft.",
                    "Aap kis cheez mein madad chahte hain, thoda spasht batayein—apna business aur shehar batayein, kisi specific check (jaise GST, FSSAI, ya Udyam) ke baare mein poochein, document upload karein, ya mock draft bharne ko kahein.",
                    "कृपया बताएं कि आप किस विषय में सहायता चाहते हैं—अपने व्यवसाय और शहर का विवरण साझा करें, किसी विशेष जांच (जैसे GST, FSSAI, या उद्यम) के बारे में पूछें, दस्तावेज़ अपलोड करें, या मॉक ड्राफ्ट तैयार करने को कहें।",
                )
        elif conv_goal == "greeting":
            answer = tr(
                "Hello! I'm SAMVAY, your Indian business registration and compliance assistant. How can I help you today?",
                "Namaste! Main SAMVAY hoon, aapka Indian business registration aur compliance assistant. Aaj main aapki kya madad kar sakta hoon?",
                "नमस्ते! मैं SAMVAY हूँ, भारतीय व्यवसाय पंजीकरण और अनुपालन में आपका सहायक। आज मैं आपकी किस प्रकार मदद कर सकता हूँ?",
            )
        elif conv_goal == "capability":
            answer = tr(
                "I help Indian business owners prepare for registrations and compliance checks across FSSAI, GST, MSME Udyam, Municipal trade licensing, Labour/EPF, Environment, DGFT IEC, and Startup India. I also verify local PDF/image documents, manage Business Passport (Regulatory DNA) versions, simulate what-if Digital Twin scenarios, prepare mock Compliance drafts, and set review reminders.\n\nPrototype boundary: SAMVAY prepares guidance and mock drafts locally for review only—it never files government applications or grants approvals.",
                "Main FSSAI, GST, MSME Udyam, Municipal trade licence, Labour/EPF, Environment, DGFT IEC aur Startup India checks mein madad karta hoon. Iske alawa local document verification, Business Passport (Regulatory DNA) versioning, Digital Twin what-if scenario comparison, mock Compliance drafts aur reminders bhi available hain.\n\nBoundary: Yeh sirf local guidance aur mock drafts taiyar karta hai—sarkari portal par submit ya approve nahi karta.",
                "मैं FSSAI, GST, MSME उद्यम, नगर निगम ट्रेड लाइसेंस, श्रम/EPF, पर्यावरण सहमति, DGFT IEC और स्टार्टअप इंडिया से जुड़े पंजीकरण व अनुपालन की तैयारी में मदद करता हूँ। इसके साथ स्थानीय दस्तावेज़ सत्यापन, बिज़नेस पासपोर्ट (Regulatory DNA) संस्करण, डिजिटल ट्विन परिदृश्य तुलना, मॉक ड्राफ्ट और रिमाइंडर भी उपलब्ध हैं।\n\nसीमा: SAMVAY केवल स्थानीय मार्गदर्शन और मॉक ड्राफ्ट तैयार करता है—यह सरकारी पोर्टल पर आवेदन जमा नहीं करता या स्वीकृति प्रदान नहीं करता।",
            )
        elif conv_goal == "business_knowledge":
            low_q = text.lower()
            if (
                "startup" in low_q
                and ("small business" in low_q or "traditional" in low_q)
            ):
                answer = tr(
                    "In India, a **startup** and a **traditional small business** differ mainly in growth intent, innovation, funding structure, and legal recognition:\n\n"
                    "- **Model & Growth:** A traditional small business (such as a local store, clinic, agency, or workshop) focuses on proven products/services and steady local cash flow. A startup is built around an innovative or tech-enabled offering designed to scale rapidly across markets.\n"
                    "- **Entity & Funding:** Small businesses often start as Sole Proprietorships or Partnerships funded through personal capital or MSME loans. Startups typically incorporate as a **Private Limited Company** or **LLP** to raise angel/VC equity and issue ESOPs.\n"
                    "- **Government Recognition:** Both can obtain **MSME Udyam** if eligible, whereas **DPIIT Startup India** recognition (tax benefits, self-certification, IP rebates) specifically requires an innovative/scalable Private Limited, LLP, or Registered Partnership.",
                    "India mein **startup** aur **traditional small business** mein mukhya antar growth, innovation aur legal structure ka hota hai:\n\n"
                    "- **Model aur Growth:** Traditional small business sthir local cash flow aur proven service/product par focus karta hai. Startup naye ya scalable/tech model se tezi se expand karne ke liye banta hai.\n"
                    "- **Structure aur Funding:** Small business aksar Proprietorship/Partnership se shuru hota hai, jabki Startups funding aur ESOP ke liye Private Limited ya LLP chunte hain.\n"
                    "- **Recognition:** Dono MSME Udyam le sakte hain, lekin **DPIIT Startup India** sirf innovative Private Limited, LLP ya Registered Partnership ko milta hai.",
                    "भारत में **स्टार्टअप** और **पारंपरिक छोटे व्यवसाय (traditional small business)** के बीच मुख्य अंतर नवाचार, विस्तार मॉडल और कानूनी संरचना का होता है:\n\n"
                    "- **मॉडल और लक्ष्य:** पारंपरिक व्यवसाय सिद्ध उत्पादों या स्थानीय सेवाओं से स्थिर आय पर केंद्रित रहता है, जबकि स्टार्टअप किसी नए, स्केलेबल या तकनीक-आधारित समाधान के साथ तेजी से बढ़ने के लिए बनाया जाता है।\n"
                    "- **संरचना और पूंजी:** छोटे व्यवसाय प्रायः प्रोप्राइटरशिप या पार्टनरशिप से शुरू होते हैं, जबकि स्टार्टअप निवेश जुटाने के लिए प्राइवेट लिमिटेड कंपनी या LLP चुनते हैं।\n"
                    "- **सरकारी मान्यता:** दोनों **MSME उद्यम** ले सकते हैं, लेकिन **DPIIT स्टार्टअप इंडिया** मान्यता केवल नवोन्मेषी प्राइवेट लिमिटेड, LLP या पंजीकृत पार्टनरशिप को मिलती है।",
                )
            elif any(
                k in low_q
                for k in (
                    "factors",
                    "consider before",
                    "keep in mind",
                    "think about",
                    "before starting",
                )
            ):
                answer = tr(
                    "Before starting a business in India, five foundational factors help prevent costly rework later:\n\n"
                    "1. **Business Model & Market Validation:** Define what product or service you will offer, who the paying customers are, and whether you will operate online, from a commercial premises, or from home.\n"
                    "2. **Legal Entity Structure:** Choose between **Sole Proprietorship** (simple setup, personal liability), **Partnership/LLP**, or **Private Limited Company** (limited liability, investor-ready) based on risk, co-founders, and funding needs.\n"
                    "3. **Capital, Budget & Financial Separation:** Estimate initial setup investment plus 3–6 months of operating runway, and plan a dedicated business bank account and clean bookkeeping.\n"
                    "4. **Location & Premises Compliance:** Verify commercial zoning/rent agreement requirements and city-level municipal trade norms before signing a lease.\n"
                    "5. **Sector-Specific Registrations:** Identify early triggers such as **GST** (supply type/threshold), **FSSAI** (only if handling food), **MSME Udyam**, or **Labour/EPF** if hiring staff.\n\n"
                    "If you'd like to explore a specific direction or compare structures, share what you're considering.",
                    "Naya business shuru karne se pehle 5 zaroori baatein dhyan mein rakhni chahiye:\n\n"
                    "1. **Business Model aur Demand:** Aap kya product/service denge, customers kaun honge, aur model online hoga ya commercial shop/home-based.\n"
                    "2. **Legal Structure:** Risk aur partners ke hisaab se Sole Proprietorship, LLP, ya Private Limited chunein.\n"
                    "3. **Budget aur Cash Runway:** Setup cost ke saath 3–6 mahine ka working capital aur alag business account plan karein.\n"
                    "4. **Location aur Premises:** Lease sign karne se pehle municipal trade rules aur premises documents check karein.\n"
                    "5. **Sector Registrations:** Turnover, sector (jaise food ho toh FSSAI, export ho toh IEC) aur staff headcount ke hisaab se registrations samjhein.\n\n"
                    "Agar aap kisi specific option par vichar kar rahe hain toh batayein, hum saath mein evaluate kar sakte hain.",
                    "नया व्यवसाय शुरू करने से पहले 5 प्रमुख बिंदुओं पर विचार करना उपयोगी होता है:\n\n"
                    "1. **व्यवसाय मॉडल और बाज़ार की मांग:** आपका उत्पाद या सेवा क्या होगी, ग्राहक कौन होंगे, और काम ऑनलाइन होगा या भौतिक स्थान से।\n"
                    "2. **कानूनी संरचना:** जोखिम और साझेदारी के अनुसार प्रोप्राइटरशिप, LLP या प्राइवेट लिमिटेड कंपनी चुनें।\n"
                    "3. **पूंजी और नकदी प्रबंधन:** शुरुआती निवेश के साथ 3–6 महीने के संचालन खर्च और अलग बिज़नेस बैंक खाते की योजना बनाएं।\n"
                    "4. **स्थान और परिसर नियम:** किराया अनुबंध करने से पहले स्थानीय नगर निगम और ज़ोनिंग नियम जांचें।\n"
                    "5. **क्षेत्र-आधारित पंजीकरण:** केवल अपने क्षेत्र और पैमाने के अनुसार **GST**, **MSME उद्यम**, या (यदि लागू हो) **FSSAI/EPF/IEC** की आवश्यकता जांचें।",
                )
            elif any(
                k in low_q
                for k in (
                    "proprietorship",
                    "sole proprietor",
                    "private limited",
                    "pvt ltd",
                    "llp",
                    "partnership",
                    "opc",
                )
            ):
                answer = tr(
                    "In India, a **Sole Proprietorship** and a **Private Limited Company** differ across liability, legal identity, compliance, and recognition eligibility:\n\n"
                    "- **Legal Identity & Liability:** A proprietorship has no separate legal identity from its owner—meaning the owner is personally liable for all business debts. A private limited company (incorporated under the Companies Act) is a separate legal entity with limited liability for shareholders.\n"
                    "- **Compliance & Setup:** Proprietorships are simpler to start with local/GST/Udyam registrations, whereas a private limited company involves formal incorporation, share capital, and statutory annual filings.\n"
                    "- **Startup India Eligibility:** Under verified DPIIT rules (Startup India), Private Limited Companies, LLPs, and Registered Partnerships qualify to apply for recognition if innovative/scalable and newly formed—sole proprietorships do not.\n\n"
                    "If you tell me which business activity and city you are planning, I can check the relevant registrations and optional Udyam/Startup India criteria for you.",
                    "India mein **Sole Proprietorship** aur **Private Limited Company** ke beech mukhya antar:\n\n"
                    "- **Legal Identity aur Liability:** Proprietorship mein owner aur business ek hi hote hain (unlimited personal liability). Private Limited company alag legal entity hoti hai jisme shareholders ki liability limited hoti hai.\n"
                    "- **Setup aur Compliance:** Proprietorship kam paperwork mein shuru ho jati hai, jabki Private Limited mein company registration aur annual statutory filings hoti hain.\n"
                    "- **Startup India Eligibility:** Verified DPIIT rules ke mutabik sirf Private Limited, LLP ya Registered Partnership Startup India recognition ke liye apply kar sakti hain—Sole Proprietorship nahi.\n\n"
                    "Jab aap apna business activity aur shehar batayenge, main applicable registrations check kar sakta hoon.",
                    "भारत में **प्रोप्राइटरशिप (Sole Proprietorship)** और **प्राइवेट लिमिटेड कंपनी (Private Limited)** के बीच मुख्य अंतर इस प्रकार हैं:\n\n"
                    "- **कानूनी पहचान और देयता:** प्रोप्राइटरशिप की मालिक से अलग कोई कानूनी पहचान नहीं होती, इसलिए व्यवसाय के सभी दायित्व मालिक पर व्यक्तिगत रूप से लागू होते हैं। प्राइवेट लिमिटेड कंपनी एक अलग कानूनी इकाई है जिसमें शेयरधारकों की देयता सीमित (limited liability) होती है।\n"
                    "- **शुरुआत और अनुपालन:** प्रोप्राइटरशिप को कम प्रक्रियाओं और स्थानीय पंजीकरणों के साथ शुरू किया जा सकता है, जबकि प्राइवेट लिमिटेड के लिए निगमन (incorporation) और नियमित वैधानिक फाइलिंग आवश्यक होती है।\n"
                    "- **स्टार्टअप इंडिया पात्रता:** DPIIT नियमों के अनुसार केवल प्राइवेट लिमिटेड कंपनी, LLP या पंजीकृत पार्टनरशिप ही स्टार्टअप इंडिया मान्यता के लिए पात्र हैं—प्रोप्राइटरशिप नहीं।\n\n"
                    "जब आप अपनी व्यवसाय गतिविधि और शहर बताएंगे, तो मैं संबंधित पंजीकरण और पात्रता की जांच कर सकता हूँ।",
                )
            else:
                src_map = {
                    "fssai": "FSSAIAgent",
                    "gst": "GSTAgent",
                    "udyam": "MSMEUdyamAgent",
                    "msme": "MSMEUdyamAgent",
                    "dgft": "DGFTAgent",
                    "iec": "DGFTAgent",
                    "startup india": "StartupIndiaAgent",
                    "dpcc": "EnvironmentAgent",
                    "epf": "LabourAgent",
                }
                matched_agent = next(
                    (a for kw, a in src_map.items() if kw in low_q), None
                )
                if matched_agent == "GSTAgent":
                    answer = tr(
                        "GST (Goods and Services Tax) registration is the tax registration for Indian businesses supplying goods or services once they exceed applicable turnover thresholds or trigger mandatory rules (such as interstate taxable supplies or e-commerce marketplace sales), or when opted into voluntarily.\n\n"
                        "For a normal GST registration, you keep your Principal Place of Business details and address proof ready for the GSTN portal. If you share your business activity, city, and whether you sell offline or online, I can check GST applicability for your business (SAMVAY prepares local guidance and mock drafts only and does not submit government filings).",
                        "GST (Goods and Services Tax) registration woh tax registration hai jo India mein goods ya services supply karne wale businesses par laagu hota hai jab annual turnover limit paar ho, interstate/online marketplace rules trigger hon, ya aap voluntary apply karein.\n\n"
                        "Normal GST registration ke liye aapke Principal Place of Business ka address aur proof lagta hai (GSTN). Apni business activity, shehar aur online/offline sales batayein toh main check kar sakta hoon ki aapko GST ki zaroorat hai ya nahi (SAMVAY sirf local guidance aur mock draft deta hai, filing nahi karta).",
                        "GST (वस्तु एवं सेवा कर) पंजीकरण भारत में माल या सेवाएं प्रदान करने वाले व्यवसायों के लिए आवश्यक कर पंजीकरण है, जब वार्षिक टर्नओवर सीमा पार हो, अंतर-राज्य या ई-कॉमर्स नियम लागू हों, या आप स्वैच्छिक आवेदन करें।\n\n"
                        "सामान्य GST पंजीकरण के लिए व्यवसाय के मुख्य स्थान (Principal Place of Business) का पता और प्रमाण तैयार रखना होता है (स्रोत: GSTN)। अपनी गतिविधि, शहर और बिक्री माध्यम साझा करें, तो मैं आपके व्यवसाय के लिए इसकी उपयुक्तता जांच सकता हूँ (SAMVAY केवल स्थानीय तैयारी में मदद करता है, आवेदन जमा नहीं करता)।",
                    )
                elif matched_agent and matched_agent in SOURCES:
                    s = SOURCES[matched_agent]
                    answer = tr(
                        f"**{s['authority']} — {s['title']}**: {s['excerpt']}. ({s['notes']} SAMVAY prepares local guidance and mock drafts only and does not file applications.)",
                        f"**{s['authority']} — {s['title']}**: {s['excerpt']}. ({s['notes']})",
                        f"**{s['authority']} — {s['title']}**: {s['excerpt']}।",
                    )
                else:
                    answer = tr(
                        "I can explain Indian business entity options, startup vs. MSME structures, pre-start planning factors, GST, FSSAI, MSME Udyam, municipal trade licensing, EPF thresholds, pollution consent, DGFT IEC, and Startup India eligibility. What specific concept or question would you like me to break down?",
                        "Main Indian business structures, startup vs MSME, pre-start planning factors, GST, FSSAI, MSME Udyam, Municipal trade rules, EPF, pollution consent, DGFT IEC aur Startup India ke baare mein detail mein samjha sakta hoon. Aap kis topic par jaankari chahte hain?",
                        "मैं भारतीय व्यवसाय संरचनाओं, स्टार्टअप बनाम MSME, शुरुआती योजना के पहलुओं, GST, FSSAI, उद्यम, नगर निगम नियम, EPF, प्रदूषण सहमति, DGFT IEC और स्टार्टअप इंडिया के बारे में विस्तार से समझा सकता हूँ। आप किस विषय पर जानना चाहते हैं?",
                    )
        elif conv_goal == "business_exploration":
            answer = tr(
                "Let's explore your options step by step before deciding on registrations or entity setup. A few helpful questions to narrow things down:\n\n"
                "- **Direction:** Are you leaning toward trading/retail, services/consulting, food, digital/software, or manufacturing?\n"
                "- **Operating Model:** Do you plan to start online, from home, or from a commercial location, and in which city or state?\n"
                "- **Scale & Budget:** Are you starting solo on a lean budget or planning partners, hiring, or outside funding?\n\n"
                "Share whichever thoughts come to mind—we can compare paths clearly without jumping into checklists.",
                "Chaliye pehle aapke business options ko step-by-step explore karte hain:\n\n"
                "- **Kshetra:** Aap retail/trading, services/consulting, food, digital, ya manufacturing mein se kis disha mein soch rahe hain?\n"
                "- **Model aur Shehar:** Online, home-based, ya commercial space—aur kis shehar/rajya mein shuru karne ka vichar hai?\n"
                "- **Scale aur Budget:** Akele lean budget se shuru karenge ya team/funding plan hai?\n\n"
                "Jo bhi aapke mind mein hai share karein, hum bina kisi pressure ke options compare karenge.",
                "आइए पंजीकरण में जाने से पहले आपके व्यावसायिक विकल्पों को चरणबद्ध तरीके से समझें:\n\n"
                "- **दिशा:** क्या आप खुदरा/ट्रेडिंग, सेवा/कंसल्टिंग, खाद्य, डिजिटल या विनिर्माण के बारे में सोच रहे हैं?\n"
                "- **मॉडल और स्थान:** क्या आप ऑनलाइन, घर से, या व्यावसायिक दुकान/कार्यालय से शुरू करना चाहते हैं, और किस शहर/राज्य में?\n"
                "- **पैमाना और बजट:** क्या आप अकेले कम पूंजी से शुरुआत करेंगे या टीम और निवेश की योजना है?\n\n"
                "अपने विचार साझा करें—हम बिना किसी अनावश्यक चेकलिस्ट के विकल्पों की तुलना कर सकते हैं।",
            )
        elif conv_goal == "conversation":
            active_pending = None if stale else last.get("pending")
            known_act = (
                snap["facts"].get("activity")
                or (
                    last.get("refs", {}).get("activity", {}).get("value")
                    if not stale
                    else None
                )
            )
            if active_pending == "preparation":
                answer = tr(
                    "Got it — keeping your current business details intact. To move forward with your food registration check, do you prepare/bake the products yourself or resell packaged items?",
                    "Theek hai — aapki maujooda business details surakshit hain. Food registration check aage badhane ke liye batayein: kya aap products khud banate/bake karte hain ya packaged items resell karte hain?",
                    "ठीक है — आपकी वर्तमान व्यावसायिक जानकारी सुरक्षित है। खाद्य पंजीकरण जांच आगे बढ़ाने के लिए बताएं: क्या आप उत्पाद स्वयं बनाते/बेक करते हैं या पैकेट बंद सामान बेचते हैं?",
                )
            elif active_pending == "premises":
                answer = tr(
                    "Understood — keeping your business details and earlier answers intact. Whenever you're ready, let me know if this will be operated from home or a commercial premises so we can narrow down local trade and FSSAI checks.",
                    "Samajh gaya — aapki ab tak ki business details aur answers saved hain. Jab ready hon batayein ki kaam ghar se chalega ya commercial shop/space se, taaki aage ke checks poore ho sakein.",
                    "समझ गया — आपकी अब तक की व्यावसायिक जानकारी सहेजी हुई है। आगे के नियम जांचने के लिए कृपया बताएं कि यह काम घर से होगा या किसी कमर्शियल दुकान/परिसर से।",
                )
            elif active_pending or known_act:
                pending_label = (
                    active_pending.replace("_", " ") if active_pending else "remaining operating details"
                )
                act_note = f" for your {known_act}" if known_act else ""
                answer = tr(
                    f"Got it — your existing business context{act_note} is still saved and unchanged. Whenever you'd like to continue, please share your {pending_label} or ask a specific registration question.",
                    f"Theek hai — aapki business details{act_note} abhi bhi surakshit hain. Jab chahein apni {pending_label} share karein ya koi registration sawaal poochein.",
                    "ठीक है — आपकी व्यावसायिक जानकारी सुरक्षित है। जब आप तैयार हों, कृपया शेष विवरण साझा करें या कोई पंजीकरण प्रश्न पूछें।",
                )
            else:
                answer = tr(
                    "I'm here whenever you'd like help with Indian business planning, registration requirements, document checks, or compliance drafts. How can I assist you?",
                    "Main Indian business planning, registration rules, document checks ya compliance drafts mein madad ke liye taiyar hoon. Batayein main kya madad kar sakta hoon?",
                    "मैं भारतीय व्यवसाय योजना, पंजीकरण आवश्यकताओं, दस्तावेज़ जांच या अनुपालन ड्राफ्ट में मदद के लिए तैयार हूँ। बताएं मैं आपकी क्या सहायता कर सकता हूँ?",
                )
        else:
            answer = tr(
                "SAMVAY is focused specifically on Indian business registration, planning, and compliance preparation (not general coding or trivia). Tell me what business question you have, what activity you are exploring or running, or ask about GST, FSSAI, MSME Udyam, Municipal, Labour, Environment, DGFT, or Startup India.",
                "SAMVAY sirf Indian business registration, planning aur compliance preparation ke liye bana hai (general coding ya trivia ke liye nahi). Apna business sawaal poochein, activity batayein, ya GST, FSSAI, Udyam, Municipal, Labour, Environment, DGFT ya Startup India ke baare mein jaanein.",
                "SAMVAY केवल भारतीय व्यवसाय पंजीकरण, योजना और अनुपालन तैयारी के लिए केंद्रित है (सामान्य कोडिंग या अन्य विषयों के लिए नहीं)। अपना व्यावसायिक प्रश्न पूछें, गतिविधि बताएं, या GST, FSSAI, उद्यम, नगर निगम, श्रम, पर्यावरण, DGFT या स्टार्टअप इंडिया के बारे में पूछें।",
            )
    elif info["third"]:
        answer = tr(
            "I kept that separate from your business. Describe the activity without personal details.",
            "Yeh aapki profile mein save nahi hua. Bina personal details ke activity batayein.",
            "मैंने इसे आपकी व्यवसाय प्रोफ़ाइल से अलग रखा है। व्यक्तिगत विवरण के बिना व्यवसाय की गतिविधि बताएं।",
        )
    elif provisional_clarify:
        if (
            cil_decision.intent == "compliance_check"
            and not facts
            and not cil_decision.provisional_facts
        ):
            pending = "activity"
            answer = "\n\n".join(
                [
                    tr(
                        "I can check GST, FSSAI, MSME Udyam, Municipal, Labour, Environment, DGFT, and Startup India requirements, verify documents, and simulate scenarios.",
                        "Main GST, FSSAI, MSME Udyam, Municipal, Labour, Environment, DGFT aur Startup India checks, document verification aur scenario comparison mein madad kar sakta hoon.",
                        "मैं GST, FSSAI, MSME उद्यम, नगर निगम, श्रम, पर्यावरण, DGFT और स्टार्टअप इंडिया की जांच, दस्तावेज़ सत्यापन और परिदृश्य तुलना में मदद कर सकता हूँ।",
                    ),
                    tr(
                        "What does your business do? (This identifies which central and local regulators apply.)",
                        "Aapka business kya karta hai?",
                        "आपका व्यवसाय क्या काम करता है? (इससे यह तय होता है कि कौन-से लाइसेंस और नियम लागू होंगे।)",
                    ),
                ]
            )
        else:
            pending = cil_decision.next_pending_field or last_pending
            if cil_decision.required_clarification and not hi:
                answer = sanitize_outbound_text(
                    cil_decision.required_clarification, sensitive_local
                )
            elif cil_decision.provisional_facts:
                pr0 = cil_decision.provisional_facts[0]
                answer = tr(
                    f"I noted '{pr0.value}' tentatively for {pr0.field.replace('_', ' ')} — please confirm with 'yes' or state the exact option so I can update your checklist.",
                    f"Maine {pr0.field.replace('_', ' ')} ke liye '{pr0.value}' tentative note kiya hai — kripya 'haan' keh kar confirm karein ya sahi details batayein.",
                    f"मैंने {pr0.field.replace('_', ' ')} के लिए '{pr0.value}' को अस्थायी रूप से नोट किया है — कृपया 'हाँ' कहकर पुष्टि करें या सटीक विवरण बताएं।",
                )
            else:
                answer = tr(
                    "Could you confirm what you'd like to update before I change your active business details?",
                    "Kripya confirm karein ki aap kaunsi business details update karna chahte hain?",
                    "कृपया पुष्टि करें कि आप कौन-सी व्यावसायिक जानकारी अपडेट करना चाहते हैं?",
                )
    else:
        ctx["f"] = snap["facts"]
        ctx["evidence"] = verify(snap["facts"], docs)
        if (
            "DocumentIntelligenceAgent" in agents
            and "DocumentIntelligenceAgent" not in cached_artifacts
            and "DocumentVerificationAgent" in agents
        ):
            out = call("DocumentIntelligenceAgent", buffered=True)
            if out is None:
                failed_agents.append("DocumentIntelligenceAgent")
            else:
                artifacts["DocumentIntelligenceAgent"] = out
        wave1_specs = [
            (a, None) for a in agents if a in SOURCES and a not in resumed
        ]
        for name in (
            "DocumentIntelligenceAgent",
            "DocumentVerificationAgent",
            "RegulatoryDNAAgent",
            "ComplianceDominoAgent",
            "SchemeDiscoveryAgent",
            "GovernmentLanguageTranslatorAgent",
            "ComplianceReminderAgent",
            "RegulatoryDigitalTwinAgent",
        ):
            if name not in agents or name in artifacts:
                continue
            if name in cached_artifacts:
                artifacts[name] = cached_artifacts[name]
                continue
            if name == "RegulatoryDigitalTwinAgent":
                if info["scenario"] is None:
                    info["scenario"] = {}
                wave1_specs.append((name, {"changes": info["scenario"]}))
            else:
<<<<<<< HEAD
                wave1_specs.append((name, None))
        if wave1_specs:
            wave1_out = [None] * len(wave1_specs)
            with ThreadPoolExecutor(
                max_workers=max(1, min(4, limit("MAX_CONCURRENT_DEPARTMENTS", 2)))
            ) as pool:
                future_map = {
                    pool.submit(call, name, override, True): (idx, name)
                    for idx, (name, override) in enumerate(wave1_specs)
                }
                for fut in as_completed(future_map):
                    idx, name = future_map[fut]
                    try:
                        wave1_out[idx] = fut.result()
                    except Exception:  # noqa: BLE001 - isolate worker failure
                        emit(
                            AgentResult(
                                agent_id=name,
                                task_id=uid(),
                                task_status="failed",
                                retryable=True,
                            ),
                            buffered=True,
                        )
                        wave1_out[idx] = None
                    flush_events()
            for (name, _), out in zip(wave1_specs, wave1_out):
                if out is None:
                    failed_agents.append(name)
                elif name in SOURCES:
                    checks.append(out)
                else:
                    artifacts[name] = out
        checks = eligibility(checks + list(resumed.values()))["items"]
        ctx["checks"] = checks
        ctx["open_checks"] = [
            x["agent"] for x in checks if x["missing"] or x["status"] == "unresolved"
        ]
        if "ZeroFormIntelligenceAgent" in agents:
            if "ZeroFormIntelligenceAgent" in cached_artifacts:
                artifacts["ZeroFormIntelligenceAgent"] = cached_artifacts[
                    "ZeroFormIntelligenceAgent"
                ]
            else:
                out = call("ZeroFormIntelligenceAgent", buffered=True)
                if out is None:
                    failed_agents.append("ZeroFormIntelligenceAgent")
                else:
                    artifacts["ZeroFormIntelligenceAgent"] = out
        if "ZeroFormIntelligenceAgent" in artifacts:
            ctx["draft"] = artifacts["ZeroFormIntelligenceAgent"]
        if "RegistrationEligibilityAgent" in agents:
            out = call("RegistrationEligibilityAgent", buffered=True)
            if out is None:
                failed_agents.append("RegistrationEligibilityAgent")
            else:
                artifacts["RegistrationEligibilityAgent"] = out
        if "IndependentAuditAgent" in agents:
            audit_override = (
                {
                    "checks": [
                        screen(a, snap["facts"], hi=hi, deva=deva)
                        for a in departments(snap["facts"])
                    ]
                }
                if not checks and snap["facts"]
                else None
            )
            out = call("IndependentAuditAgent", audit_override, buffered=True)
            if out is None:
                failed_agents.append("IndependentAuditAgent")
            else:
                artifacts["IndependentAuditAgent"] = out
        has_location = bool(facts.get("city") or facts.get("state"))
        non_delhi = (
            has_location
            and facts.get("city", "").lower() != "delhi"
            and facts.get("state", "").lower() != "delhi"
        )
        essential_missing = list(
            dict.fromkeys(
                k
                for x in checks
                if x["kind"] in ("mandatory", "conditional")
                for k in x["missing"]
                if k not in facts
                and k not in skipped_fields
                and not (x["source"] is None and has_location and k not in ("city", "state"))
                and not (non_delhi and k == "authority")
            )
        )
        explicit_req_agents = set(_cil_explicit_topics(text)) | (
            {item["agent"]} if item.get("agent") else set()
        )
        fallback_checks = [
            x
            for x in checks
            if x["kind"] != "optional" or x["agent"] in explicit_req_agents
        ]
        fallback_missing = (
            ["activity"]
            if "activity" not in facts and "activity" not in skipped_fields
            else []
        ) + [
            k
            for k in eligibility(fallback_checks)["missing"]
            if k not in facts
            and k not in skipped_fields
            and k != "activity"
            and not (non_delhi and k == "authority")
        ]
        missing = essential_missing or fallback_missing
        if not checks and facts and not item.get("agent") and not ids and not info.get("scenario"):
            onboarding_order = (
                "activity",
                "city",
                "premises",
                "channel",
                "investment",
                "employees",
            )
            onboarding_missing = [
                k
                for k in onboarding_order
                if k not in facts and k not in skipped_fields
            ]
            if onboarding_missing:
                missing = onboarding_missing
        if (
            not missing
            and targeted_dept_only
            and last_pending
            and last_pending not in facts
            and last_pending not in skipped_fields
        ):
            missing = [last_pending]
=======
                data = call(name)
            if name == "ZeroFormIntelligenceAgent":
                ctx["draft"] = data
            artifacts[name] = data
        if "IndependentAuditAgent" in agents:
            audited = call("IndependentAuditAgent")
            artifacts["IndependentAuditAgent"] = audited
        missing = eligibility(checks)["missing"]
        # Only change the conversation prompts. Eligibility still needs actuals.
        if planning and "turnover" in missing:
            missing = [k for k in missing if k not in ("turnover", "period")]
            if "forecast" not in facts and not defer_forecast:
                missing.append("forecast")
>>>>>>> origin/Ai-ka-aloo-paratha
        if not facts and not missing:
            missing = ["activity"]
        cil_authoritative_pending = (
            cil_decision.next_pending_field
            if cil_decision.next_pending_field and cil_decision.next_pending_field in missing
            else None
        )
        skip_priority = (
            item.get("agent")
            in (
                "GovernmentLanguageTranslatorAgent",
                "ComplianceReminderAgent",
                "RegulatoryDigitalTwinAgent",
                "ZeroFormIntelligenceAgent",
                "IndependentAuditAgent",
            )
            and not item["think"]
        ) or bool(
            cil_mode in ("groq", "gemini", "ollama") and cil_authoritative_pending
        )
        master_decision, mode = (
            (None, "local")
            if skip_priority or len([k for k in FIELDS if k in missing]) <= 1
            else gateway.choose_decision(
                "MasterMediatorAgent",
                missing,
                facts.get("activity"),
                True,
                context=prompt_ctx(ctx),
            )
        )
        selected = (
            cil_authoritative_pending
            if (cil_mode in ("groq", "gemini", "ollama") and cil_authoritative_pending)
            else (master_decision.field if master_decision else None)
        )
        if master_decision and any(
            (
                master_decision.findings,
                master_decision.evidence,
                master_decision.uncertainties,
                master_decision.missing_information,
                master_decision.recommendations,
                master_decision.follow_up_question,
                master_decision.reasoning,
            )
        ):
            with emit_lock:
                specialist_decisions["MasterMediatorAgent"] = master_decision.model_dump(
                    exclude_none=True
                )
        if mode != "local":
            activity.append(
                {
                    "agent": "MasterMediatorAgent",
                    "mode": mode,
                    "status": "completed",
                }
            )
        priority = next(
            (
                a.get("priority")
                for a in artifacts.values()
                if a.get("priority") in missing
            ),
            None,
        )
        pending = (
            selected
            or priority
            or (info.get("priority") if info.get("priority") in missing else None)
            or next(iter(missing), None)
        )
        if not selected and "preparation" in missing and "premises" in missing:
            pending = "premises" if hi else "preparation"
        activity_name = facts.get("activity", "")
        questions = {
            "supplies": tr(
                f"At your {example}, will you only sell items like locks and screws, offer paid fitting too, or only provide services?"
                if example == "hardware shop" else "Do you sell goods, provide services, or do both?",
                "Aap sirf samaan bechenge, fitting jaisi paid services denge, ya dono?",
            ),
            "channel": tr("Will you sell in person, online, or both?", "Dukaan se bechenge, online ya dono?"),
            "states": tr("Which states will you sell to?", "Kin states mein bechenge?"),
            "address": tr("What is the main business address?", "Business ka main address kya hai?"),
            "period": tr("Which financial year do those sales cover?", "Ye sales kis financial year ki hain?"),
            "city": tr("Which city is the premises in?", "Business kis shehar mein hai?"),
            "authority": tr("Which local authority covers the address?", "Address kis local authority ke andar hai?"),
            "employees": tr("How many people work for you?", "Kitne log kaam karte hain?"),
            "worker_type": tr("Are they direct employees, contract staff, or both?", "Direct employees hain, contract staff ya dono?"),
            "state": tr("Which state is the business in?", "Business kis state mein hai?"),
            "process": tr("What work happens at the site, such as dyeing or printing?", "Site par dyeing, printing ya aur kya kaam hota hai?"),
            "discharge": tr("Does the process generate wastewater?", "Kya kaam se wastewater nikalta hai?"),
            "category": tr("Has the pollution board confirmed an industry category?", "Pollution board ne kaunsi industry category confirm ki hai?"),
            "trade": tr("Are you importing, exporting, or both?", "Import karenge, export ya dono?"),
            "exemption": tr("Has DGFT confirmed an IEC exemption for you?", "DGFT ne IEC ki chhoot confirm ki hai?"),
            "entity": tr("How is the business set up, for example an LLP or company?", "Business LLP, company ya kis type ka hai?"),
            "innovation": tr("What makes your product or business model different?", "Product ya business model mein kya naya hai?"),
            "formation": tr("Was the enterprise formed from an existing business?", "Kya enterprise kisi existing business se bana hai?"),
            "forecast": tr(
                "Roughly how much do you expect to sell in your first year (in INR)? You can say “skip” if you're unsure.",
                "Pehle saal mein lagbhag kitne rupaye ki sales ki ummeed hai? Pata nahi toh “skip” likhein.",
            ),
            "activity": tr(
                "What does your business do? (This identifies which central and local regulators apply.)",
                "Aapka business kya karta hai?",
                "आपका व्यवसाय क्या काम करता है? (इससे यह तय होता है कि कौन-से लाइसेंस और नियम लागू होंगे।)",
            ),
            "preparation": tr(
                (
                    "Do you bake the products yourself or resell them?"
                    if activity_name == "bakery"
                    else "Do you prepare the food products yourself or resell packaged items?"
                )
                + " This decides your FSSAI registration or license category.",
                "Aap khud banate hain ya resell karte hain?",
                (
                    "क्या आप बेकरी उत्पाद स्वयं बनाते हैं या पैकेट बंद सामान बेचते हैं? इससे FSSAI पंजीकरण या लाइसेंस की श्रेणी तय होती है।"
                    if activity_name == "bakery"
                    else "क्या आप खाद्य उत्पाद स्वयं तैयार करते हैं या पैकेट बंद सामान बेचते हैं? इससे FSSAI पंजीकरण या लाइसेंस की श्रेणी तय होती है।"
                ),
            ),
            "premises": tr(
                "Is this a home or commercial premises? (Premises type determines local trade and FSSAI requirements.)",
                "Aap bakery ghar se chalayenge ya commercial shop se?"
                if activity_name == "bakery"
                else (
                    f"Aap {activity_name} ka kaam ghar se chalayenge ya commercial jagah se?"
                    if activity_name
                    else "Aapka kaam ghar se chalega ya commercial jagah se?"
                ),
                (
                    "क्या आप यह बेकरी घर से चलाएंगे या किसी कमर्शियल दुकान/परिसर से? परिसर के प्रकार से ट्रेड लाइसेंस और FSSAI नियम तय होते हैं।"
                    if activity_name == "bakery"
                    else "क्या आप यह व्यवसाय घर से चलाएंगे या किसी कमर्शियल दुकान/कार्यालय से? परिसर के प्रकार से स्थानीय नियम तय होते हैं।"
                ),
            ),
            "city": tr(
                "Which city is your business located in? (Required to check local municipal rules.)",
                "Aapka business kis shehar (city) mein hai?",
                "आपका व्यवसाय किस शहर में स्थित है? (स्थानीय नगर निगम नियम जांचने के लिए आवश्यक है।)",
            ),
            "state": tr(
                "Which state is this premises located in?",
                "Yeh premises kis state mein hai?",
                "यह परिसर किस राज्य में स्थित है?",
            ),
            "authority": tr(
                "Which local municipal authority covers your premises (for example, MCD in Delhi)?",
                "Aapke area ki local municipal authority kaunsi hai (jaise Delhi mein MCD)?",
                "आपके परिसर पर कौन-सा स्थानीय नगर निगम प्राधिकरण लागू होता है (जैसे दिल्ली में MCD)?",
            ),
            "address": tr(
                "What is the principal business address or shop number? (Needed for the GST Principal Place of Business draft.)",
                "Business ka main address ya shop number kya hai?",
                "व्यवसाय का मुख्य पता या दुकान नंबर क्या है? (GST मुख्य व्यवसाय स्थान ड्राफ्ट के लिए आवश्यक है।)",
            ),
            "turnover": tr(
                "What was your actual annual turnover and for which financial year? (A forecast stays separate and determines threshold bands.)",
                "Actual turnover kitna tha aur kis financial year ka? Forecast alag rahega.",
                "आपका वास्तविक वार्षिक टर्नओवर कितना था और किस वित्तीय वर्ष का? (अनुमानित टर्नओवर अलग रखा जाता है और इससे लाइसेंस सीमा तय होती है।)",
            ),
            "period": tr(
                "Which financial year does this turnover apply to (for example, FY 2025-26)?",
                "Yeh turnover kis financial year ka hai (jaise FY 2025-26)?",
                "यह टर्नओवर किस वित्तीय वर्ष का है (उदाहरण के लिए, FY 2025-26)?",
            ),
            "investment": tr(
                "What is your plant and equipment investment in INR? (Used for optional MSME Udyam classification.)",
                "Plant aur equipment mein kitna investment hai?",
                "संयंत्र और उपकरण (plant & equipment) में आपका निवेश कितने रुपये है? (वैकल्पिक उद्यम वर्गीकरण के लिए आवश्यक।)",
            ),
            "employees": tr(
                "How many employees or workers do you have? (Establishes whether the 20-worker EPF screen applies.)",
                "Aapke paas kul kitne employees ya workers hain?",
                "आपके पास कुल कितने कर्मचारी या कामगार हैं? (इससे तय होता है कि 20 कर्मचारियों वाली EPF सीमा लागू होती है या नहीं।)",
            ),
            "worker_type": tr(
                "Are your workers permanent, contract, or part-time?",
                "Workers permanent hain, contract par hain, ya part-time?",
                "क्या आपके कर्मचारी स्थायी (permanent), कॉन्ट्रैक्ट पर, या पार्ट-टाइम हैं?",
            ),
            "supplies": tr(
                "Do you supply goods, services, or both?",
                "Aap goods supply karte hain, services, ya dono?",
                "आप माल (goods) की आपूर्ति करते हैं, सेवाओं (services) की, या दोनों की?",
            ),
            "channel": tr(
                "Do you sell offline, online, or through e-commerce? (Online marketplaces carry specific GST triggers.)",
                "Aap offline bechte hain, online, ya e-commerce ke through?",
                "आप ऑफलाइन बेचते हैं, ऑनलाइन, या ई-कॉमर्स के माध्यम से? (ई-कॉमर्स पर अलग GST नियम लागू हो सकते हैं।)",
            ),
            "states": tr(
                "Which state(s) do you supply or operate in? (Interstate supply affects GST registration.)",
                "Aap kin states mein supply ya operate karte hain?",
                "आप किन राज्यों में आपूर्ति या संचालन करते हैं? (अंतर-राज्य आपूर्ति से GST नियम प्रभावित होते हैं।)",
            ),
            "trade": tr(
                "Are you importing, exporting, or both?",
                "Aap import karte hain, export, ya dono?",
                "क्या आप आयात (import) करते हैं, निर्यात (export), या दोनों?",
            ),
            "exemption": tr(
                "Does a specific import/export exemption apply to your goods?",
                "Kya aapke goods par koi import/export exemption laagu hoti hai?",
                "क्या आपके माल पर कोई विशेष आयात-निर्यात छूट लागू होती है?",
            ),
            "process": tr(
                "What manufacturing or industrial process does the unit run? (Needed for pollution consent classification.)",
                "Unit mein kaunsa manufacturing ya industrial process hota hai?",
                "इकाई में कौन-सी निर्माण या औद्योगिक प्रक्रिया होती है? (प्रदूषण सहमति श्रेणी जांचने के लिए आवश्यक।)",
            ),
            "discharge": tr(
                "Does the process generate wastewater/effluent or zero discharge?",
                "Kya process se wastewater/effluent nikalta hai ya no discharge hai?",
                "क्या इस प्रक्रिया से अपशिष्ट जल (effluent) निकलता है या जीरो डिस्चार्ज है?",
            ),
            "category": tr(
                "Has the unit been classified under the White, Green, Orange, or Red pollution category?",
                "Kya unit White, Green, Orange, ya Red pollution category mein aati hai?",
                "क्या इकाई को White, Green, Orange, या Red प्रदूषण श्रेणी में वर्गीकृत किया गया है?",
            ),
            "entity": tr(
                "What is your legal entity type (LLP, private limited, partnership, or proprietorship)?",
                "Aapki business entity ka type kya hai (LLP, private limited, partnership, ya proprietorship)?",
                "आपके व्यवसाय की कानूनी इकाई का प्रकार क्या है (LLP, प्राइवेट लिमिटेड, पार्टनरशिप, या प्रोप्राइटरशिप)?",
            ),
            "innovation": tr(
                "Does the business work on a new or improved product, process, or scalable model?",
                "Kya aapka business kisi naye ya behtar product, process, ya scalable model par kaam karta hai?",
                "क्या आपका व्यवसाय किसी नए या बेहतर उत्पाद, प्रक्रिया, या स्केलेबल मॉडल पर काम करता है?",
            ),
            "formation": tr(
                "Is this a newly incorporated entity or a reconstruction of an existing business?",
                "Kya yeh nayi entity hai ya purane business ka reconstruction?",
                "क्या यह एक नई निगमित इकाई है या किसी मौजूदा व्यवसाय का पुनर्गठन?",
            ),
        }
<<<<<<< HEAD
        def _safe_followup(raw_q):
            if not raw_q or not isinstance(raw_q, str):
                return ""
            cleaned = sanitize_public_text(
                re.sub(r"\b(\w+)Agent\b", r"\1", raw_q).strip()
            )
            if (
                not cleaned
                or len(cleaned) > 240
                or ("mcd" in cleaned.lower() and non_delhi)
            ):
                return ""
            return cleaned

        structured_fq = ""
        if pending:
            owner_candidates = [
                "MasterMediatorAgent",
                *(
                    x["agent"]
                    for x in checks
                    if pending in (x.get("missing") or [])
=======
        food_activity = facts.get("activity")
        if food_activity == "restaurant":
            questions["preparation"] = tr(
                "Will your restaurant prepare and serve food on-site, or only resell packaged food?",
                "Restaurant mein khana wahin prepare/serve hoga ya sirf packaged food resell hoga?",
            )
            questions["premises"] = tr(
                "Will the restaurant operate from commercial premises?",
                "Restaurant commercial premises se chalega?",
            )
        elif food_activity == "cafe":
            questions["preparation"] = tr(
                "Will your cafe prepare drinks or food on-site, or only resell packaged items?",
                "Cafe mein drinks ya food wahin prepare honge, ya sirf packaged items resell honge?",
            )
        elif food_activity == "confectionery":
            questions["preparation"] = tr(
                "Will you make sweets or desserts yourself, or resell packaged products?",
                "Mithai ya desserts khud banayenge, ya packaged products resell karenge?",
            )
        elif food_activity == "catering":
            questions["preparation"] = tr(
                "Will you prepare the catered food yourself or resell food prepared by another business?",
                "Catering ka khana khud prepare karenge ya kisi aur business ka prepared food resell karenge?",
            )
        question = (
            questions.get(
                pending,
                tr(
                    f"Please specify {pending} for this check.",
                    f"Is check ke liye {pending} batayein.",
>>>>>>> origin/Ai-ka-aloo-paratha
                ),
                *(aid for aid in specialist_decisions if aid != "MasterMediatorAgent"),
            ]
            for aid in dict.fromkeys(owner_candidates):
                dec = specialist_decisions.get(aid)
                if not dec:
                    continue
                if dec.get("field") == pending or aid != "MasterMediatorAgent":
                    cand_fq = _safe_followup(dec.get("follow_up_question"))
                    if cand_fq:
                        structured_fq = cand_fq
                        break

        question = (
            (
                structured_fq
                if structured_fq and pending not in ("preparation", "premises")
                else questions.get(
                    pending,
                    structured_fq
                    or tr(
                        f"Could you share your {pending.replace('_', ' ')} so I can complete this check?",
                        f"Is check ko poora karne ke liye {pending.replace('_', ' ')} batayein.",
                        f"इस जांच को पूरा करने के लिए कृपया अपना {pending.replace('_', ' ')} बताएं।",
                    ),
                )
            )
            if pending
            else structured_fq
        )
<<<<<<< HEAD
        dept_labels = {
            "FSSAIAgent": "FSSAI",
            "MSMEUdyamAgent": "MSME / Udyam",
            "GSTAgent": "GST",
            "MunicipalAgent": "Municipal",
            "LabourAgent": "Labour / EPF",
            "EnvironmentAgent": "Environment",
            "DGFTAgent": "DGFT",
            "StartupIndiaAgent": "Startup India",
        }
        node_labels = dept_labels | {
            "RegistrationEligibilityAgent": "Eligibility Checklist",
            "DocumentIntelligenceAgent": "Document Extraction",
            "DocumentVerificationAgent": "Document Verification",
            "ZeroFormIntelligenceAgent": "Application Draft",
            "RegulatoryDNAAgent": "Business Profile",
            "RegulatoryDigitalTwinAgent": "Scenario Simulation",
            "ComplianceDominoAgent": "Impact Analysis",
            "SchemeDiscoveryAgent": "Schemes & Opportunities",
            "GovernmentLanguageTranslatorAgent": "Notice Translation",
            "ComplianceReminderAgent": "Compliance Reminders",
            "IndependentAuditAgent": "Readiness Audit",
            "evidence": "document evidence",
            "draft": "application draft",
            "audit": "readiness audit",
            "alerts": "compliance alerts",
            "worker_type": "worker type",
            "forecast_period": "forecast period",
        }

        def clean_label(token):
            return node_labels.get(token, token.replace("_", " "))

        field_hi_labels = {
            "activity": "व्यवसाय गतिविधि",
            "premises": "परिसर",
            "city": "शहर",
            "state": "राज्य",
            "preparation": "निर्माण तरीका",
            "turnover": "टर्नओवर",
            "investment": "निवेश",
            "employees": "कर्मचारी संख्या",
            "worker_type": "कर्मचारी प्रकार",
            "address": "पता",
            "channel": "बिक्री माध्यम",
            "states": "संचालन राज्य",
            "trade": "व्यापार प्रकार",
            "entity": "कानूनी इकाई",
            "innovation": "नवाचार",
            "formation": "गठन विवरण",
        }
        activity_hi_labels = {
            "bakery": "बेकरी",
            "food": "खाद्य व्यवसाय",
            "restaurant": "रेस्टोरेंट",
            "catering": "कैटरिंग",
            "manufacturing": "निर्माण इकाई",
            "retail": "खुदरा व्यापार",
            "services": "सेवा व्यवसाय",
        }
        city_hi_labels = {
            "Kanpur": "कानपुर",
            "Delhi": "दिल्ली",
            "Meerut": "मेरठ",
            "Noida": "नोएडा",
            "Lucknow": "लखनऊ",
            "Bengaluru": "बेंगलुरु",
            "Mumbai": "मुंबई",
            "Pune": "पुणे",
            "Jaipur": "जयपुर",
        }

        def fmt_field(k):
            return field_hi_labels.get(k, k.replace("_", " ")) if deva else k.replace("_", " ")

        def fmt_check(x):
            label = dept_labels.get(x["agent"], x["agent"])
            msg = x["message"]
            city_name = facts.get("city") or facts.get("state")
            if x["status"] == "unresolved" and not x["source"]:
                if x["agent"] == "MunicipalAgent":
                    if city_name:
                        muni_hint = (
                            "local municipal body (BBMP)"
                            if city_name.lower() == "bengaluru"
                            else f"{city_name} municipal corporation"
                        )
                        hi_city = city_hi_labels.get(city_name, city_name)
                        msg = tr(
                            f"Municipal rules for {city_name} are outside the verified local database (currently only Delhi MCD is covered). Check your {muni_hint} and State Shop & Establishment Act for trade licensing.",
                            f"{city_name} ke municipal rules verified database mein nahi hain (abhi sirf Delhi MCD covered hai). Trade license ke liye apni local municipal authority aur Shop & Establishment rules check karein.",
                            f"{hi_city} के स्थानीय नगर निगम नियम इस सत्यापित डेटाबेस में शामिल नहीं हैं (वर्तमान में केवल दिल्ली MCD के नियम सत्यापित हैं)। ट्रेड लाइसेंस के लिए अपने शहर के नगर निगम और शॉप एंड एस्टैब्लिशमेंट अधिनियम के अंतर्गत जांच करें।",
                        )
                    else:
                        msg += tr(
                            " Check your local municipal body and Shop & Establishment Act for trade licensing.",
                            " Apne city ke local municipal office ya Shop & Establishment rules check karein.",
                            " अपने शहर के स्थानीय नगर निगम कार्यालय या शॉप एंड एस्टैब्लिशमेंट नियमों की जांच करें।",
                        )
                elif x["agent"] == "EnvironmentAgent":
                    if city_name:
                        msg = tr(
                            f"Pollution consent rules for {city_name} are outside the verified local database (currently only Delhi DPCC is covered). Check your State Pollution Control Board (SPCB) for Consent to Establish/Operate.",
                            f"{city_name} ke pollution rules verified database mein nahi hain (abhi sirf Delhi DPCC covered hai). Consent to Establish/Operate ke liye apne State Pollution Control Board (SPCB) se check karein.",
                            f"{city_name} के लिए प्रदूषण नियंत्रण नियम इस सत्यापित डेटाबेस में शामिल नहीं हैं (वर्तमान में केवल दिल्ली DPCC के नियम सत्यापित हैं)। स्थापना/संचालन सहमति (CTE/CTO) के लिए अपने राज्य प्रदूषण नियंत्रण बोर्ड (SPCB) से जांच करें।",
                        )
                    else:
                        msg += tr(
                            " Check your State Pollution Control Board (SPCB) for Consent to Establish/Operate.",
                            " Apne State Pollution Control Board (SPCB) se Consent to Establish/Operate check karein.",
                            " स्थापना/संचालन सहमति के लिए अपने राज्य प्रदूषण नियंत्रण बोर्ड (SPCB) से जांच करें।",
                        )
            return f"{label} — {msg}"

        explicit_agents = set(turn_intent.get("topics", [])) | (
            {item["agent"]} if item.get("agent") else set()
        )
        prev_checks = {} if stale else (last.get("checks") or {})
        is_followup = bool(
            not stale
            and prev_checks
            and not item.get("agent")
            and not ids
            and not info.get("scenario")
        )
        ack_lines = []
        if is_followup or added_keys or corrected_keys or (turn_intent.get("uncertain") and last_pending):
            for ck in corrected_keys:
                ack_lines.append(
                    tr(
                        f"Updated {ck.replace('_', ' ')} from {old_facts[ck]} to {facts[ck]} — refreshed applicable checks for the updated detail.",
                        f"{ck.replace('_', ' ')} ko {old_facts[ck]} se badal kar {facts[ck]} kar diya hai — naye details ke hisaab se checks update ho gaye hain.",
                        f"{fmt_field(ck)} को {city_hi_labels.get(str(old_facts[ck]), old_facts[ck])} से बदलकर {city_hi_labels.get(str(facts[ck]), facts[ck])} कर दिया गया है — नई जानकारी के अनुसार जांच अपडेट कर दी गई है।",
                    )
                )
            if "forecast" in added_keys:
                ack_lines.append(
                    tr(
                        f"Noted your projected forecast ({facts['forecast']:,} INR) — kept separate from actual turnover.",
                        f"Aapka projected forecast ({facts['forecast']:,} INR) note kar liya hai — actual turnover se alag rakha hai.",
                        f"आपका अनुमानित टर्नओवर ({facts['forecast']:,} INR) दर्ज कर लिया गया है — इसे वास्तविक टर्नओवर से अलग रखा गया है।",
                    )
                )
            if "investment" in added_keys:
                ack_lines.append(
                    tr(
                        f"Noted your planned budget / investment of {facts['investment']:,} INR — retained for optional MSME Udyam micro classification (threshold up to ₹2.5 crore in plant and equipment).",
                        f"Aapka planned budget / investment ({facts['investment']:,} INR) note kar liya hai — yeh optional MSME Udyam check ke liye save rahega.",
                        f"आपका नियोजित बजट / निवेश ({facts['investment']:,} INR) दर्ज कर लिया गया है — इसका उपयोग वैकल्पिक MSME उद्यम जांच के लिए किया जाएगा।",
                    )
                )
            other_added = [
                k
                for k in added_keys
                if k not in ("forecast", "investment") and k not in corrected_keys
            ]
            if other_added and (is_followup or turn_intent.get("goal") != "business_onboarding"):
                added_str = ", ".join(k.replace("_", " ") for k in other_added)
                added_str_hi = ", ".join(fmt_field(k) for k in other_added)
                ack_lines.append(
                    tr(
                        f"Added {added_str} — updated relevant compliance checks accordingly.",
                        f"Profile mein {added_str} jod diya hai aur checks update kiye hain.",
                        f"प्रोफ़ाइल में {added_str_hi} जोड़ा गया है और संबंधित अनुपालन जांच अपडेट कर दी गई है।",
                    )
                )
            elif is_followup and info.get("changes") and not ack_lines:
                confirmed_details = ", ".join(
                    k.replace("_", " ")
                    for k in info["changes"]
                    if k not in ("state", "supplies", "forecast_period")
                )
                if confirmed_details:
                    ack_lines.append(
                        tr(
                            f"Noted your {confirmed_details} context — keeping your existing profile details and compliance checks in sync.",
                            f"Aapki {confirmed_details} details note kar li hain — maujooda profile aur checks update rakhe hain.",
                            f"आपका {confirmed_details} विवरण सहेजा हुआ है — मौजूदा प्रोफ़ाइल और जांच अद्यतन रखी गई हैं।",
                        )
                    )
            if (
                turn_intent.get("uncertain")
                and last_pending
                and last_pending not in added_keys
                and last_pending not in corrected_keys
            ):
                ack_lines.append(
                    tr(
                        f"No problem — we will leave {last_pending.replace('_', ' ')} open for now.",
                        f"Koi baat nahi — {last_pending.replace('_', ' ')} ko abhi open rakhte hain.",
                        f"कोई बात नहीं — अभी के लिए {fmt_field(last_pending)} को खुला छोड़ देते हैं।",
                    )
                )

        def check_changed(x):
            old = prev_checks.get(x["agent"])
            if (
                x["agent"] in ("MunicipalAgent", "EnvironmentAgent")
                and any(k in ("city", "state") for k in (*added_keys, *corrected_keys))
            ):
                return True
            return (
                not old
                or old.get("message") != x.get("message")
                or old.get("status") != x.get("status")
                or old.get("kind") != x.get("kind")
            )

        if "RegistrationEligibilityAgent" in artifacts:
            ordered = artifacts["RegistrationEligibilityAgent"]["items"]
            if ordered:
                relevant = [
                    x
                    for x in ordered
                    if x["kind"] in ("mandatory", "conditional")
                    or x["status"] == "inapplicable"
                    or x["agent"] in explicit_agents
                    or item.get("agent") == "RegistrationEligibilityAgent"
                ]
                if not relevant:
                    relevant = ordered
                lines = list(ack_lines)
                subtype = turn_intent.get("subtype") or activity_name
                if checks and subtype and not is_followup:
                    loc = f" ({facts['city']})" if facts.get("city") else ""
                    hi_sub = activity_hi_labels.get(subtype, subtype)
                    hi_loc = (
                        f" ({city_hi_labels.get(facts['city'], facts['city'])})"
                        if facts.get("city")
                        else ""
                    )
                    lines.append(
                        tr(
                            f"Guidance for your {subtype}{loc}:",
                            f"Aapke {subtype}{loc} ke liye guidance:",
                            f"आपके {hi_sub}{hi_loc} के लिए अनुपालन मार्गदर्शन:",
                        )
                    )
                lines.extend(
                    f"{i}. {fmt_check(x)}" for i, x in enumerate(relevant, 1)
                )
            else:
                lines = [
                    tr(
                        "Share your business activity and city to build an eligibility checklist.",
                        "Eligibility checklist ke liye business activity aur city batayein.",
                    )
                ]
                if item.get("agent") == "RegistrationEligibilityAgent":
                    question = ""
        else:
            lines = list(ack_lines)
            subtype = turn_intent.get("subtype") or activity_name
            show_checks = [
                x
                for x in checks
                if (
                    x["kind"] in ("mandatory", "conditional")
                    or x["status"] == "inapplicable"
                    or x["agent"] in explicit_agents
                )
                and (
                    not is_followup
                    or check_changed(x)
                    or x["agent"] in explicit_agents
                )
            ]
            if checks and subtype and not is_followup:
                loc = f" ({facts['city']})" if facts.get("city") else ""
                hi_sub = activity_hi_labels.get(subtype, subtype)
                hi_loc = (
                    f" ({city_hi_labels.get(facts['city'], facts['city'])})"
                    if facts.get("city")
                    else ""
                )
                lines.append(
                    tr(
                        f"Guidance for your {subtype}{loc}:",
                        f"Aapke {subtype}{loc} ke liye guidance:",
                        f"आपके {hi_sub}{hi_loc} के लिए अनुपालन मार्गदर्शन:",
                    )
                )
            lines.extend(fmt_check(x) for x in show_checks)
            if not is_followup and len(lines) <= (1 if (checks and subtype) else 0):
                lines.extend(fmt_check(x) for x in checks[:2])
            if (
                checks
                and pending
                and not activity_conflict_mode
                and (
                    (not is_followup and len(show_checks) >= 2)
                    or ("city" in added_keys and show_checks)
                )
                and any(x["status"] == "unresolved" for x in show_checks)
            ):
                lines.append(
                    tr(
                        "Why this matters & what happens next: Confirming your missing operating details resolves which registrations apply cleanly and lets SAMVAY prepare your review checklist and local mock draft in Compliance (no government filing is performed).",
                        "Aage kya hoga: Baki details milne par yeh confirm hoga ki kaunse registrations laagu hote hain aur SAMVAY Compliance mein aapka mock review draft taiyar kar sakega.",
                        "आगे क्या होगा: शेष विवरण मिलने पर यह स्पष्ट हो जाएगा कि कौन-से पंजीकरण लागू होते हैं और SAMVAY अनुपालन में समीक्षा के लिए स्थानीय मॉक ड्राफ्ट तैयार कर सकेगा।",
                    )
                )
            unshown_optional = [
                x
                for x in checks
                if x["kind"] == "optional"
                and x["status"] != "inapplicable"
                and x not in show_checks
                and x["message"] not in " ".join(lines)
            ]
            if unshown_optional and not is_followup:
                lines.append(
                    tr(
                        "Udyam and recognition checks are optional opportunities.",
                        "Udyam ya recognition ka check optional hai.",
                        "उद्यम (Udyam) और स्टार्टअप इंडिया मान्यता वैकल्पिक अवसर हैं।",
                    )
                )
        if activity_conflict_mode == "additional":
            lines.insert(
                0,
                tr(
                    f"Confirmed business protection: Your active profile (v{snap['version']}) remains set to {confirmed_act} and was NOT modified. To track {new_act_input} as a separate business, add a new business workspace in My Business (+ New business). Previewing what {new_act_input} would involve:",
                    f"Aapki confirmed profile (v{snap['version']}) {confirmed_act} par surakshit hai aur badli nahi gayi hai. Alag business ke liye My Business mein naya workspace banayein. {new_act_input} ka preview:",
                    f"आपकी पुष्ट प्रोफ़ाइल (v{snap['version']}) {confirmed_act} के लिए सुरक्षित है और बदली नहीं गई है। अलग व्यवसाय के लिए My Business में नया प्रोफ़ाइल जोड़ें।",
                ),
            )
        elif activity_conflict_mode == "ambiguous_confirmed":
            lines.insert(
                0,
                tr(
                    f"Confirmed profile notice: Your active Business Passport (v{snap['version']}) is confirmed for **{confirmed_act}**, so I did not overwrite it with **{new_act_input}**. Please confirm whether **{new_act_input}** is a correction to your current business, a separate additional business (which belongs in My Business), or a what-if simulation. Summary of {new_act_input} implications:",
                    f"Aapki confirmed profile (v{snap['version']}) **{confirmed_act}** par set hai, isliye maine **{new_act_input}** ko silently overwrite nahi kiya. Batayein kya yeh correction hai, naya alag business hai, ya scenario comparison?",
                    f"आपका पुष्ट बिज़नेस पासपोर्ट (v{snap['version']}) **{confirmed_act}** के लिए सेट है, इसलिए मैंने इसे **{new_act_input}** से बदला नहीं है। कृपया बताएं कि यह सुधार है, एक अलग नया व्यवसाय है, या केवल तुलना परिदृश्य है।",
                ),
            )
            question = ""
        elif not checks and not ids and not info.get("scenario") and not item.get("agent") and facts:
            label_act = turn_intent.get("subtype") or activity_name or "business"
            if turn_intent.get("goal") == "business_onboarding" and not lines:
                lines.append(
                    tr(
                        f"I can help prepare the registration and compliance steps for your {label_act}. Before running department checks, I need a few core details: operating city/state (determines local municipal rules), whether it is commercial, home-based, or online/offline (determines GST triggers), and planned budget or headcount (checks optional Udyam or EPF applicability).",
                        f"Main aapke {label_act} ke registrations aur compliance steps ki taiyari mein madad kar sakta hoon. Department checks se pehle kuch zaroori jaankari chahiye: shehar/state (local municipal rules ke liye), shop/home aur online/offline model (GST triggers ke liye), aur budget ya staff count (Udyam aur EPF ke liye).",
                        f"मैं आपके {label_act} के पंजीकरण और अनुपालन की तैयारी में मदद कर सकता हूँ। विभागीय जांच शुरू करने से पहले मुझे कुछ मुख्य विवरण चाहिए: शहर/राज्य (स्थानीय नियमों के लिए), परिसर व ऑनलाइन/ऑफलाइन बिक्री माध्यम (GST के लिए), और बजट या कर्मचारी संख्या (उद्यम/EPF के लिए)।",
                    )
                )
            elif ack_lines and not checks:
                lines.append(
                    tr(
                        "Next step: Once you add your business activity and operating city (if not shared yet), SAMVAY will run only the relevant department checks cleanly.",
                        "Agla kadam: Business activity aur city share karne par SAMVAY sirf zaroori department checks run karega.",
                        "अगला कदम: व्यवसाय गतिविधि और शहर साझा करने के बाद SAMVAY केवल संबंधित विभागीय जांच चलाएगा।",
                    )
                )
        if "SchemeDiscoveryAgent" in artifacts and (
            not is_followup or "SchemeDiscoveryAgent" in explicit_agents
        ):
            scheme_msgs = [
                fmt_check(op)
                for op in artifacts["SchemeDiscoveryAgent"].get("opportunities", [])
                if op["message"] not in " ".join(lines)
            ]
            lines.extend(scheme_msgs)
=======
        lines = [x["message"] for x in checks if x.get("message")]
        if (question or planning) and (last.get("pending") in info["refs"] or info.get("opening") or skipping or wants_steps) and personal:
            # Keep changed advice and the final summary, skip unchanged interim guidance.
            previous = last.get("checks", {})
            lines = [
                x["message"] for x in checks if x.get("message")
                and previous.get(x["agent"], {}).get("message") != x["message"]
            ]
>>>>>>> origin/Ai-ka-aloo-paratha
        if (
            item["think"]
            and "ComplianceDominoAgent" in artifacts
            and artifacts["ComplianceDominoAgent"].get("affected")
        ):
            domino_labels = list(
                dict.fromkeys(
                    clean_label(n)
                    for n in artifacts["ComplianceDominoAgent"]["affected"]
                )
            )
            lines.append(
                tr("Downstream impact: ", "Iske aage asar: ") + ", ".join(domino_labels)
            )
        if (
            agents
            and not ids
            and not checks
            and item["agent"] == "DocumentIntelligenceAgent"
            and not docs
        ):
            lines = [
                tr(
                    "Attach a PDF or a photo for a local document check.",
                    "Local check ke liye PDF ya photo lagayein.",
                )
            ]
            question = ""
        if not ids and changes and checks and not is_followup:
            lines.append(
                tr(
                    "Based on proposed details. Confirm them before relying on the checklist.",
                    "Yeh proposed details par hai. Checklist ke liye pehle confirm karein.",
                    "यह प्रस्तावित विवरण पर आधारित है। चेकलिस्ट पर निर्भर करने से पहले इनकी पुष्टि करें।",
                )
            )
        def current_audit():
            premises_docs = [x for x in docs if x["scope"] == "premises"]
            premises_ev = (
                ctx["evidence"]
                if not any(x["scope"] == "task" for x in docs) and not changes
                else verify(snap["facts"], premises_docs)
            )
<<<<<<< HEAD
            snap_depts = departments(snap["facts"])
            if not changes and {x["agent"] for x in checks} >= set(snap_depts):
                by_agent = {x["agent"]: x for x in checks}
                snap_checks = [by_agent[a] for a in snap_depts]
            else:
                snap_checks = [screen(a, snap["facts"]) for a in snap_depts]
            with db() as d:
                existing = records(d, b, "draft")
            overrides = (
                existing[0]["edits"]
                if existing and existing[0]["version"] == snap["version"]
                else {}
            )
            draft = form(snap, premises_ev, overrides)
            draft["revision"] = (
                existing[0].get("revision", 0)
                if existing and existing[0]["version"] == snap["version"]
                else 0
            )
            return audit(snap, snap_checks, premises_ev, draft)

        def clean_blocker(blocker):
            text_b = blocker
            for raw_id, lbl in node_labels.items():
                text_b = text_b.replace(raw_id, lbl)
            return text_b.replace(" • ", ": ")

        if "IndependentAuditAgent" == item["agent"] or re.search(
=======
        if ("IndependentAuditAgent" in agents or item["agent"] == "IndependentAuditAgent") and re.search(
>>>>>>> origin/Ai-ka-aloo-paratha
            r"\b(audit|readiness)\b", text, re.IGNORECASE
        ):
            review_audit = current_audit()
            artifacts["IndependentAuditAgent"] = review_audit
            lines = [
                tr("Review status: ", "Review ka status: ") + review_audit["status"]
            ] + [clean_label(clean_blocker(b)) for b in review_audit["blockers"][:3]]
            question = ""
        if "RegulatoryDigitalTwinAgent" in artifacts and not info["scenario"]:
            lines = [
                tr(
                    "Which change should I simulate? Try a city or a turnover amount.",
                    "Kya badal kar dekhein? City ya turnover batayein.",
                )
            ]
            question = ""
            if need_capacity:
                pending = "twin_capacity"
                lines = [tr("What is the proposed production quantity and unit, for example 100 kg/day?",
                            "Nayi production quantity aur unit batayein, jaise 100 kg/day.")]
        elif "RegulatoryDigitalTwinAgent" in artifacts:
<<<<<<< HEAD
            twin_data = artifacts["RegulatoryDigitalTwinAgent"]
            city = info["scenario"].get("city", "")
=======
            city = info["scenario"].get("additional_city") or info["scenario"].get("city", "")
>>>>>>> origin/Ai-ka-aloo-paratha
            city = city if re.fullmatch("[A-Za-z ]+", city) else ""
            lines = [
                tr(
                    "I saved a separate scenario. Your current profile is unchanged.",
                    "Simulation alag save hui. Aapki confirmed profile same hai.",
                )
            ]
<<<<<<< HEAD
            delta_parts = []
            for label_key, heading in (
                ("new", tr("New", "Naye")),
                ("changed", tr("Changed", "Badle")),
                ("removed", tr("Removed", "Hate")),
                ("unresolved", tr("Needs review", "Check karein")),
            ):
                vals = twin_data.get(label_key) or []
                if vals:
                    delta_parts.append(
                        f"{heading}: {', '.join(clean_label(v) for v in vals)}"
                    )
            if delta_parts:
                lines.append(" · ".join(delta_parts))
=======
            simulation = artifacts["RegulatoryDigitalTwinAgent"]
            if "additional_city" in info["scenario"] and simulation.get("right"):
                origin = snap["facts"].get("city") or tr("Your existing outlet", "Purani branch")
                lines.append(tr(f"{origin} stays open. The additional outlet is in {city}.",
                                f"{origin} chalu rahega. Nayi branch {city} mein hai."))
            if simulation.get("right"):
                gaps = simulation["right"]["gaps"]
                if gaps:
                    lines.append(tr("Still needed", "Abhi baaki") + f" ({city or 'scenario'}) · " + ", ".join(gaps))
                lines.extend(simulation["warnings"])
                lines.append(tr("Open Digital Twin for the side-by-side comparison.",
                                "Dono results dekhne ke liye Digital Twin kholein."))
            else:
                lines = [tr("The simulation could not be checked. Review the inputs and reporting year.",
                            "Simulation check nahi hui. Inputs aur financial year dekhein.")]
>>>>>>> origin/Ai-ka-aloo-paratha
            question = ""
        elif ids:
            lines = [
                tr(
                    "Local consistency check only.",
                    "Yeh sirf local consistency check hai.",
                )
            ]
            if all(x["scope"] == "task" for x in docs if x["id"] in ids):
                selected_docs = [x for x in docs if x["id"] in ids]
                lines.append(
                    tr(
                        "Task only. Files are removed after this check.",
                        "Sirf is check ke liye. Iske baad file hata di jayegi.",
                    )
                )
                lines.append(
                    ", ".join(
                        x["kind"] + " (" + str(x["pages"]) + " pages)"
                        for x in selected_docs
                    )
                )
                question = tr(
                    "Try a clearer scan."
                    if any(x["unreadable"] for x in selected_docs)
                    else "",
                    "Scan clear nahi hai."
                    if any(x["unreadable"] for x in selected_docs)
                    else "",
                )
                if ctx["evidence"]["conflicts"]:
                    question = tr(
                        "A field differs from your passport. Review the premises in Documents.",
                        "Passport se value alag hai. Documents mein premises check karein.",
                    )
            elif ctx["evidence"]["conflicts"]:
                question = tr(
                    "Is this a correction, a move or an extra premises?",
                    "Yeh correction hai, shift hua hai ya extra premises hai?",
                )
            elif any(x["unreadable"] for x in docs if x["id"] in ids):
                question = tr("Please supply a clearer scan.", "Clear scan bhejein.")
            else:
                question = tr(
                    "Allow future premises checks in Documents if appropriate.",
                    "Aage reuse ke liye Documents mein permission dein.",
                )
        elif re.search("pending|unfinished", text, re.IGNORECASE):
<<<<<<< HEAD
            remaining = [clean_blocker(b) for b in current_audit()["blockers"]]
            pending_line = tr("Pending review — ", "Review baaki hai — ") + ", ".join(
                remaining or ["none"]
            )
            lines = (lines + [pending_line]) if info["changes"] else [pending_line]
=======
            with db() as d:
                current = pack(d, b)
            remaining = current["audit"]["blockers"]
            lines = [
                tr("Pending review â€” ", "Review baaki hai â€” ")
                + ", ".join(remaining or ["none"])
            ]
>>>>>>> origin/Ai-ka-aloo-paratha
        elif "ZeroFormIntelligenceAgent" in artifacts:
            lines = [
                tr(
                    "Your mock draft is available in Compliance (for local preparation only—SAMVAY does not file government applications).",
                    "Mock draft Compliance mein dekhein (yeh sirf local preparation ke liye hai—SAMVAY portal par submit nahi karta).",
                    "आपका मॉक ड्राफ्ट अनुपालन (Compliance) में उपलब्ध है (यह केवल स्थानीय तैयारी के लिए है—SAMVAY सरकारी पोर्टल पर आवेदन जमा नहीं करता)।",
                )
            ]
            if (
                turn_intent.get("goal") == "draft_prefill"
                and "IndependentAuditAgent" in artifacts
            ):
                audit_res = artifacts["IndependentAuditAgent"]
                lines.append(
                    tr("Review status: ", "Review ka status: ")
                    + audit_res["status"]
                    + (
                        " — "
                        + ", ".join(clean_blocker(b) for b in audit_res["blockers"][:3])
                        if audit_res["blockers"]
                        else ""
                    )
                )
            question = ""
        elif re.search("reconcil", text, re.IGNORECASE):
            lines = [
                tr(
                    "Prepare your sales register, purchase register and return extracts for the period. Live GST matching is unavailable.",
                    "Period ke sales, purchase registers aur return extracts taiyar rakhein. Live GST matching available nahi hai.",
                )
            ]
        for a in ("GovernmentLanguageTranslatorAgent", "ComplianceReminderAgent"):
            if a in artifacts:
<<<<<<< HEAD
                msg = artifacts[a]["message"]
                if item.get("agent") == a or not checks:
                    lines = [msg]
                    question = ""
                else:
                    lines.append(msg)
        if not facts and not checks and not ids and not artifacts and not failed_agents:
            lines = [
                tr(
                    "I can check GST, FSSAI, MSME Udyam, Municipal, Labour, Environment, DGFT, and Startup India requirements, verify documents, and simulate scenarios.",
                    "Main GST, FSSAI, MSME Udyam, Municipal, Labour, Environment, DGFT aur Startup India checks, document verification aur scenario comparison mein madad kar sakta hoon.",
                )
            ]
        elif not lines and not question and not failed_agents:
            if facts:
                known_summary = ", ".join(
                    f"{k.replace('_', ' ')}: {v}"
                    for k, v in facts.items()
                    if k not in ("state", "supplies", "forecast_period")
                )
                lines = [
                    tr(
                        f"Captured details ({known_summary}). Share any remaining operational specifics (like city, sales channel, or actual turnover) when ready for a full readiness review.",
                        f"Yeh details note kar li hain ({known_summary}). Poori readiness review ke liye city, channel ya turnover batayein.",
                        f"यह विवरण सहेज लिए गए हैं ({known_summary})। पूर्ण जांच के लिए शहर, बिक्री माध्यम या टर्नओवर साझा करें।",
                    )
                ]
            else:
                lines = [
                    tr(
                        "Share your business activity and city to begin a structured readiness check.",
                        "Shuru karne ke liye apna business aur city batayein.",
                        "जांच शुरू करने के लिए अपनी व्यवसाय गतिविधि और शहर बताएं।",
                    )
                ]
        if failed_agents:
            failed_labels = ", ".join(clean_label(a) for a in failed_agents)
            lines.append(
                tr(
                    f"Could not complete {failed_labels} right now; no assumptions were made for those checks.",
                    f"{failed_labels} abhi poora nahi ho saka; bina poori jaanch ke koi result assume nahi kiya gaya.",
                    f"{failed_labels} की जांच अभी पूरी नहीं हो सकी; इन विभागों के लिए कोई अनुमान नहीं लगाया गया है।",
                )
            )
        lines = list(dict.fromkeys(lines))
        if checks or specialist_decisions:
            ordered_dec_agents = [
                *(
                    x["agent"]
                    for x in checks
                    if x["kind"] in ("mandatory", "conditional")
                ),
                "MasterMediatorAgent",
                *(
                    x["agent"]
                    for x in checks
                    if x["kind"] not in ("mandatory", "conditional")
                ),
                *(
                    aid
                    for aid in specialist_decisions
                    if aid not in {x["agent"] for x in checks}
                    and aid != "MasterMediatorAgent"
                ),
            ]
            seen_items = {
                re.sub(r"\W+", " ", line.lower()).strip()
                for line in lines
            }
            struct_findings, struct_recs, struct_uncs = [], [], []
            for aid in dict.fromkeys(ordered_dec_agents):
                dec = specialist_decisions.get(aid)
                if not dec:
                    continue
                for dest, key in (
                    (struct_findings, "findings"),
                    (struct_recs, "recommendations"),
                    (struct_uncs, "uncertainties"),
                ):
                    for item_text in dec.get(key) or []:
                        cleaned_item = re.sub(
                            r"\b(\w+)Agent\b", r"\1", str(item_text).strip()
                        )
                        if non_delhi and "mcd" in cleaned_item.lower():
                            continue
                        norm = re.sub(r"\W+", " ", cleaned_item.lower()).strip()
                        if cleaned_item and norm and norm not in seen_items:
                            seen_items.add(norm)
                            dest.append(cleaned_item)
            if struct_findings and not is_followup and not ids and not info.get("scenario"):
                lines.append(
                    tr("Key findings: ", "Mukhya baatein: ", "मुख्य निष्कर्ष: ")
                    + "; ".join(struct_findings[:2])
                )
            if struct_recs and not ids and not info.get("scenario") and not activity_conflict_mode:
                lines.append(
                    tr(
                        "Recommended next steps: ",
                        "Agla sujhav: ",
                        "अनुशंसित अगले कदम: ",
                    )
                    + "; ".join(struct_recs[:2])
                )
            if struct_uncs and not ids and not info.get("scenario"):
                lines.append(
                    tr(
                        "Needs confirmation / open gaps: ",
                        "Confirm karne ke liye / khuli baatein: ",
                        "पुष्टि के लिए / शेष विवरण: ",
                    )
                    + "; ".join(struct_uncs[:2])
                )
        else:
            struct_findings, struct_recs, struct_uncs = [], [], []
=======
                lines = [artifacts[a]["message"]]
                question = ""
        if skipping:
            lines.insert(0, tr("We can leave the sales estimate open for now.",
                               "Sales ka estimate baad mein de sakte hain."))
        if planning and info.get("opening"):
            lines.insert(0, tr(
                f"You're planning to open in {opening}. We can skip past sales for now."
                if opening.isdigit() else "You haven't opened yet. We can skip past sales for now.",
                f"Aap {opening} mein shuru karenge. Abhi pichhli sales ki zaroorat nahi hai."
                if opening.isdigit() else "Business abhi shuru nahi hua hai. Pichhli sales abhi zaroori nahi hain.",
            ))
        if planning and "forecast" in info["changes"]:
            estimate = info["changes"]["forecast"]
            lines.insert(0, tr(
                f"I'll treat ₹{estimate:,} as an estimate. The turnover check will stay open until you have actual sales.",
                f"₹{estimate:,} aapka estimate hai. Actual sales milne tak turnover check baaki rahega.",
            ))
        preparation_answer = info["changes"].get("preparation")
        if preparation_answer == "prepare":
            if facts.get("activity") == "restaurant":
                acknowledgement = tr(
                    "Got it. Your restaurant will prepare and serve food on-site.",
                    "Samajh gaya. Aapke restaurant mein khana wahin prepare aur serve hoga.",
                )
            elif facts.get("activity") == "cafe":
                acknowledgement = tr(
                    "Got it. Your cafe will prepare food or drinks on-site.",
                    "Samajh gaya. Aapke cafe mein food ya drinks wahin prepare honge.",
                )
            else:
                acknowledgement = tr(
                    "Got it. You will prepare the food/products yourself.",
                    "Samajh gaya. Aap food/products khud prepare karenge.",
                )
            lines.insert(0, acknowledgement)
        elif preparation_answer == "resale":
            lines.insert(
                0,
                tr(
                    "Got it. You plan to resell packaged products.",
                    "Samajh gaya. Aap packaged products resell karenge.",
                ),
            )
        if wants_steps and any(x.get("source") for x in checks):
            lines.insert(0, tr("Follow the numbered steps below. Enter identity details and OTPs only on the official portal.",
                               "Neeche diye steps follow karein. ID details aur OTP sirf official portal par daalein."))
        if not lines and not question:
            if personal and stage == "existing":
                kind = facts.get("activity", "")
                place = str(facts.get("city", "")).title()
                label = f"{kind} business".strip()
                if expansion == "online":
                    question = tr("Will you sell through your own website or a marketplace, and will you ship outside your state?",
                                  "Apni website ya marketplace par bechenge? Kya doosre states mein bhi bhejenge?")
                elif expansion == "premises":
                    target = branch.get("city")
                    if not target:
                        pending = "branch_city"
                        question = tr("Which city is the new location in?", "Nayi branch kis shehar mein hogi?")
                    elif "keep" not in branch:
                        pending = "branch_keep"
                        question = tr(f"Will you keep the current shop open when you open in {target}?",
                                      f"{target} mein kholne ke baad purani dukaan bhi chalu rahegi?")
                    else:
                        current = place or tr("your current shop", "purani dukaan")
                        if branch["keep"]:
                            lines = [tr(f"You'll keep the {current} shop open and add a branch in {target}." if place else f"You'll keep your current shop open and add a branch in {target}.",
                                        f"{current} ki dukaan chalu rahegi aur {target} mein ek aur branch khulegi.")]
                        else:
                            lines = [tr(f"You're moving from {current} to {target}.",
                                        f"Aap {current} se {target} shift kar rahe hain.")]
                        if kind == "bakery" and not branch.get("mode"):
                            pending = "branch_preparation"
                            question = tr(f"Will you bake on-site in {target} or only sell products made elsewhere?",
                                          f"{target} mein baking bhi hogi ya sirf bahar bane products bechenge?")
                            if last.get("pending") == pending and branch == last.get("branch"):
                                question = ""
                                lines.append(tr("The branch location is clear. The remaining detail is whether it will have a kitchen.",
                                                "Branch ki jagah clear hai. Bas kitchen ka plan baaki hai."))
                        elif branch.get("mode"):
                            lines.append(tr("Branch activity: " + ("on-site baking." if branch["mode"] == "baking" else "sales only."),
                                            "Branch ka kaam: " + ("wahin baking." if branch["mode"] == "baking" else "sirf sales.")))
                            lines.append(tr("Next, prepare the new site's address and premises documents separately.",
                                            "Ab nayi jagah ka address aur documents alag taiyar rakhein."))
                        else:
                            lines.append(tr("Prepare the new site's address and list the activities planned there.",
                                            "Nayi jagah ka address aur wahan hone wale kaam ki list taiyar rakhein."))
                elif expansion:
                    lines = [tr(f"You want to expand your existing {label}" + (f" in {place}" if place else "") + ".",
                                f"Aap apna maujooda {label} badhana chahte hain.")]
                    question = tr("Are you planning a second branch, a larger shop, or online sales?",
                                  "Doosri branch kholni hai, dukaan badi karni hai ya online bechna hai?")
                else:
                    question = tr(f"What would you like to change or check for your existing {label}?",
                                  f"Apne maujooda {label} mein kya badalna ya check karna chahte hain?")
            elif facts.get("activity"):
                question = (tr("What would you like help with before opening?", "Shuru karne se pehle kis cheez mein madad chahiye?")
                            if planning else tr("Are you already operating this business or planning to start it?",
                                                "Business pehle se chal raha hai ya shuru karne ka plan hai?"))
            else:
                lines = [
                    tr(
                        "Tell me what you would like to do, and I will help with the relevant business checks.",
                        "Aap kya karna chahte hain batayein; main uske relevant business checks mein madad karunga.",
                    )
                ]
        advisory = personal and not ids and not document_question and not (
            set(artifacts) & {"ZeroFormIntelligenceAgent", "GovernmentLanguageTranslatorAgent",
                              "ComplianceReminderAgent", "RegulatoryDigitalTwinAgent"}
        ) and not plan["greeting"]
        if advisory:
            available = [x for x in checks if x.get("source") and x.get("status") != "inapplicable"]
            if topic == "fees":
                lines = [tr("I cannot verify a live fee or processing time here. Choose the application type and location on the official portal. Check the fee preview and service timeline before paying. Track a submitted application with its reference number.",
                            "Live fee ya processing time yahan verify nahi hai. Official portal par application type aur location chunein. Payment se pehle fee aur timeline dekhein. Submit karne ke baad reference number se track karein.")]
                if any(x["agent"] == "MSMEUdyamAgent" for x in available):
                    lines.insert(0, tr("Udyam registration itself is free.", "Udyam registration free hai."))
                question = "" if available else tr("Which registration and state do you mean?", "Kaunsa registration aur state hai?")
                pending = last.get("pending")
            elif topic == "approvals" and not named:
                local_approvals = True
                lines = [tr("I cannot confirm the local permit from these details. Use **Know Your Approvals** on the National Single Window System.",
                            "In details se local permit confirm nahi hai. National Single Window System par **Know Your Approvals** kholein."),
                         tr("1. Choose your state and business activity. Answer the questions about the premises and operations.",
                            "1. State aur business activity chunein. Premises aur kaam ke sawaalon ka jawab dein."),
                         tr("2. Review the suggested central and state approvals. Confirm documents and deadlines with the issuing department. The list is indicative.",
                            "2. Suggested central aur state approvals dekhein. Issuing department se documents aur deadline confirm karein. Ye preliminary list hai.")]
                question = "" if facts.get("city") else tr("Which city is the site in?", "Site kis city mein hai?")
                pending = last.get("pending")
            elif follow_business and not checks:
                lines = [continuation(previous_topic, topic, hi)]
                question = ""
                pending = last.get("pending")
            elif topic in BUSINESS_TOPICS and (facts.get("activity") or stage or previous_topic):
                extra = advice(topic, stage, example, facts.get("city"), hi, expansion, branch)
                if topic == "expand" and not checks:
                    lines = lines + extra if expansion else extra
                else:
                    lines = extra + ([x["message"] for x in checks] if checks else [])
                    if not checks:
                        question = ""
                        pending = last.get("pending")
            elif available and (topic or launches_new_activity or named or re.search(r"register|licen[cs]e", text, re.I)):
                explanations = [portal_reason(x["agent"], hi) for x in available]
                if topic == "why":
                    lines = explanations + [x["message"] for x in checks if x not in available or not x.get("missing")]
                    question = ""
                    if not named:
                        pending = last.get("pending") or pending
                else:
                    if topic == "plan":
                        lines = advice(topic, stage, example, facts.get("city"), hi, expansion, branch) + lines
                    lines.extend(explanations)
                    if topic == "how" and last.get("pending") and not info["changes"] and not named:
                        question = ""
                        pending = last["pending"]
            elif topic and not checks and facts.get("activity") and not branch_turn:
                lines = advice("plan", stage, example, facts.get("city"), hi, expansion, branch)
                if stage:
                    question = ""
                pending = last.get("pending")
            elif topic and not facts and not checks:
                lines = [tr("Start by identifying the activity, location and change you want. A new shop and an extra branch can involve different checks.",
                            "Pehle business ka kaam, jagah aur goal samjhein. Nayi shop aur extra branch ke checks alag ho sakte hain.")]
                question = tr("What business are you starting or already running, and in which city?",
                              "Kaunsa business shuru kar rahe hain ya chala rahe hain, aur kis shehar mein?")
        if document_question:
            lines = []
            question = ""
            pending = last.get("pending") or (pending if checks else None)
            for check in checks:
                if check.get("source") and check.get("status") != "inapplicable":
                    lines.extend(document_list(check["agent"], facts, hi))
                elif check.get("message"):
                    lines.append(check["message"])
            if not lines:
                question = tr("Which application do you mean, for example FSSAI, GST or Udyam?",
                              "Kis application ke documents chahiye, jaise FSSAI, GST ya Udyam?")
            else:
                lines.append(tr("Keep IDs and OTPs private. Use the official portal for uploads.",
                                "ID aur OTP chat mein share na karein. Upload official portal par karein."))
>>>>>>> origin/Ai-ka-aloo-paratha
        if ctx["evidence"]["reused"]:
            lines.append(
                tr(
                    "Reused authorised premises evidence.",
                    "Permission wala premises proof reuse hua.",
                    "अनुमत परिसर प्रमाण का पुनः उपयोग किया गया है।",
                )
            )
<<<<<<< HEAD
        can_llm_synth = (
            bool(checks)
            and (len(checks) >= 2 or bool(specialist_decisions))
            and not ids
            and not info.get("scenario")
            and not activity_conflict_mode
            and "ZeroFormIntelligenceAgent" not in artifacts
            and not re.search(r"pending|unfinished|reconcil", text, re.IGNORECASE)
            and item.get("agent")
            not in (
                "GovernmentLanguageTranslatorAgent",
                "ComplianceReminderAgent",
                "IndependentAuditAgent",
            )
            and not any(
                x["mode"] in ("unavailable", "quota_limited") for x in activity
            )
        )
        if can_llm_synth:
            synth_lines = [
                f"{dept_labels.get(x['agent'], x['agent'])} ({x['kind']}, {x['status']}): {x['message']}"
                + (
                    f" [Source: {x['source']['authority']} — {x['source']['section']}]"
                    if x.get("source")
                    else ""
                )
                for x in checks
                if x["kind"] in ("mandatory", "conditional")
                or x["status"] == "inapplicable"
                or x["agent"] in explicit_agents
            ]
            if not synth_lines:
                synth_lines = [
                    f"{dept_labels.get(x['agent'], x['agent'])} ({x['kind']}, {x['status']}): {x['message']}"
                    for x in checks[:3]
                ]
            synth_prompt = (
                "Synthesize the verified specialist compliance findings below into one clear, natural, grounded response for an Indian business owner. "
                "Prioritize mandatory/conditional items over optional schemes, deduplicate overlapping advice, clearly distinguish verified findings from unconfirmed proposals or unresolved gaps, preserve source authority names and any reused-evidence/prototype limitations (never claim government submission or approval), never invent legal requirements, never mention internal Agent IDs or internal model reasoning, and finish with the exact next follow-up question. "
                + (
                    "Respond in natural Devanagari Hindi."
                    if deva
                    else (
                        "Respond in natural Hinglish matching the user."
                        if hi
                        else "Respond in clear, concise English."
                    )
                )
            )
            synth_context = sanitize_public_text(
                f"Activity: {facts.get('activity') or 'unspecified'}\n"
                f"Location scope: {'Delhi' if facts.get('city', '').lower() == 'delhi' else (facts.get('city') or facts.get('state') or 'unspecified')}\n"
                f"Profile state: {'confirmed v' + str(snap['version']) if not changes else 'proposed unconfirmed details (must be confirmed)'}\n"
                + (
                    "User updates acknowledged: " + " | ".join(ack_lines) + "\n"
                    if ack_lines
                    else ""
                )
                + "\n".join(synth_lines)
                + (
                    "\nFindings: " + "; ".join(struct_findings[:3])
                    if struct_findings
                    else ""
                )
                + (
                    "\nRecommendations: " + "; ".join(struct_recs[:3])
                    if struct_recs
                    else ""
                )
                + (
                    "\nUncertainties: " + "; ".join(struct_uncs[:3])
                    if struct_uncs
                    else ""
                )
                + (
                    "\nReused premises evidence: yes"
                    if ctx["evidence"]["reused"]
                    else ""
                )
                + (f"\nFollow-up question: {question}" if question else "")
            )
            safe_synth_prompt = sanitize_outbound_text(synth_prompt, sensitive_local)
            safe_synth_ctx = sanitize_outbound_text(synth_context, sensitive_local)
            ai_synth, synth_mode = gateway.respond(
                [{"role": "user", "content": safe_synth_ctx}],
                safe_synth_prompt,
                max_tokens=1100,
            )
            if ai_synth:
                ai_synth = re.sub(r"\b(\w+)Agent\b", r"\1", ai_synth).strip()
                if any(
                    x["mode"] in ("unavailable", "quota_limited") for x in activity
                ):
                    ai_synth += "\n\n" + tr(
                        "Some model steps were unavailable. Local checks used. Retry later.",
                        "Kuch model steps available nahi the. Local checks hue. Baad mein retry karein.",
                        "कुछ मॉडल चरण अनुपलब्ध थे; स्थानीय नियम-आधारित जांच का उपयोग किया गया है।",
                    )
                answer = ai_synth
                activity.append(
                    {
                        "agent": "MasterMediatorAgent",
                        "mode": synth_mode,
                        "status": "completed",
                    }
                )
            else:
                if any(
                    x["mode"] in ("unavailable", "quota_limited") for x in activity
                ):
                    lines.append(
                        tr(
                            "Some model steps were unavailable. Local checks used. Retry later.",
                            "Kuch model steps available nahi the. Local checks hue. Baad mein retry karein.",
                            "कुछ मॉडल चरण अनुपलब्ध थे; स्थानीय नियम-आधारित जांच का उपयोग किया गया है।",
                        )
                    )
                answer = "\n\n".join(x for x in [*lines, question] if x)
        else:
            if any(
                x["mode"] in ("unavailable", "quota_limited")
                for x in activity
            ):
                lines.append(
                    tr(
                        "Some model steps were unavailable. Local checks used. Retry later.",
                        "Kuch model steps available nahi the. Local checks hue. Baad mein retry karein.",
                        "कुछ मॉडल चरण अनुपलब्ध थे; स्थानीय नियम-आधारित जांच का उपयोग किया गया है।",
                    )
                )
            answer = "\n\n".join(x for x in [*lines, question] if x)
        for x in checks:
            if (x["missing"] or x["status"] == "unresolved") and (
                x["kind"] != "optional" or x["agent"] in explicit_req_agents
            ):
                pending_tasks[x["agent"]] = {
                    "status": "waiting_for_input",
                    "missing": list(x["missing"]),
                }
        for name in failed_agents:
            pending_tasks[name] = {"status": "failed", "missing": []}
        for name, res_obj in task_results.items():
            if name in SOURCES:
                continue
            if res_obj.task_status in (
                "waiting_for_input",
                "waiting_for_confirmation",
                "blocked",
            ):
                pending_tasks[name] = {
                    "status": res_obj.task_status,
                    "missing": list(res_obj.missing_facts),
                }
        if targeted_dept_only and not stale:
            resolved_now = {
                x["agent"] for x in checks if not x["missing"] and x["status"] != "unresolved"
            }
            for prev_agent, prev_meta in last_pending_tasks.items():
                if prev_agent not in pending_tasks and prev_agent not in resolved_now:
                    pending_tasks[prev_agent] = prev_meta
=======
        if execution_errors:
            lines.extend(
                name + " did not complete; its finding is unresolved and can be retried."
                for name in execution_errors
            )
        answer = "\n\n".join(x for x in [*lines, question] if x)
        if personal and not ids:
            previous = targets if document_question else (() if wants_steps or launches_new_activity else last.get("checks", {}))
            attach_guides(checks, facts, example, hi, previous)
>>>>>>> origin/Ai-ka-aloo-paratha
    with db(True) as d:
        if one(d, "select status from runs where id=?", r)["status"] != "running":
            return
        flush_events(d)
        current_docs = {(v["id"], v["revision"]) for v in files(d, b, ids)}
        if any((x["id"], x["revision"]) not in current_docs for x in docs):
            raise RuntimeError("evidence_changed")
        if snapshot(d, b)["version"] != snap["version"]:
            raise RuntimeError()
        if "RegulatoryDigitalTwinAgent" in artifacts and info["scenario"] and "right" in artifacts["RegulatoryDigitalTwinAgent"]:
            data = artifacts["RegulatoryDigitalTwinAgent"]
            data["id"] = save(d, b, "scenario", data)
        task = [x["id"] for x in docs if x["scope"] == "task"]
        if task:
            d.executemany(
                "delete from files where b=? and id=? and scope='task'",
                [(b, x) for x in task],
            )
            artifacts.pop("DocumentIntelligenceAgent", None)
            artifacts.pop("DocumentVerificationAgent", None)
        proposal = None
        if (
            not is_conv
            and not provisional_clarify
            and not activity_conflict_mode
            and changes
            and not info["third"]
<<<<<<< HEAD
            and not is_greeting
            and (info["changes"] or not info["scenario"])
=======
            and not plan["greeting"]
            and info["scenario"] is None
>>>>>>> origin/Ai-ka-aloo-paratha
        ):
            proposal = {
                "changes": changes,
                "version": snap["version"],
                "refs": refs,
                "conversation": c,
            }
            proposal["id"] = save(d, b, "proposal", proposal, c)
<<<<<<< HEAD
            pending_tasks["RegulatoryDNAAgent"] = {
                "status": "waiting_for_confirmation",
                "missing": [],
            }
        if pending or any(
            v.get("status") == "waiting_for_input" and v.get("missing")
            for v in pending_tasks.values()
        ):
            turn_task_status = "waiting_for_input"
        elif proposal or any(
            v.get("status") == "waiting_for_confirmation"
            for v in pending_tasks.values()
        ):
            turn_task_status = "waiting_for_confirmation"
=======
        state = MasterAgentState(
            trace_id=r,
            user_id=u,
            business_id=b,
            conversation_id=c,
            journey_id=c,
            client_message_id=row["client"],
            user_message=text,
            detected_language=info["lang"],
            confirmed_business_facts=snap["facts"],
            proposed_business_facts=changes,
            hypothetical_changes=info["scenario"] or {},
            snapshot_version=snap["version"],
            authorized_document_references=[x["id"] for x in docs if x["scope"] == "premises"],
            detected_intents=[execution_plan.primary_intent, *execution_plan.secondary_intents],
            execution_plan=execution_plan,
            selected_agents=agents,
            completed_tasks=[k for k, v in execution_results.items() if v["task_status"] == "completed"],
            pending_tasks=[k for k, v in execution_results.items() if v["task_status"] in ("queued", "running", "waiting_for_input")],
            blocked_tasks=[k for k, v in execution_results.items() if v["task_status"] == "blocked"],
            failed_tasks=list(execution_errors),
            agent_results=execution_results,
            missing_fields=eligibility(checks)["missing"],
            conflicts=ctx["evidence"]["conflicts"],
            pending_confirmation=proposal if "proposal" in locals() else None,
            audit_result=artifacts.get("IndependentAuditAgent"),
            final_response=answer,
            execution_budget={"steps": 24, "seconds": 45, "provider_calls_remaining": gateway.remaining},
        )
        if info["scenario"] is not None and not need_capacity:
            pending = last.get("pending")
>>>>>>> origin/Ai-ka-aloo-paratha
        result = {
            "answer": answer,
            "document_question": document_question,
            "local_approvals": local_approvals,
            "lang": info["lang"],
            "checks": checks,
            "activity": activity,
            "artifacts": artifacts,
            "proposal": proposal,
            "pending": pending,
            "pending_tasks": pending_tasks,
            "task_status": turn_task_status,
            "mode": "assisted"
            if any(x["mode"] in ("groq", "gemini", "ollama") for x in activity)
            else "limited local",
        }
        cacheable_artifacts = {
            k: v
            for k, v in artifacts.items()
            if k
            in (
                "SchemeDiscoveryAgent",
                "ZeroFormIntelligenceAgent",
                *(
                    ("DocumentIntelligenceAgent", "DocumentVerificationAgent")
                    if not task
                    else ()
                ),
            )
            and k not in pending_tasks
        }
        saved_checks = {} if stale else last.get("checks", {})
        if checks:
            merged_checks = {
                k: v
                for k, v in saved_checks.items()
                if all(
                    last.get("inputs", {}).get(f) == facts.get(f)
                    for f in (*SOURCES[k]["fields"], "city", "state")
                )
            } | {x["agent"]: x for x in checks}
        else:
            merged_checks = saved_checks
        if not info["third"]:
            keep_prior = is_conv or bool(activity_conflict_mode) or provisional_clarify
            prior_turns = list(last_semantic_summary.get("turns") or [])
            summary_act = (
                facts.get("activity")
                or (
                    last_refs.get("activity", {}).get("value")
                    if not stale
                    else None
                )
                or last_semantic_summary.get("active_activity")
                or "other"
            )
            city_sum = str(facts.get("city") or "").strip().lower()
            state_sum = str(facts.get("state") or "").strip().lower()
            loc_scope_sum = (
                "delhi"
                if (city_sum == "delhi" or state_sum == "delhi")
                else ("non_delhi" if (city_sum or state_sum) else "unspecified")
            )
            next_summary = sanitize_semantic_summary(
                {
                    "active_activity": summary_act,
                    "location_scope": loc_scope_sum,
                    "last_question_field": pending
                    or (last.get("pending") if (keep_prior and not stale) else None),
                    "last_topics": list(
                        dict.fromkeys(
                            [x["agent"] for x in checks]
                            or agents
                            or (last_semantic_summary.get("last_topics") or [])
                        )
                    ),
                    "pending_confirmation": bool(new_prov_refs or proposal),
                    "turns": [
                        *prior_turns,
                        {
                            "role": "user",
                            "intent": cil_decision.intent,
                            "topics": [a for a in agents if a in REGISTRY],
                            "asked_field": last_pending,
                            "fields": list(accepted_map),
                            "note": cil_decision.message_interpretation,
                        },
                        {
                            "role": "assistant",
                            "intent": cil_decision.intent,
                            "topics": [x["agent"] for x in checks],
                            "asked_field": pending,
                            "fields": [],
                            "note": answer[:160],
                        },
                    ],
                },
                allowed_agents=set(REGISTRY),
                sensitive_values=sensitive_local,
            )
            d.execute(
                "update conversations set checkpoint=?,stamp=? where id=?",
                (
                    seal(
                        {**last, "awaiting_capacity": need_capacity}
                        if info["scenario"] is not None else {
                            "lang": info["lang"],
                            "hi_script": hi_script if hi else None,
                            "intent": turn_intent if not keep_prior else prior_intent,
                            "refs": refs
                            if not keep_prior
                            else (last_refs if not stale else {}),
                            "provisional_refs": new_prov_refs,
                            "provisional_version": prov_version,
                            "pending_confirmation": bool(new_prov_refs or proposal),
                            "semantic_summary": next_summary,
                            "version": snap["version"],
<<<<<<< HEAD
                            "pending": (last.get("pending") if not stale else None)
                            if (is_conv or bool(activity_conflict_mode))
                            else pending,
                            "skipped_fields": (
                                last.get("skipped_fields", []) if not stale else []
                            )
                            if keep_prior
                            else skipped_fields,
                            "pending_tasks": (
                                last_pending_tasks if keep_prior else pending_tasks
                            ),
                            "task_status": turn_task_status,
                            "checks": merged_checks if not (activity_conflict_mode or provisional_clarify) else saved_checks,
                            "inputs": facts
                            if (checks and not keep_prior)
                            else ({} if stale else last.get("inputs", {})),
                            "artifacts": cacheable_artifacts
                            if not keep_prior
                            else ({} if stale else last.get("artifacts", {})),
                            "docs_sig": docs_sig,
                            "docs_facts": docs_facts,
=======
                            "separate_business_activity": separate_business_activity,
                            "pending": pending,
                            "opening": opening,
                            "business_stage": stage,
                            "example": example,
                            "advisor_topic": previous_topic if follow_business else (
                                topic if topic in BUSINESS_TOPICS else "portal" if checks else previous_topic
                            ),
                            "expansion": expansion,
                            "branch": branch,
                            "defer_forecast": defer_forecast,
                            "checks": last["checks"] if document_question and last.get("pending") and last.get("checks") else {x["agent"]: x for x in checks}
                            if checks
                            else last.get("checks", {}),
                            "inputs": facts if checks else last.get("inputs", {}),
                            "orchestration": {
                                "intents": state.detected_intents,
                                "plan": execution_plan.model_dump(),
                                "failed_tasks": state.failed_tasks,
                                "snapshot_version": snap["version"],
                            },
>>>>>>> origin/Ai-ka-aloo-paratha
                        }
                    ),
                    now(),
                    c,
                ),
            )
        d.execute(
            "update runs set result=?,status='completed' where id=?", (seal(result), r)
        )
        event(d, r, "completed", result)

