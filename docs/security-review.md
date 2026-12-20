# Security review

Scope: the whole app as of migration `0007_renumber_positions` (2026-12-20). Threat model: one owner running CareerPilot on their own machine, with ports bound to `127.0.0.1`. The main risks are other sites in the same browser (CSRF, XSS), hostile content pulled into the app (job pages, alert emails, AI output), leaked secrets, and data loss.

Reviewed 2026-12-11. "Test" names the automated test that covers the control, where there is one.

## Controls in place

| Area | Control | Where / test |
|---|---|---|
| Authentication | scrypt password hashes (per-password salt, constant-time compare, dummy check for unknown emails); HttpOnly session cookie (SameSite=Lax, Secure when `COOKIE_SECURE=true`); sessions expire; sign-in is rate-limited; registration closes once the owner exists | `core/security.py`, `services/auth.py` · `test_auth.py` |
| CSRF | Double-submit token checked on every POST/PUT/PATCH/DELETE through the `Current` dependency | `api/deps.py` · `test_import_validation_and_csrf` |
| Ownership | Every query is filtered by `user_id`. Another user's id returns 404, never 403, so ids can't be probed | all services · `test_other_user_gets_404_everywhere` and earlier per-module tests |
| Input validation | Request models reject unknown fields (`StrictInput`), so clients can't set scores, approval times, file paths or owners. Lengths are capped everywhere | `schemas/*` · `test_jobpilot_schemas.py` |
| URL safety | Only `http(s)` links are stored or rendered; the UI checks again before making a link (`isSafeUrl`); outbound links use `rel="noopener noreferrer nofollow"` | `schemas/profile._url_or_none`, `lib/portfolio.isSafeUrl` · `test_import_url_rejects_unsafe_schemes`, ApprovalsPage test |
| Server-side requests (SSRF) | Career-page import and the Learning Hub link checker resolve the host and refuse private, loopback, link-local and reserved addresses on **every** redirect hop, then connect to exactly the IP that passed the check (TLS still verifies the certificate against the hostname), so a second DNS answer can't redirect the request. HTML only, 2 MB cap, 10 s timeout, robots.txt respected. Portal hosts that need a login are refused before any request | `core/url_safety.py`, `core/page_import.py`, `core/link_check.py` · `TestPageImport`, `test_url_pinning.py` |
| Gmail OAuth | Authorization-code flow with PKCE (S256). The state is random and single-use, expires after 10 minutes, is tied to the signed-in user and stored only as a SHA-256 hash; the verifier is stored encrypted. Only `gmail.readonly` is requested, and a token without it is rejected | `services/gmail.py`, `integrations/gmail.py` · `test_gmail_connect_sync_disconnect_with_fake_client`, `test_gmail_expired_state_rejected` |
| Secrets at rest | Gmail tokens are Fernet-encrypted with `TOKEN_ENCRYPTION_KEY`. They're never returned by the API and are excluded from the JSON export. Disconnecting deletes them and asks Google to revoke | `core/security.TokenCipher`, `services/export.py` · same Gmail test |
| Redirects | The OAuth callback only redirects to the first configured frontend origin with a fixed result word. There is no user-controlled redirect target | `endpoints/jobpilot.gmail_callback` · `test_gmail_not_configured` |
| Files | Resume exports are written under `STORAGE_DIR/resumes/<user id>/` with server-chosen names. Downloads re-check ownership, resolve the path and require it to stay inside `STORAGE_DIR`. The download name is sanitised and responses are `no-store`. Paths never appear in API output | `services/resumes.py` · `test_resume_generate_edit_export` |
| Document injection | Text placed in PDFs is XML-escaped before ReportLab parses it; DOCX is written as plain runs | `core/resume_builder.py` · `test_render_docx_and_pdf` |
| XSS | React escapes output. Job descriptions are shown as plain text (`whitespace-pre-wrap`), never as HTML. Imported HTML is reduced to text on the server | `JobDetailPage.tsx`, `core/jobtext.html_to_text` |
| Hostile emails | Alert parsing never fetches links. Tracking redirects are unwrapped only from their query string, and non-http targets are dropped. Max 50 jobs per email, 100 emails per sync, one sync at a time | `core/email_parsers.py`, `services/gmail.py` · `TestEmailParsers` |
| AI (optional) | Off unless configured. Each request needs explicit consent and is audited. Three uses: resume-summary wording (resume facts plus job text in `<job>`), lesson explanations (lesson plus question), and mock-interview feedback (question, curated reference and the learner's answer in `<answer>`, only after the reference is revealed). Untrusted text is always in a delimited block the model is told not to obey. Output is shown as advice, capped in length, and never saved automatically | `services/resumes.ai_summary`, `endpoints/lessons.explain`, `endpoints/interview.ai_feedback`, `integrations/llm.py` · `TestLLM`, `test_ai_summary_with_fake_provider`, `test_explain_with_fake_provider`, `test_ai_feedback_*` |
| Honesty rules | Resumes only list skills at practical or verified level; edits can't add skills, projects or experience. Learning activity never changes skill levels. Nothing is submitted or sent: "approve" only records a decision, and "applied" is only set when you record it | `services/resumes.py`, `services/applications.py` · `test_learning_never_promotes_and_profile_unchanged`, `test_approval_flow_never_sends` |
| Abuse limits | Per-user limits: 20 imports / 10 min, 6 Gmail syncs / hour, 10 AI requests / hour (HTTP 429 with `Retry-After`). Limits, including sign-in, are stored in PostgreSQL (`rate_limit_hits`), so they survive restarts and are shared across workers; each key is serialised with an advisory lock. If the database is unreachable they fall back to in-memory counting rather than turning off | `core/rate_limit.py`, `endpoints/jobpilot.py` · `test_rate_limit_persistent.py` |
| Audit | Security-relevant actions are written to the audit log (sign-in, imports, Gmail connect/sync/disconnect, approvals, status changes, exports) without secrets | `services/audit.py` |
| Network exposure | Docker binds Postgres, API and web to `127.0.0.1` only | `docker-compose.yml` |
| Dependencies | CI runs `pip-audit` on the backend requirements and `npm audit --omit=dev --audit-level=high` on every push and weekly | `.github/workflows/ci.yml` |
| Backups | `backup.sh` writes a verified `pg_dump` plus the storage archive with private permissions, optionally encrypted (AES-256 via `openssl enc -pbkdf2`, 600k iterations; passphrase via environment, never argv; plain copies removed only after the encrypted dump is verified). `restore.sh` decrypts into private temp files that are always removed, takes a safety backup first, needs you to type `RESTORE`, stops the API and restores in one transaction | `scripts/backup.sh`, `scripts/restore.sh` · `test_backup_scripts.py` |

## Known limitations (accepted for a single-user local app)

1. **Dev defaults.** `.env.example` ships `SECRET_KEY=dev-only-change-me` and Postgres `jobpilot/jobpilot` so the stack starts locally. With `ENVIRONMENT=production` the backend refuses to start on these placeholders or without `COOKIE_SECURE=true`. The app is meant for `127.0.0.1`; run `python scripts/generate_secrets.py` before serving it anywhere else (behind HTTPS).
2. **Background Gmail sync runs in the API process.** It uses FastAPI background tasks, not a separate job queue, so a sync in progress stops if the backend restarts; the run is then shown as failed or treated as stale after 15 minutes, and you can start it again. Fine for a single-user local app.
3. **Unencrypted backups are still possible.** Encryption is opt-in (`--encrypt` or `BACKUP_PASSPHRASE`). Without it, keep `backups/` on an encrypted disk.

Fixed on 2026-12-20 (previously listed here): the DNS-rebinding window on page import (connections are now pinned to the checked IP), in-memory rate limits (now in PostgreSQL), Gmail sync inside the request (now a background task polled by the UI), unencrypted-only backups, and the missing dependency audit (now a CI job).

## Checklist before exposing beyond localhost (not supported, but if you do)

- Put it behind HTTPS and set `COOKIE_SECURE=true`.
- Generate a real `SECRET_KEY`, `TOKEN_ENCRYPTION_KEY` and Postgres password.
- Set `CORS_ORIGINS` and `GOOGLE_REDIRECT_URI` to the real origin.
- Pin resolved IPs in page import (limitation 1).
- Move rate limits to a shared store.
