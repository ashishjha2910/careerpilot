from __future__ import annotations

from fastapi import APIRouter, Response, status

from app.api.deps import DB, AppSettings, Auth, Client, Current
from app.schemas.auth import AuthStatus, LoginRequest, RegisterRequest, UserOut
from app.services.auth import IssuedSession

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookies(response: Response, issued: IssuedSession, settings) -> None:
    max_age = settings.session_ttl_hours * 3600
    common = {"max_age": max_age, "secure": settings.cookie_secure, "samesite": "lax", "path": "/"}
    response.set_cookie(settings.session_cookie_name, issued.session_token, httponly=True, **common)
    # Readable by the frontend so it can echo it in the X-CSRF-Token header.
    response.set_cookie(settings.csrf_cookie_name, issued.csrf_token, httponly=False, **common)


def _clear_cookies(response: Response, settings) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


@router.get("/setup-status", response_model=AuthStatus, summary="Whether an owner account exists yet")
def setup_status(auth: Auth) -> AuthStatus:
    has_users = auth.users.count() > 0
    return AuthStatus(has_users=has_users, registration_open=auth.registration_open())


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, auth: Auth, client: Client, db: DB, settings: AppSettings, response: Response):
    issued = auth.register(email=body.email, full_name=body.full_name, password=body.password, client=client)
    db.commit()
    _set_cookies(response, issued, settings)
    return issued.user


@router.post("/login", response_model=UserOut)
def login(body: LoginRequest, auth: Auth, client: Client, db: DB, settings: AppSettings, response: Response):
    issued = auth.login(email=body.email, password=body.password, client=client)
    db.commit()
    _set_cookies(response, issued, settings)
    return issued.user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(current: Current, auth: Auth, client: Client, db: DB, settings: AppSettings, response: Response):
    auth.logout(current.session, client)
    db.commit()
    _clear_cookies(response, settings)
    return None


@router.get("/me", response_model=UserOut)
def me(current: Current, db: DB):
    db.commit()  # persists the sliding last_seen_at update, if any
    return current.user
