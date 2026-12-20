from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import PersistentRateLimiter
from app.database.models import User, UserSession
from app.database.session import get_db
from app.services.auth import AuthService, ClientInfo

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

_settings = get_settings()
login_limiter = PersistentRateLimiter("login", _settings.login_rate_limit, _settings.login_rate_window_seconds)

DB = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def _valid_ip(host: str | None) -> str | None:
    """Only real IP addresses reach INET columns (test clients and some proxies report names)."""
    if not host:
        return None
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        return None


def client_info(request: Request) -> ClientInfo:
    # Behind a reverse proxy, run uvicorn with --proxy-headers so request.client is the real IP.
    return ClientInfo(
        ip=_valid_ip(request.client.host if request.client else None),
        user_agent=request.headers.get("user-agent"),
    )


Client = Annotated[ClientInfo, Depends(client_info)]


def get_auth_service(db: DB, settings: AppSettings) -> AuthService:
    return AuthService(db, settings, login_limiter)


Auth = Annotated[AuthService, Depends(get_auth_service)]


@dataclass
class CurrentContext:
    user: User
    session: UserSession


def get_current(request: Request, auth: Auth, settings: AppSettings) -> CurrentContext:
    session = auth.resolve(request.cookies.get(settings.session_cookie_name))
    if request.method not in SAFE_METHODS:
        auth.check_csrf(session, request.headers.get(settings.csrf_header_name))
    return CurrentContext(user=session.user, session=session)


Current = Annotated[CurrentContext, Depends(get_current)]
