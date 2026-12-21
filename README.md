# CareerPilot

[![CI](https://github.com/ashishjha2910/careerpilot/actions/workflows/ci.yml/badge.svg)](https://github.com/ashishjha2910/careerpilot/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A personal, local-first career platform that joins **career development** (goals, skill gaps, learning roadmaps, study tracking) with **job search** (the JobPilot AI module: job discovery, explainable matching, tailored resumes, application tracking). It works without paid AI services. **It never submits an application, sends an email, or changes your skill levels for you.**

> **Status: feature-complete and browser-tested.** 338 backend tests (unit + PostgreSQL integration) and 86 frontend tests run on every push in GitHub Actions, plus a weekly dependency audit. Build notes are in [`docs/DEVELOPMENT_STATUS.md`](docs/DEVELOPMENT_STATUS.md).
>
> - **Career development:** profile with honest skill levels, career goals, learning roadmaps with built-in Study Notes (lessons and quizzes for every roadmap module), Learning Hub, skills assessment, projects & certifications, interview prep.
> - **JobPilot AI:** job import (pasted text or public career pages), optional read-only Gmail job-alert sync, duplicate detection, explainable matching, Resume Studio (DOCX/PDF), Approval Center and application tracker.
> - **Analytics:** learning and job-search activity over 7 / 30 / 90 / 365 days or a custom range.
> - **Optional AI:** off unless you add an API key. It can suggest resume-summary wording, explain part of a lesson, or give feedback on a mock-interview answer, each time only after you confirm what is sent.

See [`docs/architecture.md`](docs/architecture.md) for the design, data model and security model.

## Engineering highlights

- **Backend:** FastAPI on Python 3.12, SQLAlchemy 2.0, PostgreSQL 16 and Alembic migrations, organised into API, service, repository and integration layers.
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, shadcn/ui, TanStack Query and Recharts.
- **Security by design** (full table in [`docs/security-review.md`](docs/security-review.md)):
  - scrypt password hashing, server-side sessions in an HttpOnly cookie, double-submit CSRF tokens and rate-limited sign-in (limits stored in PostgreSQL, so they survive restarts);
  - every query scoped to the owner, with other users' records returning 404 so ids can't be probed;
  - SSRF protection on career-page import and link checks: private, loopback and reserved addresses refused on every redirect hop, the connection pinned to the checked IP (no DNS rebinding), robots.txt respected;
  - read-only Gmail access via OAuth with PKCE, with tokens Fernet-encrypted at rest and never returned by the API;
  - prompt-injection guarding and explicit per-request consent for every optional AI feature;
  - an audit log of security-relevant actions, and Docker ports bound to `127.0.0.1` only.
- **Testing and delivery:** unit tests, integration tests against a real PostgreSQL database, frontend component tests, type checking, linting and a `pip-audit` / `npm audit` job in GitHub Actions; Docker Compose for local development; verified backup and restore scripts with optional encryption.

---

## Quick start (Docker, recommended)

Requires **Docker Desktop**. Works the same on Windows (PowerShell), macOS and Linux.

```powershell
# 1. Create your .env
Copy-Item .env.example .env          # macOS/Linux: cp .env.example .env
python scripts/generate_secrets.py   # paste both lines into .env (replace the existing ones)

# 2. Start everything (Postgres, API with auto-migrations, web app)
docker compose up --build
```

The backend applies database migrations automatically on start. Then open **http://localhost:5173** and create your owner account. The first account is the only one; registration closes after that.

| What | URL |
|---|---|
| Web app | http://localhost:5173 |
| API health | http://localhost:8000/api/v1/health |
| API docs (OpenAPI) | http://localhost:8000/api/docs |

To try the dashboard with data: **Settings → Sample data → Load sample data**. Sample rows are flagged in the database, labelled "Sample" in the UI, and removed with one click.

### Everyday start on Windows (double-click)

After the first setup above, you don't need a terminal:

- **`Start CareerPilot.cmd`**: starts Docker if needed (Docker Desktop, or the Docker service in WSL), brings the stack up, waits until it's ready and opens http://localhost:5173. **Keep its window open while you use the app:** if Docker runs inside WSL, Windows shuts WSL down a few seconds after the last WSL program exits, which would stop CareerPilot too. Closing the window stops it; your data is kept.
- **`Stop CareerPilot.cmd`**: stops the containers. Your data is kept.

Tip: right-click `Start CareerPilot.cmd` → *Show more options* → *Send to* → *Desktop (create shortcut)*. On macOS/Linux use `bash scripts/start.sh` and `bash scripts/stop.sh`.

### Verify the stack

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-test.ps1   # Windows
./scripts/smoke-test.sh                                           # macOS/Linux/Git Bash
```

It checks backend health, that migrations are applied, the frontend, the frontend → backend proxy, and that protected routes reject anonymous requests.

### Run the tests

```powershell
# Backend: unit + integration tests against a throwaway database (jobpilot_test)
docker compose exec backend pytest -q

# Frontend: unit/component tests
docker compose exec frontend npm test

# Frontend type check
docker compose exec frontend npm run typecheck
```

The `jobpilot_test` database is created automatically the first time the Postgres volume is initialised. If you created the volume before this file existed, run:
`docker compose exec db psql -U jobpilot -c "CREATE DATABASE jobpilot_test"`

---

## Running without Docker

You need Python 3.12+, Node 20.19+ (22 recommended) and PostgreSQL 14+.

```powershell
# Database
createdb jobpilot            # or create it in pgAdmin
createdb jobpilot_test

# Backend
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1   # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Tests (separate terminal, venv active)
$env:TEST_DATABASE_URL="postgresql+psycopg://jobpilot:jobpilot@localhost:5432/jobpilot_test"   # bash: export TEST_DATABASE_URL=...
pytest -q

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

`DATABASE_URL` in `.env` must point at your local Postgres. Without `TEST_DATABASE_URL`, `pytest` runs only the unit tests.

---

## Database migrations

Migrations are additive and run automatically when the backend container starts. To run them yourself:

```powershell
docker compose exec backend alembic upgrade head      # apply everything
docker compose exec backend alembic current           # show the applied revision (expect 0007_renumber_positions)
docker compose exec backend alembic downgrade -1      # roll back the latest migration (keeps data from earlier versions)
```

Upgrading from an earlier version needs no extra steps: `0002` only adds tables and one column, and existing rows are untouched. `0003` adds project/certification columns and two skill-link tables; existing projects get a status from their end date (completed if set, otherwise in progress), and nothing is deleted. `0004` adds four interview tables; the question catalogue fills itself on first use. `0005` adds the `saved` and `withdrawn` pipeline statuses, an `oauth_states` table for the Gmail sign-in, and two indexes; its downgrade maps those statuses back to `discovered` / `on_hold`.

## Backup and recovery

Two complementary options:

1. **Personal data export (JSON).** Settings → Export & backup → *Export my data*, or `GET /api/v1/export` while signed in. This is human-readable, covers everything that's yours, and never includes passwords, sessions or OAuth tokens.
2. **Full backup (recommended weekly).** From the project folder (WSL or any bash), with the stack running:

```bash
./scripts/backup.sh
# -> backups/careerpilot-YYYYmmdd-HHMMSS.dump            (PostgreSQL, custom format, verified readable)
# -> backups/careerpilot-YYYYmmdd-HHMMSS.storage.tar.gz  (exported resumes in storage/)

./scripts/backup.sh --encrypt      # or set BACKUP_PASSPHRASE in .env
# -> the same two files encrypted (AES-256, openssl), ending in .enc; plain copies are removed after a check

./scripts/restore.sh backups/careerpilot-YYYYmmdd-HHMMSS.dump        # or ...dump.enc (asks for the passphrase)
# checks the dump, takes a safety backup of the current data, asks you to type RESTORE,
# stops the API, restores in one transaction, extracts the matching storage archive, restarts the API
```

`backups/` is git-ignored and created with private permissions. Encrypt backups you copy off the machine, and keep the passphrase somewhere safe: without it an encrypted backup can't be restored. Keep a copy of `.env` too: without `TOKEN_ENCRYPTION_KEY`, stored Gmail tokens can't be decrypted (you'd just reconnect Gmail). Test a restore occasionally.

## Project layout

```
careerpilot/
  .github/workflows/  CI: backend lint + tests (with PostgreSQL), frontend type check + tests + build
  backend/            FastAPI app (api, core, database, schemas, repositories, services, integrations, workers)
    migrations/       Alembic (0001 = initial schema as reviewable SQL)
    tests/            unit/ (no DB) and integration/ (real PostgreSQL)
  frontend/           React 19 + Vite + TypeScript + Tailwind v4 + shadcn/ui + TanStack Query + Recharts
  docs/               Architecture, security review, development notes
  scripts/            Secrets generator, smoke tests, DB init, backup.sh / restore.sh, verification script
  backups/            Your backups (git-ignored)
  storage/            Private files (resumes, uploads), git-ignored
  docker-compose.yml
```

## API

All under `/api/v1`. Interactive docs at `/api/docs`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | App + database status and migration revision |
| GET | `/auth/setup-status` | Whether the owner account exists |
| POST | `/auth/register` · `/auth/login` · `/auth/logout` | Session auth (HttpOnly cookie + CSRF token) |
| GET | `/auth/me` | Current user |
| GET / PUT | `/profile` | Master profile (core fields and preferences) |
| POST / PUT / DELETE | `/profile/{education\|experience\|projects\|certifications\|achievements}[/{id}]` | Profile sections |
| POST / PUT / DELETE | `/profile/skills[/{id}]` | Skills with proficiency: verified / practical exposure / learning |
| GET | `/skills?q=` | Skill catalogue autocomplete |
| GET | `/dashboard/summary` | All Overview data, computed from the DB |
| GET | `/integrations/status` | Real connection state of every source |
| GET | `/search?q=` | Global search (pages, jobs, skills, goals, roadmap tasks, resources, projects, certifications, interview questions) |
| GET | `/activity` | Recent account activity (notification center) |
| GET | `/export` | Download all your data as JSON (no secrets) |
| GET / POST | `/career-goals`, `/career-goals/from-template`, `/career-goals/templates` | Career goals and starting templates |
| GET / PUT / DELETE | `/career-goals/{id}`, `PUT /career-goals/{id}/skills`, `POST /career-goals/{id}/make-primary` | Edit goals, required skills, primary goal |
| GET | `/career-goals/compare` | Compare career paths (coverage, gaps, roadmap time left) |
| GET / POST | `/roadmaps`, `/roadmaps/templates` | Roadmaps (create from template, from goal gaps, or blank; always a draft) |
| GET / PUT / DELETE | `/roadmaps/{id}` | Full roadmap tree with progress and plan summary; settings |
| POST | `/roadmaps/{id}/actions/{activate\|pause\|resume\|complete\|archive\|reopen}` | Lifecycle (activate = approve the draft) |
| GET | `/roadmaps/{id}/plan?days=14` | Estimated daily / weekly / monthly plan and milestones |
| POST | `/roadmaps/{id}/reorder`, `/roadmaps/{id}/phases`, `/roadmap-phases/{id}/modules`, `/roadmap-modules/{id}/tasks` | Structure editing |
| POST / PUT | `/roadmap-tasks/{id}/status`, `/notes`, `/prerequisites` | Complete, skip, defer, notes, dependencies |
| GET | `/learning/today`, `/learning/dashboard` | Today's plan (time already logged today counts against it), streak, learning widgets |
| GET | `/lessons`, `/lessons/{slug}` | Built-in Study Notes in roadmap order, and one lesson as Markdown |
| POST | `/lessons/{slug}/explain` | Optional AI explanation of part of a lesson (needs consent; nothing saved) |
| GET / POST / DELETE | `/study-sessions` | Recorded study time |
| GET / POST / PUT / PATCH / DELETE | `/resources`, `/resources/{id}`, `/resources/{id}/check-link` | Learning Hub library |
| GET / POST | `/resources/catalog`, `/resources/catalog/{key}` | Curated, link-checked official resources |
| GET | `/skill-gaps?goal_id=` | Explainable gap analysis |
| GET | `/portfolio/summary` | Project and certification counts (by status, featured, valid / expiring / expired, verified) |
| GET / POST | `/projects` | List (search `q`, `status`, `category`, `featured`, `skill_id`, `sort`, `limit`, `offset`) and create projects |
| GET / PUT / DELETE | `/projects/{id}` | Read, replace, delete one of your projects |
| GET / POST | `/certifications` | List (search `q`, `status=active\|expiring_soon\|expired\|no_expiry`, `verified`, `skill_id`, `sort`, paging) and create |
| GET / PUT / DELETE | `/certifications/{id}` | Read, replace, delete one of your certifications |
| PUT | `/certifications/{id}/verification` | Record that **you** verified (or un-verified) a credential. Nothing is auto-verified |
| GET | `/interview/questions` | Question bank: search `q`, `category`, `topic`, `difficulty`, `question_type`, `has_choices`, `bookmarked`, `attempted`, `sort`, paging |
| GET | `/interview/questions/{id}` | Expected answer, explanation, example, follow-ups, reference (with checked date). Never the quiz option key |
| PUT / DELETE | `/interview/questions/{id}/bookmark` | Mark a question for later practice |
| GET | `/interview/topics` | Categories and topics with question counts |
| POST / GET | `/interview/sessions` | Start flashcards, a quiz, a timed assessment or a mock interview; list your sessions |
| GET | `/interview/sessions/{id}` | A session; answers only after it's finished (or per question after reveal for flashcards/mock) |
| POST | `/interview/sessions/{id}/answers` | Save answers (repeatable; rejected after a deadline) |
| POST | `/interview/sessions/{id}/questions/{question_id}/reveal` | Reveal one expected answer (flashcards and mock interviews only) |
| POST | `/interview/sessions/{id}/questions/{question_id}/ai-feedback` | Optional AI coaching on a written mock answer, after the reveal (needs consent; nothing saved) |
| POST | `/interview/sessions/{id}/submit` | Finish; the server scores it (idempotent) |
| POST | `/interview/sessions/{id}/abandon` | Stop without scoring |
| GET | `/interview/attempts` | Practice history per question |
| GET | `/interview/analytics` | Dashboard totals, weak-topic analysis, suggestions, active sessions |
| GET | `/jobs` | Job inventory with scores: `q`, `status`, `source`, `recommendation`, `min_score`, `remote`, `include_closed`, `sort=score\|newest\|company`, paging |
| POST | `/jobs/import` | Import from pasted text, or from a public career page URL (portal pages that need a login are refused; robots.txt respected) |
| GET / DELETE | `/jobs/{id}` | Job detail with skills, match breakdown and reasons; delete |
| PUT | `/jobs/{id}/status` | Save, put on hold, or return to the inventory |
| POST | `/jobs/rescore` | Recalculate all matches after profile changes |
| GET | `/integrations/gmail` | Gmail connection state and sync history (never tokens) |
| POST | `/integrations/gmail/connect` · `/disconnect` | Read-only Google sign-in (PKCE), disconnect + revoke |
| POST | `/integrations/gmail/sync` | Start scanning recent alert emails; returns `202` and runs in the background |
| GET | `/integrations/gmail/syncs/{id}` | Progress and result of one sync (the UI polls this) |
| GET / POST | `/resumes` | List; generate from your profile (optionally tailored to a job) |
| GET / PUT / DELETE | `/resumes/{id}` | Read with keyword check; edit (only profile skills at practical level or better); delete |
| GET | `/resumes/{id}/download?format=pdf\|docx` | Download (ownership-checked; no file paths exposed) |
| POST | `/resumes/{id}/ai-summary` | Optional AI wording suggestion; needs `consent_to_send: true`; nothing is saved |
| GET | `/applications/approvals` · `/applications/board` | Approval Center queue; tracker columns |
| POST | `/applications` | Prepare an application for your approval (nothing is sent) |
| GET | `/applications/{id}` | Application with timeline |
| POST | `/applications/{id}/approve` · `/send-back` · `/applied` | Approve (checklist required), send back, record that **you** applied |
| PUT | `/applications/{id}/status` · `/resume` | Interview / offer / rejected / on hold / withdrawn; change the attached resume |
| POST | `/applications/{id}/events` | Note, interview scheduled, follow-up reminder |
| GET | `/analytics?from=&to=` | Learning and job-search activity for a date range (default last 30 days, max 366) |
| POST / DELETE | `/dev/sample-data` | Development only: load or clear labelled sample data |

## Optional credentials

Everything works without these. Add them to `.env` and restart the backend.

| Feature | What | Where |
|---|---|---|
| Gmail job alerts | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (OAuth "Web application" client, Gmail API enabled, redirect URI `http://localhost:8000/api/v1/integrations/gmail/callback`, your account added as a test user) | Google Cloud Console |
| Gmail job alerts | `TOKEN_ENCRYPTION_KEY` (encrypts stored tokens) | `python scripts/generate_secrets.py` |
| AI suggestions, lesson explanations, interview feedback | `LLM_PROVIDER` (`anthropic` or `openai`), `LLM_API_KEY`, optional `LLM_MODEL` | Your AI provider |
| Encrypted backups | `BACKUP_PASSPHRASE` (12+ characters), or run `./scripts/backup.sh --encrypt` | You choose it |

## Principles

- **Never auto-submits.** Approval means "I want to proceed". You submit on the portal and click *Mark as Applied*.
- **Never misrepresents you.** Resumes only use what's in your profile. Skills are tagged verified / practical exposure / learning, and finishing a roadmap or course never promotes them. You update your level yourself when you have evidence.
- **Estimates are labelled.** Plans and completion dates are estimates from your own inputs; study time is what you actually logged.
- **No invented links or prices.** Curated resources were opened and checked; "free" is only shown when someone verified it.
- **Never pretends.** No fake integration states, no hardcoded stats, sample data always labelled.
- **Respects sites.** Gmail alerts, official APIs and public pages only. No login, CAPTCHA or access-control bypassing.
- **AI is optional and supervised.** Off by default. When on, it only rewords your own profile facts, explains lessons or coaches a practice answer, after you confirm sending each time, and saves nothing by itself.

See [`docs/security-review.md`](docs/security-review.md) for the full security review.

## License

[MIT](LICENSE) © 2026 Ashish Kumar
