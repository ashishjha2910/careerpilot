# Security review (Step 9)

Scope: the whole app as of migration `0005_jobpilot`. Threat model: one owner running CareerPilot on their own machine, with ports bound to `127.0.0.1`. The main risks are other sites in the same browser (CSRF, XSS), hostile content pulled into the app (job pages, alert emails, AI output), leaked secrets, and data loss.

Reviewed 2026-12-11. "Test" names the automated test that covers the control, where there is one.

## Controls in place

| Area | Control | Where / test |
|---|---|---|
| Authentication | scrypt password hashes (per-password salt, constant-time compare, dummy check for unknown emails); HttpOnly session cookie (SameSite=Lax, Secure when `COOKIE_SECURE=true`); sessions expire; sign-in is rate-limited; registration closes once the owner exists | `core/security.py`, `services/auth.py` · `test_auth.py` |
| CSRF | Double-submit token checked on every POST/PUT/PATCH/DELETE through the `Current` dependency | `api/deps.py` · `test_import_validation_and_csrf` |
| Ownership | Every query is filtered by `user_id`. Another user's id returns 404, never 403, so ids can't be probed | all services · `test_other_user_gets_404_everywhere` and earlier per-module tests |
| Input validation | Request models reject unknown fields (`StrictInput`), so clients can't set scores, approval times, file paths or owners. Lengths are capped everywhere | `schemas/*` · `test_jobpilot_schemas.py` |
| URL safety | Only `http(s)` links are stored or rendered; the UI checks again before making a link (`isSafeUrl`); outbound links use `rel="noopener noreferrer nofollow"` | `schemas/profile._url_or_none`, `lib/portfolio.isSafeUrl` · `test_import_url_rejects_unsafe_schemes`, ApprovalsPage test |
| Server-side requests (SSRF) | Career-page import resolves the host and refuses private, loopback, link-local and reserved addresses on **every** redirect hop. HTML only, 2 MB cap, 10 s timeout, robots.txt respected. Portal hosts that need a login are refused before any request | `core/page_import.py` · `TestPageImport` |
| Gmail OAuth | Authorization-code flow with PKCE (S256). The state is random and single-use, expires after 10 minutes, is tied to the signed-in user and stored only as a SHA-256 hash; the verifier is stored encrypted. Only `gmail.readonly` is requested, and a token without it is rejected | `services/gmail.py`, `integrations/gmail.py` · `test_gmail_connect_sync_disconnect_with_fake_client`, `test_gmail_expired_state_rejected` |
| Secrets at rest | Gmail tokens are Fernet-encrypted with `TOKEN_ENCRYPTION_KEY`. They're never returned by the API and are excluded from the JSON export. Disconnecting deletes them and asks Google to revoke | `core/security.TokenCipher`, `services/export.py` · same Gmail test |
| Redirects | The OAuth callback only redirects to the first configured frontend origin with a fixed result word. There is no user-controlled redirect target | `endpoints/jobpilot.gmail_callback` · `test_gmail_not_configured` |
| Files | Resume exports are written under `STORAGE_DIR/resumes/<user id>/` with server-chosen names. Downloads re-check ownership, resolve the path and require it to stay inside `STORAGE_DIR`. The download name is sanitised and responses are `no-store`. Paths never appear in API output | `services/resumes.py` · `test_resume_generate_edit_export` |
| Document injection | Text placed in PDFs is XML-escaped before ReportLab parses it; DOCX is written as plain runs | `core/resume_builder.py` · `test_render_docx_and_pdf` |
| XSS | React escapes output. Job descriptions are shown as plain text (`whitespace-pre-wrap`), never as HTML. Imported HTML is reduced to text on the server | `JobDetailPage.tsx`, `core/jobtext.html_to_text` |
| Hostile emails | Alert parsing never fetches links. Tracking redirects are unwrapped only from their query string, and non-http targets are dropped. Max 50 jobs per email, 100 emails per sync, one sync at a time | `core/email_parsers.py`, `services/gmail.py` · `TestEmailParsers` |
| AI (optional) | Off unless configured. Each request needs explicit consent. The prompt carries only resume facts plus job text wrapped in `<job>`, with an instruction to ignore instructions inside it. Output is a suggestion the user must paste and save, and is capped at 2,000 characters | `services/resumes.ai_summary`, `integrations/llm.py` · `TestLLM`, `test_ai_summary_with_fake_provider` |
| Honesty rules | Resumes only list skills at practical or verified level; edits can't add skills, projects or experience. Learning activity never changes skill levels. Nothing is submitted or sent: "approve" only records a decision, and "applied" is only set when you record it | `services/resumes.py`, `services/applications.py` · `test_learning_never_promotes_and_profile_unchanged`, `test_approval_flow_never_sends` |
| Abuse limits | Per-user limits: 20 imports / 10 min, 6 Gmail syncs / hour, 10 AI requests / hour (HTTP 429 with `Retry-After`) | `endpoints/jobpilot.py` |
| Audit | Security-relevant actions are written to the audit log (sign-in, imports, Gmail connect/sync/disconnect, approvals, status changes, exports) without secrets | `services/audit.py` |
| Network exposure | Docker binds Postgres, API and web to `127.0.0.1` only | `docker-compose.yml` |
| Backups | `backup.sh` writes a verified `pg_dump` plus the storage archive with private permissions. `restore.sh` takes a safety backup first, needs you to type `RESTORE`, stops the API and restores in one transaction | `scripts/backup.sh`, `scripts/restore.sh` |

## Known limitations (accepted for a single-user local app)

1. **DNS rebinding window.** Page import checks the resolved address, then `urllib` resolves the host again when it connects. A hostile DNS server could answer differently the second time. The impact is limited to what the API container can reach on its private Docker network (Postgres needs a password). Fix if the app is ever exposed: pin the checked IP for the connection.
2. **Rate limits are in memory.** They reset when the backend restarts and are per process. That's fine for one user on one process.
3. **Gmail sync runs inside the request.** A large mailbox can take a while; the history row prevents overlapping runs, and a run stuck for over 15 minutes is treated as stale.
4. **Dev defaults.** `.env.example` ships `SECRET_KEY=dev-only-change-me` and Postgres `jobpilot/jobpilot`. The app is meant for `127.0.0.1`. Run `python scripts/generate_secrets.py` and set `COOKIE_SECURE=true` before serving it anywhere else (behind HTTPS).
5. **Backups aren't encrypted.** They hold your personal data and the encrypted Gmail tokens. Keep `backups/` on an encrypted disk, or encrypt copies you move elsewhere.
6. **No automated dependency audit in the scripts.** Run `pip-audit` and `npm audit` from time to time.

## Checklist before exposing beyond localhost (not supported, but if you do)

- Put it behind HTTPS and set `COOKIE_SECURE=true`.
- Generate a real `SECRET_KEY`, `TOKEN_ENCRYPTION_KEY` and Postgres password.
- Set `CORS_ORIGINS` and `GOOGLE_REDIRECT_URI` to the real origin.
- Pin resolved IPs in page import (limitation 1).
- Move rate limits to a shared store.
