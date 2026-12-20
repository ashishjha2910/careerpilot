"""JobPilot (Step 7): import, de-duplication, matching, triage, resumes, approvals, tracker, Gmail, ownership, CSRF."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.page_import import ImportBlocked, PageJob
from app.core.security import hash_password
from app.database.models import EmailAccount, EmailSyncHistory, Job, OAuthState, User
from app.database.session import SessionLocal
from app.repositories.profiles import ProfileRepository
from app.repositories.users import UserRepository
from tests.integration.conftest import PASSWORD

JD = """Backend Engineer

Requirements
- 1+ years of experience with Python
- SQL and PostgreSQL
- Docker

Nice to have
- Kubernetes

Location: Bengaluru. Bachelor's degree required.
"""


@pytest.fixture(autouse=True)
def _reset_limiters():
    from app.api.v1.endpoints import jobpilot

    for lim in (jobpilot.import_limiter, jobpilot.sync_limiter, jobpilot.ai_limiter):
        lim.reset()
    yield


@pytest.fixture()
def tmp_storage(tmp_path):
    from app.main import app

    settings = get_settings().model_copy(update={"storage_dir": tmp_path})
    app.dependency_overrides[get_settings] = lambda: settings
    yield tmp_path
    app.dependency_overrides.pop(get_settings, None)


def _profile(client):
    for name, level in (("Python", "verified"), ("SQL", "verified"), ("Docker", "practical_exposure"), ("Kubernetes", "learning")):
        assert client.post("/api/v1/profile/skills", json={"skill_name": name, "proficiency": level}).status_code == 201
    assert client.post("/api/v1/profile/experience", json={
        "company": "Times Internet", "title": "Infrastructure Intern", "employment_type": "full_time",
        "start_date": "2023-01-01", "end_date": "2025-01-01",
        "highlights": ["Automated DNS checks in Python", "Containerised tools with Docker"]}).status_code == 201
    assert client.post("/api/v1/profile/education", json={"institution": "Uni", "degree": "B.Tech", "start_date": "2019-08-01",
                                                          "end_date": "2023-06-30"}).status_code == 201
    assert client.put("/api/v1/profile", json={"full_name": "Owner Person", "preferred_locations": ["Bengaluru"]}).status_code == 200


def _import(client, **kw):
    body = {"mode": "text", "title": "Backend Engineer", "company_name": "Acme", "location": "Bengaluru", "description": JD, **kw}
    r = client.post("/api/v1/jobs/import", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _intruder():
    with SessionLocal() as db:
        other = UserRepository(db).create(email="intruder@example.com", full_name="Intruder", password_hash=hash_password(PASSWORD))
        ProfileRepository(db).create(other.id, full_name="Intruder")
        db.commit()
    from app.main import app

    c = TestClient(app)
    assert c.post("/api/v1/auth/login", json={"email": "intruder@example.com", "password": PASSWORD}).status_code == 200
    c.headers.update({"X-CSRF-Token": c.cookies.get("jobpilot_csrf", "")})
    return c


# ===================================================================== jobs
def test_import_scores_and_explains(auth_client):
    _profile(auth_client)
    out = _import(auth_client)
    assert out["created"] is True
    job = auth_client.get(f"/api/v1/jobs/{out['job_id']}").json()
    req = {s["name"]: (s["requirement"], s["profile_level"]) for s in job["skills"]}
    assert req["Python"] == ("mandatory", "verified")
    assert req["Kubernetes"] == ("preferred", "learning")
    m = job["match"]
    assert m["hard_eligibility_passed"] is True
    assert m["overall"] >= 70 and m["recommendation"] in ("strong_match", "worth_reviewing")
    assert any(r.startswith("Skills:") for r in m["reasons"]) and any(r.startswith("Location:") for r in m["reasons"])
    assert job["status"] == "recommended" and job["experience_min_years"] == 1


def test_duplicates_detected_by_text_and_url(auth_client):
    # fingerprint() ignores descriptions under 200 normalised characters, so use a full-length posting here.
    long_jd = JD + "\nAbout the team\n" + "We build and run reliable backend services used by millions of readers every day. " * 3
    first = _import(auth_client, description=long_jd)
    again = _import(auth_client, description=long_jd + "\n")  # same text (whitespace differs) -> same fingerprint
    assert again["created"] is False and again["job_id"] == first["job_id"]

    a = _import(auth_client, title="SRE", company_name="Beta", url="https://www.linkedin.com/jobs/view/3912345678/?trackingId=x",
                description="Site reliability role. " * 5)
    b = _import(auth_client, title="SRE", company_name="Beta", url="https://linkedin.com/comm/jobs/view/3912345678",
                description="Different wording for the same posting. " * 5)
    assert a["created"] and not b["created"] and a["job_id"] == b["job_id"]
    assert auth_client.get("/api/v1/jobs").json()["total"] == 2


def test_import_url_uses_page_and_blocks_portals(auth_client, monkeypatch):
    r = auth_client.post("/api/v1/jobs/import", json={"mode": "url", "url": "https://www.naukri.com/job-listings-dev-123456789012"})
    assert r.status_code == 422 and "login" in r.json()["error"]["message"]

    def fake(url):
        if "blocked" in url:
            raise ImportBlocked("The site's robots.txt asks automated tools not to fetch this page.")
        return PageJob(url=url, title="Platform Engineer", company="Gamma", location="Pune", description=JD * 3)
    monkeypatch.setattr("app.services.jobs.import_page", fake)
    ok = auth_client.post("/api/v1/jobs/import", json={"mode": "url", "url": "https://careers.gamma.com/jobs/1"}).json()
    job = auth_client.get(f"/api/v1/jobs/{ok['job_id']}").json()
    assert job["source"] == "company_portal" and job["company_name"] == "Gamma" and job["has_description"]
    bad = auth_client.post("/api/v1/jobs/import", json={"mode": "url", "url": "https://careers.gamma.com/blocked"})
    assert bad.status_code == 422 and "robots" in bad.json()["error"]["message"]


def test_import_validation_and_csrf(auth_client, client):
    assert auth_client.post("/api/v1/jobs/import", json={"mode": "url", "url": "javascript:alert(1)"}).status_code == 422
    assert auth_client.post("/api/v1/jobs/import", json={"mode": "text", "title": "X", "company_name": "Y",
                                                          "description": JD, "status": "applied"}).status_code == 422
    r = client.post("/api/v1/jobs/import", json={"mode": "text", "title": "X", "company_name": "Y", "description": JD},
                    headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 403


def test_list_filters_sort_triage_delete(auth_client):
    _profile(auth_client)
    good = _import(auth_client)["job_id"]
    weak = _import(auth_client, title="Senior Rust Engineer", company_name="Zeta", location="Berlin",
                   description="Requirements\n- 8+ years of Rust and Scala\n- Kafka\n" + "We build streaming systems. " * 10)["job_id"]
    items = auth_client.get("/api/v1/jobs?sort=score").json()["items"]
    assert [i["id"] for i in items] == [good, weak]
    assert auth_client.get("/api/v1/jobs?q=rust").json()["total"] == 1
    assert auth_client.get("/api/v1/jobs?min_score=70").json()["total"] == 1
    assert auth_client.get("/api/v1/jobs?source=manual&sort=company&limit=1").json()["items"][0]["company_name"] == "Acme"

    weak_detail = auth_client.get(f"/api/v1/jobs/{weak}").json()
    assert weak_detail["match"]["hard_eligibility_passed"] is False and weak_detail["match"]["overall"] < 70

    assert auth_client.put(f"/api/v1/jobs/{good}/status", json={"status": "saved"}).json()["status"] == "saved"
    assert auth_client.put(f"/api/v1/jobs/{good}/status", json={"status": "applied"}).status_code == 422
    assert auth_client.get("/api/v1/jobs?status=saved").json()["total"] == 1
    assert auth_client.put(f"/api/v1/jobs/{good}/status", json={"status": "discovered"}).json()["status"] == "recommended"

    assert auth_client.post("/api/v1/jobs/rescore").json() == {"rescored": 2}
    assert auth_client.delete(f"/api/v1/jobs/{weak}").status_code == 204
    assert auth_client.get(f"/api/v1/jobs/{weak}").status_code == 404


def test_learning_never_promotes_and_profile_unchanged(auth_client):
    _profile(auth_client)
    before = auth_client.get("/api/v1/profile").json()["skills"]
    _import(auth_client)
    after = auth_client.get("/api/v1/profile").json()["skills"]
    assert {(s["skill_name"], s["proficiency"]) for s in before} == {(s["skill_name"], s["proficiency"]) for s in after}


# ===================================================================== resumes
def test_resume_generate_edit_export(auth_client, tmp_storage):
    _profile(auth_client)
    job_id = _import(auth_client)["job_id"]
    r = auth_client.post("/api/v1/resumes", json={"job_id": job_id})
    assert r.status_code == 201, r.text
    res = r.json()
    names = [s["name"] for s in res["content"]["skills"]]
    assert "Kubernetes" not in names and {"Python", "SQL", "Docker"} <= set(names)  # learning-level skills never listed
    assert res["version"] == 1 and res["ats"]["coverage"] > 0
    kube = next(k for k in res["ats"]["keywords"] if k["name"] == "Kubernetes")
    assert kube["status"] == "learning_only"
    assert auth_client.get(f"/api/v1/jobs/{job_id}").json()["status"] == "resume_ready"

    bad = auth_client.put(f"/api/v1/resumes/{res['id']}", json={"skills": ["Python", "Kubernetes"]})
    assert bad.status_code == 422
    assert auth_client.put(f"/api/v1/resumes/{res['id']}", json={"skills": ["Rust"]}).status_code == 422
    assert auth_client.put(f"/api/v1/resumes/{res['id']}", json={"project_order": ["Invented project"]}).status_code == 422
    ok = auth_client.put(f"/api/v1/resumes/{res['id']}", json={"skills": ["Python"], "summary": "Infra-minded engineer.",
                                                               "experience_bullets": {"0": ["Automated DNS checks in Python"]}})
    assert ok.status_code == 200 and [s["name"] for s in ok.json()["content"]["skills"]] == ["Python"]

    for fmt, magic, ctype in (("pdf", b"%PDF", "application/pdf"), ("docx", b"PK", "wordprocessingml")):
        d = auth_client.get(f"/api/v1/resumes/{res['id']}/download?format={fmt}")
        assert d.status_code == 200 and d.content.startswith(magic) and ctype in d.headers["content-type"]
        assert str(tmp_storage) not in d.headers.get("content-disposition", "")
    detail = auth_client.get(f"/api/v1/resumes/{res['id']}").json()
    assert detail["has_pdf"] and detail["has_docx"] and "pdf_path" not in json.dumps(detail)
    assert auth_client.get(f"/api/v1/resumes/{res['id']}/download?format=exe").status_code == 422

    v2 = auth_client.post("/api/v1/resumes", json={"job_id": job_id}).json()
    assert v2["version"] == 2
    assert [x["version"] for x in auth_client.get(f"/api/v1/resumes?job_id={job_id}").json()] == [2, 1]
    assert auth_client.delete(f"/api/v1/resumes/{v2['id']}").status_code == 204


def test_resume_needs_profile_content_and_ai_off(auth_client):
    assert auth_client.post("/api/v1/resumes", json={}).status_code == 422  # empty profile
    _profile(auth_client)
    res = auth_client.post("/api/v1/resumes", json={}).json()
    assert res["job_id"] is None and res["ats"] is None
    r = auth_client.post(f"/api/v1/resumes/{res['id']}/ai-summary", json={"consent_to_send": True})
    assert r.status_code == 422 and "off" in r.json()["error"]["message"].lower()
    assert auth_client.post(f"/api/v1/resumes/{res['id']}/ai-summary", json={"consent_to_send": False}).status_code == 422


def test_ai_summary_with_fake_provider(auth_client):
    from app.services.resumes import ResumeService

    _profile(auth_client)
    rid = auth_client.post("/api/v1/resumes", json={}).json()["id"]

    class FakeLLM:
        def suggest_summary(self, facts, job):
            assert "Python" in facts and "Kubernetes" not in facts.split("Skills (practical or verified):")[1].split("\n")[0]
            return "Engineer with Python and Docker experience."

    settings = get_settings().model_copy(update={"llm_provider": "anthropic", "llm_api_key": "k"})
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "owner@example.com"))
        out = ResumeService(db, user, settings).ai_summary(uuid.UUID(rid), None, client=FakeLLM())
    assert out["suggestion"].startswith("Engineer") and "nothing was saved" in out["note"]
    assert auth_client.get(f"/api/v1/resumes/{rid}").json()["content"]["summary"] != out["suggestion"]


# ===================================================================== approvals + tracker
def test_approval_flow_never_sends(auth_client, tmp_storage):
    _profile(auth_client)
    job_id = _import(auth_client)["job_id"]
    resume_id = auth_client.post("/api/v1/resumes", json={"job_id": job_id}).json()["id"]

    app = auth_client.post("/api/v1/applications", json={"job_id": job_id})
    assert app.status_code == 201, app.text
    a = app.json()
    assert a["status"] == "awaiting_approval" and a["resume_id"] == resume_id and a["approved_at"] is None
    assert auth_client.post("/api/v1/applications", json={"job_id": job_id}).status_code == 409
    assert [x["id"] for x in auth_client.get("/api/v1/applications/approvals").json()] == [a["id"]]

    # can't mark applied before approving
    assert auth_client.post(f"/api/v1/applications/{a['id']}/applied", json={}).status_code == 422
    # checklist must be confirmed
    assert auth_client.post(f"/api/v1/applications/{a['id']}/approve", json={"resume_reviewed": True, "details_checked": False}).status_code == 422
    ok = auth_client.post(f"/api/v1/applications/{a['id']}/approve", json={"resume_reviewed": True, "details_checked": True}).json()
    assert ok["approved_at"] and ok["status"] == "awaiting_approval"  # approved, but nothing was submitted
    board = {c["key"]: c["items"] for c in auth_client.get("/api/v1/applications/board").json()["columns"]}
    assert [i["id"] for i in board["ready"]] == [a["id"]] and board["awaiting_approval"] == []

    future = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    assert auth_client.post(f"/api/v1/applications/{a['id']}/applied", json={"applied_at": future}).status_code == 422
    applied = auth_client.post(f"/api/v1/applications/{a['id']}/applied", json={}).json()
    assert applied["status"] == "applied" and applied["applied_at"]
    assert auth_client.get(f"/api/v1/jobs/{job_id}").json()["status"] == "applied"

    iv = auth_client.put(f"/api/v1/applications/{a['id']}/status", json={"status": "interview", "note": "Round 1"}).json()
    assert iv["status"] == "interview"
    fu = auth_client.post(f"/api/v1/applications/{a['id']}/events", json={"event_type": "follow_up_set", "scheduled_for": future})
    assert fu.status_code == 201 and fu.json()["next_follow_up_at"]
    events = [e["event_type"] for e in fu.json()["events"]]
    assert events[0] == "follow_up_set" and "status_change" in events and "document_attached" in events
    assert auth_client.post(f"/api/v1/applications/{a['id']}/events", json={"event_type": "interview_scheduled"}).status_code == 422
    assert auth_client.put(f"/api/v1/applications/{a['id']}/status", json={"status": "withdrawn"}).json()["status"] == "withdrawn"
    board = {c["key"]: c["items"] for c in auth_client.get("/api/v1/applications/board").json()["columns"]}
    assert [i["id"] for i in board["closed"]] == [a["id"]]


def test_send_back_and_applied_outside(auth_client):
    _profile(auth_client)
    job_id = _import(auth_client)["job_id"]
    a = auth_client.post("/api/v1/applications", json={"job_id": job_id}).json()
    assert a["resume_id"] is None
    assert auth_client.post(f"/api/v1/applications/{a['id']}/approve",
                            json={"resume_reviewed": True, "details_checked": True}).status_code == 422  # no resume yet
    back = auth_client.post(f"/api/v1/applications/{a['id']}/send-back", json={"note": "Tailor first"}).json()
    assert back["status"] == "saved"
    assert auth_client.put(f"/api/v1/applications/{a['id']}/status", json={"status": "interview"}).status_code == 422
    outside = auth_client.post(f"/api/v1/applications/{a['id']}/applied", json={"applied_outside": True,
                                                                               "applied_at": "2026-01-10T10:00:00Z"}).json()
    assert outside["status"] == "applied" and outside["approved_at"] is None
    assert any("outside" in (e["note"] or "") for e in outside["events"])


# ===================================================================== ownership
def test_other_user_gets_404_everywhere(auth_client, tmp_storage):
    _profile(auth_client)
    job_id = _import(auth_client)["job_id"]
    rid = auth_client.post("/api/v1/resumes", json={"job_id": job_id}).json()["id"]
    aid = auth_client.post("/api/v1/applications", json={"job_id": job_id}).json()["id"]
    intruder = _intruder()
    try:
        assert intruder.get(f"/api/v1/jobs/{job_id}").status_code == 404
        assert intruder.put(f"/api/v1/jobs/{job_id}/status", json={"status": "saved"}).status_code == 404
        assert intruder.delete(f"/api/v1/jobs/{job_id}").status_code == 404
        assert intruder.get(f"/api/v1/resumes/{rid}").status_code == 404
        assert intruder.get(f"/api/v1/resumes/{rid}/download?format=pdf").status_code == 404
        assert intruder.post("/api/v1/resumes", json={"job_id": job_id}).status_code == 404
        assert intruder.post("/api/v1/applications", json={"job_id": job_id}).status_code == 404
        assert intruder.get(f"/api/v1/applications/{aid}").status_code == 404
        assert intruder.post(f"/api/v1/applications/{aid}/approve", json={"resume_reviewed": True, "details_checked": True}).status_code == 404
        assert intruder.get("/api/v1/jobs").json()["total"] == 0
        assert intruder.get("/api/v1/applications/board").json()["columns"][0]["items"] == []
    finally:
        intruder.close()


# ===================================================================== Gmail
def test_gmail_not_configured(auth_client):
    st = auth_client.get("/api/v1/integrations/gmail").json()
    assert st["configured"] is False and st["connected"] is False
    assert auth_client.post("/api/v1/integrations/gmail/connect").status_code == 422
    assert auth_client.post("/api/v1/integrations/gmail/sync", json={"days": 7}).status_code == 422
    r = auth_client.get("/api/v1/integrations/gmail/callback?state=nope&code=x", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].endswith("/integrations?gmail=invalid")
    states = {i["key"]: i["state"] for i in auth_client.get("/api/v1/integrations/status").json()["integrations"]}
    assert states["linkedin"] == "needs_gmail" and states["manual"] == "available"


def test_gmail_callback_without_session_redirects(client):
    r = client.get("/api/v1/integrations/gmail/callback?state=x&code=y", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].endswith("gmail=signin")


class FakeGmail:
    """Stands in for app.integrations.gmail.GmailClient: no network."""

    def __init__(self):
        self.revoked = []
        self.html = ('<a href="https://www.linkedin.com/comm/jobs/view/3911111111/">Backend Engineer</a><p>Acme · Bengaluru</p>'
                     '<a href="https://www.linkedin.com/comm/jobs/view/3922222222/">Data Engineer</a><p>Beta · Remote</p>')

    def authorization_url(self, state, challenge):
        self.state = state
        return f"https://accounts.google.com/o/oauth2/v2/auth?state={state}&code_challenge={challenge}"

    def exchange_code(self, code, verifier):
        from app.integrations.gmail import Tokens

        assert code == "good-code" and len(verifier) >= 43
        return Tokens("access-1", "refresh-1", 3600, "https://www.googleapis.com/auth/gmail.readonly openid email", "me@gmail.com")

    def refresh(self, rt):
        from app.integrations.gmail import Tokens

        return Tokens("access-2", rt, 3600, "", None)

    def list_alert_messages(self, token, days, max_messages):
        return ["m1", "m2"]

    def get_message(self, token, mid):
        return {"id": mid, "sender": "LinkedIn <jobalerts-noreply@linkedin.com>", "subject": "Jobs", "html": self.html, "text": None}

    def revoke(self, token):
        self.revoked.append(token)

    def profile_email(self, token):
        return "me@gmail.com"


def test_gmail_connect_sync_disconnect_with_fake_client(auth_client):
    from app.services.gmail import GmailService

    settings = get_settings().model_copy(update={"google_client_id": "cid", "google_client_secret": "sec",
                                                 "token_encryption_key": Fernet.generate_key().decode()})
    fake = FakeGmail()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "owner@example.com"))
        svc = GmailService(db, user, settings, client=fake)
        url = svc.start_connect(None)
        db.commit()
        assert "code_challenge=" in url
        row = db.scalar(select(OAuthState))
        assert row.state_hash != fake.state and b"verifier" not in row.encrypted_code_verifier  # only hashes / ciphertext stored

        assert svc.finish_connect("wrong-state", "good-code", None, None) == "invalid"
        assert svc.finish_connect(fake.state, "good-code", None, None) == "connected"
        db.commit()
        assert svc.finish_connect(fake.state, "good-code", None, None) == "invalid"  # single use
        acc = db.scalar(select(EmailAccount))
        assert acc.email_address == "me@gmail.com" and acc.status == "connected"
        assert b"access-1" not in acc.encrypted_access_token and b"refresh-1" not in acc.encrypted_refresh_token

        result = svc.sync(7, None)
        db.commit()
        assert result["status"] == "success" and result["messages_scanned"] == 2
        assert result["jobs_found"] == 4 and result["jobs_created"] == 2 and result["duplicates_skipped"] == 2
        jobs = list(db.scalars(select(Job).where(Job.user_id == user.id)))
        assert {j.company_name for j in jobs} == {"Acme", "Beta"} and all(j.description_status == "missing" for j in jobs)

        again = svc.sync(7, None)
        db.commit()
        assert again["jobs_created"] == 0 and again["duplicates_skipped"] == 4

        status = svc.status()
        assert status["connected"] and status["email_address"] == "me@gmail.com" and len(status["history"]) == 2
        assert "token" not in json.dumps(status, default=str).lower()

        svc.disconnect(None)
        db.commit()
        acc = db.scalar(select(EmailAccount))
        assert acc.status == "disconnected" and acc.encrypted_refresh_token is None and fake.revoked == ["refresh-1"]
        assert db.scalar(select(EmailSyncHistory).limit(1)) is not None

    # The API never exposes tokens either.
    body = auth_client.get("/api/v1/integrations/gmail").text
    assert "refresh-1" not in body and "access-1" not in body
    export = auth_client.get("/api/v1/export").text
    assert "encrypted_refresh_token" not in export and "refresh-1" not in export and "me@gmail.com" in export


def test_gmail_expired_state_rejected(auth_client):
    from app.services.gmail import GmailService

    settings = get_settings().model_copy(update={"google_client_id": "cid", "google_client_secret": "sec",
                                                 "token_encryption_key": Fernet.generate_key().decode()})
    fake = FakeGmail()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "owner@example.com"))
        svc = GmailService(db, user, settings, client=fake)
        svc.start_connect(None)
        row = db.scalar(select(OAuthState))
        row.created_at = datetime.now(UTC) - timedelta(minutes=30)
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
        assert svc.finish_connect(fake.state, "good-code", None, None) == "invalid"
        assert svc.finish_connect(None, None, "access_denied", None) == "invalid"


# ---------------------------------------------------------------- Gmail sync runs in the background
def _connected_gmail(settings):
    """Connect Gmail for the owner through the fake client; returns (fake, user_id)."""
    from app.services.gmail import GmailService

    fake = FakeGmail()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "owner@example.com"))
        svc = GmailService(db, user, settings, client=fake)
        svc.start_connect(None)
        db.commit()
        assert svc.finish_connect(fake.state, "good-code", None, None) == "connected"
        db.commit()
        return fake, user.id


def _gmail_settings():
    return get_settings().model_copy(update={"google_client_id": "cid", "google_client_secret": "sec",
                                             "token_encryption_key": Fernet.generate_key().decode()})


def test_background_sync_finishes_the_started_row(auth_client):
    from app.services.gmail import GmailService, run_sync_in_background

    settings = _gmail_settings()
    fake, uid = _connected_gmail(settings)
    with SessionLocal() as db:
        svc = GmailService(db, db.get(User, uid), settings, client=fake)
        hist_id = svc.start_sync(7).id
        assert svc.get_sync(hist_id)["status"] == "running"
    run_sync_in_background(uid, hist_id, settings, None, client=fake)
    with SessionLocal() as db:
        row = db.get(EmailSyncHistory, hist_id)
        assert row.status == "success" and row.jobs_created == 2 and row.finished_at is not None


def test_background_sync_crash_is_recorded_not_left_running(auth_client):
    from app.services.gmail import GmailService, run_sync_in_background

    settings = _gmail_settings()
    fake, uid = _connected_gmail(settings)

    class Exploding(FakeGmail):
        def list_alert_messages(self, *a, **k):
            raise RuntimeError("bug")

    with SessionLocal() as db:
        hist_id = GmailService(db, db.get(User, uid), settings, client=fake).start_sync(7).id
    run_sync_in_background(uid, hist_id, settings, None, client=Exploding())  # must not raise
    with SessionLocal() as db:
        row = db.get(EmailSyncHistory, hist_id)
        assert row.status == "failed" and "unexpectedly" in row.error_message and row.finished_at is not None


def test_sync_endpoint_returns_202_and_can_be_polled(auth_client, monkeypatch):
    from app.api.deps import get_settings as dep_settings
    from app.api.v1.endpoints import jobpilot
    from app.main import app

    settings = _gmail_settings()
    _connected_gmail(settings)
    started = []
    monkeypatch.setattr(jobpilot, "run_sync_in_background", lambda *args: started.append(args))
    app.dependency_overrides[dep_settings] = lambda: settings
    try:
        r = auth_client.post("/api/v1/integrations/gmail/sync", json={"days": 7})
        assert r.status_code == 202 and r.json()["status"] == "running"
        sync_id = r.json()["id"]
        assert len(started) == 1 and str(started[0][1]) == sync_id  # handed to the background task
        assert auth_client.get(f"/api/v1/integrations/gmail/syncs/{sync_id}").json()["status"] == "running"
        assert auth_client.post("/api/v1/integrations/gmail/sync", json={"days": 7}).status_code == 409  # no overlap
        assert auth_client.get(f"/api/v1/integrations/gmail/syncs/{uuid.uuid4()}").status_code == 404
    finally:
        app.dependency_overrides.pop(dep_settings, None)
