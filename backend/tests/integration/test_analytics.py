"""Analytics (Step 8): recorded activity only, date filters, validation, isolation."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from tests.integration.test_jobpilot import _import, _profile

TODAY = datetime.now(ZoneInfo(get_settings().app_timezone)).date()  # analytics buckets days in APP_TIMEZONE


def test_empty_range_has_zeroes_not_estimates(auth_client):
    r = auth_client.get("/api/v1/analytics")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["days"] == 30 and len(body["learning"]["daily"]) == 30
    assert body["learning"]["study_minutes"] == 0 and body["jobs"]["discovered"] == 0
    assert body["jobs"]["interview_rate_pct"] is None and body["jobs"]["avg_match_score"] is None
    assert "Nothing is estimated" in body["note"]


def test_counts_recorded_activity(auth_client):
    _profile(auth_client)
    assert auth_client.post("/api/v1/study-sessions", json={"duration_minutes": 45}).status_code == 201
    job_id = _import(auth_client)["job_id"]
    a = auth_client.post("/api/v1/applications", json={"job_id": job_id}).json()
    auth_client.post(f"/api/v1/applications/{a['id']}/applied", json={"applied_outside": True})
    auth_client.put(f"/api/v1/applications/{a['id']}/status", json={"status": "interview"})

    body = auth_client.get(f"/api/v1/analytics?from={(TODAY - timedelta(days=6)).isoformat()}&to={TODAY.isoformat()}").json()
    assert body["days"] == 7
    L, J = body["learning"], body["jobs"]
    assert L["study_minutes"] == 45 and L["study_sessions"] == 1 and L["active_days"] >= 1
    assert J["discovered"] == 1 and J["prepared"] == 1 and J["applied"] == 1 and J["interviews"] == 1
    assert J["interview_rate_pct"] == 100.0 and J["avg_match_score"] is not None
    assert [f["label"] for f in J["funnel"]][:3] == ["Discovered", "Prepared for approval", "Applied"]
    assert sum(b["count"] for b in J["match_bands"]) == 1

    old = auth_client.get(f"/api/v1/analytics?from={(TODAY - timedelta(days=60)).isoformat()}&to={(TODAY - timedelta(days=31)).isoformat()}").json()
    assert old["jobs"]["discovered"] == 0 and old["learning"]["study_minutes"] == 0


def test_range_validation(auth_client):
    assert auth_client.get(f"/api/v1/analytics?from={TODAY.isoformat()}&to={(TODAY - timedelta(days=1)).isoformat()}").status_code == 422
    assert auth_client.get(f"/api/v1/analytics?from={(TODAY - timedelta(days=400)).isoformat()}").status_code == 422
    assert auth_client.get("/api/v1/analytics?from=not-a-date").status_code == 422
