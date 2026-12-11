from sqlalchemy import text

from tests.integration.conftest import PASSWORD, csrf_headers


def test_first_run_registration_then_closed(client):
    assert client.get("/api/v1/auth/setup-status").json() == {"registration_open": True, "has_users": False}
    r = client.post("/api/v1/auth/register", json={"email": "Owner@Example.com", "full_name": "Owner", "password": PASSWORD})
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "owner@example.com"
    assert "password" not in str(body).lower()
    assert "jobpilot_session" in client.cookies and "jobpilot_csrf" in client.cookies
    assert client.get("/api/v1/auth/setup-status").json() == {"registration_open": False, "has_users": True}

    r2 = client.post("/api/v1/auth/register", json={"email": "other@example.com", "full_name": "X", "password": PASSWORD})
    assert r2.status_code == 403


def test_session_cookie_is_httponly(client):
    r = client.post("/api/v1/auth/register", json={"email": "o@example.com", "full_name": "O", "password": PASSWORD})
    cookies = r.headers.get_list("set-cookie")
    session_cookie = next(c for c in cookies if c.startswith("jobpilot_session="))
    csrf_cookie = next(c for c in cookies if c.startswith("jobpilot_csrf="))
    assert "HttpOnly" in session_cookie and "SameSite=lax" in session_cookie
    assert "HttpOnly" not in csrf_cookie


def test_me_logout_and_login(auth_client, engine):
    assert auth_client.get("/api/v1/auth/me").json()["full_name"] == "Owner Person"
    assert auth_client.post("/api/v1/auth/logout").status_code == 204
    auth_client.cookies.clear()
    assert auth_client.get("/api/v1/auth/me").status_code == 401

    bad = auth_client.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": "Wrong-Password-1"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "not_authenticated"
    ok = auth_client.post("/api/v1/auth/login", json={"email": "OWNER@example.com", "password": PASSWORD})
    assert ok.status_code == 200
    assert auth_client.get("/api/v1/auth/me").status_code == 200

    with engine.connect() as conn:
        actions = [r[0] for r in conn.execute(text("SELECT action FROM audit_logs ORDER BY created_at"))]
    assert actions[:4] == ["auth.register", "auth.logout", "auth.login_failed", "auth.login"]


def test_revoked_session_cannot_be_reused(auth_client):
    stolen = auth_client.cookies.get("jobpilot_session")
    auth_client.post("/api/v1/auth/logout")
    auth_client.cookies.clear()
    auth_client.cookies.set("jobpilot_session", stolen)
    assert auth_client.get("/api/v1/auth/me").status_code == 401


def test_csrf_required_for_unsafe_methods(auth_client):
    auth_client.headers.pop("X-CSRF-Token")
    r = auth_client.put("/api/v1/profile", json={"full_name": "Changed"})
    assert r.status_code == 403
    r = auth_client.put("/api/v1/profile", json={"full_name": "Changed"}, headers={"X-CSRF-Token": "forged"})
    assert r.status_code == 403
    r = auth_client.put("/api/v1/profile", json={"full_name": "Changed"}, headers=csrf_headers(auth_client))
    assert r.status_code == 200


def test_login_is_rate_limited(client):
    client.post("/api/v1/auth/register", json={"email": "o@example.com", "full_name": "O", "password": PASSWORD})
    client.cookies.clear()
    from app.core.config import get_settings

    limit = get_settings().login_rate_limit
    for _ in range(limit):
        assert client.post("/api/v1/auth/login", json={"email": "o@example.com", "password": "Nope-nope-1"}).status_code == 401
    r = client.post("/api/v1/auth/login", json={"email": "o@example.com", "password": PASSWORD})
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0


def test_protected_routes_require_session(client):
    for path in ["/api/v1/profile", "/api/v1/dashboard/summary", "/api/v1/integrations/status", "/api/v1/activity"]:
        assert client.get(path).status_code == 401
