# CareerPilot — Architecture

CareerPilot is a **local-first, single-user** career platform. It extends the original JobPilot AI codebase: career goals, skill-gap analysis, learning roadmaps, a learning resource hub and study tracking sit alongside the **JobPilot AI** job-search module (job discovery, explainable matching, tailored resumes, application tracking). **It never submits applications, sends email, or changes your skill levels on your behalf.** Every external action needs your explicit approval and is done by you.

The repository, Python package and cookie names stay `jobpilot*` so existing installs and sessions keep working; only the product name changed.

## 1. System overview

```mermaid
flowchart LR
  subgraph Browser
    UI[React + Vite SPA]
  end
  subgraph Backend[FastAPI modular monolith]
    API[/REST /api/v1/]
    AUTH[Auth & sessions]
    PROF[Profile & skills]
    DASH[Dashboard analytics]
    INT[Integration adapters]
    JOBS[Job collection & dedup]
    MATCH[Matching engine]
    RES[Resume generation]
    APP[Application tracking]
  end
  DB[(PostgreSQL)]
  FS[(storage/ — private files)]
  GMAIL[Gmail API<br/>read-only OAuth]
  LLM[Optional AI API<br/>off by default]
  WEB[Public job pages]

  UI -- same-origin /api via Vite proxy --> API
  API --> AUTH & PROF & DASH & JOBS & MATCH & RES & APP
  AUTH & PROF & DASH & JOBS & MATCH & RES & APP --> DB
  RES --> FS
  INT --> GMAIL
  INT -- SSRF-checked --> WEB
  RES -. suggestions only, with consent .-> LLM
  INT --> JOBS
```

All boxes are built (Steps 1–9). Gmail sync is started by you (Sync Gmail) and then runs as a background task in the API process while the UI polls its progress; there is no scheduler. Matching is deterministic and the AI box is optional.

## 2. Key decisions

| Decision | Choice | Why |
|---|---|---|
| Architecture | Modular monolith (one FastAPI app, one DB) | One user, one machine. Clear module boundaries without microservice overhead. |
| Sessions | Server-side sessions, random token in an `HttpOnly; SameSite=Lax` cookie; only SHA-256 hashes stored | Revocable, no JWT secrets to leak, nothing sensitive in JS. |
| CSRF | Double-submit token bound to the session (hash stored), required on every unsafe method | Cookie auth needs CSRF defence; binding to the session stops token reuse. |
| Passwords | `hashlib.scrypt` (N=2¹⁵, r=8, p=1) with per-hash salt | Memory-hard, standard library, no native build dependencies. |
| OAuth tokens | Fernet encryption at rest (`TOKEN_ENCRYPTION_KEY`) | A DB dump alone can't be used to read your Gmail. |
| Registration | Open only until the first (owner) account exists | Personal app; stops strangers creating accounts if the port is ever exposed. |
| Frontend ↔ API | Vite dev proxy on `/api` (same origin) | First-party cookies, no CORS credential headaches. |
| Enum-like columns | `VARCHAR` + `CHECK` constraints | Adding a status later is a one-line migration (no `ALTER TYPE`). |
| Migrations | Plain SQL files run by Alembic (`0001`, `0002`, …), additive, each with a tested downgrade | Reviewable DDL, verifiable on PostgreSQL directly. Tests check that models and schema agree. |
| Scheduling | None: Gmail sync and link checks run when you ask (sync finishes in a background task so the request returns at once) | Nothing runs unattended; add a scheduler only if a real need appears. |
| Sample data | `is_sample` flag on jobs/resumes/applications/profiles, dev-only endpoints | Sample data is always labelled and removable in one action. |

## 3. Backend layout

```
backend/app/
  api/            HTTP layer: routers (api/v1/endpoints), dependencies (auth, CSRF, DB session)
  core/           config, security primitives, logging, errors, rate limiting, SSRF guard (with IP pinning), text utils
  database/       SQLAlchemy Base, engine/session, models/ (one module per domain)
  schemas/        Pydantic request/response models (requests reject unknown fields)
  repositories/   Data access (queries only, no business rules)
  services/       Business logic (auth, profile, dashboard, audit, search, sample data)
  integrations/   Gmail and AI clients (stdlib HTTP) + honest status registry
  workers/        Scheduled jobs (Phase 7)
  templates/      Resume templates (Phase 5)
```

Request flow: `router → dependency (session + CSRF) → service → repository → SQLAlchemy`. Write endpoints commit explicitly before responding, so a client never sees "success" for an uncommitted change.

### Error envelope

Every error response has the same shape, which the frontend parses into `ApiError`:

```json
{ "error": { "code": "validation_error", "message": "Some fields are invalid.", "details": [{ "field": "email", "message": "..." }] }, "request_id": "9f1c…" }
```

Unhandled exceptions are logged with a request id and returned as a generic 500, so stack traces and connection strings never leak.

## 4. Data model

20 tables in 0001 (plus 10 in 0002, see §7, 2 link tables in 0003, see §8, and 4 interview tables in 0004, see §9), all with UUID primary keys, `created_at`/`updated_at` timestamps (kept current by a trigger), foreign keys with explicit `ON DELETE` behaviour, and CHECK constraints for every enumerated value.

```mermaid
erDiagram
  users ||--o{ sessions : has
  users ||--|| user_profiles : owns
  user_profiles ||--o{ education : has
  user_profiles ||--o{ experience : has
  user_profiles ||--o{ projects : has
  user_profiles ||--o{ certifications : has
  user_profiles ||--o{ achievements : has
  user_profiles ||--o{ profile_skills : has
  skills ||--o{ profile_skills : "referenced by"
  users ||--o{ email_accounts : connects
  email_accounts ||--o{ email_sync_history : logs
  job_sources ||--o{ jobs : "source of"
  users ||--o{ jobs : discovers
  jobs ||--o{ job_skills : requires
  skills ||--o{ job_skills : "normalised to"
  jobs ||--o{ job_matches : "scored in"
  user_profiles ||--o{ job_matches : "scored against"
  users ||--o{ resumes : generates
  jobs ||--o{ resumes : "tailored for"
  users ||--o{ applications : tracks
  jobs ||--|| applications : "one per job"
  applications ||--o{ application_events : timeline
  users ||--o{ audit_logs : "actions by"
```

Honesty is enforced in the schema, not just the UI:

- `profile_skills.proficiency ∈ {verified, practical_exposure, learning}`. Skills you don't have are simply absent.
- `applications`: status `applied`/`interview`/`offer_received` **requires** `applied_at`, which is only set when you click "Mark as Applied".
- Duplicate jobs are blocked by partial unique indexes on `(user, source, external_id)` and `(user, canonical_url)`. The description fingerprint is indexed for an application-level third check.
- `job_matches` scores are constrained to 0–100. Weights are stored with every score so you can always see how a number was produced.

## 5. Security

| Control | Where |
|---|---|
| Password hashing (scrypt), password policy | `core/security.py`, `schemas/auth.py` |
| Server-side sessions, revocation, sliding activity | `services/auth.py`, `sessions` table |
| CSRF on unsafe methods | `api/deps.py::get_current` |
| Login rate limiting (per IP, sliding window, stored in PostgreSQL so it survives restarts) + `Retry-After` | `core/rate_limit.py` |
| Constant-ish timing for unknown emails | `security.dummy_verify` |
| Input validation, unknown fields rejected, URL schemes restricted | `schemas/*` |
| Ownership checks on every row (queries scoped by profile/user) | `repositories/*` (tested: another user gets 404) |
| Encrypted OAuth tokens | `TokenCipher`, `email_accounts.encrypted_*` |
| SSRF guard: http(s) only, default ports, no credentials, every resolved IP must be public, re-checked on each redirect | `core/url_safety.py`, `core/page_import.py` |
| Gmail OAuth: PKCE, hashed single-use state bound to the user, readonly scope only, revoke on disconnect | `services/gmail.py` |
| Per-user limits on import, Gmail sync and AI requests | `endpoints/jobpilot.py` |
| Resume files confined to `STORAGE_DIR`, ownership-checked downloads, no paths in responses | `services/resumes.py` |
| Audit log of auth and profile changes (failed logins included) | `services/audit.py` |
| Security headers, `Cache-Control: no-store` on API | `main.py` middleware |
| Secrets only from environment; production refuses to start with dev secrets | `core/config.py` |
| Never act on instructions inside emails or job descriptions | Email and job text are parsed deterministically (no LLM). The optional AI only receives resume facts plus job text inside `<job>` tags, returns plain suggestion text, and nothing is saved or triggered by its output. |

The full Step 9 review, with tests per control and known limitations, is in [`security-review.md`](security-review.md).

## 6. Matching engine (Step 7)

Fully deterministic: no LLM is involved in extraction or scoring (`core/jd_analysis.py`, `core/matching.py`, model name `deterministic-v1`).

```
overall = 0.50·skills + 0.20·experience + 0.15·location + 0.15·eligibility
```

- **Extraction.** Skills come from a curated lexicon plus your skill catalogue (short or everyday words are skipped; ambiguous terms like "Go" or "REST" must be written the technology's way). Section headings decide mandatory vs preferred; "nice to have" and "about us" style sections never make a skill mandatory. Experience ranges, work mode, salary text and degree requirements are read with patterns.
- **Skills score.** Mandatory skills weigh 2, preferred 1. Profile level credit: `verified` 1.0, `practical_exposure` 0.6, `learning` 0.25. No skills found → neutral 50.
- **Experience.** Years are computed from your experience entries (overlaps merged, internships count half) against the posting's minimum.
- **Hard gaps** cap the score at 69, below the review threshold: a required degree you don't have, under half of the mandatory skills covered, or 3+ years short.
- **Bands:** 85+ strong, 70–84 worth reviewing, 50–69 possible, <50 low priority. These are prioritisation aids, not predictions. Every match stores its reasons, which the job page shows.
- Jobs from alert emails only have a title, so their score says "title only" until you import the description.

## 6a. JobPilot flow (Step 7)

```
Gmail alerts (readonly) ─┐                       ┌─ Resume Studio (profile-only content, DOCX/PDF, keyword check)
Paste text / career URL ─┼─ ingest ─ dedup ─ analyse ─ score ─┤
                          (source+external id,  │              └─ Approval Center ─ you apply yourself ─ Mark applied ─ Tracker
                           canonical URL,        └─ job_skills, job_matches
                           text fingerprint)
```

- **Dedup order:** (source, external id) → canonical URL (tracking parameters stripped, LinkedIn/Indeed reduced to the job id) → SHA-256 fingerprint of normalised description + company + title. A duplicate that brings a description the stored job lacks enriches it.
- **Statuses** (`0005` adds `saved`, `withdrawn`): discovered/recommended → saved → resume_ready → awaiting_approval (approved_at set by you) → applied → interview → offer_received; rejected / on_hold / withdrawn close it. The job's status mirrors its application.
- **Applied outside CareerPilot** can be recorded without the approval step; the timeline says so.
- **Optional AI** (`integrations/llm.py`): Anthropic or OpenAI over HTTPS with the standard library, only for resume-summary suggestions.

## 6b. Analytics (Step 8)

`GET /analytics?from=&to=` (default last 30 days, max 366) counts recorded rows only: study sessions, completed tasks, finished practice sessions, completed projects, jobs discovered, applications prepared, applied dates, and status changes to interview / offer / rejected. Days are bucketed in `APP_TIMEZONE`. The page uses single-series charts with a table view for each daily chart.

## 7. CareerPilot learning modules (Steps 3–4)

```mermaid
erDiagram
  users ||--o{ career_goals : sets
  career_goals ||--o{ career_goal_skills : requires
  skills ||--o{ career_goal_skills : "shared catalogue"
  users ||--o{ learning_paths : plans
  career_goals ||--o{ learning_paths : "optional link"
  learning_paths ||--o{ learning_phases : has
  learning_phases ||--o{ learning_modules : has
  learning_modules ||--o{ learning_tasks : has
  learning_tasks ||--o{ learning_task_prerequisites : "depends on"
  learning_tasks ||--o{ learning_task_resources : uses
  learning_resources ||--o{ learning_task_resources : "linked from"
  users ||--o{ learning_resources : saves
  users ||--o{ study_sessions : records
  learning_tasks ||--o{ study_sessions : "time on"
```

| Module | Backend | Pure engine (unit-tested) |
|---|---|---|
| Career goals | `services/careers.py`, `/career-goals` | `core/gaps.py` (coverage) |
| Roadmaps | `services/roadmaps.py`, `/roadmaps`, `/roadmap-*` | `core/planning.py`: list scheduling with prerequisites, deferral, study days, weekly hours; cycle detection; progress |
| Study time | `services/study.py`, `/study-sessions` | — |
| Learning Hub | `services/resources.py`, `/resources` | `core/link_check.py`: SSRF-safe HEAD/GET with re-validated redirects |
| Skill gaps | `services/gap_analysis.py`, `/skill-gaps` | `core/gaps.py`: level gap × importance, goal priority, job demand, roadmap order. Every score comes with its reasons |
| Templates & catalogue | `content/goals.py`, `content/roadmaps.py`, `content/resources.py` | `tests/unit/test_content.py` validates references, types and acyclic dependencies |
| Export | `services/export.py`, `/export` | — |

**Rules that are enforced in code, not just in the UI:**
- `profile_skills` is read-only to every learning module. Gap "current level" comes only from the profile; completing tasks or resources never promotes a skill (tested).
- Template and gap-generated roadmaps start as `draft`. A CHECK constraint requires `activated_at` for any non-draft roadmap, and progress can't be tracked on a draft.
- One scale everywhere: `none < learning < practical_exposure < verified`. Goal targets use the same values.
- Schedules are computed on request from estimates (labelled as estimates); `study_sessions` hold only recorded activity, can't be logged in the future, and are capped at 24 h.
- Resource `cost` is `free/free_tier/paid/unknown`. The "verified free" filter requires `cost_verified_at`. Curated entries record the date their links and prices were checked.
- Learning recommendations never touch `job_matches`. The JobPilot match score stays the deterministic formula in §6.

## 8. Projects & certifications (Step 5)

Migration `0003_projects_certifications` extends the existing `projects` and `certifications` tables, so the profile and the new page share one set of rows, and resumes keep using the same data.

```mermaid
erDiagram
  user_profiles ||--o{ projects : has
  user_profiles ||--o{ certifications : has
  projects ||--o{ project_skills : demonstrates
  certifications ||--o{ certification_skills : covers
  skills ||--o{ project_skills : "shared catalogue"
  skills ||--o{ certification_skills : "shared catalogue"
```

| Layer | Files |
|---|---|
| Schema | `0003_projects_certifications.{up,down}.sql`: project `status`, `category`, `problem_statement`, `solution`, `is_featured`, `outcomes`, `demo_url`, `documentation_url`; certification `is_verified`, `verified_at`, `verification_note`; `project_skills`, `certification_skills` |
| Backend | `schemas/portfolio.py` (strict input, `extra="forbid"`), `repositories/portfolio.py` (every query joins `user_profiles` on the signed-in user), `services/portfolio.py`, `endpoints/portfolio.py` |
| Frontend | `pages/portfolio/PortfolioPage.tsx`, `PortfolioDialogs.tsx`, `hooks/portfolio.ts`, `services/portfolio{Api,Types}.ts`, `lib/portfolio.ts` |

**Rules enforced in code:**
- Ownership: a project or certification is only found through `user_profiles.user_id = current user`. Another user's ID returns 404, the same as a missing one.
- Column mapping is explicit (no `**payload` into models). `repository_url` → `url`, `completion_date` → `end_date`, `achievements` → `highlights`.
- URLs must be `http`/`https` (Pydantic + CHECK constraints on the new columns; the frontend also refuses to render other schemes as links).
- Dates: completion ≥ start; planning projects have no completion date (also a CHECK); no future completion or issue dates; expiry ≥ issue. "Today" uses `APP_TIMEZONE`.
- Verification is a user record: `is_verified` defaults to false, a credential URL doesn't change it, and a CHECK keeps `verified_at` in step with `is_verified`. Verify/unverify are audited.
- Skills are linked through `SkillRepository.get_or_create`, so no duplicate catalogue entries. Linking never changes `profile_skills` or match scores.
- Expiry status (`active`, `expiring_soon` within 90 days, `expired`, `no_expiry`) is computed on read, not stored.

## 9. Interview preparation (Step 6)

Migration `0004_interview_prep` adds four tables. The question catalogue is shared and curated; everything else belongs to one user.

```mermaid
erDiagram
  skills ||--o{ interview_questions : "linked skill"
  users ||--o{ interview_sessions : practises
  interview_sessions ||--o{ interview_attempts : "one per question"
  interview_questions ||--o{ interview_attempts : "asked in (RESTRICT)"
  users ||--o{ interview_bookmarks : marks
  interview_questions ||--o{ interview_bookmarks : "marked"
```

| Layer | Files |
|---|---|
| Content | `content/interview_questions.py`: 105 curated questions with stable keys, synced into `interview_questions` on first use (cheap version check, upsert by key, deactivate removed entries) |
| Pure rules | `core/interview.py`: catalogue validation, per-attempt option shuffling, scoring, deadline/grace, weak-topic classification (unit-tested) |
| Backend | `schemas/interview.py`, `repositories/interview.py`, `services/interview.py`, `endpoints/interview.py` |
| Frontend | `pages/interview/*` (dashboard, bank, setup, session runner, history, weak topics), `hooks/interview.ts`, `services/interview{Api,Types}.ts`, `lib/interview.ts` |

**Session lifecycle**

```mermaid
stateDiagram-v2
  [*] --> in_progress: POST /sessions (questions picked at random, options shuffled, deadline set for assessments)
  in_progress --> in_progress: /answers, /reveal (flashcards & mock only)
  in_progress --> submitted: /submit → server scores
  in_progress --> expired: deadline + 3 s passed (checked on next read/answer/submit/list)
  in_progress --> abandoned: /abandon (not scored)
  submitted --> [*]
  expired --> [*]
  abandoned --> [*]
```

**Rules enforced in code:**
- Answer keys never leave the server for a running quiz or assessment (`serialize_session` only adds them once finished); the bank detail and the export never include the option key.
- `selected_choice` is stored as the original option index, mapped from the displayed position through the attempt's `choice_order`, so option position carries no information.
- Scores are computed only in `_finalize`; requests can't carry scores (`StrictInput`).
- Deadlines are server timestamps; a CHECK keeps `deadline_at = started_at + time_limit_seconds`. Late answers get 409 and the session is finalised as expired with the answers saved in time.
- Mock answers lock on reveal; self-ratings need a reveal first.
- Weak topics need 5 graded answers per topic before any label; suggestions come only from the topic's linked skill. Nothing writes to `profile_skills`, goals, tasks or `job_matches`.
- No external calls: there is no LLM integration yet, so mock interviews are manual.

## 10. Steps

See [`DEVELOPMENT_STATUS.md`](DEVELOPMENT_STATUS.md) for the live status. In summary:

| Step | Scope |
|---|---|
| JobPilot Phase 1 | Monorepo, FastAPI, PostgreSQL + Alembic, auth, profile, dashboard shell, health |
| 1–2 | Audit, CareerPilot navigation and design system |
| 3–4 | Career goals, roadmaps, study time, Learning Hub, gap analysis, learning dashboard, export |
| 5 | Projects & certifications (built) |
| 6 | Interview preparation and assessments (built) |
| 7 | JobPilot: Gmail OAuth/sync, parsers, imports, dedup, JD analysis, matching, Resume Studio, Approval Center, tracker (new statuses) (built; Gmail sync is manual by design, so no scheduler) |
| 8 | Analytics (built) |
| 9 | Security review, backup/restore scripts, docs (built) |
