from datetime import date, timedelta

import pytest
from pydantic import ValidationError

import app.schemas.portfolio as portfolio_schemas
from app.schemas.portfolio import CertificationIn, ProjectIn, VerificationIn

TODAY = date.today()


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    # Unit tests stay independent of app settings; the API uses the configured app timezone.
    monkeypatch.setattr(portfolio_schemas, "_today", lambda: TODAY)


def test_project_defaults_and_list_dedupe():
    p = ProjectIn(name="DNS audit tool", technologies=["Python", "python", "dnspython"], skills=["DNS", "dns"])
    assert p.status == "planning" and p.category == "personal" and p.is_featured is False
    assert p.technologies == ["Python", "dnspython"] and p.skills == ["DNS"]


@pytest.mark.parametrize("field", ["repository_url", "demo_url", "documentation_url"])
@pytest.mark.parametrize("bad", ["javascript:alert(1)", "file:///etc/passwd", "ftp://x.example/a", "not a url", "data:text/html,hi"])
def test_project_rejects_unsafe_urls(field, bad):
    with pytest.raises(ValidationError):
        ProjectIn(name="x", **{field: bad})


def test_project_accepts_http_urls_and_blank_means_none():
    p = ProjectIn(name="x", repository_url="https://github.com/me/x", demo_url="", documentation_url="http://docs.example.com")
    assert p.repository_url == "https://github.com/me/x" and p.demo_url is None


@pytest.mark.parametrize("kwargs, message", [
    ({"start_date": TODAY - timedelta(days=5), "completion_date": TODAY - timedelta(days=10), "status": "completed"}, "on or after"),
    ({"status": "planning", "completion_date": TODAY - timedelta(days=1)}, "planning"),
    ({"status": "in_progress", "start_date": TODAY + timedelta(days=10)}, "future"),
    ({"status": "completed", "completion_date": TODAY + timedelta(days=3)}, "future"),
])
def test_project_date_rules(kwargs, message):
    with pytest.raises(ValidationError, match=message):
        ProjectIn(name="x", **kwargs)


def test_project_planning_may_start_in_future():
    assert ProjectIn(name="x", status="planning", start_date=TODAY + timedelta(days=30)).start_date


def test_project_rejects_unknown_fields_and_bad_enums():
    with pytest.raises(ValidationError):
        ProjectIn(name="x", profile_id="00000000-0000-0000-0000-000000000000")
    with pytest.raises(ValidationError):
        ProjectIn(name="x", status="done")
    with pytest.raises(ValidationError):
        ProjectIn(name="x", category="secret")


def test_certification_rules():
    c = CertificationIn(name="AWS Cloud Practitioner", issuer="AWS", issue_date=TODAY - timedelta(days=30),
                        expiry_date=TODAY + timedelta(days=365), credential_url="https://www.credly.com/badges/x")
    assert c.is_verified is False  # a URL alone verifies nothing
    with pytest.raises(ValidationError, match="future"):
        CertificationIn(name="x", issue_date=TODAY + timedelta(days=3))
    with pytest.raises(ValidationError, match="on or after"):
        CertificationIn(name="x", issue_date=TODAY - timedelta(days=10), expiry_date=TODAY - timedelta(days=20))
    with pytest.raises(ValidationError):
        CertificationIn(name="x", credential_url="javascript:alert(1)")
    with pytest.raises(ValidationError):
        CertificationIn(name="x", verified_at="2026-01-01T00:00:00Z")


def test_verification_input():
    assert VerificationIn(is_verified=True, note="Checked on issuer site").is_verified
    with pytest.raises(ValidationError):
        VerificationIn(note="missing flag")
