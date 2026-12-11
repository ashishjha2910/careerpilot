import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.repositories.profiles import ProfileRepository
from app.repositories.users import UserRepository
from tests.integration.conftest import PASSWORD

SECTIONS = {
    "education": ({"institution": "Example University", "degree": "B.Tech", "field_of_study": "Computer Science and Engineering",
                   "start_date": "2020-08-01", "end_date": "2024-06-30"}, {"grade": "8.1 CGPA"}),
    "experience": ({"company": "Times Internet", "title": "Information Security / Infrastructure Intern",
                    "employment_type": "internship", "start_date": "2024-01-15", "end_date": "2024-07-15",
                    "highlights": ["Worked with Akamai CDN and WAF configurations"]}, {"location": "Noida"}),
    "projects": ({"name": "JobPilot AI", "technologies": ["FastAPI", "React", "PostgreSQL"], "url": "https://github.com/me/jobpilot"},
                 {"role": "Sole developer"}),
    "certifications": ({"name": "Example Cloud Fundamentals", "issuer": "Example Org", "issue_date": "2024-02-01"},
                       {"credential_id": "ABC-123"}),
    "achievements": ({"title": "Hackathon finalist", "achieved_on": "2023-03-10"}, {"description": "Top 10 of 200 teams"}),
}


def test_profile_is_created_at_registration(auth_client):
    p = auth_client.get("/api/v1/profile").json()
    assert p["full_name"] == "Owner Person" and p["email"] == "owner@example.com"
    assert p["skills"] == [] and p["is_sample"] is False
    assert 0 <= p["completeness"] < 50


def test_update_core_profile(auth_client):
    body = {
        "full_name": "Owner Person", "phone": "+91 98765 43210", "location": "Noida, India",
        "headline": "Cloud / DevOps / Network Security", "summary": "B.Tech CSE graduate " * 6,
        "preferred_job_titles": ["DevOps Engineer", "devops engineer", "Cloud Engineer"],
        "preferred_locations": ["Noida", "Remote"], "expected_salary_min": 600000, "expected_salary_max": 1000000,
        "salary_currency": "INR", "employment_preferences": {"employment_types": ["full_time"], "work_modes": ["hybrid", "remote"],
                                                              "notice_period_days": 0},
    }
    r = auth_client.put("/api/v1/profile", json=body)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["preferred_job_titles"] == ["DevOps Engineer", "Cloud Engineer"]
    assert p["employment_preferences"]["work_modes"] == ["hybrid", "remote"]
    assert float(p["expected_salary_max"]) == 1000000

    bad = auth_client.put("/api/v1/profile", json={**body, "expected_salary_min": 2000000})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "validation_error"


@pytest.mark.parametrize("section", list(SECTIONS))
def test_section_crud(auth_client, section):
    create, patch = SECTIONS[section]
    r = auth_client.post(f"/api/v1/profile/{section}", json=create)
    assert r.status_code == 201, r.text
    item = r.json()
    r = auth_client.put(f"/api/v1/profile/{section}/{item['id']}", json={**create, **patch})
    assert r.status_code == 200, r.text
    for k, v in patch.items():
        assert r.json()[k] == v
    assert len(auth_client.get("/api/v1/profile").json()[section]) == 1
    assert auth_client.delete(f"/api/v1/profile/{section}/{item['id']}").status_code == 204
    assert auth_client.get("/api/v1/profile").json()[section] == []
    assert auth_client.delete(f"/api/v1/profile/{section}/{item['id']}").status_code == 404


def test_section_validation(auth_client):
    r = auth_client.post("/api/v1/profile/experience", json={"company": "A", "title": "B", "start_date": "2024-05-01", "end_date": "2024-01-01"})
    assert r.status_code == 422
    r = auth_client.post("/api/v1/profile/projects", json={"name": "X", "url": "javascript:alert(1)"})
    assert r.status_code == 422
    r = auth_client.post("/api/v1/profile/education", json={"institution": "X", "degree": "Y", "unexpected": 1})
    assert r.status_code == 422


def test_skills_with_honest_proficiency(auth_client):
    r = auth_client.post("/api/v1/profile/skills", json={"skill_name": "Python", "category": "Language", "proficiency": "verified",
                                                         "years_experience": 2, "evidence": "Automation scripts at internship"})
    assert r.status_code == 201, r.text
    python_id = r.json()["id"]
    assert auth_client.post("/api/v1/profile/skills", json={"skill_name": "Akamai", "proficiency": "practical_exposure"}).status_code == 201
    assert auth_client.post("/api/v1/profile/skills", json={"skill_name": "Kubernetes", "proficiency": "learning"}).status_code == 201

    dup = auth_client.post("/api/v1/profile/skills", json={"skill_name": "  python ", "proficiency": "learning"})
    assert dup.status_code == 409

    r = auth_client.put(f"/api/v1/profile/skills/{python_id}", json={"skill_name": "Python", "proficiency": "practical_exposure"})
    assert r.json()["proficiency"] == "practical_exposure"

    skills = auth_client.get("/api/v1/profile").json()["skills"]
    assert [s["skill_name"] for s in skills] == ["Akamai", "Kubernetes", "Python"]
    assert {s["proficiency"] for s in skills} == {"practical_exposure", "learning"}

    found = auth_client.get("/api/v1/skills", params={"q": "kube"}).json()
    assert found[0]["name"] == "Kubernetes"

    hits = auth_client.get("/api/v1/search", params={"q": "akam"}).json()["results"]
    assert any(h["type"] == "skill" and h["title"] == "Akamai" for h in hits)

    assert auth_client.delete(f"/api/v1/profile/skills/{python_id}").status_code == 204


def test_cannot_touch_another_users_entries(auth_client):
    item = auth_client.post("/api/v1/profile/achievements", json={"title": "Mine"}).json()

    # A second account created directly (registration is closed after the owner signs up).
    with SessionLocal() as db:
        other = UserRepository(db).create(email="intruder@example.com", full_name="Intruder", password_hash=hash_password(PASSWORD))
        ProfileRepository(db).create(other.id, full_name="Intruder")
        db.commit()

    from app.main import app

    with TestClient(app) as intruder:
        assert intruder.post("/api/v1/auth/login", json={"email": "intruder@example.com", "password": PASSWORD}).status_code == 200
        headers = {"X-CSRF-Token": intruder.cookies.get("jobpilot_csrf")}
        r = intruder.put(f"/api/v1/profile/achievements/{item['id']}", json={"title": "Hijacked"}, headers=headers)
        assert r.status_code == 404
        assert intruder.delete(f"/api/v1/profile/achievements/{item['id']}", headers=headers).status_code == 404

    assert auth_client.get("/api/v1/profile").json()["achievements"][0]["title"] == "Mine"
