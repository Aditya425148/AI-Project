"""Five layer workflow. Each registered capability accepts only its declared inputs."""

import re
from typing import Literal

from pydantic import BaseModel, Field

from .media import verify
from .rules import FIELDS, SOURCES, departments, graph, screen, validate
from .store import fail, uid


class TurnContext(BaseModel):
    trace_id: str
    user_id: str
    business_id: str
    conversation_id: str
    client_message_id: str
    source: str
    reply_language: str
    snapshot_id: int
    task_checkpoint: dict
    consent_scope: list[str]
    mode: str
    budget_remaining: int


class AgentRequest(BaseModel):
    agent_id: str
    task_id: str = Field(default_factory=uid)
    intent: str = "review"
    authorized_fact_refs: dict = {}
    evidence_refs: list[str] = []
    public_source_refs: list[str] = []
    rule_versions: list[str] = []
    allowed_tools: list[str]
    prerequisites: list[str] = []
    deadline: float


class AgentResult(BaseModel):
    agent_id: str
    task_id: str
    execution_mode: str = "local"
    task_status: Literal[
        "queued",
        "running",
        "waiting_for_input",
        "waiting_for_confirmation",
        "completed",
        "blocked",
        "failed",
        "cancelled",
    ] = "completed"
    applicability: (
        Literal["applicable", "inapplicable", "conditional", "unresolved"] | None
    ) = None
    findings: dict = {}
    rule_ids: list[str] = []
    source_refs: list[str] = []
    evidence_refs: list[str] = []
    missing_facts: list[str] = []
    conflicts: list[dict] = []
    proposed_changes: dict = {}
    blockers: list[str] = []
    next_actions: list[str] = []
    artifact_ids: list[str] = []
    retryable: bool = False
    purpose: str = ""
    dependencies: list[str] = Field(default_factory=list)
    required_inputs: list[str] = Field(default_factory=list)
    error: str | None = None


REGISTRY = {}


def register(name, tool, params, layer=4):
    def add(fn):
        REGISTRY[name + "Agent"] = {
            "id": name + "Agent",
            "layer": layer,
            "provider": "gemini" if layer == 3 else "groq",
            "tool": tool,
            "version": 1,
            "params": params.split(),
            "fn": fn,
        }
        return fn

    return add


def language(text, prior="en"):
    if re.search(
        r"[\u0900-\u097F]|\b(bhai|agar|kya|mein|main(?! (office|branch|business|address|location))|khol\w*|hai|hain|chahiye|mujhe|mera|meri|hun|hoon|khud|karna|kaise|batao|karo|namaste|kitna|ka|ki|ke|aur|toh|nahi|haan)\b",
        text,
        re.IGNORECASE,
    ):
        return "hi"
    if not re.search("[a-z]", text, re.IGNORECASE) or text.strip().lower() in (
        "ok",
        "yes",
        "no",
        "gst",
        "fssai",
    ):
        return prior
    return "en"


def extract(t):
    refs = {}

    def put(k, v, m):
        refs[k] = {
            "value": v,
            "span": m[0],
            "start": m.start(),
            "end": m.end(),
            "confidence": 0.9,
            "source": "user",
            "unit": "INR"
            if k in ["income", "forecast", "profit", "turnover", "investment"]
            else None,
        }

    for k, pattern, value in [
        ("activity", r"bakery|à¤¬à¥‡à¤•à¤°à¥€", "bakery"),
        ("activity", r"\brestaurants?\b", "restaurant"),
        ("activity", r"\bcafes?\b", "cafe"),
        ("activity", r"\bcatering\b", "catering"),
        ("activity", r"confectionery|confectionary|sweet(?:s)?\s+shop|mithai|dessert(?:s)?\s+shop|ice cream(?: parlou?r)?", "confectionery"),
        ("activity", r"\bfood(?:\s+(?:business|service|outlet|stall))?\b", "food"),
        ("activity", r"factory|manufacturing", "manufacturing"),
        ("activity", r"cloth(?:ing)?\s*(?:house|shop|store)?|textile|garment(?:s)?|apparel|hardware(?:\s+(?:shop|store|business))?|electricals?(?:\s+(?:shop|store))?|electronics?(?:\s+(?:shop|store))?|grocery(?:\s+(?:shop|store))?|kirana(?:\s+(?:shop|store))?|stationery(?:\s+(?:shop|store))?|furniture(?:\s+(?:shop|store))?|mobile(?:\s+phone)?(?:\s+(?:shop|store))?|retail|store", "retail"),
        ("activity", r"\b(?:open|start|launch|set up)(?:ing)?\s+(?:a|an|my|the)\s+([a-z][a-z0-9& -]{1,60}?)(?=\s+(?:in|at|with|for|and|to|which|what|where|how)\b|[,.!?]|$)", None),
        ("activity", r"\b(salon|gym|hotel|pharmacy|clinic|workshop|florist|bookshop|laundry|boutique|repair shop|consulting firm|design studio)\b", None),
        ("name", r"([\w-]+)\s+naam ki|(?:named|called|name is)\s+([\w-]+)", None),
        ("city", r"(Meerut|Noida|Delhi|Mumbai|Pune|Bengaluru|Chennai|Lucknow)", None),
        ("city", "à¤®à¥‡à¤°à¤ ", "Meerut"),
        ("city", "à¤¨à¥‹à¤à¤¡à¤¾", "Noida"),
        ("city", "à¤¦à¤¿à¤²à¥à¤²à¥€", "Delhi"),
        ("state", r"uttar pradesh|meerut|noida|à¤®à¥‡à¤°à¤ |à¤¨à¥‹à¤à¤¡à¤¾", "Uttar Pradesh"),
        ("state", r"delhi|à¤¦à¤¿à¤²à¥à¤²à¥€", "Delhi"),
        ("authority", r"\bMCD\b", "MCD"),
        ("address", r"(shop\s*(?:no\.?\s*)?\d+[a-z]?)", None),
        ("preparation", r"khud|bake (?:them|myself)|make (?:my|them)|\b(?:prepare|cook|bake|make)\b(?=.*\b(?:food|meals?|dishes|sweets?|desserts?|products?|on[- ]site|myself)\b)", "prepare"),
        ("preparation", r"\b(?:resell|resale)\b", "resale"),
        ("preparation", r"\b(?:sell|selling)\b.*\b(?:packaged|food|products|items)\b|\bpackaged (?:food|products|items)\b", "resale"),
        ("premises", r"commercial|commercial shop|à¤¦à¥à¤•à¤¾à¤¨", "commercial shop"),
        ("premises", r"home|ghar|à¤˜à¤°", "home"),
        ("occupancy", r"rented|kiraye", "rented"),
        ("employees", r"(\d+)\s*(?:employees|workers|staff|log|à¤•à¤°à¥à¤®à¤šà¤¾à¤°à¥€)", None),
        ("worker_type", r"(contract|permanent|part.time)", None),
        ("period", r"((?:FY\s*)?20\d\d[-/]\d{2,4}|last financial year)", None),
        ("forecast_period", r"first year|pehle saal", "year 1"),
        ("supplies", r"(goods|services)", None),
        ("channel", r"(online|offline|e-commerce)", None),
        ("trade", r"(export|import)", None),
        ("process", r"(dyeing|printing|smelting)", None),
        ("discharge", r"(effluent|wastewater|no discharge)", None),
        ("category", r"white category", "white"),
        ("entity", r"(LLP|private limited|partnership)", None),
        ("innovation", r"innovati\w+", "yes"),
        ("formation", r"(reconstruction|new entity)", None),
    ]:
        m = re.search(pattern, t, re.IGNORECASE)
        if m and k not in refs:
            candidate = value or next(g for g in m.groups() if g)
            if k == "activity" and candidate.casefold() in {"account", "file", "website", "app", "page", "tab", "door"}:
                continue
            put(k, candidate, m)
    for m in re.finditer(
        r"(?:(expected|projected|forecast|estimated)\s+)?(income|turnover|investment|profit|capacity|à¤Ÿà¤°à¥à¤¨à¤“à¤µà¤°)(?:\s+(?:is|of|to|hai|â‚¹|rs\.?|inr))*\s*[:=â‚¹]?\s*([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|à¤²à¤¾à¤–|à¤•à¤°à¥‹à¤¡à¤¼|kg|litres)?",
        t,
        re.IGNORECASE,
    ):
        k = "forecast" if m[1] else m[2].lower().replace("à¤Ÿà¤°à¥à¤¨à¤“à¤µà¤°", "turnover")
        unit = (m[4] or "").lower()
        amount = float(m[3].replace(",", "") or "0") * (
            100000
            if unit.startswith(("la", "à¤²à¤¾à¤–"))
            else 10000000
            if unit.startswith(("cr", "à¤•à¤°à¥‹à¤¡à¤¼"))
            else 1
        )
        if amount.is_integer() and amount < 10**15:
            put(k, int(amount), m)
        if k == "capacity" and unit:
            put("capacity_unit", unit, m)
    for m in re.finditer(
        r"\b(" + "|".join(FIELDS) + r")\s*:\s*([^,;\n]{1,150})", t, re.IGNORECASE
    ):
        if m[1].lower() not in refs:
            put(m[1].lower(), m[2], m)
    for ref in refs.values():
        ref["period"] = refs.get(
            "forecast_period" if ref is refs.get("forecast") else "period", {}
        ).get("value")
    return refs


@register("BusinessIntelligence", "extract", "text prior pending", 1)
def intake(text, prior, pending):
    third = bool(
        re.search(
            r"\b(friend|client|brother|sister|dost|neighbour|his|her|à¤‰à¤¨à¤•à¤¾)\b",
            text,
            re.IGNORECASE,
        )
    )
    parts = re.split(
        r"\b(?:what if|suppose|hypothetical|agar|imagine|if i|scenario)\b|à¤…à¤—à¤°",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )
    if pending == "twin_capacity" and re.match(r"^\s*\d+", text):
        parts = ["", text]
    refs = {} if third else extract(parts[0])
    if not third and len(parts) == 1 and pending in ("supplies", "channel"):
        t = text.strip().lower().rstrip(".!")
        value = None
        if t in ("both", "dono", "both of them"):
            value = "both"
        elif pending == "supplies":
            goods = re.search(r"\b(goods|items|products|locks|screws|samaan|hardware)\b", t)
            services = re.search(r"\b(services?|installation|fitting|repairs?)\b", t)
            if services and not re.search(r"\b(no|without|not)\b", t):
                value = "both" if goods or re.search(r"\b(too|also|bhi)\b", t) else "services"
            elif goods:
                value = "goods"
        elif re.search(r"\b(in person|in store|shop only|only offline|dukaan se)\b", t):
            value = "offline"
        if value:
            refs[pending] = dict(value=value, span=text, source="user", confidence=0.9,
                                 start=0, end=len(text))
    if not third and len(parts) == 1 and pending == "preparation" and "preparation" not in refs:
        reply = re.fullmatch(
            r"\s*(?:yes[, ]+)?(?:i(?: will|'ll)? |we(?: will|'ll)? )?"
            r"(?:bake|cook|prepare|make them|myself|ourselves|on[- ]site|"
            r"(?:bake|cook|prepare) (?:it|them|myself|ourselves))[.! ]*",
            text, re.IGNORECASE,
        )
        if reply:
            refs[pending] = dict(value="prepare", span=text, source="user",
                                 confidence=1, start=0, end=len(text))
    if not third and len(parts) == 1 and pending in ("turnover", "investment", "forecast"):
        amount = re.fullmatch(
            r"\s*(?:₹|rs\.?|inr)?\s*([0-9]+(?:,\d+)*(?:\.\d+)?\s*(?:lakhs?|crores?|lacs?|cr)?)\s*[.]?",
            text, re.IGNORECASE
        )
        if amount:
            label = "expected turnover" if pending == "forecast" else pending
            refs = extract(label + " " + amount[1])
            if pending in refs:
                refs[pending].update(span=text, start=0, end=len(text))
    if (
        not third
        and len(parts) == 1
        and pending
        in (
            "authority",
            "states",
            "worker_type",
            "premises",
            "period",
            "activity",
            "preparation",
        )
        and not refs
        and re.fullmatch(r"[a-zA-Z ]{3,36}", text)
        and text.lower()
        not in (
            "yes",
            "haan",
            "what is pending",
            "continue",
            "hello",
            "pending",
            "resume",
            "show my pending tasks",
        )
    ):
        if (
            pending == "activity"
            and text.lower()
            not in (
                "retail",
                "services",
                "bakery",
                "catering",
                "restaurant",
                "food",
                "manufacturing",
            )
            or pending == "preparation"
            and text.lower()
            not in (
                "resale",
                "prepare",
                "resell",
            )
            or pending == "period"
        ):
            pass
        elif len(text.split()) < 4:
            refs[pending] = {
                "value": text,
                "span": text,
                "source": "user",
                "confidence": 0.6,
            }
    if (
        pending in ("employees", "turnover", "investment")
        and text.strip().isdigit()
        and not third
    ):
        refs[pending] = {
            "value": int(text),
            "span": text,
            "source": "user",
            "confidence": 1,
        }
    opening = None
    if not third and len(parts) == 1 and re.search(
        r"\b(?:(?:plan(?:ning)? to|going to|will|want to) (?:open|start|launch)"
        r"|(?:opening|launching|starting) (?:it )?(?:in 20\d\d|next year)"
        r"|(?:haven't|have not|not yet) (?:started|opened|launched)"
        r"|(?:kholunga|kholungi|kholna hai|shuru karunga|shuru karungi))\b",
        text, re.I,
    ):
        year = re.search(r"\b20\d\d\b", text)
        opening = year[0] if year else "planned"
    scenario = None
    if len(parts) > 1 and not third:
        clause = parts[1]
        scenario = {k: v["value"] for k, v in extract(clause).items()}
        if re.search(r"\b(branch|outlet|second location|additional location)\b", clause, re.I):
            scenario = {"additional_" + k: v for k, v in scenario.items() if k in ("city", "address", "state")}
            if "additional_city" not in scenario:
                scenario = {}
        if re.search(r"\bturnover\b", clause, re.I):
            amounts = re.findall(r"\b(\d+(?:\.\d+)?\s*(?:lakhs?|lacs?|crores?|cr))\b", clause, re.I)
            if amounts:
                scenario["turnover"] = extract("turnover " + amounts[-1])["turnover"]["value"]
        if "capacity" in clause.lower() or pending == "twin_capacity":
            quantity = re.search(r"\b(\d+)\s*(kg|kilograms?|litres?|liters?|units?|tonnes?|pieces?)(?:\s*(?:/|per)\s*(?:day|hour|month|week))?\b", clause, re.I)
            if quantity:
                scenario.update(capacity=int(quantity[1]), capacity_unit=quantity[0][len(quantity[1]):].strip())
        scenario = validate(scenario)
    return {
        "opening": opening,
        "lang": language(text, prior),
        "third": third,
        "refs": refs,
        "changes": validate({k: v["value"] for k, v in refs.items()}),
        "scenario": scenario,
    }


PATTERNS = {
    "FSSAIAgent": "fssai|food|bakery|à¤¬à¥‡à¤•à¤°à¥€",
    "GSTAgent": r"\bgst|reconcil",
    "MSMEUdyamAgent": "msme|udyam",
    "MunicipalAgent": "municipal|trade licen|mcd",
    "EnvironmentAgent": "pollut|consent to|waste|dpcc",
    "LabourAgent": "labour|epf|employee",
    "DGFTAgent": "dgft|import|export|iec",
    "StartupIndiaAgent": "startup|dpiit",
    "GovernmentLanguageTranslatorAgent": "translate|explain|notice|clause|letter",
    "SchemeDiscoveryAgent": "scheme|benefit|yojana",
    "ZeroFormIntelligenceAgent": "draft|prefill|form",
    "ComplianceReminderAgent": "remind|yaad",
    "RegulatoryDigitalTwinAgent": "scenario|what if|agar|à¤…à¤—à¤°",
    "RegistrationEligibilityAgent": "eligible|eligibility|registration|pending|checklist",
    "IndependentAuditAgent": "audit|ready|readiness",
}


@register("MasterMediator", "route", "text facts focus thinking attached scenario contextual_portals", 2)
def route(text, facts, focus, thinking, attached, scenario, contextual_portals=()):
    from .orchestration import create_plan

    planned = create_plan(
        text=text,
        facts=facts,
        registry=set(REGISTRY),
        contextual_portals=contextual_portals,
        focus=focus,
        thinking=thinking,
        attached=attached,
        scenario=scenario,
    )
    return {
        "plan": planned.selected_agents,
        "greeting": planned.greeting,
        "intents": [planned.primary_intent, *planned.secondary_intents],
        "reasons": planned.reasons,
        "dependencies": {task.agent_id: task.dependencies for task in planned.tasks},
    }


def specialist(name):
    @register(name[:-5], name[:-5] + "_screen", "facts hi", 3)
    def check(facts, hi):
        return screen(
            name,
            {
                k: v
                for k, v in facts.items()
                if k in SOURCES[name]["fields"] or k in ("state", "city")
            },
            hi,
        )


for name in SOURCES:
    specialist(name)


@register("RegistrationEligibility", "order", "checks")
def eligibility(checks):
    return {
        "items": sorted(
            checks,
            key=lambda r: ["mandatory", "conditional", "optional", "unresolved"].index(
                r["kind"]
            ),
        ),
        "missing": list(dict.fromkeys(k for r in checks for k in r["missing"])),
    }


@register("DocumentIntelligence", "read_pages", "docs")
def documents(docs):
    return {
        "documents": [
            {k: x[k] for k in ("id", "kind", "values", "unreadable", "pages")}
            for x in docs
        ],
        "missing": [] if docs else ["document"],
    }


register("DocumentVerification", "compare_evidence", "f docs")(verify)

FORM = ["name", "address", "city", "activity", "premises"]


@register("ZeroFormIntelligence", "map_fields", "snapshot evidence edits")
def form(snapshot, evidence, edits):
    f = snapshot["facts"]
    mapped = {k: f[k] for k in FORM if k in f}
    mapped.update({k: v for k, v in edits.items() if k in FORM})
    return {
        "label": "MOCK â€¢ NOT FOR SUBMISSION",
        "fields": mapped,
        "missing": [k for k in FORM if not mapped.get(k)],
        "provenance": {
            k: "draft edit"
            if k in edits
            else snapshot["refs"].get(k, {}).get("source", "confirmed")
            for k in mapped
        },
        "version": snapshot["version"],
        "evidence": evidence["reused"],
    }


@register("RegulatoryDNA", "diff", "snapshot changes")
def dna(snapshot, changes):
    return {
        "version": snapshot["version"],
        "changes": {k: v for k, v in changes.items() if snapshot["facts"].get(k) != v},
        "prior": {k: snapshot["facts"].get(k) for k in changes},
    }


@register("RegulatoryDigitalTwin", "simulate", "snapshot changes docs")
def twin(snapshot, changes, docs):
    from .twin import simulate
    return simulate(snapshot, changes, docs)


@register("ComplianceDomino", "dependencies", "changes")
def domino(changes):
    return {"affected": graph(changes)}


@register("SchemeDiscovery", "opportunities", "facts hi")
def schemes(facts, hi):
    return {
        "opportunities": [
            screen(a, facts, hi) for a in ("StartupIndiaAgent", "MSMEUdyamAgent")
        ]
    }


@register("GovernmentLanguageTranslator", "simplify", "text hi")
def translate(text, hi):
    terms = {
        "show cause": (
            "explain why the proposed action should not be taken",
            "batayein ki proposed action kyun na liya jaye",
        ),
        "furnish": ("provide the requested details", "maangi hui details dein"),
        "within": (
            "check the exact deadline and starting date",
            "deadline aur start date check karein",
        ),
        "liable": ("may have a legal responsibility", "kanooni zimmedari ho sakti hai"),
        "contravention": ("a possible breach of a rule", "rule tootne ka aarop"),
    }
    meanings = [v[int(hi)] for k, v in terms.items() if k in text.lower()]
    codes = re.findall(r"\b[A-Z]{2,}[-/0-9A-Z]*|\d+(?:[./-]\d+)*", text)
    message = ". ".join(meanings) or (
        "Exact clause aur reference bhejein."
        if hi
        else "Please share the exact clause and reference."
    )
    if re.search("letter|request", text, re.IGNORECASE):
        message = (
            "Mahoday, kripya is notice ki wajah, zaroori records aur jawab ki tareekh spasht karein."
            if hi
            else "Dear Officer, please clarify the grounds of this notice, the records required and the response deadline. Thank you."
        )
    return {"message": message + " " + " ".join(codes), "references": codes}


@register("ComplianceReminder", "schedule", "text hi")
def reminder(text, hi):
    m = re.search(r"\d{4}-\d\d-\d\d", text)
    return {
        "date": m[0] if m else None,
        "label": text[:120],
        "message": "Reminder ke liye date aur time confirm karein."
        if hi
        else "Confirm the date and time to enable this reminder.",
    }


@register("IndependentAudit", "audit", "snapshot checks evidence draft")
def audit(snapshot, checks, evidence, draft):
    blockers = []
    passed = []
    if not snapshot["version"]:
        blockers.append("unconfirmed profile")
    if not checks:
        blockers.append("activity and applicable checks")
    for c in checks:
        s = SOURCES.get(c["agent"])
        if not s or c["source"] != s or c["rule"] != s["version"]:
            blockers.append("source_missing " + c["agent"])
        elif c["message"] not in [
            screen(c["agent"], snapshot["facts"], hi)["message"] for hi in (True, False)
        ]:
            blockers.append("review proposed facts " + c["agent"])
        elif c["status"] == "unresolved" and c["kind"] != "optional":
            blockers.append(
                c["agent"] + " â€¢ " + (", ".join(c["missing"]) or "scope review")
            )
        else:
            passed.append(c["rule"])
    if not snapshot["facts"].get("activity"):
        blockers.append("missing activity")
    if evidence["conflicts"]:
        blockers.append("evidence conflict")
    if draft:
        blockers.extend(draft["missing"])
        if (
            draft["version"] != snapshot["version"]
            or draft["evidence"] != evidence["reused"]
        ):
            blockers.append("stale draft")
        if any(snapshot["facts"].get(k) != v for k, v in draft["fields"].items()):
            blockers.append("unconfirmed draft edits")
        if snapshot["facts"].get("occupancy") == "rented" and not any(
            x["kind"] == "rent" for x in evidence["reused"]
        ):
            blockers.append("rented premises workflow â€¢ authorised rent agreement")
    return {
        "passed": passed,
        "blockers": list(dict.fromkeys(blockers)),
        "status": "blocked" if blockers else "ready for manual review",
    }


def execute(agent, ctx, deadline, tool=None):
    import time

    spec = REGISTRY.get(agent)
    if not spec or (tool and tool != spec["tool"]):
        fail("forbidden", 403)
    args = {k: ctx[k] for k in spec["params"] if k in ctx}
    if agent in SOURCES:
        subset = set(SOURCES[agent]["fields"]) | {"city", "state"}
        args["facts"] = {k: v for k, v in args.get("facts", {}).items() if k in subset}
    req = AgentRequest(
        agent_id=agent,
        allowed_tools=[spec["tool"]],
        authorized_fact_refs=args.get("facts", {}),
        evidence_refs=[x["id"] for x in args.get("docs", [])],
        rule_versions=[SOURCES[agent]["version"]] if agent in SOURCES else [],
        deadline=deadline,
        public_source_refs=[agent] if agent in SOURCES else [],
    )
    try:
        if time.monotonic() > deadline:
            raise TimeoutError()
        f = spec["fn"](**args)
        missing = f.get("missing", [])
        return AgentResult(
            agent_id=agent,
            task_id=req.task_id,
            findings=f,
            applicability=f.get("status") if agent in SOURCES else None,
            task_status="waiting_for_confirmation"
            if agent == "RegulatoryDNAAgent" and f.get("changes")
            else "blocked"
            if f.get("blockers")
            else "waiting_for_input"
            if missing
            else "completed",
            missing_facts=missing,
            conflicts=f.get("conflicts", []),
            proposed_changes=f.get("changes", {}),
            blockers=f.get("blockers", []),
            rule_ids=[f["rule"]] if f.get("rule") else [],
            source_refs=[agent] if f.get("source") else [],
        )
    except (KeyError, ValueError, TypeError, TimeoutError, RuntimeError):
        return AgentResult(
            agent_id=agent, task_id=req.task_id, task_status="failed", retryable=True
        )

