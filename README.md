---
noteId: "8d4f8120f13311f199b1fbcb79c0ad9b"
tags: []

---

# Sandesh Saathi — Understand Every Message

An agentic AI assistant that explains everyday messages (bills, college notices, bank alerts, delivery updates) in the user's language. It can read explanations aloud, answer follow-up questions, check links, and draft replies, reminders and forwards. Every side effect needs explicit human approval.

- **Backend:** Python 3.11, FastAPI, LangGraph (`interrupt()` for human approval), SQLAlchemy and SQLite, and a LangGraph SQLite checkpointer.
- **Frontend:** React 19, Vite, Tailwind 4 and framer-motion. It is the original Sandesh-Saathi wireframe, wired to the live API.

## Quick start

```powershell
# 1. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt     # macOS/Linux: .venv/bin/pip

# 2. Frontend
cd ..\frontend
npm ci
npm run build                                            # produces frontend/dist

# 3. Run (FastAPI serves the API and the built UI on one port)
cd ..\backend
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# open http://127.0.0.1:8000
```

**Hot-reload development:** keep uvicorn running, then run `npm run dev` in `frontend/` and open http://localhost:5173. Vite proxies `/api` to port 8000.

**Docker:**

```bash
docker build -t sandesh-saathi .
docker run -p 8000:8000 --env-file .env sandesh-saathi
```

## Configuration

Copy `.env.example` to `.env` at the repository root (also read from `backend/.env`). The defaults run fully offline.

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `mock` | `mock` gives deterministic seeded explanations. `gemini` uses Google Gemini and needs `GEMINI_API_KEY`. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Model used when Gemini is enabled. |
| `URL_REPUTATION_PROVIDER` | `mock` | `mock` uses offline heuristics. `google_web_risk` checks threat lists and needs `GOOGLE_WEB_RISK_API_KEY`. |
| `URL_REPUTATION_TIMEOUT_SECONDS` / `URL_REPUTATION_CACHE_TTL_SECONDS` | `4` / `900` | Reputation request deadline and in-process cache lifetime. |
| `CHECKPOINT_BACKEND` | `sqlite` | `sqlite` keeps workflows across restarts; `memory` is for tests. |
| `DATABASE_URL` / `CHECKPOINT_SQLITE_PATH` | `backend/data/*.db` | Persistence locations. |
| `APPROVAL_TTL_SECONDS` | `600` | How long an approval stays valid. |
| `DEMO_NOW` | `2025-12-11T10:48:00+05:30` | Fixed "now" used to resolve dates such as "tomorrow" and "Friday". |
| `CORS_ORIGINS`, `RATE_LIMIT_PER_MINUTE`, `MAX_REQUEST_BYTES` | see `.env.example` | HTTP hardening. |
| `STATIC_DIR` | `frontend/dist` | Built UI served by FastAPI. |

API keys are read only by the server. The frontend never sees them and only knows the public `VITE_API_BASE_URL`.

### Scam awareness

Every message explanation now includes a structured `analysis.security` assessment and a spoken security notification. No-link messages are checked too. The existing React explanation screen displays the category, reasons, precautions and expandable per-link findings. Browser narration reads the same warning-bearing explanation; significant warnings also accompany voice follow-up answers and link rechecks.

The five message categories are **No Obvious Threat Detected**, **Suspicious**, **Potential Scam / Phishing**, **Malicious Link Detected**, and **Unable to Verify**. "No obvious threat" is not a guarantee of safety. A verified malicious-link notification requires a non-mock reputation provider's threat verdict; heuristics and AI alone cannot declare a destination malicious.

The existing pipeline remains FastAPI -> LangGraph -> agents -> typed tools -> providers, with security findings persisted in the existing JSON analysis records (no database migration required):

- `services/message_security.py` combines credential requests, urgency/account threats, prize/payment lures, remote-access requests, possible impersonation, contextual AI hints and URL findings.
- `LanguageAgent` requests a structured contextual assessment from the configured Gemini provider. The evidence must occur in the message; AI can raise caution but cannot downgrade deterministic findings. Invalid responses or unavailable AI are reported explicitly. Mock mode does not pretend to perform contextual AI analysis.
- `UrlSafetyService` extracts HTTP(S), common bare-domain links and unsupported schemes for rejection; it checks shortened URLs, brand lookalikes, encoded hostnames and deceptive addresses. Parsing rejects user information, invalid hosts, controls, backslashes and excessive length.
- The optional **Google Web Risk Lookup API** is reused, not replaced with a new third-party integration. It queries known malware, social-engineering and unwanted-software threat lists through the backend. A missing match remains unverified. Errors, rate limits and conflicting evidence never become a safe verdict.
- Five links per request receive reputation lookups. All additional links still receive local checks and an explicit "not reputation-verified" result. Requests have deadlines, a bounded four-worker capacity and a bounded cache. The application never fetches destinations or follows redirects.
- Private/local and ambiguous numeric destinations are not submitted to reputation services. Query-bearing URLs are not submitted to external reputation providers because they may contain private data. API keys are carried in a backend request header, not the URL or frontend.
- Notifications are available in all eight supported languages. In mock mode, previously unseeded explanations still fall back to English with an explicit notice; the warning follows the actual explanation language.

**Optional live configuration:** enable the Google Cloud Web Risk API and provision an API key restricted to that API. Set `URL_REPUTATION_PROVIDER=google_web_risk` and `GOOGLE_WEB_RISK_API_KEY` in the server environment. For contextual AI, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY`. No additional packages or frontend keys are needed. Defaults remain offline. Enabling a real provider sends eligible URLs to Google Web Risk and masked message text to Gemini; review privacy requirements before enabling them. Sensitive information can also occur in URL paths or natural-language text, so masking is not a complete anonymization guarantee.

**Validation coverage:** normal and no-link messages; credential advice versus harvesting; fake prizes and advance fees; bank threats; remote-access and impersonation requests; bare, shortened, malformed, private and multiple links; real-provider threat verdicts versus mock threats; unknown/no-match results; timeouts, 429/503 responses and malformed provider data; conflicting evidence; invalid AI output; warning persistence through language changes and rechecks; UI read-aloud including warnings without opening links.

**Scenario matrix:** `test_scam_awareness_validation_scenarios` in [test_workflows.py](backend/tests/test_workflows.py) runs all 12 validation scenarios from the specification through the full explanation workflow. For each scenario, it checks the risk category, that the warning appears in the explanation and in a voice follow-up answer, that no link is shown as verified safe, and that no link is opened.

**Executed validation:** 109 backend tests (including the 12-scenario matrix) and Ruff passed; TypeScript checking, 8 React tests and the production build passed; both Playwright journeys passed using `E2E_CHANNEL=msedge` because the bundled Chromium executable was unavailable. Reputation API cases used mocked HTTP responses; no live threat-intelligence or Gemini requests were made.

**Limitations:** no redirect expansion or page-content scanning, incomplete public-suffix/brand knowledge, mostly English local message patterns, and browser-dependent voices. A legitimate sender can be impersonated and new threats may not be on reputation lists. A privacy-reviewed hash-based threat-intelligence integration and a full public-suffix data source are possible future improvements.

**Enhancement files:**

- New: [message_security.py](backend/app/services/message_security.py), [ScamAwarenessCard.tsx](frontend/src/components/ScamAwarenessCard.tsx).
- Updated backend: [contracts.py](backend/app/schemas/contracts.py), [orchestrator.py](backend/app/graph/orchestrator.py), [language.py](backend/app/agents/language.py), [URL agent](backend/app/agents/url_safety.py), [URL service](backend/app/services/url_safety.py), [policy.py](backend/app/services/policy.py), [container.py](backend/app/services/container.py), [builtin.py](backend/app/tools/builtin.py), [LLM contract](backend/app/providers/llm/base.py), [mock.py](backend/app/providers/llm/mock.py), [gemini.py](backend/app/providers/llm/gemini.py), [phrasebank.py](backend/app/providers/llm/phrasebank.py), [web_risk.py](backend/app/providers/url_reputation/web_risk.py).
- Updated frontend: [types.ts](frontend/src/api/types.ts), [Understand.tsx](frontend/src/screens/Understand.tsx), [UrlSafetyCard.tsx](frontend/src/components/UrlSafetyCard.tsx).
- Updated validation: [test_unit.py](backend/tests/test_unit.py), [test_workflows.py](backend/tests/test_workflows.py), [test_api.py](backend/tests/test_api.py), [App.test.tsx](frontend/src/App.test.tsx), [journey.spec.ts](frontend/e2e/journey.spec.ts), and this README.

## Architecture

```
React UI ──REST /api/v1──▶ FastAPI routes ──▶ WorkflowService ──▶ LangGraph orchestrator
                                                         │             ├─ Guardrails agent (input + output)
                                                         │             ├─ Message Understanding agent
                                                         │             ├─ Language agent
                                                         │             ├─ Conversation agent
                                                         │             ├─ Action Planning agent
                                                         │             ├─ Reply Generation agent
                                                         │             ├─ Reminder agent
                                                         │             ├─ URL Safety agent
                                                         │             └─ approval node ── interrupt() ⇄ /approvals/{id}/decision
                                                         └─ ToolRegistry (14 typed tools, timeouts, audit events)
```

- **Tools:**
  - Reading and generation: `message_lookup`, `conversation_history`, `translation`, `reply_generation`, `reply_editing`.
  - URL checks: `url_extraction`, `url_reputation`.
  - Guardrails: `suspicious_pattern_detection`, `sensitive_data_detection`, `safety_validation`.
  - Side effects (approval required): `simulated_send`, `reminder_creation`, `forwarding`, `open_external_url`.
- **Approvals:** each side effect pauses the graph with `interrupt()`. The approval records a SHA-256 `payload_hash` and an expiry. The decision must echo that hash, so a changed payload is rejected with 409 and an expired one with 410. An approval can be used only once.
- **Safety:**
  - Message text is treated as untrusted data, and prompt-injection patterns are flagged.
  - OTPs, PINs and card numbers are masked.
  - The server never fetches URLs from messages.
  - Unknowns (year, late fee and so on) are stated rather than invented.
- **Observability:** every agent and tool step is stored as an execution event. These are shown in the UI's "Agent log" and returned by `GET /conversations/{id}/events`. Each response carries an `X-Request-ID`.

### Main endpoints (`/api/v1`)

- **Health and data:** `GET /health`, `GET /config/capabilities`, `GET /messages`, `GET /contacts`
- **Understanding:**
  - `POST /messages/{id}/analyze`
  - `POST /messages/{id}/url-safety-check`
  - `POST /conversations/{thread}/language`, `.../turns`, `.../actions`
- **Drafts:**
  - Replies: `POST .../replies/draft`, `PATCH .../replies/{draft}`, `POST .../replies/{draft}/send`
  - Reminders: `POST .../reminders/draft`, `POST .../reminders`
  - Forwards and links: `POST .../forwards/draft`, `POST .../forwards`, `POST .../links/open`
- **Approvals:** `GET /approvals/{id}`, `POST /approvals/{id}/decision`
- **Audit and privacy:** `GET .../events`, `GET /executions/{id}/events`, `POST /privacy/clear`

Interactive docs are at `/docs` when the server is running.

## Tests

```powershell
cd backend;  .\.venv\Scripts\python -m pytest -q; .\.venv\Scripts\python -m ruff check .
cd frontend; npm run typecheck; npm test; npm run build
cd frontend; npx playwright install chromium; npm run e2e    # starts its own backend on :8765
```

If the Playwright browser download is blocked (for example, by a corporate TLS proxy), set `$env:E2E_CHANNEL="msedge"` (or `chrome`) to use an installed browser.

## What is real and what is simulated

| Capability | Status |
|---|---|
| Explanations and translations | Mock provider: deterministic seeded text for the 5 demo messages. If there is no seeded text for a language, it falls back to English and says so. Real generation needs `LLM_PROVIDER=gemini`. |
| Link reputation | Mock: local heuristics only. It returns `UNVERIFIED`, or a threat for Google's official test host. Google Web Risk checks real threat lists, but a "no match" result is still shown as `UNVERIFIED`. Neither provider claims a link is safe. |
| Sending replies and forwards | **Simulated.** They are stored in a local outbox table and never delivered. Replies can be captured by voice and replayed before sending. Forwards support voice contact search, multiple recipients, and one approval for the combined message. The UI labels them "Simulated". |
| Reminders | Saved in SQLite after explicit confirmation. Voice can confirm or revise the title, date, and time. There is no OS notification. |
| Opening links | Recorded after approval, then opened by the user's own browser. |
| Speech (read-aloud and mic) | Browser Web Speech API. Reminder announcements, message replay, and voice search/commands use device browser capabilities. A notice appears when a voice or recognition isn't available. Only recognized text is sent to the server. |
| Messages | 5 seeded demo messages. The app does not read a real SMS inbox. |

## Limitations

- Single user, with no authentication. The rate limiter is in-memory and per-process.
- Mock-mode language quality is limited to the seeded content.
- Voice availability depends on the browser and the OS voices installed.
