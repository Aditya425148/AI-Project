"""Five layer workflow. Each registered capability accepts only its declared inputs."""

import re
import threading
import time
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from .media import verify
from .prompt_system import (
    PROJECTED_ONLY_FIELDS,
    SENSITIVE_LOCAL_KEYS,
    ConversationDecision,
    FactUpdate,
    PendingResolution,
    build_specialist_brief,
    sanitize_outbound_text,
)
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
    prompt_version: int = 3
    prompt_objective: str = ""
    scoped_context: dict = {}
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
_STATE_LOCK = threading.Lock()
_AGENT_RUNTIME = {}
_AGENT_CONDS = {}

AGENT_CAPABILITIES = {
    "BusinessIntelligenceAgent": {
        "domains": ["intake", "intent", "language"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Extract business facts, intent, and language",
    },
    "MasterMediatorAgent": {
        "domains": ["routing", "orchestration", "mediation"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Coordinate specialist agents and synthesize answers",
    },
    "FSSAIAgent": {
        "domains": ["food", "fssai", "foscos", "hygiene", "catering"],
        "activities": ["food", "bakery", "restaurant", "catering"],
        "concurrency_safe": True,
        "summary": "Food safety registration & licensing (FoSCoS)",
    },
    "MSMEUdyamAgent": {
        "domains": ["msme", "udyam", "enterprise", "micro", "small"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Optional Udyam enterprise registration & composite limits",
    },
    "GSTAgent": {
        "domains": ["gst", "tax", "gstn", "reconcil"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "GST registration readiness & principal place proof",
    },
    "MunicipalAgent": {
        "domains": ["municipal", "trade license", "health trade", "mcd"],
        "activities": ["food", "bakery", "restaurant", "catering", "retail", "manufacturing"],
        "concurrency_safe": True,
        "summary": "Local municipal / health trade & shop establishment checks",
    },
    "LabourAgent": {
        "domains": ["labour", "epf", "pf", "esic", "employees", "workers", "staff", "payroll"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Employee headcount & EPF social security coverage",
    },
    "EnvironmentAgent": {
        "domains": ["environment", "pollution", "dpcc", "pcb", "waste", "effluent", "consent"],
        "activities": ["manufacturing"],
        "concurrency_safe": True,
        "summary": "Pollution control consent & White-category undertaking",
    },
    "DGFTAgent": {
        "domains": [
            "dgft",
            "import",
            "importing",
            "imports",
            "export",
            "exporting",
            "exports",
            "iec",
            "customs",
            "foreign trade",
        ],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Importer-Exporter Code (IEC) & foreign trade policy",
    },
    "StartupIndiaAgent": {
        "domains": ["startup", "dpiit", "innovation", "recognition", "saas", "software"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "DPIIT Startup India recognition eligibility",
    },
    "RegistrationEligibilityAgent": {
        "domains": ["eligibility", "eligible", "checklist"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Prioritized registration & licensing checklist",
    },
    "DocumentIntelligenceAgent": {
        "domains": ["document", "ocr", "pdf", "scan", "upload"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Extract fields from uploaded PDFs/images",
    },
    "DocumentVerificationAgent": {
        "domains": ["verify", "conflict", "evidence", "proof", "rent"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Cross-check evidence against business passport",
    },
    "ZeroFormIntelligenceAgent": {
        "domains": ["draft", "prefill", "form", "application"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Map confirmed facts into mock premises draft",
    },
    "RegulatoryDNAAgent": {
        "domains": ["dna", "passport", "profile", "diff"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Track proposed business profile changes",
    },
    "RegulatoryDigitalTwinAgent": {
        "domains": ["scenario", "what_if", "branch", "simulate", "twin"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Simulate hypothetical changes safely",
    },
    "ComplianceDominoAgent": {
        "domains": ["dependencies", "impact", "domino"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Compute downstream compliance impact",
    },
    "SchemeDiscoveryAgent": {
        "domains": ["scheme", "schemes", "benefit", "yojana", "subsidy", "grant"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Identify Udyam & Startup India opportunities",
    },
    "GovernmentLanguageTranslatorAgent": {
        "domains": ["translate", "explain", "notice", "clause", "letter"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Plain-language explanation of official notices",
    },
    "ComplianceReminderAgent": {
        "domains": ["remind", "reminder", "schedule", "deadline"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Schedule compliance deadline reminders",
    },
    "IndependentAuditAgent": {
        "domains": ["audit", "readiness", "ready", "pending", "blockers"],
        "activities": ["*"],
        "concurrency_safe": True,
        "summary": "Verify blockers and readiness status",
    },
}


def register(name, tool, params, layer=4):
    def add(fn):
        agent_id = name + "Agent"
        caps = AGENT_CAPABILITIES.get(
            agent_id,
            {"domains": [], "activities": ["*"], "concurrency_safe": True, "summary": tool},
        )
        REGISTRY[agent_id] = {
            "id": agent_id,
            "layer": layer,
            "provider": "gemini" if layer == 3 else "groq",
            "tool": tool,
            "version": 1,
            "params": params.split(),
            "capabilities": caps,
            "concurrency_safe": caps.get("concurrency_safe", True),
            "fn": fn,
        }
        with _STATE_LOCK:
            _AGENT_RUNTIME[agent_id] = {
                "status": "uninitialized",
                "initialized": False,
                "active": 0,
                "queued": 0,
                "failures": 0,
                "last_error": None,
            }
            _AGENT_CONDS[agent_id] = threading.Condition(_STATE_LOCK)
        return fn

    return add


def ensure_agent(agent_id):
    spec = REGISTRY.get(agent_id)
    if not spec:
        return False, "unknown_agent"
    with _STATE_LOCK:
        st = _AGENT_RUNTIME[agent_id]
        if st["initialized"] and st["status"] != "failed":
            return True, st["status"]
        try:
            if not callable(spec.get("fn")):
                raise TypeError("missing_handler")
            if agent_id in SOURCES and not SOURCES[agent_id].get("approved"):
                raise RuntimeError("unapproved_source")
            st["initialized"] = True
            if st["status"] in ("uninitialized", "failed"):
                st["status"] = "busy" if st["active"] > 0 else "available"
                st["last_error"] = None
            return True, st["status"]
        except (RuntimeError, TypeError) as exc:
            st["status"] = "failed"
            st["last_error"] = type(exc).__name__
            st["failures"] += 1
            return False, "failed"


def acquire_agent(agent_id, deadline):
    ok, status = ensure_agent(agent_id)
    if not ok:
        return False, status
    spec = REGISTRY[agent_id]
    cond = _AGENT_CONDS[agent_id]
    with _STATE_LOCK:
        st = _AGENT_RUNTIME[agent_id]
        if not spec.get("concurrency_safe", True):
            while st["active"] > 0:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False, "busy"
                st["queued"] += 1
                try:
                    cond.wait(timeout=min(remaining, 0.5))
                finally:
                    st["queued"] = max(0, st["queued"] - 1)
                if st["status"] == "failed":
                    return False, "failed"
        st["active"] += 1
        st["status"] = "busy"
        return True, "busy"


def release_agent(agent_id, failed=False, error=None):
    cond = _AGENT_CONDS.get(agent_id)
    if not cond:
        return
    with _STATE_LOCK:
        st = _AGENT_RUNTIME[agent_id]
        st["active"] = max(0, st["active"] - 1)
        if failed:
            st["failures"] += 1
            st["last_error"] = error
            st["status"] = "failed"
        else:
            st["status"] = "busy" if st["active"] > 0 else "available"
        cond.notify_all()


def agent_states():
    with _STATE_LOCK:
        return {k: dict(v) for k, v in _AGENT_RUNTIME.items()}


_HI_ROMAN_PATTERN = re.compile(
    r"\b(bhai|agar|kya|mein|khol\w*|hai|hain|chahiye|mujhe|mera|meri|mere|hun|hoon|khud|karna|karein|karen|kaise|batao|bataiye|karo|namaste|kitna|ka|ki|ke|aur|toh|nahi|haan|yeh|woh|hum|aap\w*|samjha\w*|hogi|rahegi|agle|pehle|saal|dost)\b"
    r"|\bmain\s+(?!(?:factor|factors|reason|reasons|point|points|issue|issues|goal|goals|difference|focus|objective|objectives|challenge|challenges|benefit|benefits|purpose|question|questions|advantage|advantages|market|markets|supplier|suppliers|product|products|concern|concerns|requirement|requirements|step|steps|thing|things|part|parts|element|elements|cause|causes|problem|problems|topic|topics|office|branch|business|address|location|city|state|shop|store|street|road|area|rule|rules)\b)(?:ek|apn\w*|abhi|khud|kal|aaj|yahan|wahan|ghar|soch|khol|shuru|start|open|run|kar|bana\w*|bech|chala|len|den|dekh|puch|bat|samajh|hoon|hun|ne|se|ko|par|mein|[A-Z][a-z]+\s+mein)\b",
    re.IGNORECASE,
)


def language(text, prior="en"):
<<<<<<< HEAD
    if re.search(r"[\u0900-\u097f]", text) or _HI_ROMAN_PATTERN.search(text):
=======
    if re.search(
        r"[\u0900-\u097F]|\b(bhai|agar|kya|mein|main(?! (office|branch|business|address|location))|khol\w*|hai|hain|chahiye|mujhe|mera|meri|hun|hoon|khud|karna|kaise|batao|karo|namaste|kitna|ka|ki|ke|aur|toh|nahi|haan)\b",
        text,
        re.IGNORECASE,
    ):
>>>>>>> origin/Ai-ka-aloo-paratha
        return "hi"
    stripped = text.strip().lower()
    if not re.search("[a-z]", stripped):
        return prior
    has_en_clause = bool(
        re.search(
            r"\b(i|we|my|our|the|is|are|do|does|did|what|which|where|when|why|how|can|need|want|open\w*|start\w*|show|explain|check|draft|simulate|remind|now|please|running|starting|opening)\b",
            stripped,
        )
    )
    if len(stripped.split()) <= 3 and not has_en_clause:
        return prior
    return "en"


def hindi_script(text, prior_script=None):
    if re.search(r"[\u0900-\u097f]", text):
        return "deva"
    if _HI_ROMAN_PATTERN.search(text):
        return "roman"
    return prior_script or "deva"


CITY_STATE = {
    "delhi": ("Delhi", "Delhi"),
    "new delhi": ("Delhi", "Delhi"),
    "दिल्ली": ("Delhi", "Delhi"),
    "नई दिल्ली": ("Delhi", "Delhi"),
    "meerut": ("Meerut", "Uttar Pradesh"),
    "मेरठ": ("Meerut", "Uttar Pradesh"),
    "noida": ("Noida", "Uttar Pradesh"),
    "नोएडा": ("Noida", "Uttar Pradesh"),
    "kanpur": ("Kanpur", "Uttar Pradesh"),
    "कानपुर": ("Kanpur", "Uttar Pradesh"),
    "lucknow": ("Lucknow", "Uttar Pradesh"),
    "लखनऊ": ("Lucknow", "Uttar Pradesh"),
    "agra": ("Agra", "Uttar Pradesh"),
    "आगरा": ("Agra", "Uttar Pradesh"),
    "varanasi": ("Varanasi", "Uttar Pradesh"),
    "वाराणसी": ("Varanasi", "Uttar Pradesh"),
    "prayagraj": ("Prayagraj", "Uttar Pradesh"),
    "प्रयागराज": ("Prayagraj", "Uttar Pradesh"),
    "ghaziabad": ("Ghaziabad", "Uttar Pradesh"),
    "गाजियाबाद": ("Ghaziabad", "Uttar Pradesh"),
    "गाज़ियाबाद": ("Ghaziabad", "Uttar Pradesh"),
    "bengaluru": ("Bengaluru", "Karnataka"),
    "bangalore": ("Bengaluru", "Karnataka"),
    "बेंगलुरु": ("Bengaluru", "Karnataka"),
    "बंगलौर": ("Bengaluru", "Karnataka"),
    "mysuru": ("Mysuru", "Karnataka"),
    "mysore": ("Mysuru", "Karnataka"),
    "mumbai": ("Mumbai", "Maharashtra"),
    "मुंबई": ("Mumbai", "Maharashtra"),
    "navi mumbai": ("Navi Mumbai", "Maharashtra"),
    "thane": ("Thane", "Maharashtra"),
    "pune": ("Pune", "Maharashtra"),
    "पुणे": ("Pune", "Maharashtra"),
    "nagpur": ("Nagpur", "Maharashtra"),
    "नागपुर": ("Nagpur", "Maharashtra"),
    "nashik": ("Nashik", "Maharashtra"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "हैदराबाद": ("Hyderabad", "Telangana"),
    "chennai": ("Chennai", "Tamil Nadu"),
    "चेन्नई": ("Chennai", "Tamil Nadu"),
    "coimbatore": ("Coimbatore", "Tamil Nadu"),
    "kolkata": ("Kolkata", "West Bengal"),
    "कोलकाता": ("Kolkata", "West Bengal"),
    "ahmedabad": ("Ahmedabad", "Gujarat"),
    "अहमदाबाद": ("Ahmedabad", "Gujarat"),
    "surat": ("Surat", "Gujarat"),
    "सूरत": ("Surat", "Gujarat"),
    "vadodara": ("Vadodara", "Gujarat"),
    "वडोदरा": ("Vadodara", "Gujarat"),
    "rajkot": ("Rajkot", "Gujarat"),
    "jaipur": ("Jaipur", "Rajasthan"),
    "जयपुर": ("Jaipur", "Rajasthan"),
    "jodhpur": ("Jodhpur", "Rajasthan"),
    "udaipur": ("Udaipur", "Rajasthan"),
    "chandigarh": ("Chandigarh", "Chandigarh"),
    "चंडीगढ़": ("Chandigarh", "Chandigarh"),
    "gurgaon": ("Gurugram", "Haryana"),
    "gurugram": ("Gurugram", "Haryana"),
    "गुरुग्राम": ("Gurugram", "Haryana"),
    "गुड़गांव": ("Gurugram", "Haryana"),
    "faridabad": ("Faridabad", "Haryana"),
    "फरीदाबाद": ("Faridabad", "Haryana"),
    "indore": ("Indore", "Madhya Pradesh"),
    "इंदौर": ("Indore", "Madhya Pradesh"),
    "bhopal": ("Bhopal", "Madhya Pradesh"),
    "भोपाल": ("Bhopal", "Madhya Pradesh"),
    "kochi": ("Kochi", "Kerala"),
    "कोच्चि": ("Kochi", "Kerala"),
    "thiruvananthapuram": ("Thiruvananthapuram", "Kerala"),
    "patna": ("Patna", "Bihar"),
    "पटना": ("Patna", "Bihar"),
    "ranchi": ("Ranchi", "Jharkhand"),
    "रांची": ("Ranchi", "Jharkhand"),
    "raipur": ("Raipur", "Chhattisgarh"),
    "रायपुर": ("Raipur", "Chhattisgarh"),
    "bhubaneswar": ("Bhubaneswar", "Odisha"),
    "guwahati": ("Guwahati", "Assam"),
    "गुवाहाटी": ("Guwahati", "Assam"),
    "ludhiana": ("Ludhiana", "Punjab"),
    "लुधियाना": ("Ludhiana", "Punjab"),
    "amritsar": ("Amritsar", "Punjab"),
    "अमृतसर": ("Amritsar", "Punjab"),
    "dehradun": ("Dehradun", "Uttarakhand"),
    "देहरादून": ("Dehradun", "Uttarakhand"),
    "visakhapatnam": ("Visakhapatnam", "Andhra Pradesh"),
}
_CITY_PAT = re.compile(
    r"(?:^|(?<=[\s,.;:(/-]))("
    + "|".join(re.escape(k) for k in sorted(CITY_STATE, key=len, reverse=True))
    + r")(?=$|[\s,.;:)/?!-])",
    re.IGNORECASE,
)
_NEGATION_BEFORE = re.compile(
    r"(?:\b(?:not|no|never|instead of|replace|other than|nahi|galat)\s+(?:in\s+)?|(?:नहीं|बल्कि|गलत)\s*)$",
    re.IGNORECASE,
)


def _last_non_negated(pattern, text):
    matches = list(
        pattern.finditer(text)
        if isinstance(pattern, re.Pattern)
        else re.finditer(pattern, text, re.IGNORECASE)
    )
    valid = [
        m
        for m in matches
        if not _NEGATION_BEFORE.search(text[max(0, m.start() - 24) : m.start()])
    ]
    return (valid or matches)[-1] if matches else None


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
<<<<<<< HEAD
        ("activity", r"\b(?:bakery|bakehouse)\b|बेकरी", "bakery"),
        (
            "activity",
            r"\b(?:restaurant|catering|food|cafe|cloud kitchen|dhaba|sweet shop|halwai|beverage|dairy)\b|रेस्टोरेंट|होटल|ढाबा|मिठाई|हलवाई|कैफे|क्लाउड\s*किचन",
            "food",
        ),
        (
            "activity",
            r"\b(?:factory|manufacturing|workshop|plant|fabrication|packaging|textile|mill|assembly)\b|फैक्ट्री|कारखाना|मैन्युफैक्चरिंग|उद्योग|निर्माण|वर्कशॉप",
            "manufacturing",
        ),
        (
            "activity",
            r"\b(?:consultan\w+|consulting|agency|freelanc\w+|software|saas|it services|advisory|accounting|design studio|marketing|coaching|tuition|salon|clinic|services)\b|सॉफ्टवेयर|कंसल्टेंसी|कोचिंग|सर्विस|एजेंसी|सैलून|क्लिनिक",
            "services",
        ),
        (
            "activity",
            r"\b(?:computer\s+shop|laptop\s+shop|electronics\s+shop|mobile\s+shop|hardware\s+store|retail|(?<!bakery\s)(?<!food\s)store(?!\s*(?:no\.?\s*)?\d)|showroom|boutique|kirana|pharmacy|(?<!commercial\s)(?<!bakery\s)(?<!coffee\s)(?<!tea\s)(?<!sweet\s)shop(?!\s*(?:no\.?\s*)?\d)|dukaan)\b|स्टोर|किराना|शोरूम|(?<!कमर्शियल\s)(?<!बेकरी\s)दुकान",
            "retail",
        ),
        ("name", r"([\w-]+)\s+naam ki|(?:named|called|name is)\s+([\w-]+)", None),
        ("authority", r"\bMCD\b", "MCD"),
        ("address", r"(shop\s*(?:no\.?\s*)?\d+[a-z]?)", None),
        (
            "preparation",
            r"\b(?:khud|in[- ]?house|homemade|home[- ]?made|self[- ]?prepared)\b|\b(?:bake|prepare|make|manufactur\w*)\s+(?:the\s+|our\s+|my\s+|all\s+|every\w*\s+)?(?:[\w]+\s+){0,2}(?:yourself|ourselves|myself|them|it|everything|own)\b|\b(?:bake|prepare|make|manufactur\w*|produc(?:e|ing))\b[^.!?\n]{0,60}\b(?:cakes?|cookies?|breads?|pastries|pastry|biscuits?|buns?|muffins?|brownies?|confectionery|bakery(?:\s+products?)?|sweets?|mithai|food\s+(?:items?|products?))\b|खुद|स्वयं|बनाते|बनाता|बनाती",
            "prepare",
        ),
        (
            "preparation",
            r"\b(?:resell\w*|resale|re[- ]?sell\w*|purchase\s+and\s+(?:re)?sell|buy\s+and\s+(?:re)?sell)\b|पैकेट बंद|रिसेल",
            "resale",
        ),
        (
            "premises",
            r"commercial(?:\s+shop)?|\b(?:showroom|store(?!\s*(?:no\.?\s*)?\d)|outlet|shop(?!\s*(?:no\.?\s*)?\d)|factory|plant|office|dukaan)\b|दुकान|कार्यालय|ऑफिस|कारखाना|शोरूम|कमर्शियल",
            "commercial shop",
        ),
        ("premises", r"\b(?:home|ghar)\b|घर", "home"),
        ("occupancy", r"rented|kiraye|किराये|किराए", "rented"),
        (
            "employees",
            r"(\d+)\s*(?:(?:contract|permanent|part[- ]time|full[- ]time|temporary|casual|daily|seasonal)\s+)?(?:employees|workers|staff|log|कर्मचारी|कर्मचारियों|मजदूर|मजदूरों|स्टाफ|वर्कर|कामगार|लोग)",
            None,
        ),
        ("worker_type", r"\b(contract)(?:ed|ual)?\b", "contract"),
        ("worker_type", r"(permanent|part.time)", None),
        ("worker_type", r"कॉन्ट्रैक्ट|अनुबंध|ठेके", "contract"),
        ("worker_type", r"स्थायी|परमानेंट", "permanent"),
=======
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
>>>>>>> origin/Ai-ka-aloo-paratha
        ("period", r"((?:FY\s*)?20\d\d[-/]\d{2,4}|last financial year)", None),
        ("forecast_period", r"first year|pehle saal|पहले साल", "year 1"),
        ("forecast_period", r"\b(?:next\s+year|agle\s+saal|coming\s+year)\b|अगले\s+साल", "next year"),
        ("supplies", r"\b(goods|services)\b", None),
        ("supplies", r"सामान|माल|उत्पाद", "goods"),
        ("supplies", r"सेवाएं|सेवा|सर्विसेज", "services"),
        ("channel", r"\b(online|offline|e-commerce|ecommerce)\b", None),
        ("channel", r"ऑनलाइन|ई-कॉमर्स", "online"),
        ("channel", r"ऑफलाइन", "offline"),
        ("trade", r"\b(export|import)(?:s|ed|ing)?\b", None),
        ("trade", r"निर्यात|एक्सपोर्ट", "export"),
        ("trade", r"आयात|इंपोर्ट", "import"),
        ("exemption", r"(not exempt|no exemption|non[- ]?exempt)", "no"),
        ("exemption", r"\bexempt(?:ed)?\b", "yes"),
        ("process", r"(dyeing|printing|smelting)", None),
        ("discharge", r"(effluent|wastewater|no discharge)", None),
        ("category", r"white category", "white"),
        ("entity", r"(LLP|private limited|partnership|proprietorship|sole proprietor)", None),
        ("entity", r"प्राइवेट लिमिटेड", "private limited"),
        ("entity", r"एलएलपी", "LLP"),
        ("entity", r"पार्टनरशिप|साझेदारी", "partnership"),
        ("entity", r"प्रोप्राइटरशिप|एकल स्वामित्व", "proprietorship"),
        ("innovation", r"innovati\w+|नया उत्पाद|इनोवेशन", "yes"),
        ("formation", r"(reconstruction|new entity)", None),
    ]:
        m = _last_non_negated(pattern, t) if k in ("activity", "premises", "preparation", "channel", "trade") else re.search(pattern, t, re.IGNORECASE)
        if m and k not in refs:
<<<<<<< HEAD
            val = value or next(g for g in m.groups() if g)
            put(k, val, m)
    city_m = _last_non_negated(_CITY_PAT, t)
    if city_m:
        canonical_city, canonical_state = CITY_STATE[city_m[1].lower()]
        put("city", canonical_city, city_m)
        put("state", canonical_state, city_m)
    for k, st_pat, st_val in [
        ("state", r"\b(?:uttar pradesh|up)\b|उत्तर प्रदेश", "Uttar Pradesh"),
        ("state", r"\bdelhi\b|दिल्ली", "Delhi"),
        ("state", r"\bkarnataka\b|कर्नाटक", "Karnataka"),
        ("state", r"\bmaharashtra\b|महाराष्ट्र", "Maharashtra"),
        ("state", r"\btelangana\b|तेलंगाना", "Telangana"),
        ("state", r"\btamil nadu\b|तमिलनाडु", "Tamil Nadu"),
        ("state", r"\bwest bengal\b|पश्चिम बंगाल", "West Bengal"),
        ("state", r"\bgujarat\b|गुजरात", "Gujarat"),
        ("state", r"\brajasthan\b|राजस्थान", "Rajasthan"),
        ("state", r"\bharyana\b|हरियाणा", "Haryana"),
        ("state", r"\bmadhya pradesh\b|मध्य प्रदेश", "Madhya Pradesh"),
        ("state", r"\bkerala\b|केरल", "Kerala"),
        ("state", r"\bbihar\b|बिहार", "Bihar"),
    ]:
        m = _last_non_negated(st_pat, t)
        if m and k not in refs:
            put(k, st_val, m)
    if "activity" in refs and "supplies" not in refs:
        act_val = refs["activity"]["value"]
        if act_val == "services":
            refs["supplies"] = {
                "value": "services",
                "span": refs["activity"]["span"],
                "start": refs["activity"]["start"],
                "end": refs["activity"]["end"],
                "confidence": 0.85,
                "source": "inferred",
                "unit": None,
            }
        elif act_val in ("retail", "manufacturing"):
            refs["supplies"] = {
                "value": "goods",
                "span": refs["activity"]["span"],
                "start": refs["activity"]["start"],
                "end": refs["activity"]["end"],
                "confidence": 0.8,
                "source": "inferred",
                "unit": None,
            }
    if (
        "supplies" not in refs
        and "trade" in refs
        and re.search(
            r"\b(?:components?|parts?|products?|merchandise|hardware|machinery|equipment|items?|materials?)\b",
            t,
            re.IGNORECASE,
        )
    ):
        refs["supplies"] = {
            "value": "goods",
            "span": refs["trade"]["span"],
            "start": refs["trade"]["start"],
            "end": refs["trade"]["end"],
            "confidence": 0.8,
            "source": "inferred",
            "unit": None,
        }
    for m in re.finditer(
        r"(?:(expected|projected|forecast|estimated)\s+)?(income|turnover|investment|profit|capacity|टर्नओवर)(?:\s*(?:,|is|of|to|hai|about|around|maybe|approx(?:imately)?\.?|yet|₹|rs\.?|inr)\s*){0,5}[:=₹]?\s*([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|लाख|करोड़|kg|litres)?(?:\s+(expected|projected|forecast|estimated))?",
        t,
        re.IGNORECASE,
    ):
        k = "forecast" if (m[1] or m[5]) else m[2].lower().replace("टर्नओवर", "turnover")
=======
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
>>>>>>> origin/Ai-ka-aloo-paratha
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
        r"\b([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|लाख|करोड़)\s+(?:(?:(?:of\s+|ki\s+)?(?:expected|projected|forecast|estimated|income|turnover|revenue|aamdani|आमदनी|टर्नओवर)\s*){1,3}(?:expected|projected|forecast|estimated|hogi|होगी|rahegi|रहेगी)?|expected|projected|forecast|estimated)\b",
        t,
        re.IGNORECASE,
    ):
        is_future = bool(
            "forecast_period" in refs
            or re.search(
                r"\b(?:expected|projected|forecast|estimated|hogi|rahegi|next\s+year|agle\s+saal)\b|होगी|रहेगी|अगले\s+साल",
                m[0],
                re.IGNORECASE,
            )
        )
        key = "forecast" if is_future else "turnover"
        if key not in refs and "forecast" not in refs:
            unit = m[2].lower()
            amount = float(m[1].replace(",", "") or "0") * (
                100000
                if unit.startswith(("la", "लाख"))
                else 10000000
            )
            if amount.is_integer() and amount < 10**15:
                put(key, int(amount), m)
    for m in re.finditer(
        r"\b([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|लाख|करोड़)\s*(?:budget|investment|capital|funding|लागत|निवेश|बजट)\b|\b(?:budget|capital|funding|निवेश|बजट)\s*(?:of|is|hai|₹|rs\.?|inr)?\s*[:=₹]?\s*([\d,]+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|लाख|करोड़)\b",
        t,
        re.IGNORECASE,
    ):
        if "investment" not in refs:
            raw_num = m[1] or m[3]
            unit = (m[2] or m[4] or "").lower()
            amount = float(raw_num.replace(",", "") or "0") * (
                100000
                if unit.startswith(("la", "लाख"))
                else 10000000
                if unit.startswith(("cr", "करोड़"))
                else 1
            )
            if amount.is_integer() and amount < 10**15:
                put("investment", int(amount), m)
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


def analyze_intent(
    text,
    refs,
    scenario,
    pending=None,
    has_prior_checks=False,
    focus=None,
    attached=False,
    third=False,
):
    subtype_match = re.search(
        r"\b(computer shop|laptop shop|electronics shop|mobile shop|software consultancy|it consultancy|consultancy|restaurant|cafe|cloud kitchen|bakery|bakehouse|factory|manufacturing unit|manufacturing|retail store|store|agency|salon|clinic)\b",
        text,
        re.IGNORECASE,
    )
    subtype = subtype_match[1].lower() if subtype_match else None
    topics = []
    for agent_id, caps in AGENT_CAPABILITIES.items():
        if agent_id in ("BusinessIntelligenceAgent", "MasterMediatorAgent"):
            continue
        if any(
            re.search(r"\b" + re.escape(d.replace("_", " ")) + r"\b", text, re.IGNORECASE)
            for d in caps["domains"]
        ):
            topics.append(agent_id)

    is_greeting_head = bool(
        re.match(
            r"^\s*(?:hi+|hello|hey(?:\s+there|\s+samvay)?|namaste(?:\s+ji)?|नमस्ते|good\s+(?:morning|afternoon|evening))(?:\s+(?:samvay|there))?(?:[,!.\s]+(?:how\s+are\s+you(?:\s+doing)?|kaise\s+ho|kya\s+haal\s+hai|hope\s+you(?:'re|\s+are)\s+well))?[!.? ]*$",
            text,
            re.IGNORECASE,
        )
    )
    capability_req = bool(
        re.search(
            r"\b(?:what\s+can\s+you\s+do|how\s+can\s+you\s+help|who\s+are\s+you|your\s+capabilities|what\s+do\s+you\s+(?:support|cover|do)|how\s+does\s+samvay\s+work|what\s+agents?\s+do\s+you\s+have)\b|आप\s+क्या\s+कर\s+सकते|कैसे\s+मदद\s+कर\s+सकते",
            text,
            re.IGNORECASE,
        )
    )
    general_noncompliance = bool(
        re.search(
            r"\b(?:python|javascript|typescript|react|next\.js|java|c\+\+|rust|golang|sql|html|css|code|coding|program|function|algorithm|bug|debug|async|await|api|recursion|binary\s+search|sort\s+(?:a\s+)?list|docker|kubernetes|brainstorm|name\s+ideas|names\s+for|tagline|marketing\s+ideas|blog\s+post|poem|story|joke|capital\s+of|who\s+is|weather|recipe|summarize|explain\s+(?:how|why|what|python|react|docker|ai|ml|closures|photosynthesis|gravity|recursion|async)|write\s+(?:a|an|me)\s+(?:code|script|email|letter|essay|poem|function|query|component))\b",
            text,
            re.IGNORECASE,
        )
    )
    first_person_specific = bool(
        re.search(
            r"\b(?:my\s+(?:company|business|shop|bakery|firm|store|restaurant|cafe|factory|unit|startup)|i\s+(?:run|own|am\s+starting|am\s+opening|want\s+to\s+open|want\s+to\s+start|plan\s+to\s+open|opened)|(?:for|of)\s+my\s+|do\s+i\s+need|check\s+(?:my|gst|fssai))\b|मेरा\s+(?:बिजनेस|व्यवसाय|दुकान)|मैं\s+.*(?:खोल|शुरू)",
            text,
            re.IGNORECASE,
        )
    )
    action_trigger = bool(
        re.search(
            r"\b(?:check|apply|need\s+to\s+(?:get|apply)|required\s+for|reconcil\w*|eligib\w*|do\s+i\s+need|file|submit|prefill|draft|bhar\w*|remind|pending|audit)\b|लागू|चला|चाहिए",
            text,
            re.IGNORECASE,
        )
    )
    advisory_frame = bool(
        re.search(
            r"\b(?:factors?\s+(?:should\s+i|to|i\s+should)?\s*consider|things?\s+to\s+(?:consider|keep\s+in\s+mind|evaluate|know)\s+before|what\s+should\s+(?:i|someone|one)\s+(?:consider|think\s+about|keep\s+in\s+mind)|before\s+(?:starting|opening|launching)\s+(?:a|an)\s+(?:new\s+)?(?:business|startup|company|small\s+business)|difference\s+between|what(?:'s|\s+is)\s+the\s+difference|compare\b|vs\.?|versus|advantages\s+and\s+disadvantages|what\s+(?:is|are)\s+(?:a|an|the)?\s*(?:sole\s+proprietorship|proprietorship|private\s+limited|pvt\s+ltd|llp|partnership|opc|udyam|gst|fssai|foscos|startup\s+india|dpiit|dpcc|iec|dgft|epf)|how\s+does\s+(?:a\s+|an\s+|the\s+)?(?:sole\s+proprietorship|proprietorship|private\s+limited|pvt\s+ltd|llp|partnership|opc|udyam|gst|fssai|startup\s+india|dpcc|iec|dgft|epf)\s+work|explain\s+(?:the\s+)?(?:difference|proprietorship|private\s+limited|llp|partnership|opc|udyam|gst|fssai|startup\s+india|dgft|epf)|tell\s+me\s+about|info(?:rmation)?\s+(?:on|about)|overview\s+of|(?:gst|fssai|udyam|msme|dpcc|dgft|iec|epf|startup\s+india)\s+(?:registration\s+)?info(?:rmation)?|kya\s+hot(?:a|i|e)\s+hai(?:n)?|kya\s+hai|ke\s+baare\s+mein|matlab\s+kya|kise\s+kehte)\b|शुरू\s+करने\s+से\s+पहले|खोलने\s+से\s+पहले|किन\s+बातों\s+का\s+ध्यान|क्या\s+ध्यान\s+रख|क्या\s+अंतर|तुलना|क्या\s+होता\s+है|क्या\s+है|के\s+बारे\s+में|kholne\s+se\s+pehle|shuru\s+karne\s+se\s+pehle|kin\s+baaton|kya\s+antar",
            text,
            re.IGNORECASE,
        )
    )
    business_topic_concept = bool(
        re.search(
            r"\b(?:business(?:es)?|startups?|small\s+business(?:es)?|traditional\s+(?:small\s+)?business(?:es)?|entrepreneur\w*|proprietorship|sole\s+proprietor|partnership|llp|private\s+limited|pvt\s+ltd|opc|udyam|msme|gst|fssai|startup\s+india|dpcc|spcb|iec|dgft|epf|entity|entities|company|companies)\b|व्यवसाय|बिजनेस|स्टार्टअप",
            text,
            re.IGNORECASE,
        )
    )
    explicit_compliance = bool(
        re.search(
            r"\b(?:gst|fssai|foscos|udyam|msme|dpcc|spcb|pcb|dgft|iec|startup\s+india|dpiit|epf|esic|mcd|municip\w*|licen[cs]es?|registrations?|permits?|eligib\w*|compliance|regulatory|show[- ]?cause|audit|readiness|reconcil\w*|checklist|statutory|incorporat\w*|health\s+trade|shop\s+(?:and|&)\s+establishment)\b|लाइसेंस|पंजीकरण|अनुपालन|उद्यम|जीएसटी|एफएसएसएआई",
            text,
            re.IGNORECASE,
        )
    )
    business_knowledge_q = bool(
        advisory_frame
        and business_topic_concept
        and not attached
        and not focus
        and not general_noncompliance
        and not first_person_specific
        and not action_trigger
    )
    business_exploration = bool(
        not attached
        and not focus
        and not general_noncompliance
        and re.search(
            r"\b(?:exploring|thinking\s+about|considering|business\s+plan|profitab\w*|market\s+research|business\s+ideas?|compare\s+(?:ideas|models|options)|pros\s+and\s+cons|should\s+i\s+(?:start|open|choose)|pricing\s+strategy|business\s+model|marketing\s+plan|revenue\s+model|unit\s+economics|pitch\s+deck|which\s+business|what\s+kind\s+of\s+business|haven't\s+decided\s+what\s+business|just\s+exploring|help\s+me\s+decide)\b|व्यापार\s+के\s+विचार|बिजनेस\s+प्लान|कौन\s+सा\s+(?:व्यवसाय|बिजनेस)",
            text,
            re.IGNORECASE,
        )
        and not (first_person_specific and explicit_compliance)
    )
    lang_pref_req = bool(
        not attached
        and not focus
        and not explicit_compliance
        and not business_knowledge_q
        and not refs
        and len(text.strip().split()) <= 10
        and re.search(
            r"\b(?:(?:hinglish|hindi|english)\s+mein|in\s+(?:hinglish|hindi|english)|(?:explain|reply|respond|talk|speak|answer|samjha\w*|baat\s+kar\w*|likh\w*)\s+(?:in\s+|mein\s+)?(?:hinglish|hindi|english)|(?:hinglish|hindi|english)\s+(?:samjha\w*|prefer\w*|chahiye|please))\b|हिन्दी\s+में|हिंदी\s+में",
            text,
            re.IGNORECASE,
        )
    )
    is_greeting = bool(
        is_greeting_head
        and not capability_req
        and not business_knowledge_q
        and not business_exploration
        and not explicit_compliance
        and not general_noncompliance
        and not lang_pref_req
    )
    business_setup = bool(
        not business_knowledge_q
        and not business_exploration
        and (
            bool(subtype)
            or first_person_specific
            or re.search(
                r"\b(?:open(?:ing)?|start(?:ing)?|set(?:ting)?\s+up|run(?:ning)?|establish(?:ing)?|launch(?:ing)?)\s+(?:a|an|my|our)\s+(?:\w+\s+){0,2}(?:bakery|restaurant|cafe|cloud\s+kitchen|shop|store|factory|plant|unit|consultancy|agency|salon|clinic|business|firm|company)\b|खोलना|खोल\s*रहा|शुरू\s*कर",
                text,
                re.IGNORECASE,
            )
            or (
                re.search(r"\bwhat\s+(?:should\s+i|do\s+i)\s+(?:need|prepare)\b", text, re.IGNORECASE)
                and bool(refs)
            )
        )
        and not (advisory_frame and not first_person_specific and not subtype)
    )
    notice_req = bool(
        re.search(
            r"\b(?:notice|clause|circular|show[- ]?cause)\b|\b(?:translate|explain)\b[^.!?\n]*\b(?:notice|clause|circular|order|letter|gst|fssai|govt|government)\b",
            text,
            re.IGNORECASE,
        )
    )
    draft_req = bool(
        re.search(
            r"\b(?:prefill|gst\s+draft|compliance\s+draft|mock\s+draft|(?:fill|complete|prepare|map|bhar\w*)\s+(?:my\s+|the\s+|mera\s+)?(?:mock\s+)?(?:draft|form|application)|draft\s+(?:the\s+)?(?:form|application)|form\s+bhar\w*)\b|फॉर्म\s*भर",
            text,
            re.IGNORECASE,
        )
    )
    reminder_req = bool(
        re.search(
            r"\b(?:set\s+(?:a\s+)?reminder|remind\s+me|schedule\s+(?:a\s+)?reminder|yaad\s+dila\w*)\b",
            text,
            re.IGNORECASE,
        )
    )
    pending_req = bool(
        re.search(
            r"\b(?:what\s+is\s+pending|show\s+(?:my\s+)?pending|pending\s+tasks?|unfinished)\b",
            text,
            re.IGNORECASE,
        )
    )
    scenario_req = bool(
        (
            re.search(
                r"\b(?:what\s+if|suppose|hypothetical|agar|imagine|scenario)\b|अगर",
                text,
                re.IGNORECASE,
            )
            and (
                scenario
                or explicit_compliance
                or business_setup
                or bool(
                    re.search(
                        r"\b(?:city|branch|turnover|employees|workers|investment|unit|expand|noida|delhi|kanpur|bengaluru|mumbai|pune|chennai|hyderabad|open\s+in)\b",
                        text,
                        re.IGNORECASE,
                    )
                )
            )
        )
        or scenario
    )
    scheme_req = bool(
        re.search(
            r"\b(?:startup\s+india|dpiit|udyam|yojana|msme\s+scheme|gov(?:ernment|t)?\s+(?:scheme|subsidy|grant))\b",
            text,
            re.IGNORECASE,
        )
    )
    checklist_req = bool(
        re.search(
            r"\b(?:eligible|eligibility|registrations?|licen[cs]es?|permits?|checklist|chahiye)\b",
            text,
            re.IGNORECASE,
        )
        or (
            re.search(r"\b(?:need\s+to\s+start|what\s+do\s+i\s+need)\b", text, re.IGNORECASE)
            and (bool(refs) or business_setup or explicit_compliance)
        )
    )

    uncertain = bool(
        re.search(
            r"\b(?:not sure|don't know|do not know|unsure|uncertain|no idea|haven't decided|not decided|pata nahi|abhi nahi|decide nahi)\b",
            text,
            re.IGNORECASE,
        )
    )
    pending_answer_cues = bool(
        pending
        and not text.strip().endswith("?")
        and not re.match(
            r"^\s*(?:why|what|which|where|when|who|whom|whose|how|explain|tell|compare|define|kya|kyun|kyu|kaise|kaun|kaha|kab)\b",
            text,
            re.IGNORECASE,
        )
        and re.search(
            r"\b(?:business|shop|bakery|store|company|firm|unit|factory|product\w*|goods|services?|cakes?|cookies?|breads?|pastries|biscuits?|sweets?|premises?|office|home|house|rent\w*|commercial|sell\w*|sale|online|offline|e[- ]?commerce|market\w*|turnover|revenue|budget|invest\w*|capital|staff|worker\w*|employee\w*|export\w*|import\w*|llp|private|partner\w*|proprietor\w*|manufactur\w*|prepar\w*|bak\w*|resell\w*|resale|in[- ]?house|operat\w*|purchas\w*|finish\w*)\b",
            text,
            re.IGNORECASE,
        )
    )
    short_followup = bool(
        (has_prior_checks or pending)
        and not is_greeting
        and not capability_req
        and not business_knowledge_q
        and not business_exploration
        and not general_noncompliance
        and not lang_pref_req
        and (
            bool(refs)
            or uncertain
            or len(text.strip().split()) <= 5
            or pending_answer_cues
            or bool(
                re.search(
                    r"\b(?:yes|haan|ok|confirm|continue|resume|actually|sorry|instead)\b|खुद|कमर्शियल|दुकान",
                    text,
                    re.IGNORECASE,
                )
            )
        )
    )

    concrete_business_facts = bool(
        refs
        and not general_noncompliance
        and not is_greeting
        and not re.search(
            r"\b(?:what\s+is\s+(?:a|an|the)|tell\s+me\s+about|define|history\s+of|examples?\s+of|brainstorm|names?\s+for)\b",
            text,
            re.IGNORECASE,
        )
        and (
            ("activity" in refs and len(refs) >= 2)
            or any(
                k in refs
                for k in (
                    "turnover",
                    "forecast",
                    "investment",
                    "employees",
                    "trade",
                    "process",
                    "discharge",
                    "category",
                    "exemption",
                )
            )
        )
    )

    has_specialist_trigger = bool(
        focus
        or attached
        or (third and not lang_pref_req and not is_greeting and not capability_req and not business_knowledge_q)
        or (
            not capability_req
            and not business_exploration
            and not business_knowledge_q
            and not lang_pref_req
            and (
                explicit_compliance
                or notice_req
                or draft_req
                or reminder_req
                or pending_req
                or scenario_req
                or scheme_req
                or checklist_req
                or (business_setup and not general_noncompliance)
                or concrete_business_facts
                or short_followup
            )
        )
        or (
            business_exploration
            and (explicit_compliance or notice_req or draft_req or checklist_req)
        )
    )

    if not has_specialist_trigger:
        mode = "conversation"
        if is_greeting:
            goal = "greeting"
        elif lang_pref_req:
            goal = "language_preference"
        elif capability_req:
            goal = "capability"
        elif business_knowledge_q:
            goal = "business_knowledge"
        elif business_exploration:
            goal = "business_exploration"
        elif general_noncompliance:
            goal = "out_of_scope"
        elif re.search(
            r"\b(?:help|check|verify|status|next|clarify|what\s+should\s+i\s+do|samjhao|madad)\b",
            text,
            re.IGNORECASE,
        ):
            goal = "clarification"
        else:
            goal = "conversation"
        topics = []
    elif third and not focus and not attached:
        mode = "specialist"
        goal = "third_party"
        topics = []
    else:
        mode = "specialist"
        dept_topics = [a for a in topics if a in SOURCES]
        broad_checklist = bool(
            re.search(
                r"\b(?:all\s+(?:registrations?|licen[cs]es?|checks?)|registrations|licen[cs]es|permits|checklist|all\s+checks)\b|\bregistration\b[^.!?\n]*\b(?:and|&|with)\b|sabhi\s+(?:registrations?|licen[cs]es?)",
                text,
                re.IGNORECASE,
            )
            or (
                len(dept_topics) != 1
                and re.search(
                    r"\b(?:registrations?|licen[cs]es?|permits?|checklist)\b|chahiye",
                    text,
                    re.IGNORECASE,
                )
            )
        )
        focused_dept = (
            len(dept_topics) == 1
            and not broad_checklist
            and not any(
                a in UTILITY_FOCUSED - {"RegistrationEligibilityAgent"} for a in topics
            )
        )
        if focused_dept:
            topics = dept_topics
        progressive_onboarding = bool(
            not focus
            and not attached
            and not has_prior_checks
            and not pending
            and business_setup
            and not general_noncompliance
            and not explicit_compliance
            and not checklist_req
            and not notice_req
            and not draft_req
            and not reminder_req
            and not pending_req
            and not scenario_req
            and not scheme_req
            and "city" not in refs
            and "state" not in refs
            and not any(
                k in refs
                for k in ("employees", "trade", "process", "turnover", "investment")
            )
        )
        if scenario_req:
            goal = "scenario_simulation"
        elif notice_req:
            goal = "notice_translation"
        elif reminder_req:
            goal = "reminder"
        elif pending_req or re.search(r"\b(audit|ready|readiness)\b", text, re.IGNORECASE):
            goal = "audit_readiness"
        elif draft_req:
            goal = "draft_prefill"
        elif scheme_req:
            goal = "scheme_discovery"
        elif checklist_req and not focused_dept:
            goal = "registration_checklist"
        elif explicit_compliance:
            goal = "specific_compliance"
        elif progressive_onboarding:
            goal = "business_onboarding"
        elif refs or business_setup:
            goal = "fact_update"
        else:
            goal = "general_guidance"
        if not topics and not explicit_compliance and not focus and not attached and not business_setup and not short_followup:
            topics = []

    if re.search(
        r"\b(?:second\s+business|another\s+business|new\s+business|separate\s+business|additional\s+business|different\s+business|doosra\s+business|naya\s+business|also\s+(?:starting|opening))\b",
        text,
        re.IGNORECASE,
    ):
        switch_mode = "additional"
    elif re.search(
        r"\b(?:sorry|actually|instead|meant|galti\s+se|replace|correct|change\s+to|switch\s+to|make\s+it|not\s+(?:a\s+)?(?:computer|retail|bakery|restaurant|consultancy|factory))\b",
        text,
        re.IGNORECASE,
    ):
        switch_mode = "correction"
    else:
        switch_mode = "unspecified"

    return {
        "mode": mode,
        "goal": goal,
        "subtype": subtype,
        "topics": list(dict.fromkeys(topics)),
        "has_new_facts": bool(refs) and mode == "specialist",
        "switch_mode": switch_mode,
        "uncertain": bool(
            re.search(
                r"\b(?:not sure|don't know|do not know|unsure|uncertain|no idea|haven't decided|not decided|pata nahi|abhi nahi|decide nahi)\b",
                text,
                re.IGNORECASE,
            )
        ),
    }


@register("BusinessIntelligence", "extract", "text prior pending has_prior_checks focus attached", 1)
def intake(text, prior, pending, has_prior_checks=False, focus=None, attached=False):
    third = bool(
        re.search(
<<<<<<< HEAD
            r"\b(my friend|friend(?:'s)?|brother(?:'s)?|sister(?:'s)?|dost|neighbour(?:'s)?|his|her|उनका)\b|\bclient\s+(?:has|runs|wants|owns|opened|is\s+starting)\b",
=======
            r"\b(friend|client|brother|sister|dost|neighbour|his|her|à¤‰à¤¨à¤•à¤¾)\b",
>>>>>>> origin/Ai-ka-aloo-paratha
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
        and pending == "preparation"
        and "preparation" not in refs
    ):
        clean_prep = text.strip()
        low_prep = clean_prep.lower()
        prep_question = bool(
            clean_prep.endswith("?")
            or re.match(
                r"^(?:why|what|which|where|when|who|whom|whose|how|explain|tell|kya|kyun|kyu|kaise)\b",
                low_prep,
            )
        )
        if not prep_question and not re.search(
            r"\b(?:not sure|don't know|do not know|unsure|uncertain|no idea|pata nahi|abhi nahi|decide nahi)\b",
            low_prep,
        ):
            has_make = bool(
                re.search(
                    r"\b(?:manufactur\w*|produc(?:e|ing)|mak(?:e|ing)|bak(?:e|ing)|prepar(?:e|ing)|in[- ]?house|homemade|home[- ]?made|self[- ]?made|khud|yourself|ourselves|myself|own)\b",
                    low_prep,
                )
                and not re.search(
                    r"\b(?:don't|do not|not|never|no|nahi)\s+(?:manufactur\w*|produc\w*|mak\w*|bak\w*|prepar\w*)\b",
                    low_prep,
                )
            )
            has_resale = bool(
                re.search(
                    r"\b(?:resell\w*|resale|re[- ]?sell\w*|purchase\s+and\s+(?:re)?sell|buy\s+and\s+(?:re)?sell|outsourc\w*|ready[- ]?made|trad(?:e|ing)\s+only|packaged\s+(?:only|items|goods|products))\b",
                    low_prep,
                )
            )
            if has_make:
                refs["preparation"] = {
                    "value": "prepare",
                    "span": clean_prep,
                    "source": "user",
                    "confidence": 0.85,
                }
            elif has_resale:
                refs["preparation"] = {
                    "value": "resale",
                    "span": clean_prep,
                    "source": "user",
                    "confidence": 0.85,
                }
    if (
        not third
        and len(parts) == 1
        and pending == "period"
        and not refs
        and re.fullmatch(r"\s*(?:FY\s*)?20\d\d[-/]\d{2,4}\s*", text, re.IGNORECASE)
    ):
        refs["period"] = {
            "value": text.strip(),
            "span": text,
            "source": "user",
            "confidence": 0.9,
        }
    if (
        not third
        and len(parts) == 1
        and pending == "preparation"
        and "preparation" not in refs
    ):
        clean_prep = text.strip()
        low_prep = clean_prep.lower()
        prep_question = bool(
            clean_prep.endswith("?")
            or re.match(
                r"^(?:why|what|which|where|when|who|whom|whose|how|explain|tell|kya|kyun|kyu|kaise)\b",
                low_prep,
            )
        )
        if not prep_question and not re.search(
            r"\b(?:not sure|don't know|do not know|unsure|uncertain|no idea|pata nahi|abhi nahi|decide nahi)\b",
            low_prep,
        ):
            has_make = bool(
                re.search(
                    r"\b(?:manufactur\w*|produc(?:e|ing)|mak(?:e|ing)|bak(?:e|ing)|prepar(?:e|ing)|in[- ]?house|homemade|home[- ]?made|self[- ]?made|khud|yourself|ourselves|myself|own)\b",
                    low_prep,
                )
                and not re.search(
                    r"\b(?:don't|do not|not|never|no|nahi)\s+(?:manufactur\w*|produc\w*|mak\w*|bak\w*|prepar\w*)\b",
                    low_prep,
                )
            )
            has_resale = bool(
                re.search(
                    r"\b(?:resell\w*|resale|re[- ]?sell\w*|purchase\s+and\s+(?:re)?sell|buy\s+and\s+(?:re)?sell|outsourc\w*|ready[- ]?made|trad(?:e|ing)\s+only|packaged\s+(?:only|items|goods|products))\b",
                    low_prep,
                )
            )
            if has_make:
                refs["preparation"] = {
                    "value": "prepare",
                    "span": clean_prep,
                    "source": "user",
                    "confidence": 0.85,
                }
            elif has_resale:
                refs["preparation"] = {
                    "value": "resale",
                    "span": clean_prep,
                    "source": "user",
                    "confidence": 0.85,
                }
    if (
        not third
        and len(parts) == 1
        and pending
        in (
            "city",
            "state",
            "authority",
            "states",
            "worker_type",
            "premises",
            "period",
            "activity",
            "preparation",
            "supplies",
            "channel",
            "trade",
            "exemption",
            "entity",
            "formation",
            "category",
            "process",
            "discharge",
        )
        and not refs
        and re.fullmatch(r"[a-zA-Z .-]{2,40}", text.strip())
        and text.strip().lower()
        not in (
            "yes",
            "haan",
            "no",
            "nahi",
            "none",
            "nothing",
            "na",
            "n/a",
            "skip",
            "later",
            "cancel",
            "unknown",
            "unsure",
            "not sure",
            "don't know",
            "dont know",
            "maybe",
            "pata nahi",
            "abhi nahi",
            "maloom nahi",
            "what is pending",
            "continue",
            "hello",
            "pending",
            "resume",
            "show my pending tasks",
        )
    ):
        clean_text = text.strip()
        low = clean_text.lower()
        non_value_query = bool(
            clean_text.endswith("?")
            or re.search(
                r"\b(?:why|what|which|where|when|who|whom|whose|how|explain|tell|meaning|mean|difference|help|compare|gst|fssai|foscos|udyam|msme|dpcc|spcb|dgft|iec|epf|esic|mcd|startup|dpiit|notice|draft|scenario|audit|remind|kya|kyun|kyu|kaise|kaun|kaha|kab|samjha\w*|bata\w*)\b",
                low,
            )
            or re.match(
                r"^(?:is|are|do|does|did|can|could|will|would|should|for|about|with|from|that|this|here|no|not)\b",
                low,
            )
        )
        if (
            non_value_query
            or pending == "activity"
            and low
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
            and low
            not in (
                "resale",
                "prepare",
                "resell",
            )
            or pending == "period"
        ):
            pass
        elif len(clean_text.split()) < 4:
            refs[pending] = {
                "value": clean_text,
                "span": clean_text,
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
<<<<<<< HEAD
    changes = validate({k: v["value"] for k, v in refs.items()})
    for k, v in changes.items():
        refs[k]["value"] = v
    scenario = (
        validate({k: v["value"] for k, v in extract(parts[1]).items()})
        if len(parts) > 1
        else None
    )
    prelim_intent = analyze_intent(
        text,
        refs,
        scenario,
        pending=pending,
        has_prior_checks=has_prior_checks,
        focus=focus,
        attached=attached,
        third=third,
    )
    out_lang = language(text, prior)
    if prelim_intent.get("goal") == "language_preference":
        low_lp = text.lower()
        if "english" in low_lp:
            out_lang = "en"
        elif "hinglish" in low_lp or "hindi" in low_lp or re.search(r"[\u0900-\u097f]", text):
            out_lang = "hi"
    if prelim_intent["mode"] == "conversation" and not focus and not attached:
        return {
            "lang": out_lang,
            "third": third,
            "refs": {},
            "changes": {},
            "scenario": None,
            "intent": prelim_intent,
        }
    return {
        "lang": out_lang,
        "third": third,
        "refs": refs,
        "changes": changes,
        "scenario": scenario,
        "intent": prelim_intent,
    }


UTILITY_FOCUSED = {
    "GovernmentLanguageTranslatorAgent",
    "ComplianceReminderAgent",
    "RegulatoryDigitalTwinAgent",
    "ComplianceDominoAgent",
    "RegulatoryDNAAgent",
    "SchemeDiscoveryAgent",
    "DocumentIntelligenceAgent",
    "DocumentVerificationAgent",
    "ZeroFormIntelligenceAgent",
    "RegistrationEligibilityAgent",
    "IndependentAuditAgent",
}


def discover_agents(facts, intent, attached, scenario, thinking):
    """Select specialist and utility agents using declared capabilities and intent."""
    goal = (intent or {}).get("goal", "general_guidance")
    topics = (intent or {}).get("topics", [])
    act = facts.get("activity")
    plan = []

    if scenario is not None or goal == "scenario_simulation":
        plan.append("RegulatoryDigitalTwinAgent")
    if attached:
        plan.extend(["DocumentIntelligenceAgent", "DocumentVerificationAgent"])

    # Capability-matched explicit topics (never skip a direct question like "Do I need FSSAI?",
    # so the specialist can explicitly confirm applicability or inapplicability)
    for agent_id in topics:
        if agent_id in REGISTRY:
            plan.append(agent_id)

    if goal == "scheme_discovery" or "SchemeDiscoveryAgent" in plan:
        plan.extend(["SchemeDiscoveryAgent", "MSMEUdyamAgent", "StartupIndiaAgent"])
    if goal == "draft_prefill" or "ZeroFormIntelligenceAgent" in plan:
        plan.extend(
            ["DocumentVerificationAgent", "ZeroFormIntelligenceAgent", "IndependentAuditAgent"]
        )
    if goal == "notice_translation":
        plan.append("GovernmentLanguageTranslatorAgent")
    if goal == "reminder":
        plan.append("ComplianceReminderAgent")
    if goal == "audit_readiness":
        plan.append("IndependentAuditAgent")

    # Add domain specialists ONLY when compliance/checklist/fact work actually calls for them
    narrow_utility_only = goal in (
        "notice_translation",
        "reminder",
        "scenario_simulation",
        "draft_prefill",
    ) and not thinking
    if (intent or {}).get("mode") == "conversation" and not thinking and not attached:
        return []
    has_new_facts = bool((intent or {}).get("has_new_facts"))
    if goal == "business_onboarding" and not thinking:
        return list(dict.fromkeys(plan))
    if not narrow_utility_only and (
        thinking
        or has_new_facts
        or goal in ("registration_checklist", "audit_readiness", "fact_update", "general_guidance")
        or (goal == "specific_compliance" and not topics)
        or "RegistrationEligibilityAgent" in plan
    ):
        for dept in departments(facts):
            caps = REGISTRY[dept]["capabilities"]
            allowed = caps["activities"]
            if "*" in allowed or not act or act in allowed:
                plan.append(dept)

    if thinking:
        plan.extend(
            [
                "ComplianceDominoAgent",
                "DocumentVerificationAgent",
                "RegistrationEligibilityAgent",
            ]
        )
        if facts:
            plan.append("RegulatoryDNAAgent")
        plan.append("IndependentAuditAgent")
    elif attached:
        plan.append("IndependentAuditAgent")
    return list(dict.fromkeys(plan))


@register(
    "MasterMediator",
    "route",
    "text facts focus thinking attached scenario intent",
    2,
)
def route(text, facts, focus, thinking, attached, scenario, intent=None):
    if (
        not focus
        and not attached
        and re.fullmatch(
            r"\s*(?:hi|hello|hey|namaste|नमस्ते|hii+|good\s+(?:morning|afternoon|evening))[!. ]*",
            text,
            re.IGNORECASE,
        )
    ):
        return {"plan": [], "greeting": True, "mode": "conversation"}
    if (intent or {}).get("mode") == "conversation" and not focus and not attached and not thinking:
        return {
            "plan": [],
            "greeting": bool((intent or {}).get("goal") == "greeting"),
            "mode": "conversation",
        }
    if (intent or {}).get("goal") == "third_party" and not focus and not attached:
        return {"plan": [], "greeting": False, "mode": "specialist"}
    if focus in UTILITY_FOCUSED and not thinking:
        plan = [focus]
        if attached:
            plan += ["DocumentIntelligenceAgent", "DocumentVerificationAgent"]
        if focus == "SchemeDiscoveryAgent":
            plan += ["MSMEUdyamAgent", "StartupIndiaAgent"]
        elif focus == "ZeroFormIntelligenceAgent":
            plan += ["DocumentVerificationAgent"]
        elif focus in ("RegistrationEligibilityAgent", "IndependentAuditAgent"):
            plan += departments(facts)
        return {"plan": list(dict.fromkeys(plan)), "greeting": False, "mode": "specialist"}
    if intent is None:
        intent = analyze_intent(text, {}, scenario, focus=focus, attached=attached)
    plan = [focus] if focus else []
    plan.extend(discover_agents(facts, intent, attached, scenario, thinking))
    return {"plan": list(dict.fromkeys(plan)), "greeting": False, "mode": intent.get("mode", "specialist")}
=======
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
>>>>>>> origin/Ai-ka-aloo-paratha


def specialist(name):
    @register(name[:-5], name[:-5] + "_screen", "facts hi deva", 3)
    def check(facts, hi, deva=False):
        subset = {
            k: v
            for k, v in facts.items()
            if k in SOURCES[name]["fields"] or k in ("state", "city")
        }
        return screen(name, subset, hi, deva=True) if deva else screen(name, subset, hi)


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
            screen(c["agent"], snapshot["facts"], hi, deva=deva)["message"]
            for hi in (True, False)
            for deva in ((False, True) if hi else (False,))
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
    brief = build_specialist_brief(agent, ctx, args.get("facts"))
    req = AgentRequest(
        agent_id=agent,
        allowed_tools=[spec["tool"]],
        authorized_fact_refs=args.get("facts", {}),
        evidence_refs=[x["id"] for x in args.get("docs", [])],
        rule_versions=[SOURCES[agent]["version"]] if agent in SOURCES else [],
        prompt_version=brief["version"],
        prompt_objective=brief["objective"],
        scoped_context=brief["context"],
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

<<<<<<< HEAD

_CANONICAL_VALUES = {
    "preparation": {"prepare", "resale"},
    "channel": {"offline", "online", "ecommerce", "e-commerce", "both"},
    "trade": {"export", "import", "both"},
    "supplies": {"goods", "services", "both"},
    "exemption": {"yes", "no"},
    "category": {"white", "green", "orange", "red"},
    "worker_type": {"permanent", "contract", "part-time"},
}
_ORCHESTRATORS = {"BusinessIntelligenceAgent", "MasterMediatorAgent"}
_HEDGE_RE = re.compile(
    r"\b(?:probably|maybe|might|perhaps|not\s+sure\s+but|possibly|shayad|lagbhag)\b",
    re.IGNORECASE,
)
_CONFIRM_SHORT_RE = re.compile(
    r"^\s*(?:yes|haan|han|ji|ok|okay|sure|confirm|confirmed|correct|right|theek\s+hai|bilkul)(?:\s+(?:please|ji|confirm|that))?[!. ]*$",
    re.IGNORECASE,
)
_ANAPHORA_RE = re.compile(
    r"\b(?:that\s+one|about\s+that|for\s+that|that\s+registration|that\s+check|uske\s+baare\s+mein|uss\s+wale|woh\s+wala)\b",
    re.IGNORECASE,
)
_HI_CASUAL_GREET_RE = re.compile(
    r"^\s*(?:hi+|hello|hey|namaste|नमस्ते|good\s+(?:morning|afternoon|evening))(?:\s+(?:there|samvay|ji))?(?:[,!.\s]+(?:kaise\s+(?:ho|hi|hai|hain)|kya\s+haal\s+hai|how\s+are\s+you))?[!.? ]*$",
    re.IGNORECASE,
)
_HI_REGISTER_Q_RE = re.compile(
    r"\b(?:kaise\s+register\s+k(?:a)?r\w*|register\s+kaise\s+k(?:a)?r\w*|kya\s+(?:details|documents?)\s+(?:share|de(?:ni|na|in))\s+k(?:a)?r\w*|kaun\s*se?\s+(?:registrations?|licen[cs]es?)\s+chahiye)\b",
    re.IGNORECASE,
)
_PENDING_PRIORITY = (
    "activity",
    "preparation",
    "premises",
    "city",
    "channel",
    "supplies",
    "employees",
    "worker_type",
    "turnover",
    "period",
    "investment",
)


_HYPOTHETICAL_RE = re.compile(
    r"\b(?:what\s+if|suppose|hypothetically|hypothetical|imagine|scenario|agar)\b|अगर",
    re.IGNORECASE,
)
_EXPLICIT_CORRECTION_RE = re.compile(
    r"\b(?:sorry|actually|instead|meant|galti\s+se|replace|correct(?:\s+it)?|change\s+to|switch\s+to|moved\s+to|shifted\s+to|relocated\s+to|update\s+to|make\s+it|not\s+(?:in\s+)?(?:delhi|meerut|noida|kanpur|mumbai|pune|bengaluru|a\s+)?\w+)\b|(?:नहीं|बल्कि|गलत|सुधार)",
    re.IGNORECASE,
)


def _cil_explicit_topics(text: str) -> list[str]:
    found = []
    for agent_id, caps in AGENT_CAPABILITIES.items():
        if agent_id in _ORCHESTRATORS:
            continue
        if any(
            re.search(r"\b" + re.escape(d.replace("_", " ")) + r"\b", text, re.IGNORECASE)
            for d in caps["domains"]
        ):
            found.append(agent_id)
    return found


def _user_expressed_correction(text: str) -> str:
    local_intent = analyze_intent(text, {}, None)
    sw = local_intent.get("switch_mode", "unspecified")
    if sw in ("correction", "additional"):
        return sw
    if _EXPLICIT_CORRECTION_RE.search(text):
        return "correction"
    if (
        "activity" not in extract(text)
        and re.search(
            r"\b(?:my|mera|meri)\s+(?:city|state|location|turnover|revenue|income|investment|budget|employees|workers|staff|premises|address|channel|trade|shehar|pata)\s+(?:is|are|has\s+changed\s+to|changed\s+to|hai)\b",
            text,
            re.IGNORECASE,
        )
    ):
        return "correction"
    return "unspecified"


def _cil_utility_allowed(
    agent_id: str,
    text: str,
    raw_state: dict,
    scope: str,
    intent: str,
    has_hypothetical: bool,
    has_fact_updates: bool,
) -> bool:
    focus = raw_state.get("focus")
    attached = bool(raw_state.get("attached"))
    think = bool(raw_state.get("think"))
    docs_count = int(raw_state.get("docs_count") or 0) if isinstance(raw_state.get("docs_count"), int) else 0
    if focus == agent_id:
        return True
    if agent_id in ("DocumentIntelligenceAgent", "DocumentVerificationAgent"):
        return attached or docs_count > 0 or think or bool(
            re.search(r"\b(?:doc\w*|pdf|upload\w*|scan|verify|lease|rent\s+agreement)\b", text, re.IGNORECASE)
        )
    if agent_id == "RegulatoryDigitalTwinAgent":
        return scope == "hypothetical" or has_hypothetical or bool(
            re.search(r"\b(?:scenario|simulat\w*|digital\s+twin)\b", text, re.IGNORECASE)
        )
    if agent_id == "GovernmentLanguageTranslatorAgent":
        return bool(
            re.search(r"\b(?:notice|clause|circular|show[- ]?cause|translate|letter)\b", text, re.IGNORECASE)
        )
    if agent_id == "ComplianceReminderAgent":
        return bool(
            re.search(r"\b(?:remind\w*|schedule|deadline|yaad)\b", text, re.IGNORECASE)
        )
    if agent_id == "ZeroFormIntelligenceAgent":
        return scope == "self_business" and bool(
            re.search(r"\b(?:draft|prefill|form|bhar\w*|application)\b", text, re.IGNORECASE)
        )
    if agent_id == "IndependentAuditAgent":
        return scope == "self_business" and (
            think
            or attached
            or bool(re.search(r"\b(?:audit|readiness|ready|pending|blockers?)\b", text, re.IGNORECASE))
        )
    if agent_id == "RegistrationEligibilityAgent":
        return scope == "self_business" and (
            think
            or intent == "compliance_check"
            or bool(re.search(r"\b(?:eligib\w*|registrations?|licen[cs]es?|permits?|checklist)\b", text, re.IGNORECASE))
        )
    if agent_id == "SchemeDiscoveryAgent":
        return scope == "self_business" and (
            think
            or bool(re.search(r"\b(?:scheme|schemes|yojana|subsidy|grant|benefit|startup\s+india|udyam|dpiit)\b", text, re.IGNORECASE))
        )
    if agent_id == "ComplianceDominoAgent":
        return scope == "self_business" and (
            think
            or bool(re.search(r"\b(?:domino|dependenc\w*|impact)\b", text, re.IGNORECASE))
        )
    if agent_id == "RegulatoryDNAAgent":
        return scope == "self_business" and (
            think
            or has_fact_updates
            or bool(re.search(r"\b(?:dna|passport|profile)\b", text, re.IGNORECASE))
        )
    return False


def _cil_next_pending(
    effective_facts: dict,
    selected_agents: list[str],
    skipped_fields: list[str],
    explicit_topics: set[str] | list[str] = (),
) -> str | None:
    city_val = str(effective_facts.get("city") or "").strip().lower()
    state_val = str(effective_facts.get("state") or "").strip().lower()
    non_delhi = bool((city_val or state_val) and city_val != "delhi" and state_val != "delhi")
    mandatory_missing: set[str] = set()
    optional_explicit_missing: set[str] = set()
    explicit_set = set(explicit_topics)
    for aid in selected_agents:
        if aid not in SOURCES:
            continue
        chk = screen(aid, effective_facts)
        if chk["kind"] in ("mandatory", "conditional"):
            for k in chk["missing"]:
                if k in effective_facts or k in skipped_fields:
                    continue
                if non_delhi and k == "authority":
                    continue
                mandatory_missing.add(k)
        elif aid in explicit_set:
            for k in chk["missing"]:
                if k in effective_facts or k in skipped_fields:
                    continue
                if non_delhi and k == "authority":
                    continue
                optional_explicit_missing.add(k)
    missing_set = mandatory_missing or optional_explicit_missing
    if not effective_facts.get("activity") and "activity" not in skipped_fields:
        return "activity"
    for key in _PENDING_PRIORITY:
        if key in missing_set:
            return key
    return next(iter(missing_set), None)


def _resolve_provisional_confirmation(
    raw_state: dict,
    semantic_summary: dict | None,
) -> tuple[str | None, object, bool]:
    """Return matching non-stale (field, value, is_projected) from local provisional_refs, or (None, None, False)."""
    if not isinstance(raw_state, dict):
        return None, None, False
    prov_raw = raw_state.get("provisional_refs")
    if not isinstance(prov_raw, dict) or not prov_raw:
        return None, None, False
    prov_version = raw_state.get("provisional_version")
    conf_version = raw_state.get("confirmed_version")
    if (
        prov_version is not None
        and conf_version is not None
        and prov_version != conf_version
    ):
        return None, None, False
    pending_field = (
        raw_state.get("pending_field")
        if isinstance(raw_state.get("pending_field"), str)
        and raw_state.get("pending_field") in FIELDS
        else None
    )
    raw_summary = semantic_summary if isinstance(semantic_summary, dict) else {}
    target_prov = None
    if pending_field and pending_field in prov_raw:
        target_prov = pending_field
    elif raw_summary.get("pending_confirmation"):
        summary_q = raw_summary.get("last_question_field")
        if isinstance(summary_q, str) and summary_q in prov_raw:
            target_prov = summary_q
    if not target_prov or target_prov not in FIELDS:
        return None, None, False
    raw_pv = prov_raw[target_prov]
    pv = raw_pv.get("value") if isinstance(raw_pv, dict) else raw_pv
    pv_temp = raw_pv.get("temporal") if isinstance(raw_pv, dict) else None
    is_proj_prov = target_prov in PROJECTED_ONLY_FIELDS or pv_temp == "projected"
    return target_prov, pv, is_proj_prov


def _local_interpret(
    text: str,
    state: dict | None = None,
    semantic_summary: dict | None = None,
) -> ConversationDecision:
    """Deterministic local ConversationDecision builder with zero cloud calls."""
    raw_state = state if isinstance(state, dict) else {}
    raw_summary = semantic_summary if isinstance(semantic_summary, dict) else {}
    snap_facts = (
        dict(raw_state.get("snapshot_facts"))
        if isinstance(raw_state.get("snapshot_facts"), dict)
        else {}
    )
    refs_raw = raw_state.get("refs") if isinstance(raw_state.get("refs"), dict) else {}
    refs_vals = {
        k: (v.get("value") if isinstance(v, dict) else v)
        for k, v in refs_raw.items()
        if (v.get("value") if isinstance(v, dict) else v) is not None
    }
    facts = (
        dict(raw_state.get("facts"))
        if isinstance(raw_state.get("facts"), dict)
        else (snap_facts | refs_vals)
    )
    pending_field = (
        raw_state.get("pending_field")
        if isinstance(raw_state.get("pending_field"), str)
        and raw_state.get("pending_field") in FIELDS
        else None
    )
    if pending_field is None and isinstance(raw_summary.get("last_question_field"), str):
        cand_q = raw_summary["last_question_field"]
        if cand_q in FIELDS:
            pending_field = cand_q

    open_checks = [
        a
        for a in (raw_state.get("open_checks") or [])
        if isinstance(a, str) and a in REGISTRY
    ]
    skipped_fields = [
        k
        for k in (raw_state.get("skipped_fields") or [])
        if isinstance(k, str) and k in FIELDS
    ]
    focus = raw_state.get("focus") if isinstance(raw_state.get("focus"), str) else None
    attached = bool(raw_state.get("attached"))
    prior_lang = "hi" if raw_state.get("lang") == "hi" else "en"
    out_lang = language(text, prior_lang)
    prior_script = raw_state.get("hi_script")
    out_script = (
        "latin"
        if out_lang == "en"
        else hindi_script(
            text, prior_script if prior_script in ("roman", "deva") else None
        )
    )
    has_prior_checks = bool(open_checks or pending_field or refs_vals or snap_facts)

    # 1. Explicit Hinglish casual greetings & bare short confirmations / anaphora
    if not focus and not attached and _HI_CASUAL_GREET_RE.match(text):
        return ConversationDecision(
            intent="greeting",
            intent_confidence=0.95,
            language=out_lang,
            script=out_script,
            scope="non_business",
            message_interpretation="Casual greeting in English/Hinglish.",
            pending_resolution=PendingResolution(
                status="unanswered" if pending_field else "not_applicable",
                target_field=pending_field,
            ),
            action="respond_direct",
            next_pending_field=pending_field,
        )

    if not focus and not attached and _CONFIRM_SHORT_RE.match(text):
        target_prov, pv, is_proj_prov = _resolve_provisional_confirmation(
            raw_state, raw_summary
        )
        if target_prov is not None:
            promoted_kw = (
                {
                    "projected_facts": [
                        FactUpdate(
                            field=target_prov,
                            value=pv,
                            temporal="projected",
                            confidence=0.9,
                        )
                    ]
                }
                if is_proj_prov
                else {
                    "extracted_facts": [
                        FactUpdate(
                            field=target_prov,
                            value=pv,
                            temporal="current",
                            confidence=0.9,
                        )
                    ]
                }
            )
            return ConversationDecision(
                intent="answer_to_pending" if target_prov == pending_field else "new_business_facts",
                intent_confidence=0.9,
                language=out_lang,
                script=out_script,
                scope="self_business",
                message_interpretation="User confirmed provisional value.",
                **promoted_kw,
                pending_resolution=PendingResolution(
                    status="resolved" if target_prov == pending_field else ("unanswered" if pending_field else "not_applicable"),
                    target_field=pending_field if pending_field else None,
                ),
                action="update_and_check",
                requested_agents=[
                    a for a in departments(facts | {target_prov: pv}) if a in REGISTRY
                ],
                next_pending_field=None,
            )
        if pending_field in ("innovation", "exemption"):
            return ConversationDecision(
                intent="answer_to_pending",
                intent_confidence=0.88,
                language=out_lang,
                script=out_script,
                scope="self_business",
                message_interpretation=f"User affirmed boolean pending field {pending_field}.",
                extracted_facts=[
                    FactUpdate(
                        field=pending_field,
                        value="yes",
                        temporal="current",
                        confidence=0.88,
                    )
                ],
                pending_resolution=PendingResolution(
                    status="resolved",
                    target_field=pending_field,
                ),
                action="update_and_check",
                requested_agents=[
                    a for a in departments(facts | {pending_field: "yes"}) if a in REGISTRY
                ],
                next_pending_field=None,
            )
        if open_checks:
            return ConversationDecision(
                intent="compliance_check",
                intent_confidence=0.85,
                language=out_lang,
                script=out_script,
                scope="self_business",
                message_interpretation="User confirmed continuing open checks.",
                pending_resolution=PendingResolution(
                    status="unanswered" if pending_field else "not_applicable",
                    target_field=pending_field,
                ),
                action="resume_pending_tasks",
                requested_agents=[a for a in open_checks if a not in _ORCHESTRATORS],
                next_pending_field=pending_field,
            )
        return ConversationDecision(
            intent="ambiguous",
            intent_confidence=0.6,
            language=out_lang,
            script=out_script,
            scope="self_business",
            message_interpretation="Short confirmation without a clear target.",
            pending_resolution=PendingResolution(
                status="unanswered" if pending_field else "not_applicable",
                target_field=pending_field,
            ),
            action="confirm_switch_or_clarify",
            required_clarification="Could you clarify what detail or check you would like to confirm?",
            next_pending_field=pending_field,
            abstain_reasons=["bare_confirmation_without_target"],
        )

    if not focus and not attached and _ANAPHORA_RE.search(text):
        last_topics = [
            a
            for a in (raw_summary.get("last_topics") or [])
            if isinstance(a, str) and a in REGISTRY and a not in _ORCHESTRATORS
        ]
        if last_topics:
            ref_agent = last_topics[-1]
            is_q = "?" in text or bool(
                re.search(r"\b(?:what|kya|explain|tell)\b", text, re.IGNORECASE)
            )
            return ConversationDecision(
                intent="informational_question" if is_q else "compliance_check",
                intent_confidence=0.82,
                language=out_lang,
                script=out_script,
                scope="general_knowledge" if is_q and not facts else "self_business",
                message_interpretation="Follow-up referencing prior discussed topic.",
                pending_resolution=PendingResolution(
                    status="unanswered" if pending_field else "not_applicable",
                    target_field=pending_field,
                ),
                action="respond_direct" if is_q and not facts else "update_and_check",
                requested_agents=[] if is_q and not facts else [ref_agent],
                next_pending_field=pending_field,
            )
        return ConversationDecision(
            intent="ambiguous",
            intent_confidence=0.55,
            language=out_lang,
            script=out_script,
            scope="self_business",
            message_interpretation="Unresolved pronoun reference with no prior topic.",
            pending_resolution=PendingResolution(
                status="unanswered" if pending_field else "not_applicable",
                target_field=pending_field,
            ),
            action="confirm_switch_or_clarify",
            required_clarification="Which department or registration check are you referring to?",
            next_pending_field=pending_field,
            abstain_reasons=["unresolved_anaphora"],
        )

    # 2. Run existing deterministic intake & intent signals
    intake_res = intake(
        text,
        prior_lang,
        pending_field,
        has_prior_checks=has_prior_checks,
        focus=focus,
        attached=attached,
    )
    out_lang = intake_res["lang"]
    if out_lang == "en":
        out_script = "latin"
    elif (intake_res.get("intent") or {}).get("goal") == "language_preference":
        out_script = (
            "roman"
            if "hinglish" in text.lower()
            else (
                "deva"
                if "devanagari" in text.lower() or re.search(r"[\u0900-\u097f]", text)
                else "roman"
            )
        )
    else:
        out_script = hindi_script(
            text, prior_script if prior_script in ("roman", "deva") else None
        )

    intent_info = dict(intake_res.get("intent") or {})
    goal = intent_info.get("goal", "general_guidance")
    switch_mode = intent_info.get("switch_mode", "unspecified")
    if switch_mode == "unspecified":
        switch_mode = _user_expressed_correction(text)
    uncertain = bool(intent_info.get("uncertain"))
    hedged = bool(_HEDGE_RE.search(text))

    # Support explicit Hinglish registration/details questions when local regexes missed them
    if goal == "conversation" and _HI_REGISTER_Q_RE.search(text):
        goal = "registration_checklist"
        intent_info["mode"] = "specialist"
        intent_info["goal"] = goal

    # Map scope & base intent cleanly
    if intake_res["third"]:
        return ConversationDecision(
            intent="new_business_facts",
            intent_confidence=0.92,
            language=out_lang,
            script=out_script,
            scope="third_party",
            message_interpretation="Third-party business inquiry kept isolated from owner profile.",
            pending_resolution=PendingResolution(
                status="unanswered" if pending_field else "not_applicable",
                target_field=pending_field,
            ),
            action="respond_direct",
            next_pending_field=pending_field,
        )

    if intake_res.get("scenario") is not None and not intake_res.get("changes"):
        return ConversationDecision(
            intent="utility_request",
            intent_confidence=0.9,
            language=out_lang,
            script=out_script,
            scope="hypothetical",
            message_interpretation="Hypothetical what-if scenario simulation request.",
            pending_resolution=PendingResolution(
                status="unanswered" if pending_field else "not_applicable",
                target_field=pending_field,
            ),
            action="run_utility",
            requested_agents=["RegulatoryDigitalTwinAgent"],
            utility_target="RegulatoryDigitalTwinAgent",
            next_pending_field=pending_field,
        )

    goal_map = {
        "greeting": ("greeting", "non_business", "respond_direct"),
        "capability": ("capability", "general_knowledge", "respond_direct"),
        "business_knowledge": ("informational_question", "general_knowledge", "respond_direct"),
        "business_exploration": ("business_exploration", "general_knowledge", "respond_direct"),
        "language_preference": ("language_preference", "non_business", "respond_direct"),
        "out_of_scope": ("out_of_scope", "non_business", "respond_direct"),
        "clarification": ("ambiguous", "self_business", "confirm_switch_or_clarify"),
        "conversation": ("ambiguous", "self_business", "confirm_switch_or_clarify"),
        "registration_checklist": ("compliance_check", "self_business", "update_and_check"),
        "specific_compliance": ("compliance_check", "self_business", "update_and_check"),
        "audit_readiness": ("utility_request", "self_business", "run_utility"),
        "draft_prefill": ("utility_request", "self_business", "run_utility"),
        "notice_translation": ("utility_request", "general_knowledge", "run_utility"),
        "reminder": ("utility_request", "self_business", "run_utility"),
        "scheme_discovery": ("compliance_check", "self_business", "update_and_check"),
        "scenario_simulation": ("utility_request", "hypothetical", "run_utility"),
        "business_onboarding": ("new_business_facts", "self_business", "update_and_check"),
        "fact_update": ("new_business_facts", "self_business", "update_and_check"),
        "general_guidance": ("answer_to_pending" if pending_field else "compliance_check", "self_business", "update_and_check"),
    }
    cil_intent, scope, action = goal_map.get(
        goal, ("ambiguous", "self_business", "confirm_switch_or_clarify")
    )

    if switch_mode == "additional" and intake_res["changes"].get("activity"):
        cil_intent = "business_switch"
    elif switch_mode == "correction" and intake_res["changes"]:
        cil_intent = "fact_correction"

    # Extract and bucket candidate facts by temporal & confidence
    extracted_facts: list[FactUpdate] = []
    provisional_facts: list[FactUpdate] = []
    projected_facts: list[FactUpdate] = []
    uncertainties: list[str] = []
    abstain_reasons: list[str] = []
    switch_handling = "none"
    required_clarification = None

    if scope == "self_business":
        raw_refs = intake_res.get("refs") or {}
        validated_vals = validate(
            {
                k: v["value"]
                for k, v in raw_refs.items()
                if isinstance(v, dict) and k in FIELDS
            }
        )
        for fld, val in validated_vals.items():
            ref_conf = float((raw_refs.get(fld) or {}).get("confidence", 0.9))
            if pending_field and fld == pending_field and not hedged and ref_conf < 0.8:
                ref_conf = 0.85
            if hedged and fld not in ("forecast", "forecast_period"):
                ref_conf = min(ref_conf, 0.65)
            is_proj = fld in PROJECTED_ONLY_FIELDS
            if is_proj:
                if ref_conf >= 0.8:
                    projected_facts.append(
                        FactUpdate(
                            field=fld,
                            value=val,
                            temporal="projected",
                            confidence=ref_conf,
                        )
                    )
                elif ref_conf >= 0.5:
                    provisional_facts.append(
                        FactUpdate(
                            field=fld,
                            value=val,
                            temporal="projected",
                            confidence=ref_conf,
                        )
                    )
                continue

            if ref_conf < 0.5:
                abstain_reasons.append(f"low_confidence:{fld}")
                continue
            if ref_conf < 0.8:
                provisional_facts.append(
                    FactUpdate(
                        field=fld,
                        value=val,
                        temporal="current",
                        confidence=ref_conf,
                    )
                )
            else:
                extracted_facts.append(
                    FactUpdate(
                        field=fld,
                        value=val,
                        temporal="current",
                        confidence=ref_conf,
                    )
                )

    # Confirmed Passport conflict handling
    if snap_facts and extracted_facts:
        filtered_extracted = []
        for ef in extracted_facts:
            old_val = snap_facts.get(ef.field)
            if old_val is not None and old_val != ef.value:
                if ef.field == "activity":
                    if switch_mode == "correction":
                        switch_handling = "correction"
                        filtered_extracted.append(ef)
                    elif switch_mode == "additional":
                        switch_handling = "additional_business"
                        action = "confirm_switch_or_clarify"
                        uncertainties.append(
                            f"Confirmed profile is {old_val}; requested {ef.value} is a separate business."
                        )
                        required_clarification = (
                            f"Your confirmed profile is {old_val}; add {ef.value} under My Business as a separate business or confirm if replacing."
                        )
                    else:
                        switch_handling = "ask_user"
                        action = "confirm_switch_or_clarify"
                        uncertainties.append(
                            f"Confirmed profile is {old_val}; unclear whether {ef.value} is a correction or new business."
                        )
                        required_clarification = (
                            f"Your active Business Passport is confirmed for {old_val}. Is {ef.value} a correction or a separate additional business?"
                        )
                elif switch_mode == "correction":
                    if switch_handling != "additional_business":
                        switch_handling = "correction"
                    filtered_extracted.append(ef)
                elif switch_mode == "additional":
                    switch_handling = "additional_business"
                    action = "confirm_switch_or_clarify"
                else:
                    if switch_handling != "additional_business":
                        switch_handling = "ask_user"
                    action = "confirm_switch_or_clarify"
                    provisional_facts.append(
                        FactUpdate(
                            field=ef.field,
                            value=ef.value,
                            temporal="current",
                            confidence=0.65,
                        )
                    )
                    uncertainties.append(
                        f"New {ef.field} differs from confirmed Business Passport value."
                    )
                    required_clarification = (
                        f"Your Business Passport currently has {ef.field.replace('_', ' ')} confirmed. Should I update it to {ef.value}?"
                    )
            else:
                filtered_extracted.append(ef)
        extracted_facts = filtered_extracted

    # Resolve pending_resolution strictly against accepted/confirmed facts
    accepted_fields = {ef.field for ef in extracted_facts} | {
        pf.field for pf in projected_facts
    }
    prov_fields = {pr.field for pr in provisional_facts}
    if pending_field:
        if pending_field in accepted_fields:
            pending_res = PendingResolution(status="resolved", target_field=pending_field)
            if not raw_refs.get("activity") and cil_intent == "new_business_facts":
                cil_intent = "answer_to_pending"
        elif pending_field in prov_fields:
            pending_res = PendingResolution(status="partial", target_field=pending_field)
        elif uncertain:
            pending_res = PendingResolution(
                status="uncertain_skip", target_field=pending_field
            )
            skipped_fields = [*skipped_fields, pending_field]
        else:
            pending_res = PendingResolution(status="unanswered", target_field=pending_field)
    else:
        pending_res = PendingResolution(status="not_applicable", target_field=None)

    effective_facts = (
        facts
        | {ef.field: ef.value for ef in extracted_facts}
        | {pf.field: pf.value for pf in projected_facts}
    )

    if cil_intent == "compliance_check" and not effective_facts.get("activity") and not open_checks and not _cil_explicit_topics(text):
        action = "confirm_switch_or_clarify"
        required_clarification = (
            "Please share your business activity and city so I can determine applicable registrations."
        )
        abstain_reasons.append("missing_activity_for_checklist")

    # Select requested downstream agents (orchestrators excluded)
    requested_agents: list[str] = []
    utility_target: str | None = None
    if action in ("update_and_check", "resume_pending_tasks", "run_utility"):
        route_intent = dict(intent_info)
        if route_intent.get("goal") == "specific_compliance":
            has_genuinely_new = any(
                ef.field != "supplies"
                and (ef.field not in facts or facts[ef.field] != ef.value)
                for ef in extracted_facts
            )
            if not has_genuinely_new:
                route_intent["has_new_facts"] = False
        discovered = route(
            text,
            effective_facts,
            focus,
            bool(raw_state.get("think")),
            attached,
            intake_res.get("scenario"),
            route_intent,
        ).get("plan", [])
        requested_agents = [a for a in discovered if a not in _ORCHESTRATORS and a in REGISTRY]
        if (
            intent_info.get("goal") == "registration_checklist"
            and "RegistrationEligibilityAgent" not in requested_agents
            and effective_facts
        ):
            requested_agents.append("RegistrationEligibilityAgent")
        if action == "run_utility":
            utility_target = next(
                (a for a in requested_agents if a in UTILITY_FOCUSED), None
            )
    elif cil_intent == "ambiguous" and not required_clarification:
        required_clarification = (
            "Could you share your business activity, city, or which check you need help with?"
        )
        abstain_reasons.append("insufficient_intent_signal")

    next_pending = (
        None
        if action == "respond_direct" and not pending_field
        else _cil_next_pending(
            effective_facts,
            requested_agents,
            skipped_fields,
            explicit_topics=_cil_explicit_topics(text),
        )
        or (
            None
            if pending_res.status in ("resolved", "uncertain_skip")
            else pending_field
        )
    )

    dec_dict = {
        "intent": cil_intent,
        "intent_confidence": 0.9 if cil_intent != "ambiguous" else 0.55,
        "language": out_lang,
        "script": out_script,
        "scope": scope,
        "message_interpretation": sanitize_outbound_text(
            f"Classified intent={cil_intent}, scope={scope}, action={action}."
        )[:200],
        "extracted_facts": [ef.model_dump() for ef in extracted_facts],
        "provisional_facts": [pr.model_dump() for pr in provisional_facts],
        "projected_facts": [pf.model_dump() for pf in projected_facts],
        "pending_resolution": pending_res.model_dump(),
        "switch_handling": switch_handling,
        "action": action,
        "requested_agents": list(dict.fromkeys(requested_agents)),
        "utility_target": utility_target,
        "required_clarification": required_clarification,
        "next_pending_field": next_pending,
        "uncertainties": uncertainties,
        "abstain_reasons": abstain_reasons,
    }
    return ConversationDecision.model_validate(
        dec_dict,
        context={"confirmed_fields": list(snap_facts.keys())},
    )


def _validate_candidate_value(fld: str, raw_val) -> tuple[bool, str | int | None]:
    try:
        cleaned = validate({fld: raw_val})[fld]
    except HTTPException:
        return False, None
    allowed_set = _CANONICAL_VALUES.get(fld)
    if allowed_set and str(cleaned).lower() not in allowed_set:
        return False, None
    return True, cleaned


def enforce_cil_policy(
    raw_decision: ConversationDecision,
    text: str,
    state: dict | None = None,
    semantic_summary: dict | None = None,
) -> ConversationDecision:
    """Deterministically enforce rules, privacy, confidence, Passport protection, and registry limits."""
    raw_state = state if isinstance(state, dict) else {}
    snap_facts = (
        dict(raw_state.get("snapshot_facts"))
        if isinstance(raw_state.get("snapshot_facts"), dict)
        else {}
    )
    refs_raw = raw_state.get("refs") if isinstance(raw_state.get("refs"), dict) else {}
    refs_vals = {
        k: (v.get("value") if isinstance(v, dict) else v)
        for k, v in refs_raw.items()
        if (v.get("value") if isinstance(v, dict) else v) is not None
    }
    facts = (
        dict(raw_state.get("facts"))
        if isinstance(raw_state.get("facts"), dict)
        else (snap_facts | refs_vals)
    )
    pending_field = (
        raw_state.get("pending_field")
        if isinstance(raw_state.get("pending_field"), str)
        and raw_state.get("pending_field") in FIELDS
        else None
    )
    skipped_fields = [
        k
        for k in (raw_state.get("skipped_fields") or [])
        if isinstance(k, str) and k in FIELDS
    ]

    dec = raw_decision.model_copy(deep=True)
    abstain_reasons = list(dec.abstain_reasons)
    uncertainties = list(dec.uncertainties)

    # 1. Deterministic third-party, hypothetical & informational guards
    local_third = bool(
        re.search(
            r"\b(my friend|friend(?:'s)?|brother(?:'s)?|sister(?:'s)?|dost|neighbour(?:'s)?|his|her|उनका)\b|\bclient\s+(?:has|runs|wants|owns|opened|is\s+starting)\b",
            text,
            re.IGNORECASE,
        )
    )
    hyp_parts = _HYPOTHETICAL_RE.split(text, maxsplit=1)
    has_hypothetical = len(hyp_parts) > 1
    hyp_only = bool(has_hypothetical and not hyp_parts[0].strip())
    if local_third:
        dec.scope = "third_party"
    elif hyp_only:
        dec.scope = "hypothetical"

    local_info_check = analyze_intent(text, {}, None)
    if local_info_check.get("goal") in (
        "greeting",
        "capability",
        "business_knowledge",
        "business_exploration",
        "language_preference",
        "out_of_scope",
    ):
        intent_backstop_map = {
            "greeting": ("greeting", "non_business"),
            "capability": ("capability", "general_knowledge"),
            "business_knowledge": ("informational_question", "general_knowledge"),
            "business_exploration": ("business_exploration", "general_knowledge"),
            "language_preference": ("language_preference", "non_business"),
            "out_of_scope": ("out_of_scope", "non_business"),
        }
        dec.intent, dec.scope = intent_backstop_map[local_info_check["goal"]]
        dec.action = "respond_direct"

    raw_clauses = [
        c.strip()
        for sent in re.findall(r"[^.!?\n]+[.?!\n]*", text)
        for c in re.split(
            r",\s*(?=(?:why|what|which|where|when|who|whom|whose|how|kya|kyun|kyu|kaise)\b|(?:क्या|क्यों|कैसे)(?=\s|$))",
            sent,
            flags=re.IGNORECASE,
        )
        if c.strip()
    ]
    _interrogative_start = re.compile(
        r"^(?:(?:why|what|which|where|when|who|whom|whose|how|kya|kyun|kyu|kaise)\b|(?:क्या|क्यों|कैसे)(?=\s|$))",
        re.IGNORECASE,
    )

    def _is_interrogative_clause(clause: str) -> bool:
        cl = clause.strip()
        return bool(cl.endswith("?") or _interrogative_start.match(cl))

    raw_extract_map = extract(text)

    def _field_rejected_as_question(fld: str, val) -> bool:
        sval = str(val).strip()
        if "?" in sval or _interrogative_start.match(sval):
            return True
        if not raw_clauses:
            return False
        span = (raw_extract_map.get(fld) or {}).get("span")
        if not span and fld == "state":
            span = (raw_extract_map.get("city") or {}).get("span")
        needles = [str(span).strip().lower()] if span else []
        if sval.lower() not in needles:
            needles.append(sval.lower())
        matching = [
            cl for cl in raw_clauses if any(n and n in cl.lower() for n in needles)
        ]
        if matching:
            return all(_is_interrogative_clause(cl) for cl in matching)
        return all(_is_interrogative_clause(cl) for cl in raw_clauses)

    user_switch_cue = _user_expressed_correction(text)
    if dec.switch_handling == "correction" and user_switch_cue != "correction":
        dec.switch_handling = (
            "additional_business" if user_switch_cue == "additional" else "ask_user"
        )

    extracted: list[FactUpdate] = []
    provisional: list[FactUpdate] = []
    projected: list[FactUpdate] = []

    hyp_tail = hyp_parts[1] if has_hypothetical else ""
    hyp_tail_refs = extract(hyp_tail) if hyp_tail else {}
    non_hyp_refs = extract(hyp_parts[0]) if has_hypothetical else {}

    if dec.scope == "self_business":
        # Merge raw candidates & normalize temporal/confidence buckets deterministically
        all_candidates = [
            *dec.extracted_facts,
            *dec.provisional_facts,
            *dec.projected_facts,
        ]
        for cand in all_candidates:
            fld = cand.field
            val = cand.value
            temp = cand.temporal
            conf = cand.confidence
            if conf < 0.5:
                abstain_reasons.append(f"low_confidence:{fld}")
                continue
            if has_hypothetical and fld in hyp_tail_refs and fld not in non_hyp_refs:
                abstain_reasons.append(f"hypothetical_clause_isolated:{fld}")
                continue
            if fld in (
                "city",
                "state",
                "authority",
                "premises",
                "activity",
                "preparation",
            ) and _field_rejected_as_question(fld, val):
                abstain_reasons.append(f"question_rejected_as_fact:{fld}")
                continue
            if temp == "projected" or fld in PROJECTED_ONLY_FIELDS:
                mapped_fld = (
                    "forecast"
                    if fld in ("turnover", "income", "forecast")
                    else "forecast_period"
                    if fld in ("period", "forecast_period")
                    else None
                )
                if not mapped_fld:
                    abstain_reasons.append(f"invalid_projected_field:{fld}")
                    continue
                ok, cleaned = _validate_candidate_value(mapped_fld, val)
                if not ok:
                    abstain_reasons.append(f"invalid_value:{mapped_fld}")
                    continue
                item = FactUpdate(
                    field=mapped_fld,
                    value=cleaned,
                    temporal="projected",
                    confidence=conf,
                )
                if conf >= 0.8:
                    projected.append(item)
                else:
                    provisional.append(item)
                continue

            if temp == "hypothetical":
                continue

            ok, cleaned = _validate_candidate_value(fld, val)
            if not ok:
                abstain_reasons.append(f"invalid_value:{fld}")
                continue
            item = FactUpdate(
                field=fld, value=cleaned, temporal="current", confidence=conf
            )
            if conf >= 0.8:
                extracted.append(item)
            else:
                provisional.append(item)

        # Restore exact locally sensitive values (name, address, additional_address) stripped from LLM
        if not local_third:
            local_refs = extract(hyp_parts[0] if has_hypothetical else text)
            seen_fields = {x.field for x in extracted} | {x.field for x in provisional}
            for k in SENSITIVE_LOCAL_KEYS:
                if k in local_refs and k not in seen_fields:
                    ok, cleaned = _validate_candidate_value(k, local_refs[k]["value"])
                    if ok:
                        extracted.append(
                            FactUpdate(
                                field=k,
                                value=cleaned,
                                temporal="current",
                                confidence=0.9,
                            )
                        )
    else:
        dec.pending_resolution = PendingResolution(
            status="unanswered" if pending_field else "not_applicable",
            target_field=pending_field,
        )

    # Deduplicate by field keeping highest confidence
    def _dedup(items: list[FactUpdate]) -> list[FactUpdate]:
        by_f: dict[str, FactUpdate] = {}
        for x in items:
            if x.field not in by_f or x.confidence > by_f[x.field].confidence:
                by_f[x.field] = x
        return list(by_f.values())

    extracted = _dedup(extracted)
    projected = _dedup(projected)
    accepted_keys = {x.field for x in extracted} | {x.field for x in projected}
    provisional = [x for x in _dedup(provisional) if x.field not in accepted_keys]

    # Confirmed Business Passport conflict protection (never trust LLM correction claim without user cue)
    allow_user_correction = user_switch_cue == "correction"
    if snap_facts and extracted:
        safe_extracted: list[FactUpdate] = []
        for ef in extracted:
            old_val = snap_facts.get(ef.field)
            if old_val is not None and old_val != ef.value:
                if ef.field == "activity":
                    if allow_user_correction:
                        dec.switch_handling = "correction"
                        safe_extracted.append(ef)
                    else:
                        if dec.switch_handling == "none" or dec.switch_handling == "correction":
                            dec.switch_handling = (
                                "additional_business"
                                if user_switch_cue == "additional"
                                else "ask_user"
                            )
                        dec.action = "confirm_switch_or_clarify"
                        uncertainties.append(
                            f"Confirmed Business Passport activity is {old_val}; did not overwrite with {ef.value}."
                        )
                        if not dec.required_clarification:
                            dec.required_clarification = (
                                f"Your active Business Passport is confirmed for {old_val}. Is {ef.value} a correction or a separate additional business?"
                            )
                elif allow_user_correction:
                    if dec.switch_handling != "additional_business":
                        dec.switch_handling = "correction"
                    safe_extracted.append(ef)
                elif user_switch_cue == "additional" or dec.switch_handling == "additional_business":
                    dec.switch_handling = "additional_business"
                    dec.action = "confirm_switch_or_clarify"
                else:
                    if dec.switch_handling != "additional_business":
                        dec.switch_handling = "ask_user"
                    dec.action = "confirm_switch_or_clarify"
                    provisional.append(
                        FactUpdate(
                            field=ef.field,
                            value=ef.value,
                            temporal="current",
                            confidence=0.65,
                        )
                    )
                    uncertainties.append(
                        f"Conflicts with confirmed Business Passport field {ef.field}."
                    )
                    if not dec.required_clarification:
                        dec.required_clarification = (
                            f"Your Business Passport currently has {ef.field.replace('_', ' ')} confirmed. Should I update it to {ef.value}?"
                        )
            else:
                safe_extracted.append(ef)
        extracted = safe_extracted

    # Cloud/local parity: short confirmation ("yes") promotes only matching non-stale provisional target
    if (
        not raw_state.get("focus")
        and not raw_state.get("attached")
        and _CONFIRM_SHORT_RE.match(text)
    ):
        raw_sum_dict = semantic_summary if isinstance(semantic_summary, dict) else {}
        target_prov, pv, is_proj_prov = _resolve_provisional_confirmation(
            raw_state, raw_sum_dict
        )
        if target_prov is not None:
            mapped_target = (
                "forecast"
                if is_proj_prov and target_prov in ("turnover", "income", "forecast")
                else "forecast_period"
                if is_proj_prov and target_prov in ("period", "forecast_period")
                else None
                if is_proj_prov
                else target_prov
            )
            if mapped_target:
                ok_prov, cleaned_prov = _validate_candidate_value(mapped_target, pv)
                if ok_prov:
                    item_prov = FactUpdate(
                        field=mapped_target,
                        value=cleaned_prov,
                        temporal="projected" if is_proj_prov else "current",
                        confidence=0.9,
                    )
                    if is_proj_prov:
                        projected = _dedup([*projected, item_prov])
                    else:
                        extracted = _dedup([*extracted, item_prov])
                    provisional = [x for x in provisional if x.field != mapped_target]
                    dec.intent = (
                        "answer_to_pending"
                        if target_prov == pending_field
                        else "new_business_facts"
                    )
                    dec.scope = "self_business"
                    dec.action = "update_and_check"
                    for d_aid in departments(facts | {mapped_target: cleaned_prov}):
                        if d_aid not in dec.requested_agents:
                            dec.requested_agents.append(d_aid)

    # Pending-resolution strict verification (check provisional FIRST so confirmed snap_facts cannot force resolved)
    accepted_keys = {x.field for x in extracted} | {x.field for x in projected}
    prov_keys = {x.field for x in provisional}
    if pending_field:
        if pending_field in prov_keys:
            pending_res = PendingResolution(status="partial", target_field=pending_field)
        elif pending_field in accepted_keys or (
            dec.pending_resolution.status == "resolved"
            and pending_field in snap_facts
        ):
            pending_res = PendingResolution(status="resolved", target_field=pending_field)
        elif dec.pending_resolution.status == "uncertain_skip":
            pending_res = PendingResolution(
                status="uncertain_skip", target_field=pending_field
            )
            skipped_fields = [*skipped_fields, pending_field]
        else:
            pending_res = PendingResolution(status="unanswered", target_field=pending_field)
    else:
        pending_res = PendingResolution(status="not_applicable", target_field=None)

    # Filter requested_agents strictly against REGISTRY, intent, capabilities, utility gates & departments(effective_facts)
    effective_facts = (
        facts
        | {x.field: x.value for x in extracted}
        | {x.field: x.value for x in projected}
    )
    allowed_depts = set(departments(effective_facts))
    explicit_topics = set(_cil_explicit_topics(text))
    non_actionable_intent = dec.intent in (
        "greeting",
        "capability",
        "informational_question",
        "business_exploration",
        "language_preference",
        "out_of_scope",
        "ambiguous",
    )
    if non_actionable_intent or dec.scope in ("general_knowledge", "non_business", "third_party"):
        if (
            dec.intent == "utility_request"
            and dec.utility_target == "GovernmentLanguageTranslatorAgent"
            and _cil_utility_allowed(
                "GovernmentLanguageTranslatorAgent",
                text,
                raw_state,
                dec.scope,
                dec.intent,
                has_hypothetical,
                bool(accepted_keys),
            )
        ):
            pass
        else:
            dec.action = (
                "confirm_switch_or_clarify"
                if dec.intent == "ambiguous"
                else "respond_direct"
            )

    filtered_agents: list[str] = []
    if dec.action in ("update_and_check", "resume_pending_tasks", "run_utility"):
        for aid in dec.requested_agents:
            if aid not in REGISTRY or aid in _ORCHESTRATORS:
                continue
            if aid in SOURCES:
                if dec.scope != "self_business":
                    continue
                if aid not in allowed_depts and aid not in explicit_topics:
                    continue
                filtered_agents.append(aid)
            elif aid in UTILITY_FOCUSED and _cil_utility_allowed(
                aid,
                text,
                raw_state,
                dec.scope,
                dec.intent,
                has_hypothetical,
                bool(accepted_keys),
            ):
                filtered_agents.append(aid)

    # Validate utility_target with the same utility gate
    utility_target = (
        dec.utility_target
        if dec.action == "run_utility"
        and dec.utility_target in UTILITY_FOCUSED
        and _cil_utility_allowed(
            dec.utility_target,
            text,
            raw_state,
            dec.scope,
            dec.intent,
            has_hypothetical,
            bool(accepted_keys),
        )
        else None
    )

    # Deterministic next_pending_field priority parity across local and cloud
    if pending_res.status == "partial" and pending_field:
        next_pending = pending_field
    elif dec.action in ("update_and_check", "resume_pending_tasks"):
        prio_pending = _cil_next_pending(
            effective_facts,
            filtered_agents,
            skipped_fields,
            explicit_topics=explicit_topics,
        )
        next_pending = prio_pending or (
            None
            if pending_res.status in ("resolved", "uncertain_skip")
            else pending_field
        )
    else:
        next_pending = (
            dec.next_pending_field
            if dec.next_pending_field in FIELDS
            else (
                None
                if pending_res.status in ("resolved", "uncertain_skip")
                else pending_field
            )
        )

    # Collect exact sensitive local values from ALL local buckets (confirmed, unconfirmed, and provisional)
    sensitive_local: list[str] = []
    prov_bucket = raw_state.get("provisional_refs") if isinstance(raw_state.get("provisional_refs"), dict) else {}
    for bucket in (snap_facts, facts, refs_vals, prov_bucket):
        for k in SENSITIVE_LOCAL_KEYS:
            v = bucket.get(k)
            if isinstance(v, dict):
                v = v.get("value")
            if isinstance(v, (str, int)) and not isinstance(v, bool):
                sv = str(v).strip()
                if sv:
                    sensitive_local.append(sv)
    for pr_item in provisional:
        if pr_item.field in SENSITIVE_LOCAL_KEYS and pr_item.value is not None:
            sv = str(pr_item.value).strip()
            if sv:
                sensitive_local.append(sv)
    sensitive_tuple = tuple(dict.fromkeys(sensitive_local))

    sanitized_interp = (
        sanitize_outbound_text(dec.message_interpretation, sensitive_tuple)[:200]
        or f"intent={dec.intent}"
    )
    sanitized_clarify = (
        sanitize_outbound_text(dec.required_clarification, sensitive_tuple)
        if dec.required_clarification
        else None
    )
    sanitized_uncertainties = [
        sanitize_outbound_text(u, sensitive_tuple) for u in dict.fromkeys(uncertainties)
    ]

    return ConversationDecision.model_validate(
        {
            "intent": dec.intent,
            "intent_confidence": dec.intent_confidence,
            "language": dec.language,
            "script": dec.script,
            "scope": dec.scope,
            "message_interpretation": sanitized_interp,
            "extracted_facts": [x.model_dump() for x in extracted],
            "provisional_facts": [x.model_dump() for x in provisional],
            "projected_facts": [x.model_dump() for x in projected],
            "pending_resolution": pending_res.model_dump(),
            "switch_handling": dec.switch_handling,
            "action": dec.action,
            "requested_agents": list(dict.fromkeys(filtered_agents)),
            "utility_target": utility_target,
            "required_clarification": sanitized_clarify,
            "next_pending_field": next_pending,
            "uncertainties": sanitized_uncertainties,
            "abstain_reasons": list(dict.fromkeys(abstain_reasons)),
        },
        context={"confirmed_fields": list(snap_facts.keys())},
    )


def interpret_turn(
    text: str,
    state: dict | None = None,
    semantic_summary: dict | None = None,
    gateway=None,
) -> tuple[ConversationDecision, str]:
    """Coordinate CIL cloud interpretation (max 1 call) or local fallback + policy enforcement."""
    raw_state = state if isinstance(state, dict) else {}
    focus = raw_state.get("focus")
    attached = bool(raw_state.get("attached"))
    trivial_greeting = bool(_HI_CASUAL_GREET_RE.match(text)) and not focus and not attached
    empty_attachment = attached and not text.strip()

    if gateway is not None and not trivial_greeting and not empty_attachment and not focus:
        raw_dec, mode = gateway.interpret_turn(
            text, state=raw_state, semantic_summary=semantic_summary
        )
        if raw_dec is not None:
            return (
                enforce_cil_policy(
                    raw_dec, text, state=raw_state, semantic_summary=semantic_summary
                ),
                mode,
            )
    else:
        mode = "local"

    local_dec = _local_interpret(text, state=raw_state, semantic_summary=semantic_summary)
    return (
        enforce_cil_policy(
            local_dec, text, state=raw_state, semantic_summary=semantic_summary
        ),
        mode if mode in ("quota_limited", "unavailable", "unverified", "budget_local") else "local",
    )
=======
>>>>>>> origin/Ai-ka-aloo-paratha
