"""Roadmaps: draft -> approve, editing, prerequisites, status rules, plan, study time, no auto-promotion."""

from datetime import UTC, date, datetime, timedelta


def _template(client, key="cloud_infrastructure", **kw):
    r = client.post("/api/v1/roadmaps", json={"mode": "template", "template_key": key, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _tasks(roadmap):
    return [t for ph in roadmap["phases"] for m in ph["modules"] for t in m["tasks"]]


def test_template_roadmap_starts_as_draft_and_needs_approval(auth_client):
    rm = _template(auth_client)
    assert rm["status"] == "draft" and rm["activated_at"] is None
    assert len(rm["phases"]) == 7
    first = _tasks(rm)[0]
    r = auth_client.post(f"/api/v1/roadmap-tasks/{first['id']}/status", json={"status": "completed"})
    assert r.status_code == 409  # no progress tracking on an unapproved draft
    r = auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/activate")
    assert r.status_code == 200 and r.json()["status"] == "active" and r.json()["start_date"]
    assert auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/activate").status_code == 409


def test_template_links_curated_resources_and_dependencies(auth_client):
    rm = _template(auth_client)
    tasks = _tasks(rm)
    with_res = [t for t in tasks if t["resources"]]
    assert with_res and all(r["url"].startswith("https://") for t in with_res for r in t["resources"])
    assert any(t["prerequisite_ids"] for t in tasks)
    lib = auth_client.get("/api/v1/resources", params={"limit": 100}).json()
    assert lib["total"] >= len({r["id"] for t in with_res for r in t["resources"]})
    # Creating a second roadmap reuses the same library entries (no duplicates).
    _template(auth_client)
    assert auth_client.get("/api/v1/resources", params={"limit": 100}).json()["total"] == lib["total"]


def test_prerequisites_block_completion_unless_forced(auth_client):
    rm = _template(auth_client)
    auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/activate")
    blocked = next(t for t in _tasks(rm) if t["blocked_by"])
    r = auth_client.post(f"/api/v1/roadmap-tasks/{blocked['id']}/status", json={"status": "completed"})
    assert r.status_code == 409 and r.json()["error"]["details"]["blocked_by"]
    r = auth_client.post(f"/api/v1/roadmap-tasks/{blocked['id']}/status", json={"status": "completed", "force": True})
    done = next(t for t in _tasks(r.json()) if t["id"] == blocked["id"])
    assert done["status"] == "completed" and done["completed_at"]
    r = auth_client.post(f"/api/v1/roadmap-tasks/{blocked['id']}/status", json={"status": "todo"})
    assert next(t for t in _tasks(r.json()) if t["id"] == blocked["id"])["completed_at"] is None


def test_custom_roadmap_editing_reorder_and_cycles(auth_client):
    rm = auth_client.post("/api/v1/roadmaps", json={"mode": "blank", "title": "Custom"}).json()
    assert auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/activate").status_code == 409  # no tasks yet
    rm = auth_client.post(f"/api/v1/roadmaps/{rm['id']}/phases", json={"title": "Basics"}).json()
    phase_id = rm["phases"][0]["id"]
    rm = auth_client.post(f"/api/v1/roadmap-phases/{phase_id}/modules", json={"title": "Linux", "skill_name": "Linux"}).json()
    module_id = rm["phases"][0]["modules"][0]["id"]
    for title in ("A", "B", "C"):
        rm = auth_client.post(f"/api/v1/roadmap-modules/{module_id}/tasks", json={"title": title, "estimated_minutes": 30}).json()
    a, b, c = _tasks(rm)
    assert all(t["is_custom"] for t in (a, b, c))
    # New items are appended in creation order (regression: positions used to repeat 0, making order random)
    assert [(t["title"], t["sort_order"]) for t in (a, b, c)] == [("A", 0), ("B", 1), ("C", 2)]
    rm = auth_client.post(f"/api/v1/roadmaps/{rm['id']}/phases", json={"title": "Second"}).json()
    assert [p["sort_order"] for p in rm["phases"]] == [0, 1]

    rm = auth_client.post(f"/api/v1/roadmaps/{rm['id']}/reorder", json={"level": "tasks", "parent_id": module_id,
                                                                      "ordered_ids": [c["id"], a["id"], b["id"]]}).json()
    assert [t["title"] for t in _tasks(rm)] == ["C", "A", "B"]
    bad = auth_client.post(f"/api/v1/roadmaps/{rm['id']}/reorder", json={"level": "tasks", "parent_id": module_id, "ordered_ids": [a["id"]]})
    assert bad.status_code == 422

    assert auth_client.put(f"/api/v1/roadmap-tasks/{b['id']}/prerequisites", json={"prerequisite_ids": [a["id"]]}).status_code == 200
    cyc = auth_client.put(f"/api/v1/roadmap-tasks/{a['id']}/prerequisites", json={"prerequisite_ids": [b["id"]]})
    assert cyc.status_code == 409
    rm = auth_client.put(f"/api/v1/roadmap-tasks/{a['id']}/notes", json={"notes": "Use a VM"}).json()
    assert next(t for t in _tasks(rm) if t["id"] == a["id"])["notes"] == "Use a VM"
    rm = auth_client.delete(f"/api/v1/roadmap-tasks/{c['id']}").json()
    assert len(_tasks(rm)) == 2


def test_defer_skip_pause_resume_and_plan(auth_client):
    rm = _template(auth_client, "backend_python", hours_per_week=10, study_days=[1, 2, 3, 4, 5])
    auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/activate")
    t0, t1 = _tasks(rm)[:2]
    past = (date.today() - timedelta(days=3)).isoformat()
    assert auth_client.post(f"/api/v1/roadmap-tasks/{t0['id']}/status", json={"status": "deferred", "deferred_until": past}).status_code == 422
    later = (date.today() + timedelta(days=10)).isoformat()
    r = auth_client.post(f"/api/v1/roadmap-tasks/{t0['id']}/status", json={"status": "deferred", "deferred_until": later})
    assert next(t for t in _tasks(r.json()) if t["id"] == t0["id"])["deferred_until"] == later
    auth_client.post(f"/api/v1/roadmap-tasks/{t1['id']}/status", json={"status": "skipped"})

    plan = auth_client.get(f"/api/v1/roadmaps/{rm['id']}/plan", params={"days": 14}).json()
    assert plan["summary"]["is_estimate"] is True and plan["summary"]["daily_capacity_minutes"] == 120
    planned_ids = {i["task_id"] for d in plan["days"] for i in d["items"]}
    assert t1["id"] not in planned_ids  # skipped
    assert plan["summary"]["estimated_completion"] is not None and plan["weeks"]
    assert any(m["title"].startswith("API checkpoint") for m in plan["milestones"])

    assert auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/pause").json()["status"] == "paused"
    assert auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/resume").json()["status"] == "active"
    assert auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/frobnicate").status_code == 422


def test_study_time_tracks_actuals_and_never_promotes_skills(auth_client):
    auth_client.post("/api/v1/profile/skills", json={"skill_name": "Python", "proficiency": "learning"})
    rm = _template(auth_client, "backend_python")
    auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/activate")
    task = _tasks(rm)[0]
    r = auth_client.post("/api/v1/study-sessions", json={"task_id": task["id"], "duration_minutes": 45, "notes": "Chapters 1–3",
                                                         "started_at": datetime.now(UTC).isoformat()})
    assert r.status_code == 201
    rm2 = auth_client.get(f"/api/v1/roadmaps/{rm['id']}").json()
    t = next(x for x in _tasks(rm2) if x["id"] == task["id"])
    assert t["spent_minutes"] == 45 and t["status"] == "in_progress" and rm2["spent_minutes"] == 45
    # Finish every Python task: the profile level must not change.
    for x in _tasks(rm2):
        if x["skill_name"] == "Python":
            auth_client.post(f"/api/v1/roadmap-tasks/{x['id']}/status", json={"status": "completed", "force": True})
    skills = {s["skill_name"]: s["proficiency"] for s in auth_client.get("/api/v1/profile").json()["skills"]}
    assert skills["Python"] == "learning"

    today = auth_client.get("/api/v1/learning/today").json()
    assert today["minutes_logged_today"] >= 45 and today["streak_days"] >= 1 and today["active_roadmaps"] == 1
    future = auth_client.post("/api/v1/study-sessions", json={"duration_minutes": 10, "started_at": "2999-01-01T00:00:00Z"})
    assert future.status_code == 422
    sessions = auth_client.get("/api/v1/study-sessions").json()
    assert sessions[0]["task_title"] == task["title"]
    assert auth_client.delete(f"/api/v1/study-sessions/{sessions[0]['id']}").status_code == 204


def test_todays_plan_shrinks_after_logging_time_today(auth_client):
    rm = _template(auth_client, "backend_python")
    auth_client.put(f"/api/v1/roadmaps/{rm['id']}", json={"title": rm["title"], "hours_per_week": 7,
                                                          "study_days": [1, 2, 3, 4, 5, 6, 7]})  # 60 min every day
    auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/activate")
    before = sum(p["minutes"] for p in auth_client.get("/api/v1/learning/today").json()["planned"])
    assert before == 60
    task = _tasks(rm)[0]
    auth_client.post("/api/v1/study-sessions", json={"task_id": task["id"], "duration_minutes": 40,
                                                     "started_at": datetime.now(UTC).isoformat()})
    after = auth_client.get("/api/v1/learning/today").json()
    assert sum(p["minutes"] for p in after["planned"]) == 20  # 60 - 40 already done today
    assert after["minutes_logged_today"] >= 40  # the dashboard total is unaffected


def test_roadmap_from_goal_gaps(auth_client):
    g = auth_client.post("/api/v1/career-goals", json={"title": "Cloud Engineer", "skills": [
        {"skill_name": "AWS", "required_level": "practical_exposure"}, {"skill_name": "Linux", "required_level": "verified"}]}).json()
    auth_client.post("/api/v1/profile/skills", json={"skill_name": "Linux", "proficiency": "verified"})
    rm = auth_client.post("/api/v1/roadmaps", json={"mode": "from_goal", "goal_id": g["id"]}).json()
    assert rm["status"] == "draft" and rm["goal_id"] == g["id"]
    modules = [m["title"] for ph in rm["phases"] for m in ph["modules"]]
    assert modules == ["AWS"]  # Linux is already met
    assert any(t["resources"] for t in _tasks(rm))  # curated AWS docs attached

    auth_client.post("/api/v1/profile/skills", json={"skill_name": "AWS", "proficiency": "verified"})
    assert auth_client.post("/api/v1/roadmaps", json={"mode": "from_goal", "goal_id": g["id"]}).status_code == 409


def test_learning_dashboard_and_gaps(auth_client):
    empty = auth_client.get("/api/v1/learning/dashboard").json()
    assert empty["has_goals"] is False and empty["roadmaps"] == [] and len(empty["weekly_activity"]) == 7
    auth_client.post("/api/v1/career-goals/from-template", json={"template_key": "cloud_engineer"})
    rm = _template(auth_client)
    auth_client.post(f"/api/v1/roadmaps/{rm['id']}/actions/activate")
    d = auth_client.get("/api/v1/learning/dashboard").json()
    assert d["primary_goal"]["title"] == "Cloud Engineer" and d["roadmaps"][0]["status"] == "active"
    assert d["top_gaps"] and d["top_gaps"][0]["severity"] in ("low", "medium", "high")

    gaps = auth_client.get("/api/v1/skill-gaps").json()
    assert gaps["jobs_analyzed"] == 0 and any("market demand" in n for n in gaps["notes"])
    scores = [r["priority_score"] for r in gaps["rows"]]
    assert scores == sorted(scores, reverse=True)
    aws = next(r for r in gaps["rows"] if r["skill_name"] == "AWS")
    assert aws["open_tasks"] and aws["resources"]
