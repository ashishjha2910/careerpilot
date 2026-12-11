import pytest
from pydantic import ValidationError

from app.schemas.jobpilot import AiSummaryIn, ApproveIn, EventIn, ImportIn, MarkAppliedIn, ResumeEdit, TriageIn

DESC = "We are hiring a backend engineer to build Python services on PostgreSQL."


def test_import_text_needs_title_company_and_description():
    assert ImportIn(mode="text", title="Dev", company_name="Acme", description=DESC).title == "Dev"
    with pytest.raises(ValidationError):
        ImportIn(mode="text", title="Dev", description=DESC)
    with pytest.raises(ValidationError):
        ImportIn(mode="text", title="Dev", company_name="Acme", description="too short")


@pytest.mark.parametrize("url", ["javascript:alert(1)", "file:///etc/passwd", "ftp://example.com/x"])
def test_import_url_rejects_unsafe_schemes(url):
    with pytest.raises(ValidationError):
        ImportIn(mode="url", url=url)


def test_import_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        ImportIn(mode="url", url="https://careers.acme.com/1", score=99)


def test_approval_checklist_must_be_complete():
    assert ApproveIn(resume_reviewed=True, details_checked=True)
    with pytest.raises(ValidationError):
        ApproveIn(resume_reviewed=True, details_checked=False)


def test_ai_requires_consent():
    with pytest.raises(ValidationError):
        AiSummaryIn(consent_to_send=False)


def test_event_rules():
    with pytest.raises(ValidationError):
        EventIn(event_type="interview_scheduled")
    with pytest.raises(ValidationError):
        EventIn(event_type="note", note="   ")
    assert EventIn(event_type="note", note="Called recruiter").note == "Called recruiter"


def test_triage_and_applied_cannot_set_pipeline_fields():
    with pytest.raises(ValidationError):
        TriageIn(status="applied")
    with pytest.raises(ValidationError):
        MarkAppliedIn(approved_at="2026-01-01T00:00:00Z")


def test_resume_edit_limits():
    with pytest.raises(ValidationError):
        ResumeEdit(skills=["x"] * 61)
    with pytest.raises(ValidationError):
        ResumeEdit(content={"skills": []})
