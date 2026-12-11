"""Honest integration status. A source is only ever reported "connected" when there is a real,
working connection behind it.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.models import EmailAccount


@dataclass(frozen=True)
class SourceInfo:
    key: str
    name: str
    kind: str
    phase: int
    how: str


# Job portals are read through the job-alert emails they send to Gmail. None of them offers a
# public job-search API for individual job seekers, and their sites must not be scraped behind login.
SOURCES: tuple[SourceInfo, ...] = (
    SourceInfo("naukri", "Naukri", "Gmail job alerts", 7, "Parsed from Naukri job-alert emails in Gmail."),
    SourceInfo("linkedin", "LinkedIn", "Gmail job alerts", 7, "Parsed from LinkedIn job-alert emails in Gmail."),
    SourceInfo("indeed", "Indeed", "Gmail job alerts", 7, "Parsed from Indeed job-alert emails in Gmail."),
    SourceInfo("foundit", "Foundit", "Gmail job alerts", 7, "Parsed from Foundit job-alert emails in Gmail."),
    SourceInfo("company_portal", "Company career pages", "Public pages", 7,
               "Imported from public career-page URLs (no login, robots.txt respected)."),
    SourceInfo("manual", "Manual URL import", "Manual", 7, "Paste a job URL or description."),
)


def integration_statuses(db: Session, settings: Settings, user_id: uuid.UUID) -> dict:
    account = db.scalar(
        select(EmailAccount).where(EmailAccount.user_id == user_id, EmailAccount.status != "disconnected")
        .order_by(EmailAccount.updated_at.desc())
    )
    if account is not None and account.status == "connected":
        gmail = {"state": "connected", "detail": f"Connected as {account.email_address} (read-only)."}
    elif account is not None:
        gmail = {"state": "error", "detail": account.last_error or "The connection needs attention."}
    elif not settings.google_oauth_configured:
        gmail = {"state": "not_configured",
                 "detail": "Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env to connect Gmail. Manual import works without it."}
    else:
        gmail = {"state": "not_connected", "detail": "Credentials are set. Connect Gmail (read-only) to scan job-alert emails."}

    items = [{"key": "gmail", "name": "Gmail", "kind": "Google OAuth (read-only)", "phase": 7, **gmail}]
    gmail_ready = gmail["state"] == "connected"
    for src in SOURCES:
        if src.kind == "Gmail job alerts":
            state = "available" if gmail_ready else "needs_gmail"
            detail = src.how + ("" if gmail_ready else " Connect Gmail to use it; meanwhile paste jobs with manual import.")
        else:
            state, detail = "available", src.how
        items.append({"key": src.key, "name": src.name, "kind": src.kind, "phase": src.phase, "state": state, "detail": detail})

    llm = {
        "key": "llm", "name": "AI model (optional)", "kind": "LLM API", "phase": 7,
        "state": "not_configured" if not settings.llm_configured else "available",
        "detail": ("Off. Set LLM_PROVIDER, LLM_API_KEY and LLM_MODEL in .env to get optional resume-summary suggestions. "
                   "Everything else works without an API key."
                   if not settings.llm_configured else
                   f"{settings.llm_provider} is configured. AI only suggests resume-summary wording, after you confirm sending, "
                   "and never saves anything by itself."),
    }
    return {"integrations": items, "llm": llm}
