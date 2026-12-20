"""Gmail job-alert sync (Step 7). Read-only.

- OAuth 2 authorisation-code flow with PKCE. The state is random, stored only as a SHA-256 hash, tied to the
  signed-in user, single use, and expires after 10 minutes. The PKCE verifier is stored encrypted.
- Tokens are encrypted with TOKEN_ENCRYPTION_KEY before they reach the database and are never returned by the API.
- Only the gmail.readonly scope is requested. Nothing is sent, labelled, archived or deleted.
- Sync scans alert emails from known job portals, parses the job links (no page fetching), and ingests them
  through JobService, so de-duplication and scoring are the same as manual imports.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.email_parsers import parse_alert
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.core.security import TokenCipher, generate_token, hash_token
from app.database.models import EmailAccount, EmailSyncHistory, OAuthState, User
from app.integrations.gmail import ALERT_QUERY, GmailClient, GmailError, pkce_pair
from app.services import audit
from app.services.jobs import JobService

STATE_TTL = timedelta(minutes=10)
STALE_SYNC = timedelta(minutes=15)
MAX_MESSAGES = 100


class GmailService:
    def __init__(self, db: Session, user: User, settings: Settings, client: GmailClient | None = None):
        self.db = db
        self.user = user
        self.settings = settings
        self._client = client

    # ------------------------------------------------------------------ plumbing
    def _require_configured(self) -> None:
        if not self.settings.google_oauth_configured:
            raise ValidationFailedError("Gmail isn't configured. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env and restart.")
        if not self.settings.token_encryption_key:
            raise ValidationFailedError("Set TOKEN_ENCRYPTION_KEY in .env before connecting Gmail (tokens are stored encrypted).")

    @property
    def client(self) -> GmailClient:
        if self._client is None:
            s = self.settings
            self._client = GmailClient(s.google_client_id, s.google_client_secret, s.google_redirect_uri)
        return self._client

    @property
    def cipher(self) -> TokenCipher:
        return TokenCipher(self.settings.token_encryption_key)

    def account(self) -> EmailAccount | None:
        return self.db.scalar(
            select(EmailAccount).where(EmailAccount.user_id == self.user.id, EmailAccount.provider == "google")
            .order_by((EmailAccount.status == "disconnected"), EmailAccount.updated_at.desc()).limit(1)
        )

    def _audit(self, action: str, account_id: uuid.UUID | None, ip: str | None, **details) -> None:
        audit.record(self.db, action, user_id=self.user.id, entity_type="email_account", entity_id=account_id,
                     ip_address=ip, details=details or None)

    # ------------------------------------------------------------------ status
    @staticmethod
    def _history(h: EmailSyncHistory) -> dict:
        return {"id": h.id, "status": h.status, "messages_scanned": h.messages_scanned, "jobs_found": h.jobs_found,
                "jobs_created": h.jobs_created, "duplicates_skipped": h.duplicates_skipped, "error_message": h.error_message,
                "started_at": h.started_at, "finished_at": h.finished_at}

    def status(self) -> dict:
        acc = self.account()
        history = []
        if acc is not None:
            history = [self._history(h) for h in self.db.scalars(
                select(EmailSyncHistory).where(EmailSyncHistory.email_account_id == acc.id)
                .order_by(EmailSyncHistory.started_at.desc()).limit(10))]
        connected = acc is not None and acc.status == "connected"
        return {
            "configured": self.settings.google_oauth_configured, "connected": connected,
            "email_address": acc.email_address if acc is not None and acc.status != "disconnected" else None,
            "status": acc.status if acc is not None else None, "last_synced_at": acc.last_synced_at if acc else None,
            "last_error": acc.last_error if acc is not None and acc.status == "error" else None, "history": history,
            "ai_configured": self.settings.llm_configured,
        }

    # ------------------------------------------------------------------ connect
    def start_connect(self, ip: str | None) -> str:
        self._require_configured()
        now = datetime.now(UTC)
        self.db.execute(delete(OAuthState).where(OAuthState.user_id == self.user.id))  # one pending flow at a time
        state = generate_token()
        verifier, challenge = pkce_pair()
        self.db.add(OAuthState(user_id=self.user.id, provider="google", state_hash=hash_token(state),
                               encrypted_code_verifier=self.cipher.encrypt(verifier), expires_at=now + STATE_TTL))
        self._audit("gmail.connect_start", None, ip)
        return self.client.authorization_url(state, challenge)

    def finish_connect(self, state: str | None, code: str | None, error: str | None, ip: str | None) -> str:
        """Handle Google's redirect. Returns a short result key for the frontend: connected | denied | invalid | failed."""
        if not state:
            return "invalid"
        row = self.db.scalar(select(OAuthState).where(OAuthState.state_hash == hash_token(state)))
        if row is None or row.user_id != self.user.id:
            return "invalid"
        self.db.delete(row)  # single use, whatever happens next
        self.db.flush()
        if row.expires_at < datetime.now(UTC):
            return "invalid"
        if error or not code:
            self._audit("gmail.connect_denied", None, ip)
            return "denied"
        self._require_configured()
        try:
            tokens = self.client.exchange_code(code, self.cipher.decrypt(row.encrypted_code_verifier))
            email = tokens.email or self.client.profile_email(tokens.access_token)
        except GmailError as exc:
            self._audit("gmail.connect_failed", None, ip, reason=str(exc))
            return "failed"
        if not email:
            return "failed"
        acc = self.db.scalar(select(EmailAccount).where(
            EmailAccount.user_id == self.user.id, EmailAccount.provider == "google", EmailAccount.email_address == email))
        if acc is None:
            acc = EmailAccount(user_id=self.user.id, provider="google", email_address=email)
            self.db.add(acc)
        # Other Google accounts of this user are disconnected: one connected mailbox at a time.
        for other in self.db.scalars(select(EmailAccount).where(EmailAccount.user_id == self.user.id, EmailAccount.email_address != email)):
            self._clear(other)
        acc.encrypted_access_token = self.cipher.encrypt(tokens.access_token)
        if tokens.refresh_token:
            acc.encrypted_refresh_token = self.cipher.encrypt(tokens.refresh_token)
        acc.token_expires_at = datetime.now(UTC) + timedelta(seconds=max(60, tokens.expires_in - 60))
        acc.scopes = tokens.scope.split()
        acc.status, acc.last_error = "connected", None
        self.db.flush()
        self._audit("gmail.connect", acc.id, ip, email=email)
        return "connected"

    @staticmethod
    def _clear(acc: EmailAccount) -> None:
        acc.encrypted_access_token = acc.encrypted_refresh_token = None
        acc.token_expires_at = None
        acc.status = "disconnected"

    def disconnect(self, ip: str | None) -> None:
        acc = self.account()
        if acc is None or acc.status == "disconnected":
            return
        token = None
        try:
            if acc.encrypted_refresh_token and self.settings.token_encryption_key:
                token = self.cipher.decrypt(acc.encrypted_refresh_token)
        except ValueError:
            token = None
        self._clear(acc)
        self._audit("gmail.disconnect", acc.id, ip)
        if token and self.settings.google_oauth_configured:
            self.client.revoke(token)

    # ------------------------------------------------------------------ sync
    def _access_token(self, acc: EmailAccount) -> str:
        now = datetime.now(UTC)
        if acc.encrypted_access_token and acc.token_expires_at and acc.token_expires_at > now:
            return self.cipher.decrypt(acc.encrypted_access_token)
        if not acc.encrypted_refresh_token:
            raise GmailError("Gmail access expired. Please connect Gmail again.")
        tokens = self.client.refresh(self.cipher.decrypt(acc.encrypted_refresh_token))
        acc.encrypted_access_token = self.cipher.encrypt(tokens.access_token)
        acc.token_expires_at = now + timedelta(seconds=max(60, tokens.expires_in - 60))
        return tokens.access_token

    def sync(self, days: int, ip: str | None) -> dict:
        """Start and finish a sync in this request (used by tests and scripts)."""
        hist = self.start_sync(days)
        return self.run_sync(hist.id, ip)

    def start_sync(self, days: int) -> EmailSyncHistory:
        """Validate and record a "running" sync. Commits so a second request sees it straight away."""
        self._require_configured()
        acc = self.account()
        if acc is None or acc.status == "disconnected":
            raise ValidationFailedError("Connect Gmail first.")
        running = self.db.scalar(select(EmailSyncHistory).where(
            EmailSyncHistory.email_account_id == acc.id, EmailSyncHistory.status == "running",
            EmailSyncHistory.started_at > datetime.now(UTC) - STALE_SYNC))
        if running is not None:
            raise ConflictError("A Gmail sync is already running. Wait for it to finish.")
        hist = EmailSyncHistory(email_account_id=acc.id, status="running", query=f"{ALERT_QUERY} newer_than:{days}d")
        self.db.add(hist)
        self.db.commit()  # make "running" visible to a second request before the slow part starts
        return hist

    def get_sync(self, history_id: uuid.UUID) -> dict:
        acc = self.account()
        hist = self.db.get(EmailSyncHistory, history_id)
        if acc is None or hist is None or hist.email_account_id != acc.id:
            raise NotFoundError("Sync not found.")
        return self._history(hist)

    def run_sync(self, history_id: uuid.UUID, ip: str | None) -> dict:
        """The slow part: read alert emails and ingest jobs into an already-started history row."""
        acc = self.account()
        hist = self.db.get(EmailSyncHistory, history_id)
        if acc is None or hist is None or hist.email_account_id != acc.id or hist.status != "running":
            raise NotFoundError("Sync not found.")
        days = int(hist.query.rsplit("newer_than:", 1)[1].rstrip("d"))
        jobs = JobService(self.db, self.user, self.settings)
        try:
            token = self._access_token(acc)
            ids = self.client.list_alert_messages(token, days, MAX_MESSAGES)
            for mid in ids:
                msg = self.client.get_message(token, mid)
                hist.messages_scanned += 1
                for p in parse_alert(msg["sender"], msg["subject"], msg["html"], msg["text"]):
                    hist.jobs_found += 1
                    _, created = jobs.ingest(
                        source_key=p.source, title=p.title, company=p.company, location=p.location, url=p.url,
                        external_id=p.external_id, metadata={"imported_from": "gmail", "gmail_message_id": mid},
                    )
                    if created:
                        hist.jobs_created += 1
                    else:
                        hist.duplicates_skipped += 1
            hist.status = "success"
            acc.status, acc.last_error, acc.last_synced_at = "connected", None, datetime.now(UTC)
        except (GmailError, ValueError) as exc:
            # Jobs already ingested from earlier messages are kept (they're complete rows); the run is "partial".
            message = str(exc) if isinstance(exc, GmailError) else "Stored Gmail tokens couldn't be read. Please connect Gmail again."
            hist.status = "partial" if hist.messages_scanned else "failed"
            hist.error_message = message
            acc.status, acc.last_error = "error", message
        hist.finished_at = datetime.now(UTC)
        self._audit("gmail.sync", acc.id, ip, status=hist.status, created=hist.jobs_created, found=hist.jobs_found)
        self.db.flush()
        return self._history(hist)


_log = logging.getLogger("jobpilot.gmail")


def run_sync_in_background(user_id: uuid.UUID, history_id: uuid.UUID, settings: Settings, ip: str | None,
                           client: GmailClient | None = None, session_factory: Callable[[], Session] | None = None) -> None:
    """Background task: finish a started sync in its own database session.

    Never raises. If something unexpected breaks, the history row is marked failed instead of being left
    "running" until it goes stale.
    """
    if session_factory is None:
        from app.database.session import SessionLocal

        session_factory = SessionLocal
    with session_factory() as db:
        try:
            user = db.get(User, user_id)
            if user is None:
                return
            GmailService(db, user, settings, client=client).run_sync(history_id, ip)
            db.commit()
        except Exception:
            db.rollback()
            _log.exception("gmail_sync_crashed")
            hist = db.get(EmailSyncHistory, history_id)
            if hist is not None and hist.status == "running":
                hist.status = "failed"
                hist.error_message = "The sync stopped unexpectedly. Try again in a few minutes."
                hist.finished_at = datetime.now(UTC)
                db.commit()
