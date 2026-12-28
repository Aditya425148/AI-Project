import re
import time
from concurrent.futures import ThreadPoolExecutor

from .agents import TurnContext, audit, eligibility, execute, form
from .gateway import Gateway, limit
from .media import files, verify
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
    result = {
        "label": "MOCK READINESS • NOT FILED",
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
    ctx = {
        "text": text,
        "prior": context.reply_language,
        "pending": last.get("pending"),
        "snapshot": snap,
        "docs": docs,
        "focus": item.get("agent"),
        "thinking": item["think"],
        "attached": bool(ids),
        "edits": {},
        "draft": None,
    }
    activity = []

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
        if res.task_status == "failed":
            raise ValueError(name)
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
            field, mode = gateway.choose(
                name,
                missing,
                ctx.get("facts", res.findings.get("changes", {})).get("activity"),
            )
            res.execution_mode = mode
            if field:
                res.next_actions = [field]
            if field:
                res.findings["priority"] = field
            if name in SOURCES and field:
                res.findings["missing"].sort(key=lambda k: k != field)
        emit(res)
        return res.findings

    info = call("BusinessIntelligenceAgent")
    if item.get("agent") == "RegulatoryDigitalTwinAgent" and info["scenario"] is None:
        info["scenario"] = info["changes"]
        info["changes"] = {}
        info["refs"] = {}
    hi = info["lang"] == "hi"

    def tr(a, b):
        return b if hi else a

    refs = (
        last.get("refs", {})
        if last.get("version") == snap["version"] and not info["third"]
        else {}
    )
    refs.update(info["refs"])
    changes = {
        k: v["value"] for k, v in refs.items() if v["value"] != snap["facts"].get(k)
    }
    facts = {} if info["third"] else snap["facts"] | changes
    ctx.update(facts=facts, hi=hi, changes=changes, scenario=info["scenario"])
    plan = call("MasterMediatorAgent")
    agents = plan["plan"]
    if item["think"] and not plan["greeting"]:
        agents.extend(
            a
            for a in search(text, facts)
            if a not in agents and a in departments(facts)
        )
    if (
        not plan["greeting"]
        and not info["third"]
        and not info["scenario"]
        and (
            info["changes"]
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
        audited = call("IndependentAuditAgent")
        artifacts["IndependentAuditAgent"] = audited
        missing = eligibility(checks)["missing"]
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
        lines = [x["message"] for x in checks[:2]]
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
        if "IndependentAuditAgent" == item["agent"] or re.search(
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
        elif "RegulatoryDigitalTwinAgent" in artifacts:
            city = info["scenario"].get("city", "")
            city = city if re.fullmatch("[A-Za-z ]+", city) else ""
            lines = [
                tr(
                    "I saved a separate scenario. Your current profile is unchanged.",
                    f"Main {city} branch ka alag scenario bana raha hoon. Aapki current profile same rahegi.",
                )
            ]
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
                tr("Pending review — ", "Review baaki hai — ")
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
        if not lines and not question:
            lines = [
                tr(
                    "Review the changes or ask for a registration checklist.",
                    "Changes check karein ya registration checklist maangein.",
                )
            ]
        if ctx["evidence"]["reused"]:
            lines.append(
                tr(
                    "Reused authorised premises evidence.",
                    "Permission wala premises proof reuse hua.",
                )
            )
        if any(
            x["mode"] in ("unavailable", "quota_limited", "unverified", "budget_local")
            for x in activity
        ):
            lines.append(
                tr(
                    "Some model steps were unavailable. Local checks used. Retry later.",
                    "Kuch model steps available nahi the. Local checks hue. Baad mein retry karein.",
                )
            )
        answer = "\n\n".join(x for x in [*lines, question] if x)
    with db(True) as d:
        if one(d, "select status from runs where id=?", r)["status"] != "running":
            return
        current_docs = {(v["id"], v["revision"]) for v in files(d, b, ids)}
        if any((x["id"], x["revision"]) not in current_docs for x in docs):
            raise RuntimeError("evidence_changed")
        if snapshot(d, b)["version"] != snap["version"]:
            raise RuntimeError()
        if "RegulatoryDigitalTwinAgent" in artifacts and info["scenario"]:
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
            and (info["changes"] or not info["scenario"])
        ):
            proposal = {"changes": changes, "version": snap["version"], "refs": refs}
            proposal["id"] = save(d, b, "proposal", proposal, c)
        result = {
            "answer": answer,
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
                        {
                            "lang": info["lang"],
                            "refs": refs,
                            "version": snap["version"],
                            "pending": pending,
                            "checks": {x["agent"]: x for x in checks}
                            if checks
                            else last.get("checks", {}),
                            "inputs": facts if checks else last.get("inputs", {}),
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
