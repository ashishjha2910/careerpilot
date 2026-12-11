from datetime import date

import pytest
from pydantic import ValidationError

from app.core.text import normalize_skill_name
from app.schemas.auth import RegisterRequest
from app.schemas.profile import ExperienceIn, ProfileSkillIn, ProfileUpdate, ProjectIn


def test_register_lowercases_email_and_enforces_policy():
    r = RegisterRequest(email="Me@Example.COM", full_name="  Test User ", password="Job-Pilot-2026")
    assert r.email == "me@example.com" and r.full_name == "Test User"
    with pytest.raises(ValidationError):
        RegisterRequest(email="me@example.com", full_name="X", password="weakpassword")


def test_register_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        RegisterRequest(email="me@example.com", full_name="X", password="Job-Pilot-2026", is_admin=True)


def test_experience_rules():
    ok = ExperienceIn(company="Times Internet", title="Information Security Intern", employment_type="internship",
                      start_date=date(2024, 1, 1), end_date=date(2024, 6, 30))
    assert ok.employment_type == "internship"
    with pytest.raises(ValidationError):
        ExperienceIn(company="A", title="B", start_date=date(2024, 6, 1), end_date=date(2024, 1, 1))
    with pytest.raises(ValidationError):
        ExperienceIn(company="A", title="B", start_date=date(2024, 1, 1), end_date=date(2024, 6, 1), is_current=True)
    with pytest.raises(ValidationError):
        ExperienceIn(company="A", title="B", start_date=date(2024, 1, 1), employment_type="volunteer")


def test_profile_update_dedupes_lists_and_checks_salary():
    p = ProfileUpdate(full_name="Me", preferred_locations=["Noida", "noida", "Remote"])
    assert p.preferred_locations == ["Noida", "Remote"]
    with pytest.raises(ValidationError):
        ProfileUpdate(full_name="Me", expected_salary_min=10, expected_salary_max=5)
    with pytest.raises(ValidationError):
        ProfileUpdate(full_name="Me", salary_currency="rupees")


def test_project_url_must_be_http():
    assert ProjectIn(name="X", url="").url is None
    assert ProjectIn(name="X", url="https://github.com/me/x").url == "https://github.com/me/x"
    with pytest.raises(ValidationError):
        ProjectIn(name="X", url="javascript:alert(1)")


def test_skill_proficiency_is_restricted():
    assert ProfileSkillIn(skill_name="Python", proficiency="verified").proficiency == "verified"
    with pytest.raises(ValidationError):
        ProfileSkillIn(skill_name="Python", proficiency="expert")


@pytest.mark.parametrize("raw,expected", [("  Spring   Boot ", "spring boot"), ("C++", "c++"), ("Node.js", "node.js")])
def test_normalize_skill_name(raw, expected):
    assert normalize_skill_name(raw) == expected
