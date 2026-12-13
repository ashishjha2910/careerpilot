from sqlalchemy import text


def test_empty_dashboard_is_all_zeroes(auth_client):
    r = auth_client.get("/api/v1/dashboard/summary")
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d["stats"].values()) == {0}
    assert len(d["discovery_trend"]) == 30 and all(p["count"] == 0 for p in d["discovery_trend"])
    assert len(d["weekly_applications"]) == 8
    assert [b["count"] for b in d["match_distribution"]] == [0, 0, 0, 0]
    assert d["recent_jobs"] == [] and d["pending_approvals"] == []
    assert d["gmail"]["state"] == "not_configured"
    assert d["has_sample_data"] is False


def test_dashboard_numbers_match_database(auth_client, engine):
    assert auth_client.post("/api/v1/dev/sample-data").status_code == 200
    assert auth_client.post("/api/v1/dev/sample-data").status_code == 409  # not loaded twice

    d = auth_client.get("/api/v1/dashboard/summary").json()
    with engine.connect() as conn:
        q = lambda sql: conn.execute(text(sql)).scalar()  # noqa: E731
        assert d["stats"]["total_jobs"] == q("SELECT count(*) FROM jobs") == 28
        assert d["stats"]["strong_matches"] == q("SELECT count(*) FROM job_matches WHERE overall_score >= 85")
        assert d["stats"]["applications_submitted"] == q("SELECT count(*) FROM applications WHERE applied_at IS NOT NULL")
        assert d["stats"]["resumes_generated"] == q("SELECT count(*) FROM resumes WHERE kind = 'resume' AND NOT is_master")
        assert d["stats"]["awaiting_review"] == q(
            "SELECT count(*) FROM jobs WHERE status IN ('recommended','resume_ready','awaiting_approval')")
        assert d["stats"]["interviews_scheduled"] == q(
            "SELECT count(*) FROM application_events WHERE event_type='interview_scheduled' AND scheduled_for >= now()")
        assert sum(p["count"] for p in d["discovery_trend"]) == 28
        assert sum(b["count"] for b in d["match_distribution"]) == q("SELECT count(*) FROM job_matches")
        assert sum(b["count"] for b in d["status_distribution"]) == q("SELECT count(*) FROM applications")
    assert d["has_sample_data"] is True
    assert all(j["is_sample"] for j in d["recent_jobs"])
    scores = [j["overall_score"] for j in d["recommended_jobs"]]
    assert scores == sorted(scores, reverse=True) and all(s >= 70 for s in scores)

    assert auth_client.delete("/api/v1/dev/sample-data").json()["jobs_removed"] == 28
    d = auth_client.get("/api/v1/dashboard/summary").json()
    assert d["stats"]["total_jobs"] == 0 and d["has_sample_data"] is False


def test_integrations_are_reported_honestly(auth_client):
    data = auth_client.get("/api/v1/integrations/status").json()
    states = {i["key"]: i["state"] for i in data["integrations"]}
    assert states["gmail"] == "not_configured"
    assert "connected" not in states.values()
    assert data["llm"]["state"] == "not_configured"


def test_activity_feed(auth_client):
    auth_client.put("/api/v1/profile", json={"full_name": "New Name"})
    items = auth_client.get("/api/v1/activity").json()
    assert [i["title"] for i in items[:2]] == ["Profile details updated", "Account created"]


def test_sample_job_details_load(auth_client):
    """Regression: sample match data must use the same shape as real matches."""
    assert auth_client.post("/api/v1/dev/sample-data").status_code == 200
    jobs = auth_client.get("/api/v1/jobs", params={"page_size": 100}).json()["items"]
    assert jobs
    for job in jobs:
        r = auth_client.get(f"/api/v1/jobs/{job['id']}")
        assert r.status_code == 200, r.text
        match = r.json().get("match")
        if match:
            assert all(isinstance(s, dict) and "name" in s for s in match["matched"] + match["missing"])
