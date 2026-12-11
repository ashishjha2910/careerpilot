"""Projects & Certifications API (Step 5): CRUD, validation, filters, pagination, skills, verification, ownership."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.repositories.profiles import ProfileRepository
from app.repositories.users import UserRepository
from tests.integration.conftest import PASSWORD

TODAY = date.today()


def _project(client, **kw):
    body = {"name": "DNS audit tool", "category": "personal", "status": "completed", "technologies": ["Python", "dnspython"],
            "skills": ["Python", "DNS"], "start_date": (TODAY - timedelta(days=60)).isoformat(),
            "completion_date": (TODAY - timedelta(days=10)).isoformat(), "repository_url": "https://github.com/me/dns-audit",
            "outcomes": ["Audited 1,200 domains in 3 minutes"], "achievements": ["Found 40 dangling CNAMEs"], **kw}
    r = client.post("/api/v1/projects", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _cert(client, **kw):
    body = {"name": "AWS Certified Cloud Practitioner", "issuer": "Amazon Web Services", "credential_id": "ABC-123",
            "issue_date": (TODAY - timedelta(days=100)).isoformat(), "expiry_date": (TODAY + timedelta(days=900)).isoformat(),
            "credential_url": "https://www.credly.com/badges/abc", "skills": ["AWS"], **kw}
    r = client.post("/api/v1/certifications", json=body)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------- projects
def test_project_crud(auth_client):
    p = _project(auth_client, is_featured=True, problem_statement="Manual DNS checks were slow", solution="Async resolver")
    assert p["status"] == "completed" and p["is_featured"] is True and p["repository_url"].startswith("https://")
    assert {s["name"] for s in p["skills"]} == {"Python", "DNS"}
    assert p["outcomes"] == ["Audited 1,200 domains in 3 minutes"] and p["achievements"] == ["Found 40 dangling CNAMEs"]

    got = auth_client.get(f"/api/v1/projects/{p['id']}").json()
    assert got["problem_statement"] == "Manual DNS checks were slow"

    upd = auth_client.put(f"/api/v1/projects/{p['id']}", json={"name": "DNS audit tool v2", "status": "archived", "skills": ["Python"],
                                                               "demo_url": "https://demo.example.com"}).json()
    assert upd["name"] == "DNS audit tool v2" and upd["status"] == "archived" and [s["name"] for s in upd["skills"]] == ["Python"]
    assert upd["repository_url"] is None  # PUT replaces the whole record

    assert auth_client.delete(f"/api/v1/projects/{p['id']}").status_code == 204
    assert auth_client.get(f"/api/v1/projects/{p['id']}").status_code == 404
    assert auth_client.delete(f"/api/v1/projects/{p['id']}").status_code == 404


def test_project_appears_in_profile_and_profile_api_still_works(auth_client):
    p = _project(auth_client)
    prof = auth_client.get("/api/v1/profile").json()
    entry = next(x for x in prof["projects"] if x["id"] == p["id"])
    assert entry["url"] == p["repository_url"] and entry["end_date"] == p["completion_date"]
    # Editing through the older profile endpoint must not wipe Step 5 fields.
    r = auth_client.put(f"/api/v1/profile/projects/{p['id']}", json={"name": "Renamed", "url": entry["url"]})
    assert r.status_code == 200
    after = auth_client.get(f"/api/v1/projects/{p['id']}").json()
    assert after["name"] == "Renamed" and after["status"] == "completed" and after["outcomes"] == p["outcomes"]


def test_profile_tab_project_with_end_date_still_works(auth_client):
    """Regression guard: projects created from My profile get a status consistent with their end date."""
    r = auth_client.post("/api/v1/profile/projects", json={"name": "Old project", "end_date": "2024-05-01"})
    assert r.status_code == 201, r.text
    assert auth_client.get(f"/api/v1/projects/{r.json()['id']}").json()["status"] == "completed"
    r2 = auth_client.post("/api/v1/profile/projects", json={"name": "Ongoing"})
    assert auth_client.get(f"/api/v1/projects/{r2.json()['id']}").json()["status"] == "in_progress"


@pytest.mark.parametrize("patch", [
    {"repository_url": "javascript:alert(1)"},
    {"demo_url": "file:///etc/passwd"},
    {"documentation_url": "ftp://x.example/doc"},
    {"status": "planning"},  # planning + completion date
    {"start_date": (TODAY - timedelta(days=5)).isoformat(), "completion_date": (TODAY - timedelta(days=10)).isoformat()},
    {"completion_date": (TODAY + timedelta(days=5)).isoformat()},
    {"status": "done"},
    {"category": "secret"},
    {"profile_id": "00000000-0000-0000-0000-000000000000"},  # mass assignment attempt
])
def test_project_validation(auth_client, patch):
    body = {"name": "x", "status": "completed", "completion_date": (TODAY - timedelta(days=1)).isoformat(), **patch}
    r = auth_client.post("/api/v1/projects", json=body)
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "validation_error"


def test_project_filters_search_sort_and_pagination(auth_client):
    _project(auth_client, name="Alpha", status="completed", is_featured=True, technologies=["Go"], skills=["Go"])
    _project(auth_client, name="Bravo", status="in_progress", completion_date=None, technologies=["Terraform"], skills=["Terraform"])
    _project(auth_client, name="Charlie", status="planning", completion_date=None, start_date=None, category="academic", skills=[])
    page = auth_client.get("/api/v1/projects").json()
    assert page["total"] == 3 and page["items"][0]["name"] == "Alpha"  # featured first by default
    assert [p["name"] for p in auth_client.get("/api/v1/projects", params={"status": "in_progress"}).json()["items"]] == ["Bravo"]
    assert auth_client.get("/api/v1/projects", params={"category": "academic"}).json()["total"] == 1
    assert auth_client.get("/api/v1/projects", params={"featured": True}).json()["total"] == 1
    assert [p["name"] for p in auth_client.get("/api/v1/projects", params={"q": "terra"}).json()["items"]] == ["Bravo"]
    skill_id = next(s["id"] for s in auth_client.get("/api/v1/projects", params={"q": "Alpha"}).json()["items"][0]["skills"])
    assert [p["name"] for p in auth_client.get("/api/v1/projects", params={"skill_id": skill_id}).json()["items"]] == ["Alpha"]
    p2 = auth_client.get("/api/v1/projects", params={"sort": "name", "limit": 2, "offset": 2}).json()
    assert p2["total"] == 3 and [p["name"] for p in p2["items"]] == ["Charlie"]
    assert auth_client.get("/api/v1/projects", params={"limit": 0}).status_code == 422
    assert auth_client.get("/api/v1/projects", params={"status": "bogus"}).status_code == 422


def test_skills_reuse_catalogue_and_never_change_proficiency(auth_client):
    auth_client.post("/api/v1/profile/skills", json={"skill_name": "Python", "proficiency": "learning"})
    _project(auth_client, skills=["python", "  Python ", "DNS"])
    _cert(auth_client, skills=["PYTHON"])
    with SessionLocal() as db:
        from sqlalchemy import text

        assert db.execute(text("SELECT count(*) FROM skills WHERE normalized_name = 'python'")).scalar() == 1
    skills = {s["skill_name"]: s["proficiency"] for s in auth_client.get("/api/v1/profile").json()["skills"]}
    assert skills == {"Python": "learning"}  # no promotion, no new profile skills


# ---------------------------------------------------------------- certifications
def test_certification_crud_and_status(auth_client):
    c = _cert(auth_client)
    assert c["is_verified"] is False and c["verified_at"] is None  # a URL alone verifies nothing
    assert c["status"] == "active" and c["days_until_expiry"] in (899, 900, 901)  # app timezone vs test clock
    assert [s["name"] for s in c["skills"]] == ["AWS"]
    upd = auth_client.put(f"/api/v1/certifications/{c['id']}", json={"name": c["name"], "issuer": "AWS",
                                                                     "expiry_date": (TODAY + timedelta(days=30)).isoformat()}).json()
    assert upd["issuer"] == "AWS" and upd["status"] == "expiring_soon" and upd["credential_url"] is None
    assert auth_client.get(f"/api/v1/certifications/{c['id']}").json()["name"] == c["name"]
    assert auth_client.delete(f"/api/v1/certifications/{c['id']}").status_code == 204
    assert auth_client.get(f"/api/v1/certifications/{c['id']}").status_code == 404


def test_verification_is_explicit_and_audited(auth_client, engine):
    c = _cert(auth_client)
    v = auth_client.put(f"/api/v1/certifications/{c['id']}/verification", json={"is_verified": True, "note": "Checked on Credly"}).json()
    assert v["is_verified"] is True and v["verified_at"] and v["verification_note"] == "Checked on Credly"
    # Editing other fields with is_verified still true keeps the original verification time.
    again = auth_client.put(f"/api/v1/certifications/{c['id']}", json={"name": c["name"], "is_verified": True,
                                                                       "verification_note": "Checked on Credly"}).json()
    assert again["verified_at"] == v["verified_at"]
    un = auth_client.put(f"/api/v1/certifications/{c['id']}/verification", json={"is_verified": False}).json()
    assert un["is_verified"] is False and un["verified_at"] is None
    from sqlalchemy import text

    with engine.connect() as conn:
        actions = [r[0] for r in conn.execute(text("SELECT action FROM audit_logs WHERE action LIKE 'certification.%' ORDER BY created_at"))]
    assert actions == ["certification.create", "certification.verify", "certification.update", "certification.unverify"]
    assert auth_client.put(f"/api/v1/certifications/{c['id']}/verification", json={"verified_at": "2020-01-01"}).status_code == 422


@pytest.mark.parametrize("patch", [
    {"issue_date": (TODAY + timedelta(days=3)).isoformat()},
    {"issue_date": (TODAY - timedelta(days=5)).isoformat(), "expiry_date": (TODAY - timedelta(days=10)).isoformat()},
    {"credential_url": "javascript:alert(1)"},
    {"credential_url": "file:///c:/secrets.txt"},
    {"verified_at": "2026-01-01T00:00:00Z"},
])
def test_certification_validation(auth_client, patch):
    r = auth_client.post("/api/v1/certifications", json={"name": "x", **patch})
    assert r.status_code == 422, r.text


def test_certification_filters_and_summary(auth_client):
    _cert(auth_client, name="Valid long", expiry_date=(TODAY + timedelta(days=500)).isoformat())
    _cert(auth_client, name="Soon", expiry_date=(TODAY + timedelta(days=20)).isoformat(), is_verified=True)
    _cert(auth_client, name="Expired", issue_date=(TODAY - timedelta(days=800)).isoformat(), expiry_date=(TODAY - timedelta(days=5)).isoformat())
    _cert(auth_client, name="Forever", expiry_date=None, issuer="Cisco")
    names = lambda params: [c["name"] for c in auth_client.get("/api/v1/certifications", params=params).json()["items"]]  # noqa: E731
    assert names({"status": "expired"}) == ["Expired"]
    assert names({"status": "expiring_soon"}) == ["Soon"]
    assert names({"status": "active"}) == ["Valid long"]
    assert names({"status": "no_expiry"}) == ["Forever"]
    assert names({"verified": True}) == ["Soon"]
    assert names({"q": "cisco"}) == ["Forever"]
    assert names({"sort": "expiry_date", "limit": 2}) == ["Expired", "Soon"]
    _project(auth_client, status="in_progress", completion_date=None, is_featured=True)
    s = auth_client.get("/api/v1/portfolio/summary").json()
    assert s["projects"]["total"] == 1 and s["projects"]["in_progress"] == 1 and s["projects"]["featured"] == 1
    assert s["certifications"] == {"total": 4, "valid": 3, "expiring_soon": 1, "expired": 1, "verified": 1, "unverified": 3}


# ---------------------------------------------------------------- ownership & auth
def test_cross_user_access_is_rejected(auth_client):
    p = _project(auth_client)
    c = _cert(auth_client)
    with SessionLocal() as db:
        other = UserRepository(db).create(email="intruder@example.com", full_name="Intruder", password_hash=hash_password(PASSWORD))
        ProfileRepository(db).create(other.id, full_name="Intruder")
        db.commit()
    from app.main import app

    with TestClient(app) as intruder:
        assert intruder.post("/api/v1/auth/login", json={"email": "intruder@example.com", "password": PASSWORD}).status_code == 200
        h = {"X-CSRF-Token": intruder.cookies.get("jobpilot_csrf")}
        for path in (f"/api/v1/projects/{p['id']}", f"/api/v1/certifications/{c['id']}"):
            assert intruder.get(path).status_code == 404
            assert intruder.delete(path, headers=h).status_code == 404
        assert intruder.put(f"/api/v1/projects/{p['id']}", json={"name": "Hijacked"}, headers=h).status_code == 404
        assert intruder.put(f"/api/v1/certifications/{c['id']}", json={"name": "Hijacked"}, headers=h).status_code == 404
        assert intruder.put(f"/api/v1/certifications/{c['id']}/verification", json={"is_verified": True}, headers=h).status_code == 404
        assert intruder.get("/api/v1/projects").json()["total"] == 0
        assert intruder.get("/api/v1/certifications").json()["total"] == 0
        assert intruder.get("/api/v1/portfolio/summary").json()["projects"]["total"] == 0
    assert auth_client.get(f"/api/v1/projects/{p['id']}").json()["name"] == "DNS audit tool"


def test_auth_and_csrf_required(client, auth_client):
    auth_client.headers.pop("X-CSRF-Token")
    assert auth_client.post("/api/v1/projects", json={"name": "x"}).status_code == 403
    assert auth_client.post("/api/v1/certifications", json={"name": "x"}).status_code == 403
    auth_client.cookies.clear()
    for path in ("/api/v1/projects", "/api/v1/certifications", "/api/v1/portfolio/summary"):
        assert auth_client.get(path).status_code == 401


def test_search_and_export_include_portfolio(auth_client):
    _project(auth_client, name="SSL expiry monitor")
    _cert(auth_client, name="CompTIA Security+")
    hits = auth_client.get("/api/v1/search", params={"q": "ssl"}).json()["results"]
    assert any(h["type"] == "project" for h in hits)
    hits = auth_client.get("/api/v1/search", params={"q": "comptia"}).json()["results"]
    assert any(h["type"] == "certification" for h in hits)
    export = auth_client.get("/api/v1/export").json()
    assert export["counts"]["project_skills"] == 2 and export["counts"]["certification_skills"] == 1
