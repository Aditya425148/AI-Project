import re
import time
from concurrent.futures import ThreadPoolExecutor

from .agents import REGISTRY, AgentResult, TurnContext, audit, eligibility, execute, extract, form
from .advisor import BUSINESS_TOPICS, advice, continuation, intent, portal_reason
from .gateway import Gateway, limit
from .portal_guides import attach_guides, business_example, asks_for_documents, document_list
from .media import files, verify
from .orchestration import MasterAgentState, business_context, create_plan, ready_batches, requested_portals
from .rules import SOURCES, departments, graph, retrieve, screen, search
from .store import db, event, now, one, records, save, seal, snapshot, unseal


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
    gateway = Gateway()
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
        "pending": "twin_capacity" if last.get("awaiting_capacity") else (
            None if document_question or topic in ("why", "how", "plan") else last.get("pending")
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
    execution_results = {}
    execution_errors = {}
    execution_plan = None

    def emit(result):
        with db(True) as d:
            if one(d, "select status from runs where id=?", r)["status"] != "running":
                raise InterruptedError()
            event(
                d,
                r,
                "agent",
                result.model_dump(
                    exclude={"findings", "proposed_changes", "conflicts"}
                ),
            )
        activity.append(
            {
                "agent": result.agent_id,
                "mode": result.execution_mode,
                "status": result.task_status,
                "priority": next(iter(result.next_actions), None),
            }
        )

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
        if name != "MasterMediatorAgent":
            missing = list(res.missing_facts)
            if name == "DocumentVerificationAgent":
                missing = [x["field"] for x in res.conflicts]
            if name == "SchemeDiscoveryAgent":
                missing = eligibility(res.findings["opportunities"])["missing"]
            if name in ("ComplianceReminderAgent", "IndependentAuditAgent") and (
                item["think"] or item["agent"] == name
            ):
                missing = eligibility(ctx.get("checks", []))["missing"]
            if (
                name in ("RegulatoryDNAAgent", "ComplianceDominoAgent")
                and item["think"]
            ):
                missing = list(ctx["changes"])
            if name == "DocumentIntelligenceAgent" and not ctx["docs"]:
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
                missing = list(ctx["changes"])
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
    if (
        not plan["greeting"]
        and not info["third"]
        and not info["scenario"]
        and not branch_turn
        and not document_question
        and topic not in BUSINESS_TOPICS and topic != "approvals" and not follow_business and not named
        and (
            info["changes"]
            or signal
            or info.get("opening")
            or skipping
            or wants_steps
            or re.search(r"\b(resume|continue|pending|haan|yes)\b", text, re.IGNORECASE)
        )
    ):
        agents.extend(
            a for a in last.get("checks", {}) if a in SOURCES and a not in agents
        )
    resumed = {}
    for a, previous in last.get("checks", {}).items():
        if (
            a not in agents
            or a not in SOURCES
            or previous["missing"]
            or last.get("lang") != info["lang"]
        ):
            continue
        if previous["source"] == retrieve(a, facts) and all(
            last.get("inputs", {}).get(k) == facts.get(k) for k in SOURCES[a]["fields"]
        ):
            resumed[a] = previous
    checks = []
    local_approvals = False
    artifacts = {}
    pending = None
    if plan["greeting"]:
        answer = tr(
            "Hello! What business would you like help with?",
            "Namaste! Aapko kis business mein madad chahiye?",
        )
    elif info["third"]:
        answer = tr(
            "I kept that separate from your business. Describe the activity without personal details.",
            "Yeh aapki profile mein save nahi hua. Bina personal details ke activity batayein.",
        )
    else:
        ctx["f"] = snap["facts"]
        ctx["evidence"] = verify(snap["facts"], docs)
        with ThreadPoolExecutor(
            max_workers=max(1, min(2, limit("MAX_CONCURRENT_DEPARTMENTS", 2)))
        ) as pool:
            checks = list(
                pool.map(call, [a for a in agents if a in SOURCES and a not in resumed])
            ) + list(resumed.values())
        ctx["checks"] = checks
        for name in (
            "DocumentIntelligenceAgent",
            "DocumentVerificationAgent",
            "RegulatoryDNAAgent",
            "ComplianceDominoAgent",
            "RegistrationEligibilityAgent",
            "SchemeDiscoveryAgent",
            "GovernmentLanguageTranslatorAgent",
            "ComplianceReminderAgent",
            "RegulatoryDigitalTwinAgent",
            "ZeroFormIntelligenceAgent",
        ):
            if name not in agents:
                continue
            if name == "RegulatoryDigitalTwinAgent":
                if info["scenario"] is None:
                    info["scenario"] = {}
                ctx["changes"] = info["scenario"]
                data = call(name)
                ctx["changes"] = changes
            else:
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
        if not facts and not missing:
            missing = ["activity"]
        selected, mode = gateway.choose(
            "MasterMediatorAgent", missing, facts.get("activity"), True
        )
        if mode != "local":
            activity.append(
                {"agent": "MasterMediatorAgent", "mode": mode, "status": "completed"}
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
                "What does your business do?", "Aapka business kya karta hai?"
            ),
            "preparation": tr(
                "Do you bake the products yourself or resell them?",
                "Aap khud banate hain ya resell karte hain?",
            ),
            "premises": tr(
                "Is this a home or commercial premises?",
                "Aap bakery ghar se chalayenge ya commercial shop se?",
            ),
            "turnover": tr(
                "What was your actual annual turnover and for which financial year? A forecast stays separate.",
                "Actual turnover kitna tha aur kis financial year ka? Forecast alag rahega.",
            ),
            "investment": tr(
                "What is your plant and equipment investment in INR?",
                "Plant aur equipment mein kitna investment hai?",
            ),
        }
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
                ),
            )
            if pending
            else ""
        )
        lines = [x["message"] for x in checks if x.get("message")]
        if (question or planning) and (last.get("pending") in info["refs"] or info.get("opening") or skipping or wants_steps) and personal:
            # Keep changed advice and the final summary, skip unchanged interim guidance.
            previous = last.get("checks", {})
            lines = [
                x["message"] for x in checks if x.get("message")
                and previous.get(x["agent"], {}).get("message") != x["message"]
            ]
        if (
            plan.get("plan")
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
        if not ids and changes and checks:
            lines.append(
                tr(
                    "Based on proposed details. Confirm them before relying on the checklist.",
                    "Yeh proposed details par hai. Checklist ke liye pehle confirm karein.",
                )
            )
        if len(checks) > 2 and any(x["kind"] == "optional" for x in checks[2:]):
            lines.append(
                tr(
                    "Udyam and recognition checks are optional opportunities.",
                    "Udyam ya recognition ka check optional hai.",
                )
            )
        if ("IndependentAuditAgent" in agents or item["agent"] == "IndependentAuditAgent") and re.search(
            r"\b(audit|readiness)\b", text, re.IGNORECASE
        ):
            with db() as d:
                review = pack(d, b)
            artifacts["IndependentAuditAgent"] = review["audit"]
            lines = [
                tr("Review status: ", "Review ka status: ") + review["audit"]["status"]
            ] + review["audit"]["blockers"][:3]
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
            city = info["scenario"].get("additional_city") or info["scenario"].get("city", "")
            city = city if re.fullmatch("[A-Za-z ]+", city) else ""
            lines = [
                tr(
                    "I saved a separate scenario. Your current profile is unchanged.",
                    "Simulation alag save hui. Aapki confirmed profile same hai.",
                )
            ]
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
            with db() as d:
                current = pack(d, b)
            remaining = current["audit"]["blockers"]
            lines = [
                tr("Pending review â€” ", "Review baaki hai â€” ")
                + ", ".join(remaining or ["none"])
            ]
        elif "ZeroFormIntelligenceAgent" in artifacts:
            lines = [
                tr(
                    "Your mock draft is available in Compliance.",
                    "Mock draft Compliance mein dekhein.",
                )
            ]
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
        if ctx["evidence"]["reused"]:
            lines.append(
                tr(
                    "Reused authorised premises evidence.",
                    "Permission wala premises proof reuse hua.",
                )
            )
        if execution_errors:
            lines.extend(
                name + " did not complete; its finding is unresolved and can be retried."
                for name in execution_errors
            )
        answer = "\n\n".join(x for x in [*lines, question] if x)
        if personal and not ids:
            previous = targets if document_question else (() if wants_steps or launches_new_activity else last.get("checks", {}))
            attach_guides(checks, facts, example, hi, previous)
    with db(True) as d:
        if one(d, "select status from runs where id=?", r)["status"] != "running":
            return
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
            changes
            and not info["third"]
            and not plan["greeting"]
            and info["scenario"] is None
        ):
            proposal = {"changes": changes, "version": snap["version"], "refs": refs}
            proposal["id"] = save(d, b, "proposal", proposal, c)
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
            "mode": "assisted"
            if any(x["mode"] in ("groq", "gemini", "ollama") for x in activity)
            else "limited local",
        }
        if not info["third"]:
            d.execute(
                "update conversations set checkpoint=?,stamp=? where id=?",
                (
                    seal(
                        {**last, "awaiting_capacity": need_capacity}
                        if info["scenario"] is not None else {
                            "lang": info["lang"],
                            "refs": refs,
                            "version": snap["version"],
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

