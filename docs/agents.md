# Agent verification matrix

All paths in this table are relative to backend/app. The registry is in agents.py. Each ID has a direct test, an expired-deadline case and a chat router case under backend/tests/test_app.py. The test column refers to the parameterized node for that row's full ID. The Agents page exposes all 21 roles.

| ID | Layer | Cloud binding | Handler and tool | Test | Entry point |
| --- | --- | --- | --- | --- | --- |
| BusinessIntelligenceAgent | 1 | Groq | agents.py · extract | test_agent[BusinessIntelligenceAgent] | Home, both microphones |
| MasterMediatorAgent | 2 | Groq | agents.py · route | test_agent[MasterMediatorAgent] | Home, Think |
| FSSAIAgent | 3 | Gemini | agents.py + rules.py · FSSAI_screen | test_agent[FSSAIAgent] | Agents → Consult in chat |
| MSMEUdyamAgent | 3 | Gemini | agents.py + rules.py · MSMEUdyam_screen | test_agent[MSMEUdyamAgent] | Agents → Consult in chat |
| GSTAgent | 3 | Gemini | agents.py + rules.py · GST_screen | test_agent[GSTAgent] | Agents → Consult in chat |
| MunicipalAgent | 3 | Gemini | agents.py + rules.py · Municipal_screen | test_agent[MunicipalAgent] | Agents → Consult in chat |
| LabourAgent | 3 | Gemini | agents.py + rules.py · Labour_screen | test_agent[LabourAgent] | Agents → Consult in chat |
| EnvironmentAgent | 3 | Gemini | agents.py + rules.py · Environment_screen | test_agent[EnvironmentAgent] | Agents → Consult in chat |
| DGFTAgent | 3 | Gemini | agents.py + rules.py · DGFT_screen | test_agent[DGFTAgent] | Agents → Consult in chat |
| StartupIndiaAgent | 3 | Gemini | agents.py + rules.py · StartupIndia_screen | test_agent[StartupIndiaAgent] | Agents → Consult in chat |
| RegistrationEligibilityAgent | 4 | Groq | agents.py · order | test_agent[RegistrationEligibilityAgent] | Compliance |
| DocumentIntelligenceAgent | 4 | Groq | agents.py + media.py · read_pages | test_agent[DocumentIntelligenceAgent] | Documents, + |
| DocumentVerificationAgent | 4 | Groq | agents.py + media.py · compare_evidence | test_agent[DocumentVerificationAgent] | Documents, Think |
| ZeroFormIntelligenceAgent | 4 | Groq | agents.py · map_fields | test_agent[ZeroFormIntelligenceAgent] | Compliance |
| RegulatoryDNAAgent | 4 | Groq | agents.py · diff | test_agent[RegulatoryDNAAgent] | My Business |
| RegulatoryDigitalTwinAgent | 4 | Groq | agents.py · simulate | test_agent[RegulatoryDigitalTwinAgent] | Digital Twin |
| ComplianceDominoAgent | 4 | Groq | agents.py · dependencies | test_agent[ComplianceDominoAgent] | Activity, Think |
| SchemeDiscoveryAgent | 4 | Groq | agents.py · opportunities | test_agent[SchemeDiscoveryAgent] | Home → schemes |
| GovernmentLanguageTranslatorAgent | 4 | Groq | agents.py · simplify | test_agent[GovernmentLanguageTranslatorAgent] | Home → explain notice |
| ComplianceReminderAgent | 4 | Groq | agents.py · schedule | test_agent[ComplianceReminderAgent] | Home → remind, bell |
| IndependentAuditAgent | 4 | Groq | agents.py · audit | test_agent[IndependentAuditAgent] | Compliance, Activity |

Layer 5 is persistent state and shared services. See store.py, 001.sql, media.py, report.py, gateway.py, sources.json and main.py. The orchestration state machine lives in workflow.py. The public priority prompts are in prompts.json. All computations, evidence extraction, source validation and writes run locally. An enabled model's role is deliberately narrow. It can select a field already supplied by that agent for emphasis or follow-up. A handler requiring no language decision can run without inference.
