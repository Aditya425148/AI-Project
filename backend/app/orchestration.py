"""Typed, registry-validated orchestration for the local conversation workflow."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TaskStatus = Literal[
    "queued",
    "running",
    "waiting_for_input",
    "completed",
    "blocked",
    "failed",
    "cancelled",
]


class PlannedTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str
    agent_id: str
    purpose: str
    dependencies: list[str] = Field(default_factory=list)
    required_inputs: list[str] = Field(default_factory=list)
    status: TaskStatus = "queued"
    input_snapshot_version: int = 0
    retry_count: int = 0


class ExecutionPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    primary_intent: str
    secondary_intents: list[str] = Field(default_factory=list)
    detected_language: str = "en"
    selected_agents: list[str] = Field(default_factory=list)
    reasons: dict[str, str] = Field(default_factory=dict)
    tasks: list[PlannedTask] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    confirmation_required: bool = False
    execution_mode: Literal["normal", "think"] = "normal"
    expected_output: str = "guidance"
    greeting: bool = False

    @model_validator(mode="after")
    def unique_tasks_and_dependencies(self):
        ids = [task.agent_id for task in self.tasks]
        if len(ids) != len(set(ids)) or set(ids) != set(self.selected_agents):
            raise ValueError("task agents must be unique and match selected agents")
        known = {task.task_id for task in self.tasks}
        if any(set(task.dependencies) - known for task in self.tasks):
            raise ValueError("task dependency is not in this plan")
        return self


class MasterAgentState(BaseModel):
    """Snapshot of one run; parallel workers receive isolated input mappings."""

    model_config = ConfigDict(extra="forbid")
    trace_id: str
    user_id: str
    business_id: str
    premises_id: str | None = None
    conversation_id: str
    journey_id: str | None = None
    client_message_id: str
    user_message: str
    detected_language: str = "en"
    conversation_summary: str = ""
    confirmed_business_facts: dict = Field(default_factory=dict)
    proposed_business_facts: dict = Field(default_factory=dict)
    hypothetical_changes: dict = Field(default_factory=dict)
    snapshot_version: int = 0
    rule_versions: dict[str, str] = Field(default_factory=dict)
    authorized_document_references: list[str] = Field(default_factory=list)
    detected_intents: list[str] = Field(default_factory=list)
    execution_plan: ExecutionPlan | None = None
    selected_agents: list[str] = Field(default_factory=list)
    completed_tasks: list[str] = Field(default_factory=list)
    pending_tasks: list[str] = Field(default_factory=list)
    blocked_tasks: list[str] = Field(default_factory=list)
    failed_tasks: list[str] = Field(default_factory=list)
    agent_results: dict[str, dict] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    conflicts: list[dict] = Field(default_factory=list)
    pending_confirmation: dict | None = None
    audit_result: dict | None = None
    final_response: str = ""
    execution_budget: dict = Field(default_factory=lambda: {"steps": 24, "seconds": 45})


def _has(text, pattern):
    return bool(re.search(pattern, text, re.IGNORECASE))


def business_context(text, facts):
    """Return current-turn evidence only. The conversation owns persistence."""
    t = text.casefold()
    expansion = _has(t, r"\b(?:expand(?:ing)?|expansion|grow my business|scale up|(?:second|another|new|additional) (?:branch|outlet|location)|(?:business|dukaan|dukan|karobar) (?:ko )?badha\w*)\b")
    expansion = expansion or _has(t, r"\b(?:one more|ek aur|dusri|doosri|2nd) (?:branch|outlet|shop)\b")
    existing = expansion or _has(t, (
        r"\b(?:existing (?:business|shop|store)|already (?:open|operating|started|running)|"
        r"now operating|already exists|already have one|(?:i|we) (?:already )?(?:run|own|operate|opened|started)|"
        r"(?:i am|we are|i'm) (?:already )?running|"
        r"(?:i|we) (?:already )?have (?!to |a plan |an idea |not )(?:an? |my |our )?(?:[\w-]+ ){0,3}"
        r"(?:business|shop|store|house|bakery|restaurant|cafe|factory|company)|"
        r"(?:mera|meri|hamara|hamari) (?:[\w-]+ ){0,3}(?:business|dukaan|dukan|shop|bakery|karobar) (?:hai|chal)|"
        r"pehle se|chala (?:raha|rahi) (?:hu|hun)|chalat[ai] (?:hu|hun))\b"
    ))
    if _has(t, r"\b(?:not yet (?:open|started)|haven't (?:opened|started)|don't have a business|abhi shuru nahi)\b"):
        return "planned", False
    if existing or re.fullmatch(r"(?:existing|already running|already operating|pehle se chal raha hai)[.! ]*", t):
        return "existing", expansion
    if facts.get("activity") and _has(t, r"\b(?:planning to start|new business|opening|starting|launching|set up|khol (?:raha|rahi)|shuru karna|naya business)\b"):
        return "planned", False
    return None, False


def classify(text, facts, focus=None, attached=False, scenario=None, pending=None):
    """Classify intent locally. The raw message never crosses a provider boundary."""
    t = text.strip()
    low = t.casefold()
    greeting = bool(re.fullmatch(r"(?:hi|hello|hey|namaste|नमस्ते)[!. ]*", t, re.I))
    intents = []
    if greeting:
        intents.append("greeting")
    if attached:
        intents.append("document_analysis")
    if scenario is not None or _has(low, r"what if|agar|scenario|simulate|if i (?:open|hire|export|increase)"):
        intents.append("digital_twin")
    if _has(low, r"(?:^|\b)(?:form|draft|prefill|fill(?:ing)?|application form)(?:\b|$)|form bhar"):
        intents.append("form_filling")
    if _has(low, r"scheme|yojana|subsidy|benefit|grant"):
        intents.append("scheme_discovery")
    if _has(low, r"notice|translate|clause|letter|meaning of (?:this|the) (?:document|order)"):
        intents.append("notice_explanation")
    if _has(low, r"remind|reminder|yaad dil|due date"):
        intents.append("reminder")
    if _has(low, r"audit|readiness|ready for review|compliance pack"):
        intents.append("audit")
    registration = _has(low, r"registration|register|licen[cs]e|checklist|what do i need|kya (?:kya )?(?:chahiye|karna)|start(?:ing)? (?:a|my) business|open(?:ing)? (?:a|my) business|open(?:ing)? (?:a|an|my) (?:cloth(?:ing)?(?: house| shop| store)?|textile(?: business)?|garment(?: shop)?|hardware|electricals?|electronics?|grocery|kirana|stationery|furniture|mobile(?: phone)?|shop|store|house)(?:\s+(?:shop|store|business))?") or bool(facts.get("activity") and _has(low, r"\b(open|start|launch|set up)\b"))
    stage, expansion = business_context(text, facts)
    if scenario is None and (expansion or stage == "existing"):
        intents.append("business_expansion" if expansion else "existing_business")
        registration = bool(_has(low, r"registration|register|licen[cs]e|checklist|what do i need|kya .*chahiye"))
    if registration:
        intents.append("registration_guidance")
    if _has(low, r"(?:\b|^)(?:employee|employees|worker|staff|labou?r|epf|esic|hire|hiring|people work|log kaam|karamchari)"):
        intents.append("workforce_compliance")
    if _has(low, r"export|import|dubai|overseas|foreign market|iec"):
        intents.append("trade_compliance")
    if _has(low, r"gst|reconcil|tax return"):
        intents.append("gst_guidance")
    if _has(low, r"pollut|environment|waste|effluent|dpcc|consent"):
        intents.append("environment_compliance")
    if _has(low, r"fssai|food|bakery|restaurant|catering|cafe|confectionery|confectionary|mithai|khana|khady") and (registration or _has(low, r"what should i prepare|what.*prepare|prepare for")):
        intents.append("food_registration")
    if focus:
        intents.append("direct_agent_consultation")
    if pending and len(t.split()) <= 5:
        intents.append("contextual_follow_up")
    if not intents and (facts.get("activity") or _has(low, r"company|business|dukaan|shop|startup")):
        intents.append("business_profile")
    if not intents:
        intents.append("general_question")
    primary = next(
        (name for name in intents if name not in ("contextual_follow_up", "business_profile")),
        intents[0],
    )
    return primary, list(dict.fromkeys(intents)), greeting


def requested_portals(text):
    patterns = {
        "FSSAIAgent": "foscos|fssai",
        "GSTAgent": "gst|gstn",
        "MSMEUdyamAgent": "udyam|msme",
        "MunicipalAgent": "mcd",
        "LabourAgent": "epf|epfo|shram suvidha",
        "EnvironmentAgent": "dpcc",
        "DGFTAgent": "dgft|iec",
        "StartupIndiaAgent": "startup india|dpiit|nsws",
    }
    return [agent for agent, pattern in patterns.items() if _has(text, rf"\b(?:{pattern})\b")]


def create_plan(text, facts, registry, focus=None, thinking=False, attached=False, scenario=None, pending=None, snapshot_version=0, previous_agents=None, contextual_portals=()):
    """Select registered capabilities from intent and direct evidence of need."""
    primary, intents, greeting = classify(text, facts, focus, attached, scenario, pending)
    if greeting and not focus and not attached:
        return ExecutionPlan(primary_intent="greeting", detected_language="hi" if _has(text, r"namaste|नमस्ते") else "en", greeting=True)

    chosen: list[str] = []
    reasons: dict[str, str] = {}

    def add(agent, why):
        if agent in registry and agent not in chosen:
            chosen.append(agent)
            reasons[agent] = why

    add("BusinessIntelligenceAgent", "Extract facts and separate third-party or hypothetical details.")
    add("MasterMediatorAgent", "Coordinate the current request and validate the registered plan.")
    if focus:
        add(focus, "User directly requested this registered specialist.")
    portals = requested_portals(text) if scenario is None else []
    for portal in portals:
        add(portal, "The user named this portal or registration.")
    for portal in contextual_portals:
        add(portal, "Continue the registration or approval under discussion.")
    if "document_analysis" in intents:
        add("DocumentIntelligenceAgent", "Read the attached authorized document locally.")
        add("DocumentVerificationAgent", "Compare extracted fields with confirmed facts and permissions.")
    if "workforce_compliance" in intents:
        add("LabourAgent", "The request asks about employees or workforce conditions.")
    if "trade_compliance" in intents:
        add("DGFTAgent", "The request asks about import, export, or foreign trade.")
    if "gst_guidance" in intents:
        add("GSTAgent", "The request asks about GST or reconciliation.")
    if "environment_compliance" in intents:
        add("EnvironmentAgent", "The request asks about environment, waste, or consent.")
    if "food_registration" in intents:
        add("FSSAIAgent", "The registration request concerns food preparation or sale.")
        if facts.get("city", "").casefold() == "delhi":
            add("MunicipalAgent", "A food premises in the supported Delhi jurisdiction may need a municipal check.")
    if "registration_guidance" in intents and not portals:
        if facts.get("activity") and facts.get("activity") not in ("food", "bakery", "restaurant", "catering", "cafe", "confectionery"):
            add("GSTAgent", "Review GST registration inputs for this business; applicability depends on confirmed facts.")
            add("MSMEUdyamAgent", "Show the optional Udyam classification screen for this business.")
            if "startup" in str(facts.get("activity", "")).casefold() or _has(text, r"\b(startup|start-up)\b"):
                add("StartupIndiaAgent", "Check the optional DPIIT startup recognition screen.")
        if facts.get("activity") in ("food", "bakery", "restaurant", "catering", "cafe", "confectionery"):
            add("FSSAIAgent", "Food activity is part of the requested registration guidance.")
        if facts.get("employees") is not None:
            add("LabourAgent", "Workforce facts were supplied with the registration request.")
        if facts.get("trade"):
            add("DGFTAgent", "Trade facts were supplied with the registration request.")
        if facts.get("process"):
            add("EnvironmentAgent", "A regulated production process was supplied.")
        if facts:
            add("RegistrationEligibilityAgent", "Order the checks selected for this registration request.")
        add("IndependentAuditAgent", "Audit the requested registration checklist and identify unresolved limits.")
    if "form_filling" in intents:
        add("ZeroFormIntelligenceAgent", "Prepare the existing local mock draft from confirmed facts and authorized evidence.")
        add("IndependentAuditAgent", "Review the draft before presenting it as ready for manual review.")
    if "scheme_discovery" in intents:
        add("SchemeDiscoveryAgent", "The user asked about schemes or benefits.")
    if "notice_explanation" in intents:
        add("GovernmentLanguageTranslatorAgent", "Explain the supplied notice or regulatory language using reviewed sources.")
    if "reminder" in intents:
        add("ComplianceReminderAgent", "The user asked to prepare a compliance reminder.")
    if "digital_twin" in intents:
        add("RegulatoryDigitalTwinAgent", "Run isolated hypothetical changes without changing the confirmed profile.")
        for agent in ("FSSAIAgent", "LabourAgent", "DGFTAgent", "GSTAgent", "EnvironmentAgent"):
            if agent in registry and agent in chosen:
                continue
            field = {"FSSAIAgent": "activity", "LabourAgent": "employees", "DGFTAgent": "trade", "GSTAgent": "supplies", "EnvironmentAgent": "process"}[agent]
            if field in (scenario or {}):
                add(agent, "Re-evaluate the department affected by a hypothetical change.")
    if "audit" in intents:
        add("IndependentAuditAgent", "The user explicitly requested readiness or audit review.")
    if pending and ("contextual_follow_up" in intents or facts):
        for agent in previous_agents or []:
            if agent in registry and agent in (
                "FSSAIAgent", "MSMEUdyamAgent", "GSTAgent", "MunicipalAgent",
                "LabourAgent", "EnvironmentAgent", "DGFTAgent", "StartupIndiaAgent",
            ):
                add(agent, "Resume an incomplete department check after its pending fact was supplied.")
    if "business_profile" in intents and facts:
        add("RegulatoryDNAAgent", "Review newly stated business facts as an unconfirmed proposal.")
    if attached:
        add("IndependentAuditAgent", "Audit any consequential result after document verification.")

    if thinking and not greeting:
        # Think mode deepens only an already identified compliance task.
        if any(agent in chosen for agent in ("FSSAIAgent", "LabourAgent", "DGFTAgent", "GSTAgent", "EnvironmentAgent")):
            add("RegistrationEligibilityAgent", "Think mode orders the relevant checks already selected.")
            add("IndependentAuditAgent", "Think mode requests an independent review of selected findings.")

    # The route agent itself is the planner; avoid selecting unrelated departments by default.
    ids = list(chosen)
    task_ids = {agent: f"{i + 1}:{agent}" for i, agent in enumerate(ids)}
    tasks = []
    for agent in ids:
        deps = []
        if agent != "BusinessIntelligenceAgent":
            deps.append(task_ids["BusinessIntelligenceAgent"])
        if agent not in ("BusinessIntelligenceAgent", "MasterMediatorAgent"):
            deps.append(task_ids["MasterMediatorAgent"])
        if agent == "DocumentVerificationAgent" and "DocumentIntelligenceAgent" in task_ids:
            deps.append(task_ids["DocumentIntelligenceAgent"])
        if agent == "RegistrationEligibilityAgent":
            deps.extend(task_ids[a] for a in ids if a in registry and a in ("FSSAIAgent", "MSMEUdyamAgent", "GSTAgent", "MunicipalAgent", "LabourAgent", "EnvironmentAgent", "DGFTAgent", "StartupIndiaAgent"))
        tasks.append(PlannedTask(task_id=task_ids[agent], agent_id=agent, purpose=reasons[agent], dependencies=list(dict.fromkeys(deps)), input_snapshot_version=snapshot_version))
    return ExecutionPlan(
        primary_intent=primary,
        secondary_intents=[x for x in intents if x != primary],
        detected_language="hi" if _has(text, r"[\u0900-\u097f]|\b(bhai|mujhe|meri|mera|kya|hai|hain|hoon|khud|chahiye|agar|toh)\b") else "en",
        selected_agents=ids,
        reasons=reasons,
        tasks=tasks,
        confirmation_required=bool(facts),
        execution_mode="think" if thinking else "normal",
        expected_output="checklist" if "registration_guidance" in intents else "guidance",
        greeting=False,
    )


def ready_batches(plan: ExecutionPlan):
    """Validate acyclic dependencies and return deterministic bounded-ready waves."""
    by_id = {task.task_id: task for task in plan.tasks}
    remaining = set(by_id)
    completed = set()
    batches = []
    while remaining:
        wave = [
            task for task in plan.tasks
            if task.task_id in remaining and set(task.dependencies) <= completed
        ]
        if not wave:
            raise ValueError("execution plan contains a dependency cycle")
        batches.append(wave)
        completed.update(task.task_id for task in wave)
        remaining.difference_update(task.task_id for task in wave)
    return batches
