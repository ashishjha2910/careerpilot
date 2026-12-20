# CareerPilot — Development Status

> Single source of truth for where the build stands. Update it at the end of every step.
> Last updated: 2026-12-11 (Steps 1–6 verified on the owner's machine; Steps 7–9 built, waiting for the owner's verification run)

## How to read this file

- **Verified here** = executed in the build sandbox (real PostgreSQL 16, Pydantic, pure-Python logic, esbuild bundling).
- **Needs a run on your machine** = written and statically checked, but the sandbox has no internet, so FastAPI, SQLAlchemy, psycopg and npm packages can't be installed here. These run for the first time on your machine.
- A feature is only marked **Done** once its tests have actually passed somewhere. Until then it's **Built, unverified**.

---

## 1. Implementation inventory (audit of JobPilot Phase 1, 2026-11-29)

### What works (built in Phase 1)

| Area | What exists | Verification |
|---|---|---|
| Monorepo | `backend/` FastAPI, `frontend/` React 19 + Vite + TS + Tailwind v4 + shadcn-style components, `docker-compose.yml`, `scripts/` | Structure only |
| Database | 20 tables, migration `0001` (plain SQL run by Alembic), UUID PKs, CHECK constraints, `updated_at` triggers, partial unique indexes for job dedup | **Verified here**: up/down/up on PostgreSQL 16, constraints and triggers checked |
| Auth | Owner-only registration, scrypt hashing, server-side sessions (hashed tokens), HttpOnly cookie, session-bound CSRF, login rate limit, audit log | Unit tests verified here; integration tests need a run on your machine |
| Profile | Core fields, preferences (JSONB), education, experience (incl. internships), projects, certifications, achievements, skills with `verified / practical_exposure / learning` | Schemas verified here; API needs a run on your machine |
| Skills catalogue | Shared `skills` table (normalized name + aliases) used by `profile_skills` and `job_skills` | Schema verified |
| Dashboard | `/dashboard/summary`: 7 stats + 4 series, all from DB queries | GROUP BY placeholder bug found and fixed; SQL forms verified on PostgreSQL |
| Integrations | Honest status registry (Gmail `not_configured` until credentials exist) | Needs a run |
| Security utils | SSRF URL validator, Fernet token cipher, rate limiter, JSON logging with redaction, error envelope, security headers | Unit tests verified here |
| Frontend | App shell (sidebar, mobile sheet, Ctrl+K search, activity feed, theme), Login, Overview, Profile editor, Integrations, Settings (sample data), honest "planned" pages | Bundles cleanly; vitest + `tsc` need a run on your machine |
| Tests | 45 backend unit tests (pass), 34 integration tests (not yet run), 3 frontend test files (not yet run) | — |

### Partially implemented

| Item | State |
|---|---|
| `jobs`, `job_skills`, `job_matches`, `resumes`, `applications`, `application_events`, `email_accounts`, `email_sync_history` | Tables and models exist. Only the dashboard and sample-data loader read or write them. No CRUD APIs or UI yet. |
| `core/url_safety.py` | SSRF validator exists and is tested. Not yet wired to any fetcher. |
| `requirements.txt` | Lists python-docx and ReportLab, but no code uses them yet. |
| Master resume upload | `user_profiles.master_resume_path` column exists; no upload endpoint. |

### Not implemented

Gmail OAuth + sync, alert parsers, job inventory UI, manual URL import, JD analysis, matching engine, Resume Studio, Approval Center, application tracker UI, APScheduler, notifications beyond the audit feed, export/backup.

### Technical limitations (current)

- Build sandbox: no package installs, no Docker, so code is first exercised for real on the owner's machine (the stack has run there under Docker Compose since 2026-12-05; see the verification run in §4).
- In-process rate limiter: fine for a single process, not shared across workers.
- Single-user by design: registration closes after the owner account.
- No frontend lockfile yet (created on the first `npm install`).

### Existing database constraints new work must respect

- `applications.status` and `jobs.status` share one CHECK list: `discovered, analyzing, recommended, resume_ready, awaiting_approval, applied, interview, rejected, on_hold, offer_received`.
- `ck_applications_applied_has_timestamp`: `applied/interview/offer_received` require `applied_at`.
- `uq_applications_job_id`: one application per job.
- `profile_skills.proficiency ∈ {verified, practical_exposure, learning}`, unique per (profile, skill).
- `skills.normalized_name` unique and lowercase. **All modules must reference this one catalogue.**
- Partial unique indexes for job dedup: `(user, source, external_id)` and `(user, canonical_url)`.
- Cookie names `jobpilot_session` / `jobpilot_csrf` stay as they are, so the CareerPilot rename doesn't sign you out.

### Integration points

| Point | Used by |
|---|---|
| `skills` catalogue | Career goal requirements, roadmap modules/tasks, resources, study sessions, gap engine, JD extraction |
| `profile_skills` | Gap engine "current level" (read-only; nothing auto-promotes) |
| `job_skills` | Gap engine "market demand" (counts across your collected jobs) |
| `audit_logs` + `ACTION_TITLES` | Activity feed for every new write |
| `/search` | Extend with goals, roadmap tasks, resources |
| `DashboardService` | Extend with learning widgets |

---

## 2. Decisions for CareerPilot

| # | Decision | Reason |
|---|---|---|
| D1 | Keep repo/package names and cookie names; rename the **product** to CareerPilot in UI/API titles. "JobPilot AI" becomes the job-search module. | No broken sessions or paths |
| D2 | Hierarchy is **roadmap → phase → module → task**; "topic" is a field on tasks/modules, not a fifth table | Matches the brief's entity list without an extra level users must manage |
| D3 | No separate `learning_progress` table: progress lives on `learning_tasks` (status, completed_at, notes) plus `study_sessions` (time). No `resource_bookmarks` table: `bookmarked` is a column. | "Avoid duplicating information"; single user |
| D4 | One proficiency scale everywhere: `none < learning < practical_exposure < verified`. Goal requirements use the same scale. | Gap analysis can compare without inventing levels like "Intermediate" |
| D5 | Completing tasks, resources or assessments **never** changes `profile_skills`. The UI offers "update my proficiency" as a deliberate manual action. | Brief: no automatic promotion |
| D6 | Roadmaps from templates or AI start as **draft** and need explicit activation | "User must approve the generated plan" |
| D7 | Schedules (daily/weekly/monthly, completion date) are **computed**, not stored, from estimates, hours/week, study days and dependencies. Labelled "estimate". | Always consistent with the current plan |
| D8 | Resource `cost` is `free / free_tier / paid / unknown` plus `cost_verified_at`. The UI only says "Free" when a date is recorded, and user-added resources default to `unknown`. | "Never claim free without verifying" |
| D9 | Curated resources are a small catalogue of official documentation whose URLs were checked when written (see `app/content/resources.py`). Links are re-checkable from the app (SSRF-safe HEAD/GET). | "Do not invent resource URLs" |
| D10 | New migrations follow 0001: reviewable SQL run by Alembic, additive only, with a tested downgrade | Verifiable on real PostgreSQL in the sandbox |
| D11 | Application statuses (`Saved … Withdrawn`) will be introduced in **Step 7** with an explicit old-to-new status migration. They don't change in Steps 1–4. | Isolates the only non-additive change |

---

## 3. Phase plan and status

| Step | Scope | Status |
|---|---|---|
| 1 | Repository audit, implementation plan (this file) | **Done** |
| 2 | CareerPilot navigation, design system, dashboard learning widgets | **Tests, real `tsc` and production build pass** on the owner's machine (2026-12-05) |
| 3 | Career Goals (CRUD, primary goal, templates, comparison) + Learning Roadmap (templates, from-gaps, blank, draft→approve, phases/modules/tasks, prerequisites, reorder, skip/defer, notes, study time, estimated day/week/month plan) | **Tests pass** on the owner's machine (2026-12-05) |
| 4 | Learning Hub (library, filters, bookmarks, ratings, link check, curated catalogue) + skill gap analysis + data export | **Tests pass** on the owner's machine (2026-12-05) |
| 5 | Projects & Certifications: CRUD, status/category, tech stack, linked skills, outcomes, links, featured; certifications with expiry status and user-recorded verification; search, filters, pagination | **Tests pass** on the owner's machine (2026-12-05); browser walkthrough pending |
| 6 | Interview preparation: curated question bank (105 questions, 47 topics), flashcards, server-scored quizzes, server-timed assessments, mock interviews without AI, practice history, weak-topic analysis | **Tests pass** on the owner's machine (2026-12-05); browser walkthrough pending |
| 7 | JobPilot: Gmail OAuth/sync, parsers, manual import, dedup, JD analysis, matching, Resume Studio, Approval Center, application tracker (new statuses) | **Built, unverified**: unit tests, migration up/down and static checks pass here; integration and frontend tests need the owner's run |
| 8 | Analytics (learning + job, date filters) | **Built, unverified** (same as Step 7) |
| 9 | Security review, backup/restore, docs | **Built**: `docs/security-review.md`, `scripts/backup.sh` / `restore.sh` (pg_dump/pg_restore round trip verified here on PostgreSQL 16), README and architecture updated |

### Blocking dependency

Resolved for automated tests: on 2026-12-05 the full backend suite (234 tests) and the frontend suite (58 tests), real `tsc` and `vite build` passed on the owner's machine. Steps 7–9 now need one verification run on the owner's machine (`verify-steps-7-9.sh`) and a browser walkthrough.

---

## 4. Step log

### Completion pass, 2026-12-20

A full browser walkthrough (Playwright, fresh account, every page plus every detail page with realistic data, and the
flows in section 5 driven through the UI), followed by fixes for everything it and the known-limitations list turned up.

| Change | Why | Tests |
|---|---|---|
| Sign-in / sign-up now land on the dashboard | `AuthContext` called `queryClient.clear()`, which detached the `["auth","me"]` observer, so the login page stayed up until a reload | `AuthContext.test.tsx` (fails on the old code) |
| Sample-job detail pages load | Sample data stored matched/missing skills as strings; the API expects `{name, requirement, level}` | `test_sample_job_details_load` |
| Page import and link checks connect to the checked IP | Closes the DNS-rebinding window; TLS still verifies the hostname | `test_url_pinning.py` (incl. a local TLS server) |
| Rate limits in PostgreSQL (migration 0006) | Survive restarts, shared across workers, advisory-locked, in-memory fallback | `test_rate_limit_persistent.py`, `test_0006_*` |
| Gmail sync in the background | `POST /sync` returns 202; `GET /syncs/{id}` is polled; a crash marks the run failed | Gmail tests in `test_jobpilot.py`, `jobpilotApi.test.ts` |
| Encrypted backups; scripts executable | `--encrypt` / `BACKUP_PASSPHRASE`; the `.sh` files lacked the executable bit, so `./scripts/backup.sh` failed with "Permission denied" | `test_backup_scripts.py` (real scripts, fake docker) |
| Dependency audit job in CI | `pip-audit` + `npm audit`, on push and weekly | CI |
| Today's plan counts time already logged today | Logging an hour no longer leaves a full hour planned for today | `test_planning.py`, `test_todays_plan_shrinks_after_logging_time_today` |
| Repeated roadmap positions renumbered (migration 0007) | Repairs lists saved before the `_next_order` fix without moving anything | `test_0007_*` |
| Optional AI feedback on mock-interview answers | Was deferred in Step 6; consent-gated, after reveal, nothing saved | `test_ai_feedback_*`, `AiFeedback.test.tsx` |
| Warnings and a stray backup file removed | `httpx2`, Alembic `path_separator`; `api.test.ts.before-fix` | — |

Totals after this pass: 338 backend tests, 86 frontend tests, type check and production build clean, `ruff` clean,
`pip-audit` and `npm audit` clean.

### Steps 7–9, built 2026-12-05 → 2026-12-11

**Decisions**
- D12: Pipeline statuses were extended, not renamed: `0005` adds `saved` and `withdrawn` to the existing job/application statuses, so the dashboard and sample data keep working. Its downgrade maps them to `discovered` / `on_hold` (this supersedes D11's "old-to-new status migration").
- D13: Matching and JD extraction are deterministic (`deterministic-v1`). AI is optional, off by default, and only suggests resume-summary wording after per-request consent.
- D14: Gmail sync is manual (Sync Gmail button), so nothing runs unattended and APScheduler isn't used.
- D15: "Approve" records your decision only; CareerPilot never submits. Applications sent before using the app can be recorded as "applied outside CareerPilot", and the timeline says so.
- D16: Job pages on LinkedIn / Naukri / Indeed / Foundit need a login, so URL import refuses them; those jobs arrive via Gmail alerts or pasted text.

**Built**
- Backend:
  - Core logic: `core/jobtext.py`, `jd_analysis.py`, `matching.py`, `email_parsers.py`, `page_import.py`, `resume_builder.py`
  - API clients: `integrations/gmail.py`, `llm.py`
  - Services: `jobs.py`, `gmail.py`, `resumes.py`, `applications.py`, `analytics.py`
  - Endpoints: `jobpilot.py`, `analytics.py`
  - Migration `0005_jobpilot`
- Frontend:
  - Pages: Jobs (inventory, import dialog, Gmail sync), job detail (match breakdown, skills vs profile, next steps), Resume Studio, Approval Center, Tracker (board + timeline), Analytics (presets, custom range, table views)
  - Gmail panel on Integrations
  - The "planned" placeholders are removed
- Step 9: `docs/security-review.md`, `scripts/backup.sh`, `scripts/restore.sh`, `backups/` git-ignored, README and architecture updated.

**Verified here (cloud sandbox)**
- 171 backend unit tests pass, including 45 new ones: parsers, analysis, matching, page import with a mocked network, Gmail and AI clients with mocked HTTP, resume DOCX/PDF rendering, and schemas.
- Migration `0005`: upgrade → downgrade (identical schema) → re-upgrade on PostgreSQL 16; new statuses accepted, bogus rejected, expired OAuth state rejected.
- `ruff`, `pyright` clean.
- Frontend: `tsc` over app and tests with stand-in types, esbuild bundle OK, pure helper tests pass.
- pg_dump → pg_restore `--clean --single-transaction` round trip.

**Not run yet, needs the owner's machine**
- New integration tests: `test_jobpilot.py` (16), `test_analytics.py` (3), the updated `test_health.py` and `test_schema.py`.
- New frontend tests: `JobPilot.test.tsx`, `jobpilot.test.ts`, `analytics.test.ts` under real vitest.
- The real `npm run build`.
- A browser walkthrough of the new pages.
- Gmail against real Google: that needs your OAuth client, and its flow is covered only with a fake client in tests.

**Known limitations:** see `docs/security-review.md` (DNS-rebinding window on page import, in-memory rate limits, sync runs inside the request, unencrypted backups).

### Verification run on the owner's machine, 2026-12-05 (WSL Ubuntu + Docker Compose)

| Check | Result |
|---|---|
| Backend: `pytest -q` (unit + integration, all migrations to `0004_interview_prep`) | **234 passed** |
| Frontend: `npm test` (vitest, 8 files) | **58 passed** |
| Frontend: `npm run build` (`tsc -b` incl. test files + `vite build`) | **Pass** (warning only: main JS chunk 1.27 MB; route-level code splitting is a later optimisation) |
| Browser walkthrough of Steps 2–6 | Not yet done |

**Fixed during this run**
- `api/v1/endpoints/interview.py`: `category` and `topic` on `/interview/questions` and `/interview/attempts` shared one `Query(...)` object, so FastAPI read `topic` from the `category` parameter and the topic filter was silently ignored. Each parameter now has its own `Query`. Caught by `test_catalogue_syncs_and_bank_filters`.
- `pages/portfolio/PortfolioPage.test.tsx`: the edit test reused a fixture whose demo URL is deliberately `javascript:…`; the form correctly refused to save it. The edit test now uses a safe copy. (App behaviour was correct.)
- `services/api.test.ts` (Phase 1 test): `tsc -b` type-checks tests, and `err` was `unknown`; the awaited result is now cast to `ApiError`. The owner also made the fetch mock return a fresh `Response` per call (a body can only be read once).
- `services/roadmaps.py` (Step 3 bug): `_next_order` computed `(max(sort_order) or -1) + 1`, so once a position `0` existed (falsy in Python) every new phase, module or task got `0` again and display order fell back to random UUIDs. Now `0 if max is None else max + 1`. `test_custom_roadmap_editing_reorder_and_cycles` failed about 5 times in 6 because of it; it now also asserts positions 0, 1, 2 right after creation, so the bug can't pass by luck again. No other `or -1` patterns exist in the backend. **Existing custom roadmaps** may still hold repeated positions; one move up/down on an item renumbers that list.

**Intermittent failures:** the roadmap test's failures were the real bug above (first attributed to overlapping runs, which was wrong). One `test_auth::test_first_run_registration_then_closed` failure happened while an interrupted run may still have been active, and hasn't recurred since. Rule anyway: a test run stopped with Ctrl+C can keep running inside the container, and every test wipes the shared `jobpilot_test` database, so don't start a run while another is active.

**Final run (2026-12-05, after the roadmap fix):** roadmap test 10/10 in a row; full backend suite **234 passed**; frontend tests, `typecheck`, `build` and `scripts/smoke-test.sh` all pass; `alembic current` = `0004_interview_prep`.

**Known warnings (harmless, to clean up later):** Starlette recommends `httpx2` for its test client; Alembic suggests `path_separator = os` in `alembic.ini`.


### Step 6: Interview Preparation, built 2026-11-30

**Migration `0004_interview_prep`** (down_revision `0003_projects_certifications`; additive, reversible). Four new tables; no existing table is changed.

| Table | Purpose | Key rules |
|---|---|---|
| `interview_questions` | Shared curated catalogue, synced from `app/content/interview_questions.py` by `catalog_key` | Category/topic are free text (no migration per topic). Difficulty and type CHECKs. Options (JSONB, 2–6) and `correct_choice` must come together and be in range. `choice_prompt` only with options. Reference URL http(s) only; `reference_checked_on` only with a URL. `skill_id` → shared `skills` (SET NULL) |
| `interview_sessions` | One practice run (flashcards, quiz, assessment, mock interview), owned by a user (CASCADE) | `assessment` ⇔ time limit; `deadline_at = started_at + time_limit` (CHECK); mock type ⇔ mock interview; `in_progress` ⇔ no `finished_at`; only assessments can expire; a finished quiz/assessment always has a score; score ≤ total |
| `interview_attempts` | One row per question in a session | Unique (session, question) and (session, position); per-attempt shuffled `choice_order`; `selected_choice` stored as the original option index; `is_correct` written only by the server; answer ≤ 10,000 chars; question FK is RESTRICT, so history can't lose its question |
| `interview_bookmarks` | Questions marked for later | PK (user, question) |

**Catalogue.** 105 questions in five featured categories (Cloud & Infrastructure 26, Networking & CDN 26, Security 19, Software Engineering 23, Professional Skills 11) across 47 topics. 63 have multiple-choice options, and 67 cite a reference from the Learning Hub catalogue whose links were checked on 2026-11-29 (shown with that date). No other link is marked as checked. It is synced into the database lazily on the first interview request (one cheap version check per request). Entries removed from the file are deactivated, never deleted.

**Backend**: `core/interview.py` (pure rules: catalogue validation, option shuffling, scoring, deadlines, weak-topic classification), `schemas/interview.py`, `repositories/interview.py`, `services/interview.py`, `api/v1/endpoints/interview.py`; models in `database/models/interview.py`; wiring in `router.py`, `audit.py` (6 actions), `search.py` (question hits), `export.py` (sessions, attempts, bookmarks; question identities without the answer key), `core/constants.py`.

**API** (`/api/v1/interview`): `GET /questions`, `GET /questions/{id}`, `PUT|DELETE /questions/{id}/bookmark`, `GET /topics`, `POST|GET /sessions`, `GET /sessions/{id}`, `POST /sessions/{id}/answers`, `POST /sessions/{id}/questions/{qid}/reveal`, `POST /sessions/{id}/submit`, `POST /sessions/{id}/abandon`, `GET /attempts`, `GET /analytics`.

**Rules enforced by the server**
- *Ownership*: sessions, attempts and bookmarks are always read through the signed-in user; another user's id returns 404.
- *Answer secrecy*: a running quiz or assessment never includes the correct option, expected answer or explanation. Flashcards and mock interviews reveal one question at a time on request. The question bank shows the written answer but never the option key. The export leaves the key out too.
- *Option order*: options are shuffled per attempt (the catalogue has the correct option second in 60 of 63 questions, so position must not give it away).
- *Scoring*: correctness = stored selection vs. the catalogue key; unanswered = incorrect. Request bodies reject unknown fields, so a client can't send a score or `is_correct`.
- *Timer*: the server sets `deadline_at` when an assessment starts. Answers are accepted until the deadline + 3 s network grace. No background job: an overdue assessment is finalised as `expired` the next time it is opened, listed, answered or submitted, scoring only answers saved in time. Submit is idempotent. The browser countdown uses the server clock offset, and a refresh restores answers and the true remaining time.
- *Mock interviews*: write an answer (or explicitly skip), then reveal. The answer locks after reveal, and the self-rating is only possible after reveal.
- *Weak topics*: from submitted quiz/assessment answers only. Fewer than 5 graded answers in a topic → "not enough data". Below 60% → weak, below 75% → needs revision, 80%+ → strong, otherwise developing; a recent drop of 15+ points (last 10 answers) → needs revision. Flashcard and mock self-ratings are shown alongside, never mixed into accuracy. Suggestions are unfinished roadmap tasks and Learning Hub resources linked to the topic's skill.
- *Read-only towards the rest of the app*: nothing writes `profile_skills`, skill proficiency, goal requirements, task completion or match scores. The Skills Assessment "Assessment" column now shows quiz results for context only.
- *AI*: no LLM client exists yet (Step 7), so mock interviews are fully manual and no data leaves the machine.

**Frontend** (`/interview`): `pages/interview/InterviewHome.tsx` (layout with section tabs + dashboard), `QuestionBank.tsx` (bank with search/filters/sort/pagination + question detail), `PracticeSetup.tsx`, `SessionRunner.tsx` (flashcards, quiz, timed assessment with server-based countdown and auto-submit, mock interview, results), `Insights.tsx` (history + weak topics); `services/interviewTypes.ts`, `services/interviewApi.ts`, `hooks/interview.ts`, `lib/interview.ts`. Nav entry loses its Step 6 tag; search shows interview questions; Skills Assessment shows quiz results per skill.

**Tests**: unit `test_interview.py` (22: catalogue integrity, shuffling, scoring, deadlines, classification); integration `test_interview.py` (18 functions, one parametrized ×10); `test_schema.py` (0004 downgrade keeps everything else); `test_health.py` (revision 0004, new paths); frontend `lib/interview.test.ts` (7) and `pages/interview/Interview.test.tsx` (11).

#### Step 6 verification record (2026-11-30)

| Check | Result | Where |
|---|---|---|
| 0004 up on a populated 0003 DB; down restores the exact 0003 schema (pg_dump diff); re-up | Pass | Sandbox, PostgreSQL 16 |
| 37 constraint checks (keys, options/answer key, MC without options, reference rules, deadline = start + limit, timed/mock/kind rules, scored-when-finished, score ≤ total, duplicate question/position, RESTRICT, cascade, trigger) | Pass | Sandbox |
| Real catalogue loaded twice via upsert (105 rows, idempotent) | Pass | Sandbox |
| Hand-written equivalents of the service's main queries (bank list with stats/DISTINCT ON/EXISTS, needs-practice and unattempted pools, analytics, suggestions join, practice-day timezone cast, microsecond deadline) | Pass | Sandbox |
| Interview models vs. database columns and nullability | 0 mismatches | Sandbox |
| Backend unit tests | **126 passed** (22 new) | Sandbox |
| ruff; pyright over app, tests, migrations (112 files) | Clean / 0 errors | Sandbox |
| Frontend bundle; type check with React stand-ins incl. test files; a planted error is caught | Pass | Sandbox (tsc 7) |
| Frontend helper tests (interview, portfolio, learning, format) | **24 passed** | Sandbox (Node) |
| Backend integration tests (83 functions incl. 18 new) | **Not yet run** | Your machine |
| vitest (incl. `Interview.test.tsx`), real `tsc`, `vite build` | **Not yet run** | Your machine |
| Clicking through `/interview` in a browser | **Not yet done** | Your machine |

**Correction to earlier records:** the Step 5 and Steps 2–4 entries say "pyright clean". The pyright configuration used then had absolute `include` paths, which current pyright ignores, so those runs analysed no files. The configuration was fixed in Step 6 and pyright now analyses all 112 backend files with 0 errors (missing-package diagnostics suppressed, as before, because FastAPI and SQLAlchemy can't be installed here).

#### Step 6 known limitations

- **No AI feedback.** *Resolved 2026-12-20:* optional, consent-gated AI feedback on written mock answers is available after the reference is revealed.
- **Distractor quality.** In several multiple-choice questions the correct option is noticeably more detailed than the wrong ones. Shuffling hides position, not wording; the content should be reviewed and distractors tightened over time.
- **Catalogue size.** 105 questions is a solid start, not exhaustive. Some featured topics have only 1–2 questions (for example Azure, Edge delivery, Zero trust), so topic-level stats need repeat practice to reach the 5-answer threshold.
- **No custom questions** yet; the schema supports them later via a non-curated source.
- **Lazy expiry.** An abandoned tab's assessment stays "in progress" in the database until it is next opened or listed (then it is finalised correctly as expired). No background job, by design.
- **Concurrent first sync.** Two simultaneous first requests could race creating catalogue skills; one would get a 409 and succeed on retry. Single-user app, so this is unlikely.
- Weak-topic statuses on the Skills Assessment page use overall accuracy only (the recent-drop rule is applied on the Weak topics page).


### Step 5: Projects & Certifications, built 2026-11-29

**Migration `0003_projects_certifications`** (down_revision `0002_careerpilot_learning`; additive, reversible)
- `projects` + `problem_statement`, `solution`, `category` (default `other` for existing rows), `status` (`planning / in_progress / completed / archived`), `is_featured`, `outcomes TEXT[]`, `demo_url`, `documentation_url`. Existing columns are reused: `url` = repository URL, `end_date` = completion date, `highlights` = key achievements.
- Backfill: existing projects with an end date → `completed`, otherwise `in_progress` (run with the `updated_at` trigger disabled so timestamps don't change).
- `certifications` + `is_verified` (default false), `verified_at`, `verification_note`; CHECK `is_verified = (verified_at IS NOT NULL)`.
- New link tables `project_skills`, `certification_skills` (cascade from the owner, `RESTRICT` on `skills`).
- CHECKs: status, category, planning ⇒ no completion date, http/https on new URL columns. URL-scheme checks on the **legacy** `projects.url` and `certifications.credential_url` are added `NOT VALID` (enforced for new writes, old rows not rescanned).

**Backend**: `schemas/portfolio.py`, `repositories/portfolio.py`, `services/portfolio.py`, `api/v1/endpoints/portfolio.py`; models in `database/models/profile.py`; wiring in `router.py`, `audit.py` (8 action titles), `search.py` (project/certification hits), `export.py` (link tables), `core/constants.py`. `services/profile.py`: projects added on the profile get a status from their end date (regression fix for the new planning CHECK).

**Frontend**: `pages/portfolio/PortfolioPage.tsx` (tabs synced to `?tab=`, summary counts, search/filters/sort, pagination, cards, verify toggle with confirmation, `?new=project`/`?project=` deep links), `PortfolioDialogs.tsx` (add/edit forms), `hooks/portfolio.ts`, `services/portfolioApi.ts`, `services/portfolioTypes.ts`, `lib/portfolio.ts`. `/projects` route replaces the planned page; nav "Projects & Certs" loses its Step 5 tag; search icons; "Add project" quick action; profile tabs link to the new page.

**Tests**: unit `test_portfolio_schemas.py` (25); integration `test_portfolio.py` (13 functions, several parametrized); `test_health.py` / `test_schema.py` updated (revision 0003, downgrade keeps projects); frontend `lib/portfolio.test.ts` (9) and `pages/portfolio/PortfolioPage.test.tsx` (13).

#### Step 5 verification record

| Check | Result | Where |
|---|---|---|
| 0003 up on a populated 0002 DB; backfill correct; `updated_at` untouched | Pass | Sandbox, PostgreSQL 16 |
| 0003 down restores the **exact** 0002 schema (pg_dump diff), rows kept, re-up works | Pass | Sandbox |
| New constraints: bad status/category, planning + completion date, `javascript:`/`file:` URLs, verified without `verified_at`, duplicate skill link, FK restrict, cascade | Pass | Sandbox |
| Summary, expiry-status and tech-search SQL | Pass | Sandbox |
| Model columns match the DB for 16 tables | Pass | Sandbox |
| Backend unit tests | **104 passed** | Sandbox |
| ruff check, pyright | Clean | Sandbox |
| Frontend bundles; cross-file type check with React stand-ins (tsc 7) | Pass | Sandbox |
| Frontend helper tests (`portfolio`, `learning`, `format`) | 17 passed | Sandbox (Node) |
| Backend integration tests (64 functions incl. 13 new) | **Not yet run** | Your machine |
| vitest incl. `PortfolioPage.test.tsx`, real `tsc`, `vite build` | **Not yet run** | Your machine |
| Clicking through the page in a browser | **Not yet done** | Your machine |

#### Step 5 known limitations

- **No images or attachments.** There's no secure upload store (no storage service, virus scanning or signed URLs), so uploads were left out. Link screenshots from your repository instead.
- **Verification is your own record.** No issuer integration exists (Credly, AWS, Cisco …), so CareerPilot never verifies a credential itself. A URL alone never sets `is_verified`.
- Legacy URL-scheme CHECKs are `NOT VALID`: an unsafe URL stored before Step 5 stays in the DB (the UI won't render it as a link) until you edit that row.
- The profile's Projects / Certifications tabs still edit the shared core fields only. Step 5 fields (status, outcomes, linked skills, verification…) are left untouched there and edited on the new page.
- No project milestones or project templates yet, and certifications have no "planned / preparing" states: the Step 5 brief covered held credentials only.
- Expiry reminders appear on the page and in counts only; there are no notifications.


### Steps 2–4: built 2026-11-29

**Migration `0002_careerpilot_learning`** (additive only)
- New tables: `career_goals`, `career_goal_skills`, `learning_paths`, `learning_phases`, `learning_modules`, `learning_tasks`, `learning_task_prerequisites`, `learning_resources`, `learning_task_resources`, `study_sessions`
- New column: `user_profiles.preferred_industries TEXT[] DEFAULT '{}'`

**Backend**
| Area | Files |
|---|---|
| Models | `database/models/careers.py`, `database/models/learning.py`, `profile.py` (+industries) |
| Pure engines | `core/planning.py` (scheduler, cycles, progress), `core/gaps.py` (gap scoring), `core/link_check.py` (SSRF-safe link check), `core/constants.py` |
| Content | `content/goals.py` (7 goal templates), `content/roadmaps.py` (Cloud/Infra 7 phases, Backend, SecOps), `content/resources.py` (37 URL-verified entries) |
| Services | `services/careers.py`, `roadmaps.py`, `study.py`, `resources.py`, `gap_analysis.py`, `learning_dashboard.py`, `export.py`; search + audit titles extended |
| API | `endpoints/careers.py`, `endpoints/learning.py`, `endpoints/resources.py`, `/export` in `system.py` (≈45 new routes) |
| Tests | unit: `test_planning.py`, `test_gaps.py`, `test_link_check.py`, `test_content.py`; integration: `test_careers.py`, `test_roadmaps.py`, `test_resources.py`, updated `test_health.py`, `test_schema.py` |

**Frontend**
| Area | Files |
|---|---|
| Navigation & brand | `components/layout/nav.ts` (Overview / Grow / Job search / Insights / Account), `Sidebar.tsx`, `index.html`, search icons |
| Data layer | `services/learningTypes.ts`, `services/learningApi.ts`, `hooks/learning.ts`, `lib/learning.ts` |
| Pages | `pages/goals/*`, `pages/roadmaps/*` (list, detail with plan/schedule, dialogs), `pages/hub/*`, `pages/skills/*`, `pages/LearningOverview.tsx` (dashboard widgets + quick actions), planned pages for Steps 5–8, Settings export, Profile industries |
| Shared | `components/learning/shared.tsx` (level/severity badges, log-time dialog, Today panel) |
| Tests | `lib/learning.test.ts` |

### Verification record (2026-11-29)

| Check | Result | Where |
|---|---|---|
| Migration 0002 up on a populated 0001 DB, existing rows untouched | Pass | Sandbox, PostgreSQL 16 |
| 0002 down restores the **exact** 0001 schema (pg_dump diff), re-up works | Pass | Sandbox |
| 11 new constraints (one primary goal, draft-approval, completed_at, study days, self-prereq, URL scheme, rating, duration, FK restrict on skills, cascade) | Pass | Sandbox |
| Model columns and nullability match the DB for all 16 profile/learning tables | Pass | Sandbox |
| Backend unit tests (security, rate limit, SSRF, schemas, planner, gaps, link check, content integrity) | **79 passed** | Sandbox |
| ruff + pyright (undefined names/imports) | Clean | Sandbox |
| 37 curated resource URLs open and load real pages | Pass (GitHub Skills rejected: redirect page) | Sandbox (web fetch) |
| Frontend: all 54 files parse, app bundles, no unused imports/locals | Pass | Sandbox (esbuild) |
| Frontend cross-file type check with React stand-ins (props, API types, signatures); a planted error is caught | Pass | Sandbox (tsc 6) |
| Frontend helper tests (`format`, `learning`) | 8 passed | Sandbox (Node) |
| Backend integration tests (50 functions: auth, profile, dashboard, schema, careers, roadmaps, resources, export) | **Not yet run** | Your machine |
| vitest suite, real `tsc` with React types, `vite build` | **Not yet run** | Your machine |
| Clicking through the UI in a browser | **Not yet done** | Your machine |

### Known gaps / honest limitations

- Learning-mode **sample data** isn't seeded yet (Settings sample data still covers job-search tables only). The templates give a realistic start in two clicks.
- **AI roadmap suggestions** (LLM) are not built; "from goal gaps" is deterministic. LLM features are optional and come in Step 7.
- **Assessment status** in the gap table shows "Not assessed" until Step 6 adds quizzes.
- Drag-and-drop reordering is not implemented; move up/down buttons are.
- Link checks run from your machine on request; there's no background re-checking.

### Next step

All nine steps are built and the browser walkthrough is done (see "Completion pass, 2026-12-20"). Next ideas, none
required: learning-mode sample data, drag-and-drop reordering, scheduled link re-checks, and a real job queue if the app
ever runs for more than one user.

## 5. How to verify (run on your machine)

```bash
docker compose up --build -d
docker compose exec backend alembic current          # expect 0007_renumber_positions (head)
docker compose exec backend pytest -q --tb=short     # unit + integration (uses jobpilot_test; don't run two at once)
docker compose exec frontend npm test
docker compose exec frontend npm run typecheck
docker compose exec frontend npm run build
bash scripts/smoke-test.sh                           # (Windows PowerShell: scripts/smoke-test.ps1)
```

Then in the browser: create a goal from the *Cloud Engineer* template → *Plan from gaps* or *New roadmap → Cloud / Infrastructure* → review → **Approve & activate** → complete a task, log 30 minutes → check Overview, Skills Assessment and the Learning Hub. For Step 5: **Projects & Certs** → add a project with tech tags, skills and a repository link → edit, filter, delete → *Certifications* tab → add one with an expiry date → *Mark verified* → confirm the counts change. For Step 6: **Interview Prep** → *Question bank* (search, filter, bookmark) → *Practice* → a 5-question quiz → submit → check the score and explanations → a 2-minute timed assessment (leave it to run out, refresh the page) → a behavioural mock interview → *Weak topics*. For Steps 7–9: **JobPilot AI** → *Import job* (paste a real description) → open it and read the match reasons → *Generate tailored resume* → in Resume Studio try adding a learning-level skill (it should be refused) → download PDF and DOCX → *Prepare for approval* → tick both checks → *Approve* → *I've applied* → on the Tracker move it to Interview and add a follow-up → **Analytics** (7/30/90 days, custom range, table view) → `./scripts/backup.sh`.

Or run everything automated at once: `bash verify-steps-7-9.sh`.

If anything fails, paste the output into the next session along with this file.
