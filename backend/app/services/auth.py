"""Local authentication with server-side sessions.

Flow: login -> random session token in an HttpOnly cookie + random CSRF token in a readable
cookie. Only SHA-256 hashes of both are stored. Unsafe requests must echo the CSRF token in a
header (double-submit, bound to the session).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AuthenticationError, ConflictError, PermissionDeniedError, RateLimitedError
from app.core.rate_limit import RateLimiter
from app.core.security import dummy_verify, generate_token, hash_password, hash_token, tokens_match, verify_password
from app.database.models import User, UserSession
from app.repositories.profiles import ProfileRepository
from app.repositories.users import SessionRepository, UserRepository
from app.services import audit

_SEEN_UPDATE_INTERVAL = timedelta(minutes=5)


@dataclass
class IssuedSession:
    user: User
    session_token: str
    csrf_token: str
    expires_at: datetime


@dataclass
class ClientInfo:
    ip: str | None
    user_agent: str | None


def _now() -> datetime:
    return datetime.now(UTC)


class AuthService:
    def __init__(self, db: Session, settings: Settings, limiter: RateLimiter):
        self.db = db
        self.settings = settings
        self.limiter = limiter
        self.users = UserRepository(db)
        self.sessions = SessionRepository(db)

    def registration_open(self) -> bool:
        return self.settings.allow_registration or self.users.count() == 0

    def register(self, *, email: str, full_name: str, password: str, client: ClientInfo) -> IssuedSession:
        if not self.registration_open():
            raise PermissionDeniedError("Registration is closed. JobPilot is a personal app with a single owner account.")
        if self.users.get_by_email(email):
            raise ConflictError("An account with this email already exists.")
        user = self.users.create(email=email, full_name=full_name, password_hash=hash_password(password))
        # Start the master profile with what we already know; everything else is entered by the user.
        ProfileRepository(self.db).create(user.id, full_name=full_name, email=email)
        audit.record(self.db, "auth.register", user_id=user.id, entity_type="user", entity_id=user.id,
                     ip_address=client.ip, user_agent=client.user_agent)
        return self._issue(user, client)

    def login(self, *, email: str, password: str, client: ClientInfo) -> IssuedSession:
        key = f"login:{client.ip or 'unknown'}"
        if not self.limiter.hit(key):
            raise RateLimitedError(
                "Too many sign-in attempts. Please wait and try again.",
                headers={"Retry-After": str(self.limiter.retry_after(key))},
            )
        user = self.users.get_by_email(email)
        if user is None:
            dummy_verify(password)  # keep timing similar for unknown emails
            ok = False
        else:
            ok = verify_password(password, user.password_hash) and user.is_active
        if not ok:
            audit.record(self.db, "auth.login_failed", user_id=user.id if user else None,
                         ip_address=client.ip, user_agent=client.user_agent)
            # Commit now: the request transaction is rolled back when the error propagates,
            # and failed attempts must stay in the audit log.
            self.db.commit()
            raise AuthenticationError("Email or password is incorrect.")
        self.limiter.reset(key)
        user.last_login_at = _now()
        audit.record(self.db, "auth.login", user_id=user.id, ip_address=client.ip, user_agent=client.user_agent)
        return self._issue(user, client)

    def _issue(self, user: User, client: ClientInfo) -> IssuedSession:
        session_token, csrf_token = generate_token(), generate_token()
        expires_at = _now() + timedelta(hours=self.settings.session_ttl_hours)
        self.sessions.create(
            user_id=user.id,
            token_hash=hash_token(session_token),
            csrf_token_hash=hash_token(csrf_token),
            user_agent=(client.user_agent or "")[:500] or None,
            ip_address=client.ip,
            expires_at=expires_at,
        )
        return IssuedSession(user=user, session_token=session_token, csrf_token=csrf_token, expires_at=expires_at)

    def resolve(self, session_token: str | None) -> UserSession:
        if not session_token:
            raise AuthenticationError("Please sign in.")
        now = _now()
        session = self.sessions.get_active_by_token_hash(hash_token(session_token), now)
        if session is None or not session.user.is_active:
            raise AuthenticationError("Your session has expired. Please sign in again.")
        if now - session.last_seen_at > _SEEN_UPDATE_INTERVAL:
            session.last_seen_at = now
        return session

    @staticmethod
    def check_csrf(session: UserSession, header_token: str | None) -> None:
        if not header_token or not tokens_match(header_token, session.csrf_token_hash):
            raise PermissionDeniedError("Missing or invalid CSRF token. Refresh the page and try again.")

    def logout(self, session: UserSession, client: ClientInfo) -> None:
        self.sessions.revoke(session.id, _now())
        audit.record(self.db, "auth.logout", user_id=session.user_id, ip_address=client.ip, user_agent=client.user_agent)
