"""Centralized modular prompt engineering system for SAMVAY agents."""

import json
import re
from collections.abc import Iterable
from functools import lru_cache
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    ValidationInfo,
    field_validator,
    model_validator,
)

from .rules import FIELDS, NUMERIC, SOURCES
from .store import ROOT

SAFE_ACTIVITIES = ("bakery", "food", "restaurant", "cafe", "confectionery", "catering", "manufacturing", "retail", "services")
SAFE_SUBTYPES = {
    "computer shop",
    "laptop shop",
    "electronics shop",
    "mobile shop",
    "software consultancy",
    "it consultancy",
    "consultancy",
    "restaurant",
    "cafe",
    "cloud kitchen",
    "bakery",
    "bakehouse",
    "factory",
    "manufacturing unit",
    "manufacturing",
    "retail store",
    "store",
    "agency",
    "salon",
    "clinic",
}
SAFE_CITIES = {
    "meerut",
    "noida",
    "delhi",
    "new delhi",
    "mumbai",
    "navi mumbai",
    "thane",
    "pune",
    "nagpur",
    "nashik",
    "bengaluru",
    "bangalore",
    "mysuru",
    "mysore",
    "hyderabad",
    "chennai",
    "coimbatore",
    "kolkata",
    "ahmedabad",
    "surat",
    "vadodara",
    "rajkot",
    "jaipur",
    "jodhpur",
    "udaipur",
    "lucknow",
    "kanpur",
    "agra",
    "varanasi",
    "prayagraj",
    "chandigarh",
    "gurgaon",
    "gurugram",
    "faridabad",
    "ghaziabad",
    "indore",
    "bhopal",
    "kochi",
    "thiruvananthapuram",
    "patna",
    "ranchi",
    "raipur",
    "bhubaneswar",
    "guwahati",
    "ludhiana",
    "amritsar",
    "dehradun",
    "visakhapatnam",
}
SAFE_SUPPLIES = {"goods", "services", "both"}
SAFE_TRADE = {"export", "import", "both"}
SAFE_NOTICE_TERMS = {"turnover", "investment", "period", "address", "employees"}


SAFE_EVIDENCE_KINDS = {"rent", "utility", "identity", "other"}
PROJECTED_ONLY_FIELDS = {"forecast", "forecast_period"}
ACTUAL_FINANCE_FIELDS = {"turnover", "income", "period"}
VALID_FIELDS_SET = set(FIELDS)
NUMERIC_FIELDS_SET = set(NUMERIC)
SENSITIVE_LOCAL_KEYS = ("name", "address", "additional_address")

CIL_INTENTS = (
    "greeting",
    "capability",
    "informational_question",
    "business_exploration",
    "new_business_facts",
    "answer_to_pending",
    "fact_correction",
    "business_switch",
    "compliance_check",
    "utility_request",
    "language_preference",
    "out_of_scope",
    "ambiguous",
)
SAFE_SCRIPTS = {"latin", "roman", "deva"}
SAFE_TURN_INTENTS = set(CIL_INTENTS) | {"conversation"}


class StructuredAgentDecision(BaseModel):
    """Structured output contract returned by gateway model calls."""

    model_config = ConfigDict(extra="forbid")
    field: str | None = None
    findings: list[str] = []
    evidence: list[str] = []
    uncertainties: list[str] = []
    missing_information: list[str] = []
    recommendations: list[str] = []
    follow_up_question: str | None = None
    reasoning: str | None = None


class FactUpdate(BaseModel):
    """Candidate business fact proposed by the Conversation Intelligence Layer."""

    model_config = ConfigDict(extra="forbid")
    field: str
    value: StrictStr | StrictInt
    temporal: Literal["current", "projected", "hypothetical"] = "current"
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("field")
    @classmethod
    def check_field(cls, v: str) -> str:
        if v not in VALID_FIELDS_SET:
            raise ValueError(f"unknown_fact_field:{v}")
        return v

    @field_validator("value", mode="after")
    @classmethod
    def check_value(cls, v: str | int, info) -> str | int:
        if isinstance(v, str):
            v = v.strip()
            if not v or len(v) > 180 or "\n" in v:
                raise ValueError("invalid_fact_value_text")
        fld = info.data.get("field")
        if fld in NUMERIC_FIELDS_SET:
            raw = str(v).strip()
            if not re.fullmatch(r"[0-9]{1,15}", raw):
                raise ValueError("expected_whole_units")
            return int(raw)
        return v


class PendingResolution(BaseModel):
    """Status of the active follow-up question in the current turn."""

    model_config = ConfigDict(extra="forbid")
    status: Literal[
        "resolved", "partial", "uncertain_skip", "unanswered", "not_applicable"
    ] = "not_applicable"
    target_field: str | None = None

    @field_validator("target_field")
    @classmethod
    def check_target_field(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_FIELDS_SET:
            raise ValueError(f"unknown_pending_field:{v}")
        return v

    @model_validator(mode="after")
    def check_consistency(self):
        if self.status == "not_applicable" and self.target_field is not None:
            raise ValueError("not_applicable_cannot_have_target_field")
        if self.status != "not_applicable" and self.target_field is None:
            raise ValueError("active_pending_status_requires_target_field")
        return self


class ConversationDecision(BaseModel):
    """Unified structured proposal emitted by the Conversation Intelligence Layer."""

    model_config = ConfigDict(extra="forbid")
    intent: Literal[
        "greeting",
        "capability",
        "informational_question",
        "business_exploration",
        "new_business_facts",
        "answer_to_pending",
        "fact_correction",
        "business_switch",
        "compliance_check",
        "utility_request",
        "language_preference",
        "out_of_scope",
        "ambiguous",
    ]
    intent_confidence: float = Field(ge=0.0, le=1.0)
    language: Literal["en", "hi"]
    script: Literal["latin", "roman", "deva"]
    scope: Literal[
        "self_business",
        "third_party",
        "hypothetical",
        "general_knowledge",
        "non_business",
    ]
    message_interpretation: str = Field(min_length=1, max_length=200)

    extracted_facts: list[FactUpdate] = []
    provisional_facts: list[FactUpdate] = []
    projected_facts: list[FactUpdate] = []
    pending_resolution: PendingResolution
    switch_handling: Literal[
        "none", "correction", "additional_business", "ask_user"
    ] = "none"

    action: Literal[
        "respond_direct",
        "update_and_check",
        "resume_pending_tasks",
        "run_utility",
        "confirm_switch_or_clarify",
    ]
    requested_agents: list[str] = []
    utility_target: str | None = None
    required_clarification: str | None = None
    next_pending_field: str | None = None
    uncertainties: list[str] = []
    abstain_reasons: list[str] = []

    @field_validator("next_pending_field")
    @classmethod
    def check_next_pending(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_FIELDS_SET:
            raise ValueError(f"unknown_next_pending_field:{v}")
        return v

    @model_validator(mode="after")
    def enforce_contracts(self, info: ValidationInfo):
        # 1. Canonical projected_facts contract: forecast / forecast_period only, never turnover/income/period,
        # and only permitted for self_business scope
        if self.projected_facts and self.scope != "self_business":
            raise ValueError("non_self_scope_cannot_emit_projected_facts")
        for pf in self.projected_facts:
            if pf.temporal != "projected":
                raise ValueError("projected_facts_must_have_projected_temporal")
            if pf.field not in PROJECTED_ONLY_FIELDS:
                raise ValueError("projected_facts_only_allows_forecast_fields")
            if pf.confidence < 0.8:
                raise ValueError("projected_facts_requires_high_confidence")

        # 2. Accepted current extracted_facts contract: high confidence, current temporal, self_business only
        if self.extracted_facts and self.scope != "self_business":
            raise ValueError("non_self_scope_cannot_emit_extracted_facts")
        for ef in self.extracted_facts:
            if ef.temporal != "current":
                raise ValueError("extracted_facts_must_have_current_temporal")
            if ef.field in PROJECTED_ONLY_FIELDS:
                raise ValueError("forecast_fields_belong_in_projected_facts")
            if ef.confidence < 0.8:
                raise ValueError("extracted_facts_requires_high_confidence")

        # 3. Medium-confidence provisional_facts contract: self_business only, strictly 0.50 <= confidence < 0.80,
        # temporal="projected" restricted strictly to forecast/forecast_period, and cannot resolve pending
        if self.provisional_facts and self.scope != "self_business":
            raise ValueError("non_self_scope_cannot_emit_provisional_facts")
        provisional_fields = set()
        for pr in self.provisional_facts:
            if not (0.5 <= pr.confidence < 0.8):
                raise ValueError("provisional_facts_requires_medium_confidence")
            if pr.temporal == "hypothetical":
                raise ValueError("provisional_facts_cannot_be_hypothetical")
            if pr.temporal == "projected" and pr.field not in PROJECTED_ONLY_FIELDS:
                raise ValueError("projected_provisional_only_allows_forecast_fields")
            if pr.temporal != "projected" and pr.field in PROJECTED_ONLY_FIELDS:
                raise ValueError("forecast_fields_must_be_projected")
            provisional_fields.add(pr.field)

        accepted_fields = {ef.field for ef in self.extracted_facts} | {
            pf.field for pf in self.projected_facts
        }
        if provisional_fields & accepted_fields:
            raise ValueError("field_cannot_be_both_accepted_and_provisional")

        if (
            self.pending_resolution.status == "resolved"
            and self.pending_resolution.target_field in provisional_fields
        ):
            raise ValueError("provisional_fact_cannot_resolve_pending_question")

        if self.pending_resolution.status == "resolved":
            raw_confirmed = (
                (info.context or {}).get("confirmed_fields")
                if isinstance(info.context, dict)
                else ()
            )
            confirmed_set = set(_safe_field_list(raw_confirmed))
            if (
                self.pending_resolution.target_field not in accepted_fields
                and self.pending_resolution.target_field not in confirmed_set
            ):
                raise ValueError("resolved_pending_requires_supporting_fact")

        return self


class SemanticTurnSummary(BaseModel):
    """Sanitized rolling conversation turn summary (never holds raw PII or raw business facts)."""

    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    intent: str = Field(min_length=1, max_length=48)
    topics: list[str] = []
    asked_field: str | None = None
    fields: list[str] = []
    note: str = Field(default="", max_length=160)


class SemanticSummary(BaseModel):
    """Bounded, privacy-sanitized semantic state passed to external CIL prompts."""

    model_config = ConfigDict(extra="forbid")
    active_activity: str = "other"
    location_scope: Literal["delhi", "non_delhi", "unspecified"] = "unspecified"
    last_question_field: str | None = None
    last_topics: list[str] = []
    pending_confirmation: bool = False
    turns: list[SemanticTurnSummary] = Field(default_factory=list, max_length=6)


class CilExample(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input: dict
    output: ConversationDecision


class CilPromptSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str
    objective: str
    intent_rules: list[str]
    confidence_policy: list[str]
    projected_policy: list[str]
    pending_policy: list[str]
    switch_policy: list[str]
    boundaries: list[str]
    output_contract: dict
    examples: list[CilExample]


class AgentExample(BaseModel):
    input: dict
    output: StructuredAgentDecision


class TaggedAgentExample(AgentExample):
    id: str
    tags: list[str] = []
    lang: str = "en"


class AgentPromptSpec(BaseModel):
    role: str
    expertise: str
    responsibilities: list[str]
    objective: str
    boundaries: list[str]
    context_keys: list[str]
    examples: list[AgentExample]


class PromptLibrary(BaseModel):
    version: int
    global_boundaries: list[str]
    followup_rubric: list[str]
    output_contract: dict
    cil: CilPromptSpec | None = None
    agents: dict[str, AgentPromptSpec]


@lru_cache(maxsize=1)
def load_prompt_library() -> PromptLibrary:
    """Load and validate the centralized agent prompt definitions once."""
    raw = json.loads((ROOT / "prompts.json").read_text(encoding="utf-8"))
    return PromptLibrary.model_validate(raw)


@lru_cache(maxsize=1)
def load_example_library() -> dict[str, list[TaggedAgentExample]]:
    """Load and validate the comprehensive specialist example library once."""
    path = ROOT / "agent_examples.json"
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        agent_id: [TaggedAgentExample.model_validate(item) for item in items]
        for agent_id, items in raw.items()
    }


def _safe_field_list(items) -> list[str]:
    if not isinstance(items, (list, tuple, set)):
        return []
    valid = set(FIELDS) | {"name", "address", "forecast"}
    return [k for k in items if isinstance(k, str) and k in valid]


def _safe_agent_list(items, allowed_agents: set[str]) -> list[str]:
    if not isinstance(items, (list, tuple, set)):
        return []
    return [k for k in items if isinstance(k, str) and k in allowed_agents]


def sanitize_context(
    agent_id: str,
    raw_context: dict | None,
    category: str | None = None,
    source_meta: dict | None = None,
) -> dict:
    """Build strictly privacy-safe, categorical, agent-scoped dynamic context."""
    lib = load_prompt_library()
    spec = lib.agents[agent_id]
    raw = raw_context or {}
    allowed_agents = set(lib.agents)
    facts = raw.get("facts") or {}

    act = raw.get("activity") or facts.get("activity") or category
    safe_act = act if act in SAFE_ACTIVITIES else "other"

    city_val = str(facts.get("city") or raw.get("city") or "").strip().lower()
    state_val = str(facts.get("state") or raw.get("state") or "").strip().lower()
    if city_val == "delhi" or state_val == "delhi":
        location_scope = "delhi"
    elif city_val or state_val:
        location_scope = "non_delhi"
    else:
        location_scope = "unspecified"

    safe_city = city_val if city_val in SAFE_CITIES else ("provided" if city_val else "unspecified")

    subtype_raw = str(raw.get("subtype") or "").strip().lower()
    supplies_raw = str(facts.get("supplies") or raw.get("supplies") or "").strip().lower()
    trade_raw = str(facts.get("trade") or raw.get("trade") or "").strip().lower()

    full_safe = {
        "activity": safe_act,
        "subtype": subtype_raw if subtype_raw in SAFE_SUBTYPES else safe_act,
        "location_scope": location_scope,
        "city_category": safe_city,
        "supplies": supplies_raw if supplies_raw in SAFE_SUPPLIES else "unspecified",
        "trade": trade_raw if trade_raw in SAFE_TRADE else "unspecified",
        "stage": "followup" if raw.get("is_followup") else "initial",
        "lang": "hi" if raw.get("lang") == "hi" else "en",
        "hi_script": raw.get("hi_script"),
        "goal": raw.get("goal") or "general_guidance",
        "uncertain": bool(raw.get("uncertain")),
        "known_fields": sorted(_safe_field_list(facts.keys())),
        "confirmed_version": int(raw.get("confirmed_version") or 0),
        "confirmed_fields": sorted(_safe_field_list(raw.get("confirmed_fields"))),
        "skipped_fields": _safe_field_list(raw.get("skipped_fields")),
        "corrected_fields": _safe_field_list(raw.get("corrected_fields")),
        "proposed_fields": _safe_field_list((raw.get("changes") or {}).keys()),
        "scenario_fields": _safe_field_list((raw.get("scenario") or {}).keys()),
        "open_checks": _safe_agent_list(raw.get("open_checks"), allowed_agents),
        "explicit_topics": _safe_agent_list(raw.get("explicit_topics"), allowed_agents),
        "conflicts": _safe_field_list(raw.get("conflicts")),
        "docs_count": int(raw.get("docs_count") or 0),
        "unreadable_docs": bool(raw.get("unreadable_docs")),
        "evidence_kinds": [
            k for k in (raw.get("evidence_kinds") or []) if k in ("rent", "utility", "identity", "other")
        ],
        "authorized_premises_reused": bool(raw.get("authorized_premises_reused")),
        "notice_terms": [
            t for t in (raw.get("notice_terms") or []) if t in SAFE_NOTICE_TERMS
        ],
        "verified_source": (
            {
                "authority": source_meta["authority"],
                "jurisdiction": source_meta["jurisdiction"],
                "version": source_meta["version"],
                "excerpt": source_meta["excerpt"],
            }
            if source_meta
            else {}
        ),
    }
    scoped = {k: full_safe[k] for k in spec.context_keys if k in full_safe}
    for extra in ("confirmed_version", "confirmed_fields", "corrected_fields", "lang", "hi_script"):
        if full_safe.get(extra):
            scoped[extra] = full_safe[extra]
    if agent_id in (
        "MasterMediatorAgent",
        "DocumentIntelligenceAgent",
        "DocumentVerificationAgent",
        "ZeroFormIntelligenceAgent",
        "IndependentAuditAgent",
    ):
        for ev_k in ("docs_count", "evidence_kinds", "authorized_premises_reused"):
            if full_safe.get(ev_k):
                scoped[ev_k] = full_safe[ev_k]
    return scoped


def build_specialist_brief(agent_id: str, ctx: dict, facts: dict | None = None) -> dict:
    """Called by Master Agent / runtime to attach scoped prompt metadata to a specialist task."""
    lib = load_prompt_library()
    spec = lib.agents[agent_id]
    source_meta = SOURCES.get(agent_id)
    snap_facts = (ctx.get("snapshot") or {}).get("facts") or {}
    snap_ver = (ctx.get("snapshot") or {}).get("version") or 0
    docs_list = ctx.get("docs") or []
    ev = ctx.get("evidence") or {}
    raw = {
        "facts": facts if facts is not None else (ctx.get("facts") or ctx.get("f") or {}),
        "activity": (facts or {}).get("activity"),
        "subtype": (ctx.get("intent") or {}).get("subtype"),
        "goal": (ctx.get("intent") or {}).get("goal"),
        "confirmed_version": snap_ver,
        "confirmed_fields": list(snap_facts.keys()),
        "skipped_fields": ctx.get("skipped_fields") or [],
        "corrected_fields": ctx.get("corrected_fields") or [],
        "is_followup": bool(ctx.get("is_followup")),
        "open_checks": ctx.get("open_checks") or [],
        "explicit_topics": (ctx.get("intent") or {}).get("topics") or [],
        "changes": ctx.get("changes") or {},
        "scenario": ctx.get("scenario") or {},
        "conflicts": [
            x.get("field") for x in ev.get("conflicts", []) if x.get("field")
        ],
        "docs_count": len(docs_list),
        "unreadable_docs": any(x.get("unreadable") for x in docs_list),
        "evidence_kinds": [d.get("kind") for d in docs_list if d.get("kind")],
        "authorized_premises_reused": bool(ev.get("reused")),
        "lang": "hi" if ctx.get("hi") else "en",
        "hi_script": "deva" if ctx.get("deva") else ("roman" if ctx.get("hi") else None),
        "uncertain": bool((ctx.get("intent") or {}).get("uncertain")),
    }
    return {
        "version": lib.version,
        "agent_id": agent_id,
        "role": spec.role,
        "objective": spec.objective,
        "boundaries": spec.boundaries,
        "context": sanitize_context(agent_id, raw, source_meta=source_meta),
    }


def select_relevant_examples(
    agent_id: str,
    fields: list[str],
    scoped_context: dict,
    max_examples: int = 2,
) -> list[dict]:
    """Select the most task-relevant few-shot examples dynamically without inflating token budget."""
    lib_examples = load_example_library().get(agent_id)
    if not lib_examples:
        spec = load_prompt_library().agents[agent_id]
        return [
            {
                "input": ex.input,
                "output": {"field": ex.output.field, **ex.output.model_dump(exclude_defaults=True)},
            }
            for ex in spec.examples[:max_examples]
        ]

    want_lang = scoped_context.get("lang", "en")
    want_script = scoped_context.get("hi_script")
    want_loc = scoped_context.get("location_scope")
    want_act = scoped_context.get("activity")
    has_conflicts = bool(scoped_context.get("conflicts"))
    has_skipped = bool(scoped_context.get("skipped_fields") or scoped_context.get("uncertain"))
    has_corr = bool(scoped_context.get("corrected_fields"))
    has_confirmed = bool(scoped_context.get("confirmed_version"))
    is_followup = scoped_context.get("stage") == "followup"
    field_set = set(fields)

    def score(item: TaggedAgentExample) -> tuple[int, int]:
        tags = set(item.tags)
        inp = item.input
        s = 0
        if item.lang == want_lang or (want_lang == "hi" and item.lang in ("hi", "hinglish")):
            s += 4
        if want_script == "deva" and "deva" in tags:
            s += 3
        if want_loc and inp.get("location_scope") == want_loc:
            s += 4
        if want_act and inp.get("activity") == want_act:
            s += 4
        if has_conflicts and "conflict" in tags:
            s += 6
        if has_skipped and ("skipped" in tags or "uncertain" in tags):
            s += 5
        if has_corr and "correction" in tags:
            s += 5
        if has_confirmed and "confirmed_profile" in tags:
            s += 3
        if is_followup and "followup" in tags:
            s += 3
        if "do_not_activate" in tags and not fields:
            s += 5
        elif "do_not_activate" in tags and fields:
            s -= 3
        if item.output.field in field_set:
            s += 3
        overlap = len(field_set.intersection(inp.get("fields", [])))
        s += min(3, overlap)
        return (s, 1 if item.output.follow_up_question else 0)

    ranked = sorted(lib_examples, key=score, reverse=True)[:max_examples]
    return [
        {
            "input": ex.input,
            "output": {"field": ex.output.field, **ex.output.model_dump(exclude_defaults=True)},
        }
        for ex in ranked
    ]


def compile_agent_prompt(
    agent_id: str,
    fields: list[str],
    category: str | None,
    context: dict | None = None,
    source_meta: dict | None = None,
) -> dict:
    """Construct a modular, compact, evidence-grounded prompt payload for an agent."""
    lib = load_prompt_library()
    spec = lib.agents[agent_id]
    source = source_meta if source_meta is not None else SOURCES.get(agent_id)
    scoped_context = sanitize_context(agent_id, context, category=category, source_meta=source)
    return {
        "version": lib.version,
        "agent": agent_id,
        "role": spec.role,
        "expertise": spec.expertise,
        "responsibilities": spec.responsibilities,
        "objective": spec.objective,
        "boundaries": [*lib.global_boundaries, *spec.boundaries],
        "followup_rubric": lib.followup_rubric,
        "context": scoped_context,
        "fields": fields,
        "examples": select_relevant_examples(agent_id, fields, scoped_context, max_examples=2),
        "output_contract": lib.output_contract,
    }


_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_GSTIN_RE = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?|0[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_LONG_NUM_RE = re.compile(r"\b\d{7,}\b")
_PIN_RE = re.compile(
    r"(?i:\b(?:pin(?:\s*code)?|pincode|postal\s*code|zip(?:\s*code)?)\s*[:=-]?\s*|\b(?:delhi|meerut|noida|kanpur|lucknow|mumbai|navi\s+mumbai|thane|pune|nagpur|nashik|bengaluru|bangalore|mysuru|mysore|hyderabad|chennai|coimbatore|kolkata|ahmedabad|surat|vadodara|rajkot|jaipur|jodhpur|udaipur|chandigarh|gurugram|gurgaon|faridabad|ghaziabad|indore|bhopal|patna|kochi|varanasi|agra|prayagraj|ranchi|raipur|bhubaneswar|guwahati|ludhiana|amritsar|dehradun|visakhapatnam|uttar\s+pradesh|maharashtra|karnataka|gujarat|rajasthan|haryana|tamil\s+nadu|telangana|west\s+bengal|kerala|bihar|madhya\s+pradesh|punjab|odisha|assam|uttarakhand|jharkhand|chhattisgarh|andhra\s+pradesh)\s*[-,]?\s+)([1-9]\d{5})\b"
)
_PREMISES_RE = re.compile(
    r"\b(?:shop|house|plot|flat|door|building|floor|room|office|gali|sector|lane|ward|block)\s*(?:no\.?|#)?\s*[A-Za-z0-9/-]*\d+[A-Za-z0-9/-]*\b",
    re.IGNORECASE,
)
_STREET_ADDR_RE = re.compile(
    r"\b\d+[A-Za-z]?(?:/\d+[A-Za-z]?)?\s+(?:[A-Z][A-Za-z.-]*\s+){0,3}(?:Road|Rd|Street|St|Marg|Nagar|Colony|Vihar|Market|Bazaar|Chowk)\b",
    re.IGNORECASE,
)
_NAMED_ENTITY_RE = re.compile(
    r"\b((?i:my\s+name\s+is|owner(?:\s+name)?\s+is|proprietor(?:\s+name)?\s+is|called|named|name\s+is|m/s)\s+)([A-Z][\w.-]*(?:\s+[A-Z][\w.-]*){0,2})"
)
_NAAM_KI_RE = re.compile(r"\b([\w-]+)(\s+naam\s+ki)\b", re.IGNORECASE)


def sanitize_public_text(text: str) -> str:
    """Redact PII, trade names, account/tax identifiers, and street addresses before cloud calls."""
    if not text:
        return ""
    out = _GSTIN_RE.sub("[redacted-id]", text)
    out = _PAN_RE.sub("[redacted-id]", out)
    out = _PHONE_RE.sub("[redacted-phone]", out)
    out = _AADHAAR_RE.sub("[redacted-id]", out)
    out = _EMAIL_RE.sub("[redacted-email]", out)
    out = _LONG_NUM_RE.sub("[redacted-number]", out)
    out = _PIN_RE.sub(
        lambda m: m.group(0)[: len(m.group(0)) - len(m.group(1))] + "[redacted-pin]",
        out,
    )
    out = _PREMISES_RE.sub("[premises]", out)
    out = _STREET_ADDR_RE.sub("[address]", out)
    out = _NAMED_ENTITY_RE.sub(r"\1[redacted]", out)
    out = _NAAM_KI_RE.sub(r"[business]\2", out)
    return re.sub(r"\s{2,}", " ", out).strip()


def sanitize_outbound_text(text: str, sensitive_values: Iterable[str] = ()) -> str:
    """Redact exact locally stored business/address strings first, then pattern-based PII."""
    if not isinstance(text, str) or not text:
        return ""
    out = text
    secrets = (
        sensitive_values
        if isinstance(sensitive_values, (list, tuple, set))
        else ()
    )
    for secret in sorted(
        {str(v).strip() for v in secrets if isinstance(v, str) and len(v.strip()) >= 3},
        key=len,
        reverse=True,
    ):
        out = re.sub(
            r"(?<!\w)" + re.escape(secret) + r"(?!\w)",
            "[redacted]",
            out,
            flags=re.IGNORECASE,
        )
    return sanitize_public_text(out)


def _as_dict(val) -> dict:
    return val if isinstance(val, dict) else {}


def _safe_int(val, default: int = 0) -> int:
    if isinstance(val, bool):
        return default
    if isinstance(val, int):
        return val
    if isinstance(val, str) and re.fullmatch(r"\s*\d+\s*", val):
        return int(val.strip())
    return default


def _collect_sensitive_values(state: dict | None) -> tuple[str, ...]:
    if not isinstance(state, dict):
        return ()
    found = []
    for bucket in (
        _as_dict(state.get("facts")),
        _as_dict(state.get("snapshot_facts")),
        _as_dict(state.get("refs")),
    ):
        for key in SENSITIVE_LOCAL_KEYS:
            raw_val = bucket.get(key)
            if isinstance(raw_val, dict):
                raw_val = raw_val.get("value")
            if isinstance(raw_val, (str, int)) and not isinstance(raw_val, bool):
                s = str(raw_val).strip()
                if s:
                    found.append(s)
    return tuple(dict.fromkeys(found))


def sanitize_semantic_summary(
    raw_summary: dict | SemanticSummary | None,
    allowed_agents: set[str] | None = None,
    sensitive_values: Iterable[str] = (),
) -> dict:
    """Normalize and redact a semantic conversation summary for external model prompts."""
    if allowed_agents is None:
        allowed_agents = set(load_prompt_library().agents)
    if isinstance(raw_summary, SemanticSummary):
        src = raw_summary.model_dump()
    elif isinstance(raw_summary, dict):
        src = dict(raw_summary)
    else:
        src = {}
    act = src.get("active_activity")
    safe_act = act if isinstance(act, str) and act in SAFE_ACTIVITIES else "other"
    loc = src.get("location_scope")
    safe_loc = (
        loc
        if isinstance(loc, str) and loc in ("delhi", "non_delhi", "unspecified")
        else "unspecified"
    )
    last_q = src.get("last_question_field")
    safe_last_q = last_q if isinstance(last_q, str) and last_q in VALID_FIELDS_SET else None
    safe_last_topics = _safe_agent_list(src.get("last_topics"), allowed_agents)

    turns_raw = src.get("turns")
    if not isinstance(turns_raw, (list, tuple)):
        turns_raw = []

    turns_out = []
    for td in list(turns_raw)[-6:]:
        if not isinstance(td, dict):
            continue
        role = td.get("role")
        if role not in ("user", "assistant"):
            continue
        raw_intent = td.get("intent")
        safe_intent = (
            raw_intent
            if isinstance(raw_intent, str) and raw_intent in SAFE_TURN_INTENTS
            else "conversation"
        )
        asked = td.get("asked_field")
        safe_asked = asked if isinstance(asked, str) and asked in VALID_FIELDS_SET else None
        raw_note = td.get("note")
        note = sanitize_outbound_text(
            raw_note if isinstance(raw_note, str) else "", sensitive_values
        )[:160]
        turns_out.append(
            SemanticTurnSummary(
                role=role,
                intent=safe_intent,
                topics=_safe_agent_list(td.get("topics"), allowed_agents),
                asked_field=safe_asked,
                fields=_safe_field_list(td.get("fields")),
                note=note,
            )
        )

    return SemanticSummary(
        active_activity=safe_act,
        location_scope=safe_loc,
        last_question_field=safe_last_q,
        last_topics=safe_last_topics,
        pending_confirmation=bool(src.get("pending_confirmation")),
        turns=turns_out,
    ).model_dump()


def compile_cil_prompt(
    message: str,
    state: dict | None = None,
    semantic_summary: dict | SemanticSummary | None = None,
) -> dict:
    """Compile a strictly sanitized, non-mutating CIL prompt payload for external inference."""
    lib = load_prompt_library()
    if lib.cil is None:
        raise ValueError("cil_prompt_spec_missing")
    raw_state = _as_dict(state)
    allowed_agents = set(lib.agents)
    sensitive_values = _collect_sensitive_values(raw_state)
    facts = _as_dict(raw_state.get("facts"))
    snap_facts = _as_dict(raw_state.get("snapshot_facts"))
    refs = _as_dict(raw_state.get("refs"))
    provisional_refs = _as_dict(raw_state.get("provisional_refs"))

    act = raw_state.get("activity") or facts.get("activity") or snap_facts.get("activity")
    safe_act = act if isinstance(act, str) and act in SAFE_ACTIVITIES else "other"
    raw_city = facts.get("city") or snap_facts.get("city") or ""
    raw_state_loc = facts.get("state") or snap_facts.get("state") or ""
    city_val = raw_city.strip().lower() if isinstance(raw_city, str) else ""
    state_val = raw_state_loc.strip().lower() if isinstance(raw_state_loc, str) else ""
    if city_val == "delhi" or state_val == "delhi":
        location_scope = "delhi"
    elif city_val or state_val:
        location_scope = "non_delhi"
    else:
        location_scope = "unspecified"

    pending_raw = raw_state.get("pending_field")
    safe_pending = (
        pending_raw
        if isinstance(pending_raw, str) and pending_raw in VALID_FIELDS_SET
        else None
    )
    script_raw = raw_state.get("hi_script")
    safe_script = (
        script_raw if isinstance(script_raw, str) and script_raw in SAFE_SCRIPTS else None
    )
    ev_raw = raw_state.get("evidence_kinds")
    safe_ev = (
        [k for k in ev_raw if isinstance(k, str) and k in SAFE_EVIDENCE_KINDS]
        if isinstance(ev_raw, (list, tuple, set))
        else []
    )

    safe_state = {
        "activity": safe_act,
        "location_scope": location_scope,
        "confirmed_version": _safe_int(raw_state.get("confirmed_version"), 0),
        "confirmed_fields": sorted(_safe_field_list(list(snap_facts.keys()))),
        "proposed_fields": sorted(_safe_field_list(list(refs.keys()))),
        "provisional_fields": sorted(_safe_field_list(list(provisional_refs.keys()))),
        "known_fields": sorted(_safe_field_list(list(facts.keys()))),
        "pending_field": safe_pending,
        "skipped_fields": _safe_field_list(raw_state.get("skipped_fields")),
        "open_checks": _safe_agent_list(raw_state.get("open_checks"), allowed_agents),
        "lang": "hi" if raw_state.get("lang") == "hi" else "en",
        "hi_script": safe_script,
        "docs_count": _safe_int(raw_state.get("docs_count"), 0),
        "evidence_kinds": safe_ev,
        "conflicts": _safe_field_list(raw_state.get("conflicts")),
    }

    safe_summary = sanitize_semantic_summary(
        semantic_summary,
        allowed_agents=allowed_agents,
        sensitive_values=sensitive_values,
    )
    safe_message = sanitize_outbound_text(
        message if isinstance(message, str) else "", sensitive_values
    )

    return {
        "version": lib.version,
        "component": "ConversationIntelligenceLayer",
        "role": lib.cil.role,
        "objective": lib.cil.objective,
        "instructions": {
            "intent_rules": lib.cil.intent_rules,
            "confidence_policy": lib.cil.confidence_policy,
            "projected_policy": lib.cil.projected_policy,
            "pending_policy": lib.cil.pending_policy,
            "switch_policy": lib.cil.switch_policy,
        },
        "boundaries": [*lib.global_boundaries, *lib.cil.boundaries],
        "state": safe_state,
        "semantic_summary": safe_summary,
        "message": safe_message,
        "examples": [
            {
                "input": ex.input,
                "output": ex.output.model_dump(),
            }
            for ex in lib.cil.examples
        ],
        "output_contract": lib.cil.output_contract,
    }
