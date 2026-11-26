"""Authentication: registration, login, logout, protected routes, CSRF."""
from backend.extensions import db
from backend.models import User
from backend.tests.conftest import register


def test_registration_creates_admin_and_company(new_client, app):
    client = new_client()
    response = register(client)
    assert response.status_code == 201
    user = response.get_json()["data"]["user"]
    assert user["role"] == "admin"
    assert user["company"]["name"] == "Acme Logistics"
    assert "password_hash" not in user
    # password is stored hashed, never in plain text
    with app.app_context():
        stored = db.session.query(User).filter_by(email="admin@acme.test").one()
        assert stored.password_hash != "Password123"
        assert stored.check_password("Password123")


def test_registration_ignores_role_and_company_from_browser(new_client):
    client = new_client()
    response = client.post("/api/auth/register", json={
        "full_name": "Sneaky", "email": "s@x.test", "company_name": "Mine", "password": "Password123",
        "role": "reviewer", "company_id": 999})
    assert response.status_code == 201
    assert response.get_json()["data"]["user"]["role"] == "admin"
    assert response.get_json()["data"]["user"]["company"]["name"] == "Mine"


def test_duplicate_registration_rejected(new_client):
    assert register(new_client()).status_code == 201
    response = register(new_client())
    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "email_taken"


def test_registration_validation_errors(new_client):
    response = new_client().post("/api/auth/register", json={"email": "bad", "password": "short"})
    assert response.status_code == 422
    fields = response.get_json()["error"]["fields"]
    assert {"email", "password", "full_name", "company_name"} <= set(fields)


def test_login_and_me(new_client):
    register(new_client())
    client = new_client()
    response = client.post("/api/auth/login", json={"email": "admin@acme.test", "password": "Password123"})
    assert response.status_code == 200
    assert client.client.get_cookie("access_token_cookie").http_only
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["data"]["user"]["email"] == "admin@acme.test"


def test_incorrect_password(new_client):
    register(new_client())
    response = new_client().post("/api/auth/login", json={"email": "admin@acme.test", "password": "Wrong12345"})
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "invalid_credentials"


def test_unknown_email_gives_same_error(new_client):
    response = new_client().post("/api/auth/login", json={"email": "nobody@acme.test", "password": "Wrong12345"})
    assert response.status_code == 401
    assert response.get_json()["error"]["message"] == "Incorrect email or password."


def test_protected_routes_require_login(new_client):
    client = new_client()
    for url in ("/api/auth/me", "/api/brands", "/api/dashboard/summary", "/api/assets", "/api/shipments",
                "/api/approvals", "/api/settings"):
        assert client.get(url).status_code == 401, url


def test_logout_revokes_token_server_side(admin):
    token_cookie = admin.client.get_cookie("access_token_cookie").value
    csrf = admin.client.get_cookie("csrf_access_token").value
    assert admin.post("/api/auth/logout").status_code == 200
    assert admin.get("/api/auth/me").status_code == 401
    # Re-using the old token (e.g. a stolen copy) must also fail.
    admin.client.set_cookie("access_token_cookie", token_cookie)
    admin.client.set_cookie("csrf_access_token", csrf)
    response = admin.get("/api/auth/me")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "token_revoked"


def test_csrf_header_required_for_unsafe_requests(admin):
    # Raw request without the X-CSRF-TOKEN header
    response = admin.client.post("/api/brands", json={"name": "No CSRF"})
    assert response.status_code == 401


def test_login_is_throttled_after_repeated_failures(new_client, app):
    client = new_client()
    register(client, email="victim@example.com")
    client.post("/api/auth/logout")
    limit = app.config["LOGIN_MAX_ATTEMPTS"]
    for _ in range(limit):
        assert client.post("/api/auth/login", json={"email": "victim@example.com", "password": "Wrongpass1"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"email": "victim@example.com", "password": "Password123"})
    assert blocked.status_code == 429          # even the right password waits until the window passes
    assert blocked.get_json()["error"]["code"] == "too_many_attempts"
    # another account from the same address is not affected
    assert client.post("/api/auth/login", json={"email": "other@example.com", "password": "x1234567"}).status_code == 401


def test_successful_login_resets_failure_count(new_client, app):
    client = new_client()
    register(client, email="forgetful@example.com")
    client.post("/api/auth/logout")
    for _ in range(app.config["LOGIN_MAX_ATTEMPTS"] - 1):
        client.post("/api/auth/login", json={"email": "forgetful@example.com", "password": "Wrongpass1"})
    assert client.post("/api/auth/login", json={"email": "forgetful@example.com", "password": "Password123"}).status_code == 200
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"email": "forgetful@example.com", "password": "Wrongpass1"}).status_code == 401


def test_unknown_email_takes_as_long_as_wrong_password(new_client):
    client = new_client()
    """Timing leak check: unknown emails must also run a (dummy) password hash."""
    import time
    register(client, email="timed@example.com")
    client.post("/api/auth/logout")

    def median_ms(email):
        samples = []
        for _ in range(3):
            start = time.perf_counter()
            client.post("/api/auth/login", json={"email": email, "password": "Wrongpass1"})
            samples.append((time.perf_counter() - start) * 1000)
        return sorted(samples)[1]

    known, unknown = median_ms("timed@example.com"), median_ms("nobody@example.com")
    assert unknown > known * 0.5, (known, unknown)


def test_logout_removes_expired_blocklist_rows(admin, app):
    from datetime import timedelta
    from backend.models import TokenBlocklist
    from backend.models.base import utc_now
    with app.app_context():
        db.session.add(TokenBlocklist(jti="old-token", user_id=User.query.first().id, expires_at=utc_now() - timedelta(days=1)))
        db.session.commit()
    assert admin.post("/api/auth/logout").status_code == 200
    with app.app_context():
        assert TokenBlocklist.query.filter_by(jti="old-token").count() == 0
        assert TokenBlocklist.query.count() == 1          # only the token just revoked


def test_session_endpoint_is_public_and_never_fails(new_client):
    """Used by the public landing page: 200 for visitors and members, only the name is exposed."""
    client = new_client()
    body = client.get("/api/auth/session")
    assert body.status_code == 200 and body.get_json()["data"] == {"logged_in": False}
    register(client, email="session@example.com", name="Sam Session")
    data = client.get("/api/auth/session").get_json()["data"]
    assert data == {"logged_in": True, "full_name": "Sam Session"}
    client.post("/api/auth/logout")
    assert client.get("/api/auth/session").get_json()["data"] == {"logged_in": False}   # revoked token
