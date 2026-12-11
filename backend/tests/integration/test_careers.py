"""Career goals API: CRUD, single primary goal, templates, honest coverage, comparison, ownership."""

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.repositories.profiles import ProfileRepository
from app.repositories.users import UserRepository
from tests.integration.conftest import PASSWORD


def _goal(client, title="Cloud Engineer", **kw):
    body = {"title": title, "priority": 2, "skills": [
        {"skill_name": "Linux", "required_level": "verified"},
        {"skill_name": "AWS", "required_level": "practical_exposure"},
        {"skill_name": "Kubernetes", "importance": "optional", "required_level": "learning"},
    ], **kw}
    r = client.post("/api/v1/career-goals", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_first_goal_becomes_primary_and_coverage_uses_profile_only(auth_client):
    auth_client.post("/api/v1/profile/skills", json={"skill_name": "Linux", "proficiency": "verified"})
    auth_client.post("/api/v1/profile/skills", json={"skill_name": "AWS", "proficiency": "learning"})
    g = _goal(auth_client)
    assert g["is_primary"] is True
    skills = {s["skill_name"]: s for s in g["skills"]}
    assert skills["Linux"]["current_level"] == "verified" and skills["Linux"]["gap"] == 0
    assert skills["AWS"]["current_level"] == "learning" and skills["AWS"]["gap"] == 1
    assert skills["Kubernetes"]["current_level"] == "none"
    assert g["coverage"] == {"required_total": 2, "required_met": 1, "percent": 50, "high_gaps": 0}


def test_only_one_primary_goal(auth_client):
    a = _goal(auth_client, "Cloud Engineer")
    b = _goal(auth_client, "DevOps Engineer")
    assert b["is_primary"] is False
    r = auth_client.post(f"/api/v1/career-goals/{b['id']}/make-primary")
    assert r.json()["is_primary"] is True
    goals = {g["id"]: g["is_primary"] for g in auth_client.get("/api/v1/career-goals").json()}
    assert goals == {a["id"]: False, b["id"]: True}


def test_duplicate_title_rejected_case_insensitively(auth_client):
    _goal(auth_client, "Cloud Engineer")
    r = auth_client.post("/api/v1/career-goals", json={"title": "cloud engineer"})
    assert r.status_code == 409


def test_replace_skills_and_validation(auth_client):
    g = _goal(auth_client)
    r = auth_client.put(f"/api/v1/career-goals/{g['id']}/skills", json={"skills": [{"skill_name": "Python", "required_level": "verified"}]})
    assert [s["skill_name"] for s in r.json()["skills"]] == ["Python"]
    bad = auth_client.put(f"/api/v1/career-goals/{g['id']}/skills", json={"skills": [{"skill_name": "AWS"}, {"skill_name": "aws"}]})
    assert bad.status_code == 422
    bad = auth_client.put(f"/api/v1/career-goals/{g['id']}/skills", json={"skills": [{"skill_name": "AWS", "required_level": "expert"}]})
    assert bad.status_code == 422


def test_templates_and_comparison(auth_client):
    templates = auth_client.get("/api/v1/career-goals/templates").json()
    keys = {t["key"] for t in templates}
    assert {"cloud_engineer", "devops_engineer", "cdn_waf_engineer", "backend_engineer"} <= keys
    r = auth_client.post("/api/v1/career-goals/from-template", json={"template_key": "cloud_engineer"})
    assert r.status_code == 201
    g = r.json()
    assert g["template_key"] == "cloud_engineer" and len(g["skills"]) >= 5
    assert next(t for t in auth_client.get("/api/v1/career-goals/templates").json() if t["key"] == "cloud_engineer")["already_added"]
    auth_client.post("/api/v1/career-goals/from-template", json={"template_key": "backend_engineer"})
    comparison = auth_client.get("/api/v1/career-goals/compare").json()
    assert {c["title"] for c in comparison} == {"Cloud Engineer", "Backend Engineer"}
    assert all("percent" in c["coverage"] for c in comparison)


def test_update_and_delete_keeps_roadmaps(auth_client):
    g = _goal(auth_client)
    r = auth_client.put(f"/api/v1/career-goals/{g['id']}", json={"title": "Cloud Engineer", "priority": 1, "status": "paused",
                                                                  "target_date": "2027-06-30"})
    assert r.json()["status"] == "paused" and r.json()["target_date"] == "2027-06-30"
    rm = auth_client.post("/api/v1/roadmaps", json={"mode": "blank", "title": "My plan", "goal_id": g["id"]}).json()
    assert auth_client.delete(f"/api/v1/career-goals/{g['id']}").status_code == 204
    assert auth_client.get(f"/api/v1/roadmaps/{rm['id']}").json()["goal_id"] is None


def test_other_users_goals_are_invisible(auth_client):
    g = _goal(auth_client)
    with SessionLocal() as db:
        other = UserRepository(db).create(email="intruder@example.com", full_name="Intruder", password_hash=hash_password(PASSWORD))
        ProfileRepository(db).create(other.id, full_name="Intruder")
        db.commit()
    from app.main import app

    with TestClient(app) as intruder:
        intruder.post("/api/v1/auth/login", json={"email": "intruder@example.com", "password": PASSWORD})
        h = {"X-CSRF-Token": intruder.cookies.get("jobpilot_csrf")}
        assert intruder.get(f"/api/v1/career-goals/{g['id']}").status_code == 404
        assert intruder.delete(f"/api/v1/career-goals/{g['id']}", headers=h).status_code == 404
        assert intruder.get("/api/v1/career-goals").json() == []
