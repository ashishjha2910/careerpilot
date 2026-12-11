"""Application settings, loaded from environment variables (and an optional .env file).

Secrets never have usable defaults in production: `validate_for_production` refuses to start
with the development placeholders.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent

DEV_SECRET_PLACEHOLDER = "dev-only-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CareerPilot"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    log_json: bool = True

    database_url: str = "postgresql+psycopg://jobpilot:jobpilot@localhost:5432/jobpilot"

    # Comma-separated list of browser origins allowed to call the API with cookies.
    cors_origins: str = "http://localhost:5173"

    # Used to derive nothing else: sessions are random tokens stored hashed server-side.
    secret_key: str = DEV_SECRET_PLACEHOLDER
    # Fernet key (urlsafe base64, 32 bytes) for encrypting OAuth tokens at rest.
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    token_encryption_key: str = ""

    session_cookie_name: str = "jobpilot_session"
    csrf_cookie_name: str = "jobpilot_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    session_ttl_hours: int = Field(default=24 * 7, ge=1, le=24 * 90)
    cookie_secure: bool = False  # set true when served over HTTPS

    # Registration is open only while no user exists, unless this is true.
    allow_registration: bool = False

    login_rate_limit: int = 10  # attempts per window per IP
    login_rate_window_seconds: int = 300

    # Used for "today" and weekly buckets on the dashboard.
    app_timezone: str = "Asia/Kolkata"

    # Recommendation thresholds (prioritisation only — not a prediction of selection).
    match_strong_threshold: int = Field(default=85, ge=0, le=100)
    match_review_threshold: int = Field(default=70, ge=0, le=100)
    match_possible_threshold: int = Field(default=50, ge=0, le=100)

    storage_dir: Path = REPO_DIR / "storage"
    max_upload_mb: int = 10

    # Optional integrations — empty means "not configured", and the UI says so.
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/integrations/gmail/callback"
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = ""

    @field_validator("log_level")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def google_oauth_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_provider and self.llm_api_key)

    def validate_for_production(self) -> None:
        if self.environment != "production":
            return
        problems = []
        if self.secret_key == DEV_SECRET_PLACEHOLDER or len(self.secret_key) < 32:
            problems.append("SECRET_KEY must be set to a random value of 32+ characters")
        if not self.token_encryption_key:
            problems.append("TOKEN_ENCRYPTION_KEY must be set")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true in production")
        if problems:
            raise RuntimeError("Refusing to start: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_for_production()
    return settings
