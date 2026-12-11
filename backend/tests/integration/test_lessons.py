"""Lesson API: signed-in only, read-only content, optional AI tutor with consent."""

from app.api.v1.endpoints import lessons as lessons_endpoint
from app.core.config import get_settings
from app.main import app


def test_lessons_require_sign_in(client):
    assert client.get("/api/v1/lessons").status_code == 401


def test_list_and_read_lessons(auth_client):
    items = auth_client.get("/api/v1/lessons").json()
    assert items and all("body" not in i for i in items)
    slug = items[0]["slug"]
    one = auth_client.get(f"/api/v1/lessons/{slug}").json()
    assert one["slug"] == slug and "## Self-check quiz" in one["body"]
    assert auth_client.get("/api/v1/lessons/does-not-exist").status_code == 404
    assert auth_client.get("/api/v1/lessons/..%2Fsecrets").status_code in (404, 422)


def test_explain_needs_consent_and_configured_ai(auth_client):
    slug = auth_client.get("/api/v1/lessons").json()[0]["slug"]
    no_consent = auth_client.post(f"/api/v1/lessons/{slug}/explain", json={"question": "Why?", "consent_to_send": False})
    assert no_consent.status_code == 422
    off = auth_client.post(f"/api/v1/lessons/{slug}/explain", json={"question": "Why does this work?", "consent_to_send": True})
    assert off.status_code == 422 and "off" in off.text


def test_explain_with_fake_provider(auth_client, monkeypatch):
    slug = auth_client.get("/api/v1/lessons").json()[0]["slug"]
    seen = {}

    def fake_complete(self, system, user, max_tokens=300):
        seen["user"] = user
        return "Here is a simpler explanation."

    monkeypatch.setattr(lessons_endpoint.LLMClient, "complete", fake_complete)
    configured = get_settings().model_copy(update={"llm_provider": "anthropic", "llm_api_key": "k"})
    app.dependency_overrides[get_settings] = lambda: configured
    try:
        r = auth_client.post(f"/api/v1/lessons/{slug}/explain", json={"question": "Explain the diagram", "consent_to_send": True})
    finally:
        app.dependency_overrides.pop(get_settings, None)
    assert r.status_code == 200, r.text
    assert r.json()["answer"] == "Here is a simpler explanation." and "nothing was saved" in r.json()["note"]
    assert "Explain the diagram" in seen["user"]
