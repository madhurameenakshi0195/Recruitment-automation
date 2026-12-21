# RecruitAI – Build Status & Handoff

Date: 2026-12-11. Scope decision: **inbox reply sync (module 6) and follow-up automation (workflow step 8) are skipped for now.**

## Verification status (be honest about this)
| Check | Result |
|---|---|
| Service-layer unit tests (`tests/test_services.py`) | 7/7 pass in the build sandbox |
| All Python compiles, Jinja templates parse, JS passes `node --check` | yes |
| Flask routes + database flows (`tests/test_outreach_flow.py`) | **written, NOT run** (no Flask-SQLAlchemy in sandbox) |
| Migration `c1d2e3f4a5b6` against real PostgreSQL | **NOT run** |
| Live Gemini call, Google OAuth, real Gmail send, LibreOffice PDF in your setup | **NOT run** (no network/credentials) |

First thing to do: `pip install -r requirements.txt && pytest -q && flask db upgrade`, fix anything that fails.

## What was done this session
1. **Candidate management** – skills + target roles fields, PUT update, soft-deactivate, Gmail connection shown in the UI.
2. **Resume upload** – PDF/DOCX, extension + file-signature check, 10 MB cap, text extraction, primary resume, download, delete (blocked if used by a campaign).
3. **AI resume customization (Gemini)** – job + resume -> JSON; result passes an **anti-fabrication guard**: skills must already be in the resume, rewritten lines/summary may not add new tools/acronyms/numbers, original lines must exist verbatim. Rejections are reported per resume (`/api/resumes/<id>/report`). DOCX sources are edited **in place** (formatting kept); PDF sources produce a clean new DOCX. PDF export via LibreOffice if installed. Originals are never modified.
4. **Job discovery (permitted sources only)** – `/api/jobs/discover/paste` (text you copy from a post you can legitimately view) and `/api/jobs/discover/feeds` (JSON feeds you list in `DISCOVERY_FEED_URLS`). Existing filters (USA, role, C2C, last 24h) reused via the shared `job_import_service`.
5. **Gmail outreach** – OAuth per candidate (send-only scope, tokens Fernet-encrypted), AI/template email draft, CC/BCC, resume attachment, preview + edit page, **manual approval required**, edit-after-approve resets approval, send history in `email_activities`, Gmail message/thread ids stored.
6. **Safety** – unique(candidate, job, recruiter); 30-day same-recruiter cool-down per candidate; daily send limit (25) and min spacing (20s); atomic approved->sending claim (no double send); header-injection checks.
7. **Analytics** – `/analytics` page, `/api/analytics/summary`, downloadable dark HTML report.
8. **Engineering** – `AuditLog` table + logging, `flask pipeline-run` (creates drafts only; safe for cron), clean `requirements.txt` (old pip-freeze kept as `requirements-freeze-old.txt`), new migration, tests.

## Setup
1. Fill `.env` from `.env.example` (Gemini key, Google OAuth client, `TOKEN_ENCRYPTION_KEY`).
2. Google Cloud: enable Gmail API, create OAuth client (Web), add redirect `http://127.0.0.1:5000/auth/google/callback`, add yourself as a test user.
3. `flask db upgrade`, `python run.py`.
4. Flow: Candidates (add + Connect Gmail) -> Resumes (upload, optional tailor) -> Job Discovery -> Outreach (draft, preview, approve, send) -> Analytics.

## Still remaining
- **Deferred by you:** inbox reply sync, follow-up automation, "reply received" analytics, reply-aware stopping.
- **Authentication for the app itself** – API/pages are open; the LinkedIn login only stores a session profile and gates nothing. Must be added before any deployment (anyone reaching the server could send mail).
- Real scheduling (APScheduler/cron) around `flask pipeline-run` and feed discovery; background send queue.
- Gmail scope `gmail.send` is "sensitive": production use needs Google OAuth app verification (test-user mode is fine for personal use).
- Gemini: no retry/backoff or per-day cost cap yet; no manual-edit UI for tailored resumes (download and edit the DOCX).
- Candidate-specific duplicate prevention covers job + recruiter cool-down; no cross-job "same company" rule.
- CSRF protection for the POST APIs, rate limiting on the API, HTTPS/secure cookies, production WSGI config, Docker/deploy.
- LinkedIn: sign-in does not grant post-search access; there is no automated LinkedIn scraping (by design).
- Pagination on lists, UI for editing candidates, UI for pasting job posts (API exists).
- Further tests: routes (upload, customize with mocked Gemini), OAuth callback, migration.

## Security notes
- The uploaded zip contained a real `.env` and a `venv/`. The `.env` is excluded from the delivered zip; **rotate the LinkedIn client secret and any keys in it if the zip was shared anywhere.**
- Never commit `TOKEN_ENCRYPTION_KEY`; losing it means candidates must reconnect Gmail.
