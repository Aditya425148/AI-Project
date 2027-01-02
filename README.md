# SAMVAY AI

A local preparation assistant for Indian business owners. All decisions, edits, OCR, audio and files stay on the laptop by default. It does not submit applications, take payments, collect OTPs, authenticate government documents or predict approvals. **Limited local** uses real tools and bilingual templates. Review important facts and the source links before acting.

## Start on this Windows machine

From the project directory in PowerShell, with the installed dependencies, run `npm.cmd run local`. Open [SAMVAY AI](http://127.0.0.1:3000) and create a local account with a username and password of at least 10 characters. The first workspace is empty. Use My Business to add or select another. The server listens on [port 8000](http://127.0.0.1:8000/api/health). Stop both with Ctrl+C. The Next proxy keeps browser requests same-origin. Use the same browser hostname throughout.

For a clean install use Node 22 and Python 3.13, the versions tested here.

```powershell
npm.cmd ci
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt
backend/.venv/Scripts/python backend/check.py
npm.cmd run local
```

Linux or macOS setup uses the same project and launcher. The locked Python set was tested on Windows x64. Native wheels can differ by platform.

```sh
npm ci
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
backend/.venv/bin/python backend/check.py
npm run local
```

No environment file is required. To customize settings copy `backend/.env.example` to `backend/.env` once. Leave keys blank for local use. The root example contains only the local proxy destination and the telemetry setting. The launcher disables Next and Hugging Face telemetry. For separate servers run `npm run dev -- --hostname 127.0.0.1` from the root and `.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log` from backend. Use one backend worker. Startup applies the SQLite migration and rebuilds the reviewed public index. Reminders catch up on restart, then run every 15 seconds while the backend runs. The browser polls the bell every 30 seconds.

## Speech and optional models

The current machine has multilingual Whisper small and base under the ignored virtual environment. A clean install needs a one-time public weights download for speech input. From the project root, use the following command. On Unix replace the Python path with `backend/.venv/bin/python`.

```powershell
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:HF_HUB_DISABLE_XET='1'
backend/.venv/Scripts/python -c "from faster_whisper.utils import download_model; download_model('small',output_dir='backend/.venv/small')"
```

For a smaller download replace both occurrences of small with base and set `WHISPER_MODEL=base`. Model loading is offline and CPU int8. The backend uses PyAV for audio, RapidOCR for scans and the eSpeak NG library for WAV output. If Windows cannot load a native library, check the x64 Visual C++ runtime and run `backend/check.py`. No OpenAI key or realtime WebSocket is needed.

- Use either mic on localhost or 127.0.0.1. Remote access needs HTTPS and an explicitly allowed same origin. The launcher binds loopback only. Check the browser permission and Windows microphone privacy settings. Close other apps holding the device.
- Speak for up to 90 seconds, stop and edit the transcript before sending. For Hindi select the recognition language under + before recording. The automatic language setting can misidentify short recordings. Review names, identifiers, amounts and dates. Optional hands-free mode only accepts a small set of confident greetings and task queries with a four-second cancel window.
- For silent, unclear or unsupported input try another microphone, a quieter room or a current browser with WebM/Opus or MP4 recording. Use text if the model is missing. Read aloud prefers an installed offline voice, then local eSpeak. Browser autoplay policies may require pressing Read aloud.
- Optional Ollama support uses an already installed local multilingual model, for example `OLLAMA_MODEL=qwen3:4b`. Use only an offline local installation at `http://127.0.0.1:11434`. The app sends a restricted prioritization request. It never downloads a model in response to chat.

## Optional dedicated free accounts

**Stay local when uncertain.** Live provider credentials and account billing were unavailable during verification. The server cannot independently prove account billing state. Configuration flags are explicit operator attestations. No provider signup, trial, card, paid model, cloud audio, search or automatic upgrade is required.

1. In the Groq console check the selected organization, the Free plan, no paid billing and the account's [limits](https://console.groq.com/docs/rate-limits). Check access to [the model](https://console.groq.com/docs/models) and the [request guide](https://console.groq.com/docs/quickstart). Only then set `GROQ_MODEL=openai/gpt-oss-20b`, the dedicated key and `GROQ_FREE_PLAN_CONFIRMED=true`.
2. In Google AI Studio check the API key's project, Free tier, no linked billing account and model eligibility under [pricing](https://ai.google.dev/gemini-api/docs/pricing), [limits](https://ai.google.dev/gemini-api/docs/rate-limits), [terms](https://ai.google.dev/gemini-api/terms) and the [developer API guide](https://ai.google.dev/gemini-api/docs/quickstart). Only then set `GEMINI_MODEL=gemini-3.1-flash-lite`, the dedicated key and `GEMINI_FREE_PROJECT_CONFIRMED=true`.
3. Set `SAMVAY_MODE=free-cloud` and `FREE_ONLY=true` in the backend only. Each provider is gated separately. Check Agents and /api/health after restarting. Defaults for daily calls and tokens are conservative application caps. Match them to the actual free quotas. A missing flag, unknown model, provider failure or quota exhaustion leaves local checks available. The gateway never changes providers. Retries are counted. Failed calls reserve a conservative token estimate.
4. To disable all remote steps restore `SAMVAY_MODE=local` and remove keys and attestations. Provider requests contain fixed role instructions, known field names, anonymous activity classes and public excerpts only. Model output can prioritize a known field. It cannot change legal rules, authorize writes or introduce free-form claims.

## Fictional demo

With the services stopped run `backend/.venv/Scripts/python backend/demo.py seed` then `npm.cmd run local:demo`. Sign in with the printed one-time generated local credentials. Demo storage lives under `~/.samvay-demo`. For a safe reset stop the launcher, run `backend/.venv/Scripts/python backend/demo.py reset` to archive the marked workspace, then seed again. This never targets the regular workspace.

1. Send “Bhai, main Meerut mein BakeHouse naam ki bakery khol raha hun. Kya registration chahiye?” Leave the proposal open. Send “Khud banata hun, commercial shop hai, Shop 12. Pehle saal ka expected turnover 15 lakh hai.” Confirm the combined v1. The 1,500,000 INR forecast is separate from actual turnover.
2. Select +, Save uploads to vault and the fictional rent PDF printed by the seed script. Send. Open Review evidence. Compare Shop 12 and Shop 21. Review the correction and rented occupancy, then confirm v2. Allow reuse for this premises and save permissions.
3. Restart, reopen the thread, then choose New conversation. Ask “What is pending?” Try “Agar Noida mein second branch kholun toh?” Use Digital Twin to compare another turnover value, discard it or review adoption. A scenario uses the chosen snapshot and never changes the passport itself.
4. Open Compliance and edit the mock premises draft. Withdraw reuse in Documents. The **rented premises demo workflow** requires an authorized agreement. This internal evidence check is specific to the mock draft. Restore permission, recheck and export the mock pack. Unsupported local rules remain unresolved.
5. Run the offline tests for simulated Groq outages and Gemini rate limits. No account is needed.

## Storage and routes

Default storage is `~/.samvay`. `SAMVAY_HOME` can select another private directory outside the source tree. Protect both the directory and its backup with OS permissions and disk encryption. The Fernet key lives beside the SQLite file. Loss of the key prevents recovery. Files, extraction, snapshots, chat contents, derived records and checkpoints are encrypted. Indexing metadata such as usernames, titles, business labels, reminder labels and filenames is readable in SQLite. Cookies are HttpOnly and SameSite Strict with a one-day lifetime. Writes require the same origin and X-Samvay header. Each business belongs to one account. This is a single-machine application.

The FastAPI router in `backend/app/main.py` implements the following under `/api`. The browser adapter is in `src/lib/live.tsx`.

| Surface | API paths |
| --- | --- |
| Account and profile | session, bootstrap, profile, businesses, businesses/{id}/select |
| Home and History | chat/turns, runs/{id}/events and cancel, conversations, conversations/{id}/messages |
| Passport | businesses/{id}/confirm, proposals/{id} |
| Documents | evidence and evidence/{id} with revision-bound preview |
| Speech | voice/transcribe, voice/speak |
| Agents and Activity | agents, agents/{id}/runs, health |
| Twin | scenarios and scenarios/{id}/compare |
| Compliance | journeys/evaluate, journeys/current/readiness, drafts, journeys/current/pack?format=pdf or json |
| Bell | notifications, reminders, reminders/{id}/{read,snooze,reschedule,cancel} |

SQLite mappings are in `backend/app/001.sql`. Businesses contain owner membership. Snapshots contain premises, typed facts and provenance. Runs store a pair of messages and attachments per unique client ID. Conversations hold checkpoints. Events retain ordered agent activity. Files contain encrypted bytes, analysis, revision and consent. Records store evaluations, drafts, proposals and scenarios. The public FTS5 index is built from `backend/app/sources.json`. See [implementation status and limitations](docs/implementation-status.md) and the [agent matrix](docs/agents.md).

## Knowledge review

Read the scope, locator and effective date of each primary source before changing any decision. From backend run `.venv/Scripts/python -m app.ingest --help`. Example for a manually obtained public PDF or UTF-8 text file follows. Omit --local to fetch the specified official HTTPS URL. Redirects and other hosts are rejected.

```powershell
.venv/Scripts/python -m app.ingest FSSAIAgent --url https://www.fssai.gov.in/business/licensing --title "Licensing" --section "Food businesses" --local public-source.txt
```

This writes an unapproved candidate in the private review directory. Manually check authority, dates, units, exceptions and version. Update sources.json and the corresponding pure screen and tests, then restart. Private uploads never enter public retrieval.

## Verification

From the root run `npm.cmd run typecheck`, `npm.cmd run lint` and `npm.cmd run build`. Set `NEXT_TELEMETRY_DISABLED=1` for manual npm commands. From backend run `.venv/Scripts/python -m pytest -q`. Set `SAMVAY_SPEECH_TEST=yes` to include real local Whisper decoding of synthetic speech. The default suite uses temporary databases and mock provider transports. To smoke-test both real providers only after the free checks above, explicitly set `SAMVAY_LIVE_TEST=yes` and run `.venv/Scripts/python -m pytest -q tests/test_app.py::test_live`. It uses synthetic categories only.

For Chromium, install `playwright==1.66.0` in a Python environment containing reportlab, then `python -m playwright install chromium` once. Run a separate demo server and set `SAMVAY_URL=http://127.0.0.1:3000` before running `python docs/browser_test.py` from the root. It creates a random fictional account, uses browser media emulation and deliberately aborts one request to test retry. The browser transcript response is stubbed. The Python speech tests exercise the actual local audio stack.

Run `python docs/browser_speech.py` on the same demo server for a separate Chromium recording and playback test. It supplies a synthetic English WAV through the browser audio device and uses the real local transcription endpoint. Install Whisper small first.
