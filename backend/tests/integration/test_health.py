from alembic.script import ScriptDirectory

from tests.integration.conftest import alembic_config


def test_health_reports_database_and_migration(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "ok"
    assert body["migration_revision"] == ScriptDirectory.from_config(alembic_config()).get_current_head()
    assert r.headers["X-Request-ID"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_openapi_lists_v1_routes(client):
    paths = client.get("/api/openapi.json").json()["paths"]
    for p in ["/api/v1/health", "/api/v1/auth/login", "/api/v1/profile", "/api/v1/profile/experience/{item_id}",
              "/api/v1/dashboard/summary", "/api/v1/integrations/status", "/api/v1/career-goals", "/api/v1/roadmaps/{path_id}/plan",
              "/api/v1/resources", "/api/v1/skill-gaps", "/api/v1/study-sessions", "/api/v1/learning/today", "/api/v1/export",
              "/api/v1/projects", "/api/v1/certifications/{cert_id}/verification",
              "/api/v1/portfolio/summary", "/api/v1/interview/questions", "/api/v1/interview/sessions/{session_id}/submit",
              "/api/v1/interview/analytics", "/api/v1/jobs", "/api/v1/jobs/import", "/api/v1/jobs/{job_id}",
              "/api/v1/resumes", "/api/v1/resumes/{resume_id}/download", "/api/v1/applications/board",
              "/api/v1/applications/{app_id}/approve", "/api/v1/integrations/gmail/sync"]:
        assert p in paths


def test_unknown_route_uses_error_envelope(client):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"
