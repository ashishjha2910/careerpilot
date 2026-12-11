"""Learning Hub: CRUD, filters, honest cost labelling, curated catalogue, link checks, export."""

import app.services.resources as resources_module
from app.core.link_check import LinkResult


def _res(client, **kw):
    body = {"title": "Docker docs", "url": "https://docs.docker.com/get-started/", "skill_name": "Docker", "topic": "Containers", **kw}
    r = client.post("/api/v1/resources", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_crud_and_duplicate_url(auth_client):
    r = _res(auth_client, provider="Docker", difficulty="beginner")
    assert r["skill_name"] == "Docker" and r["link_status"] == "unchecked" and r["cost"] == "unknown"
    assert auth_client.post("/api/v1/resources", json={"title": "Again", "url": r["url"]}).status_code == 409
    upd = auth_client.put(f"/api/v1/resources/{r['id']}", json={"title": "Docker: get started", "url": r["url"], "status": "completed"}).json()
    assert upd["status"] == "completed" and upd["completed_at"]
    assert auth_client.delete(f"/api/v1/resources/{r['id']}").status_code == 204
    assert auth_client.get(f"/api/v1/resources/{r['id']}").status_code == 404


def test_url_validation(auth_client):
    for url in ["javascript:alert(1)", "ftp://x.example/file", "https://user:pw@x.example/"]:
        assert auth_client.post("/api/v1/resources", json={"title": "x", "url": url}).status_code == 422


def test_free_only_requires_verification(auth_client):
    _res(auth_client, url="https://a.example/1", cost="free")  # claimed, not verified
    _res(auth_client, url="https://a.example/2", cost="free", cost_verified=True)
    _res(auth_client, url="https://a.example/3", cost="unknown", cost_verified=True)  # can't verify "unknown"
    free = auth_client.get("/api/v1/resources", params={"free_only": True}).json()
    assert [i["url"] for i in free["items"]] == ["https://a.example/2"]


def test_filters_bookmarks_rating_and_pagination(auth_client):
    a = _res(auth_client, url="https://a.example/1", difficulty="beginner")
    _res(auth_client, url="https://a.example/2", title="Terraform tutorials", skill_name="Terraform", difficulty="intermediate")
    auth_client.patch(f"/api/v1/resources/{a['id']}", json={"bookmarked": True, "rating": 5})
    assert auth_client.get("/api/v1/resources", params={"bookmarked": True}).json()["total"] == 1
    assert auth_client.get("/api/v1/resources", params={"difficulty": "intermediate"}).json()["items"][0]["title"] == "Terraform tutorials"
    assert auth_client.get("/api/v1/resources", params={"q": "terra"}).json()["total"] == 1
    page = auth_client.get("/api/v1/resources", params={"limit": 1, "offset": 1, "sort": "title"}).json()
    assert page["total"] == 2 and len(page["items"]) == 1
    assert auth_client.patch(f"/api/v1/resources/{a['id']}", json={"rating": 9}).status_code == 422


def test_catalog_add_is_idempotent_and_verified(auth_client):
    catalog = auth_client.get("/api/v1/resources/catalog").json()
    assert len(catalog) >= 30 and all(c["verified_on"] for c in catalog)
    key = next(c["key"] for c in catalog if c["key"] == "owasp-top10")
    first = auth_client.post(f"/api/v1/resources/catalog/{key}").json()
    second = auth_client.post(f"/api/v1/resources/catalog/{key}").json()
    assert first["id"] == second["id"] and first["cost"] == "free" and first["cost_verified_at"]
    assert next(c for c in auth_client.get("/api/v1/resources/catalog").json() if c["key"] == key)["resource_id"] == first["id"]
    assert auth_client.post("/api/v1/resources/catalog/not-a-real-key").status_code == 404


def test_link_check_records_result(auth_client, monkeypatch):
    r = _res(auth_client)
    monkeypatch.setattr(resources_module, "check_link", lambda url: LinkResult("broken", 404, url, "Site answered HTTP 404"))
    out = auth_client.post(f"/api/v1/resources/{r['id']}/check-link").json()
    assert out["status"] == "broken" and out["http_status"] == 404
    assert auth_client.get(f"/api/v1/resources/{r['id']}").json()["link_status"] == "broken"


def test_export_contains_learning_data_but_no_secrets(auth_client):
    auth_client.post("/api/v1/career-goals/from-template", json={"template_key": "backend_engineer"})
    auth_client.post("/api/v1/roadmaps", json={"mode": "template", "template_key": "backend_python"})
    _res(auth_client, url="https://a.example/x")
    r = auth_client.get("/api/v1/export")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    body = r.json()
    assert body["format"] == "careerpilot-export"
    assert body["counts"]["career_goals"] == 1 and body["counts"]["learning_tasks"] > 0 and body["counts"]["learning_resources"] >= 1
    text = r.text.lower()
    assert "password_hash" not in text and "scrypt$" not in text and "token_hash" not in text
