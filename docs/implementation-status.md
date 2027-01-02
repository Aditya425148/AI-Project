# SAMVAY implementation and verification

Windows x64, 28 December 2026. Node 22.17, Python 3.13 and Next 16.5.3. The specification was read from Downloads. There was no root copy or Git metadata in this workspace.

## Implemented and exercised

- [x] Read project instructions, local Next guides, manifests, home, layout and old browser stores. Captured the original [desktop](before-desktop.png) and [phone](before-phone.png). The old submit action captured a draft, Think opened a category picker, the waveform submitted text, and the speech proxy required an OpenAI key.
- [x] Local accounts, per-business SQLite state, five memory types, foreign keys, migration, encrypted data, session expiry and confirmation versions. See backend/app/001.sql, store.py, main.py and tests/test_app.py, test_regressions.py.
- [x] Real chat in the original home shell, optimistic turns, event replay, retry, stop, recent history, theme and navigation. See PromptWorkspace.tsx, Welcome.tsx, live.tsx and browser_test.py. Captured [empty desktop](empty-desktop.png), [empty phone](empty-phone.png), [active desktop](active-desktop.png) and [active phone](active-phone.png).
- [x] Both recording controls, permission and device errors, track cleanup, silence, invalid codec, transcript review, playback and stop. See useVoice.ts, media.py and tests/test_media.py. browser_speech.py exercised the real Chromium recorder, upload, Whisper small, chat, eSpeak response and audio controls using a synthetic English WAV. It transcribed the complete bakery question correctly.
- [x] Five layers, 21 registered tools, 13 Groq and eight Gemini assignments. Direct, deadline and routed execution for each ID. See [matrix](agents.md), agents.py, prompts.json, workflow.py and test_agent.
- [x] Reviewed limited source records and dated screens, local FTS5, staged public ingestion, missing facts, conflicting and stale sources, turnover boundary and units. See sources.json, rules.py and ingest.py.
- [x] PDF text and real synthetic image OCR, encrypted vault, duplicate recognition, attachment-only chat, correction, consent, deletion, replacement controls, expiry checks, evidence exclusion, stale and duplicate confirmation. See media.py, WorkspaceViews.tsx and test_demo.
- [x] Profile and scenario versions, comparison and discard, editable premises draft, audit, dependency checks, reminders and mock PDF/JSON packs. Tested recovery by reopening persisted data, version isolation, reminder catch-up and PDF labels. See report.py, store.py and test_regressions.py.
- [x] Provider privacy, separate free switches, allowlist, mocked transports, malformed or blocked replies, quotas, outage, timeout and retry handling. A local chat test blocks outbound socket connections. No paid services or live cloud requests were used.
- [x] One-command launcher, redacted setup check, isolated demo seed and archive reset, Windows instructions and cross-platform commands in README.md.

## Test record

| Command | Outcome |
| --- | --- |
| npm.cmd run build | Passed, 19 static outputs |
| npm.cmd run typecheck and npm.cmd run lint | Passed |
| backend/.venv/Scripts/python -m pip check | Passed |
| backend/.venv/Scripts/ruff check backend/app backend/tests backend/demo.py backend/check.py | Passed |
| From backend, SAMVAY_SPEECH_TEST=yes and .venv/Scripts/python -m pytest -q | 60 passed, 1 skipped for live cloud credentials |
| python docs/browser_test.py on the isolated local launcher | Passed, including delayed first turn, reconnect, Injected request failure and retry, stop then new chat, upload conflict and route smoke checks |
| python docs/browser_speech.py on the isolated local launcher | Passed with synthetic English audio, actual local recording transport, decoder and TTS |
| npm.cmd run local | Started both servers, GET / returned 200 and /api/health reported local for both providers |

Fixed during verification: missing eSpeak path conversion, split OCR boxes, an evidence request type mismatch, empty DELETE bodies rejected as oversize, stale draft edits, a repeated New conversation link retaining old state, navigation validation warnings, and a staging test using the home directory. Browser tests deliberately abort one chat request, which logs ERR_FAILED during retry testing.

## Open checks and scope limits

- [ ] Live Groq, Gemini and Ollama inference. Only mocked provider transports ran. The configured cloud task ranks allowlisted fields, while the local engine parses facts and renders the answer. Free eligibility still requires manual account verification.
- [ ] Physical microphone, speaker and field accuracy. The Hindi and mixed-language synthetic tests exercised the stack but lost words including place names. Small improved English over base. Always review the transcript. Other browsers and operating systems were not tested.
- [ ] Comprehensive legal coverage. These are narrow preparation screens and term explanations. Municipal and environmental sources cover selected Delhi checks only. No live reconciliation, document authentication, regulator-specific filing forms, or broad legal translation. The mock premises draft is the implemented form.
- [ ] Broader automation. Local intake uses patterns, checkpoints reuse completed checks with unchanged inputs and safe retry is manual after interruption. There is no learned embedding index, general autonomous task planner, or comprehensive dependency-based alert rewriting. Complex date formats, multi-site histories and uncommon scanned layouts need further work.
- [ ] Full visual and interaction parity for secondary pages. The home hero, shell, brand, navigation and theme remain. Live views use the existing theme tokens and replace demo-only panels. Some new controls remain English. Route smoke tests do not verify every secondary control or all possible interactions.
- [ ] Deployment hardening. This is for one local owner per business on a trusted laptop. SQLite metadata is readable, the vault key requires OS protection, and parser subprocesses have limits but no separate OS sandbox. The Windows dependency lock and installation steps need verification on macOS and Linux.
