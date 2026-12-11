from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import EmailStr, Field, field_validator

from app.core.security import PasswordPolicyError, validate_password_policy
from app.schemas.common import ORMModel, Str200, StrictInput


class RegisterRequest(StrictInput):
    email: EmailStr
    full_name: Str200
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.lower()

    @field_validator("password")
    @classmethod
    def _policy(cls, v: str) -> str:
        try:
            validate_password_policy(v)
        except PasswordPolicyError as exc:
            raise ValueError(str(exc)) from exc
        return v


class LoginRequest(StrictInput):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.lower()


class UserOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    created_at: datetime
    last_login_at: datetime | None


class AuthStatus(ORMModel):
    """Returned by /auth/setup-status so the UI can show 'create account' vs 'sign in'."""

    registration_open: bool
    has_users: bool
