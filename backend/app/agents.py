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
        r"[ऀ-ॿ]|\b(bhai|agar|kya|mein|main(?! (office|branch|business|address|location))|khol\w*|hai|hain|chahiye|mujhe|mera|meri|hun|hoon|khud|karna|kaise|batao|karo|namaste|kitna|ka|ki|ke|aur|toh|nahi|haan)\b",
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
        ("activity", r"bakery|बेकरी", "bakery"),
        ("activity", r"restaurant|catering|food|cafe|रेस्टोरेंट", "food"),
        ("activity", r"factory|manufacturing", "manufacturing"),
        ("activity", r"retail|store", "retail"),
        ("name", r"([\w-]+)\s+naam ki|(?:named|called|name is)\s+([\w-]+)", None),
        ("city", r"(Meerut|Noida|Delhi|Mumbai|Pune|Bengaluru|Chennai|Lucknow)", None),
        ("city", "मेरठ", "Meerut"),
        ("city", "नोएडा", "Noida"),
        ("city", "दिल्ली", "Delhi"),
        ("state", r"uttar pradesh|meerut|noida|मेरठ|नोएडा", "Uttar Pradesh"),
        ("state", r"delhi|दिल्ली", "Delhi"),
        ("authority", r"\bMCD\b", "MCD"),
        ("address", r"(shop\s*(?:no\.?\s*)?\d+[a-z]?)", None),
        ("preparation", r"khud|bake (?:them|myself)|make (?:my|them)|खुद", "prepare"),
        ("preparation", r"resell|resale", "resale"),
        ("premises", r"commercial|commercial shop|दुकान", "commercial shop"),
        ("premises", r"home|ghar|घर", "home"),
        ("occupancy", r"rented|kiraye", "rented"),
        ("employees", r"(\d+)\s*(?:employees|workers|staff|log|कर्मचारी)", None),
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
            put(k, value or next(g for g in m.groups() if g), m)
    for m in re.finditer(
        r"(?:(expected|projected|forecast|estimated)\s+)?(income|turnover|investment|profit|capacity|टर्नओवर)(?:\s+(?:is|of|to|hai|₹|rs\.?|inr))*\s*[:=₹]?\s*([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|लाख|करोड़|kg|litres)?",
        t,
        re.IGNORECASE,
    ):
        k = "forecast" if m[1] else m[2].lower().replace("टर्नओवर", "turnover")
        unit = (m[4] or "").lower()
        amount = float(m[3].replace(",", "") or "0") * (
            100000
            if unit.startswith(("la", "लाख"))
            else 10000000
            if unit.startswith(("cr", "करोड़"))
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
            r"\b(friend|client|brother|sister|dost|neighbour|his|her|उनका)\b",
            text,
            re.IGNORECASE,
        )
    )
    parts = re.split(
        r"\b(?:what if|suppose|hypothetical|agar|imagine|if i|scenario)\b|अगर",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )
    refs = {} if third else extract(parts[0])
    if not third and len(parts) == 1 and pending in ("turnover", "investment"):
        amount = re.fullmatch(
            r"\s*[0-9]+(?:\.\d+)?\s*(?:lakhs?|crores?|lacs?)\s*", text, re.IGNORECASE
        )
        if amount:
            refs = extract(pending + " " + text)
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
    return {
        "lang": language(text, prior),
        "third": third,
        "refs": refs,
        "changes": validate({k: v["value"] for k, v in refs.items()}),
        "scenario": validate({k: v["value"] for k, v in extract(parts[1]).items()})
        if len(parts) > 1
        else None,
    }


PATTERNS = {
    "FSSAIAgent": "fssai|food|bakery|बेकरी",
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
    "RegulatoryDigitalTwinAgent": "scenario|what if|agar|अगर",
    "RegistrationEligibilityAgent": "eligible|eligibility|registration|pending|checklist",
    "IndependentAuditAgent": "audit|ready|readiness",
}


@register("MasterMediator", "route", "text facts focus thinking attached scenario", 2)
def route(text, facts, focus, thinking, attached, scenario):
    if (
        not focus
        and not attached
        and re.fullmatch(r"\s*(hi|hello|hey|namaste|नमस्ते)[!. ]*", text, re.IGNORECASE)
    ):
        return {"plan": [], "greeting": True}
    plan = [focus] if focus else []
    plan.extend(k for k, v in PATTERNS.items() if re.search(v, text, re.IGNORECASE))
    if scenario is not None:
        plan += ["RegulatoryDigitalTwinAgent"]
    if attached:
        plan += ["DocumentIntelligenceAgent", "DocumentVerificationAgent"]
    if thinking or "RegistrationEligibilityAgent" in plan or not plan:
        plan += departments(facts)
    if thinking:
        plan += [
            "ComplianceDominoAgent",
            "DocumentVerificationAgent",
            "RegistrationEligibilityAgent",
        ]
    if "SchemeDiscoveryAgent" in plan:
        plan += ["MSMEUdyamAgent", "StartupIndiaAgent"]
    if "ZeroFormIntelligenceAgent" in plan:
        plan += ["DocumentVerificationAgent"]
    if facts:
        plan += ["RegulatoryDNAAgent"]
    plan += ["IndependentAuditAgent"]
    return {"plan": list(dict.fromkeys(plan)), "greeting": False}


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
        "label": "MOCK • NOT FOR SUBMISSION",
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
    f = snapshot["facts"]
    alt = f | changes

    def evaluate(x):
        return {a: screen(a, x) for a in departments(x)}

    a, b = evaluate(f), evaluate(alt)
    return {
        "version": snapshot["version"],
        "changes": changes,
        "baseline": f,
        "scenario": alt,
        "new": sorted(b.keys() - a.keys()),
        "removed": sorted(a.keys() - b.keys()),
        "changed": sorted(
            k
            for k in a.keys() & b.keys()
            if a[k] != b[k] or set(changes) & set(SOURCES[k]["fields"])
        ),
        "unresolved": [k for k, v in b.items() if v["status"] == "unresolved"],
        "before": list(a.values()),
        "after": list(b.values()),
        "evidence": verify(alt, docs)["reused"],
    }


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
                c["agent"] + " • " + (", ".join(c["missing"]) or "scope review")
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
            blockers.append("rented premises workflow • authorised rent agreement")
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
