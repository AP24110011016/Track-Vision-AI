"""
Shared pytest fixtures.

Tests run against a SEPARATE, empty MySQL database (TrackVision AI supports only MySQL).
Create it once (see docs/installation.md):

    CREATE DATABASE trackvision_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
    GRANT ALL PRIVILEGES ON trackvision_test.* TO 'trackvision'@'localhost';

Connection settings come from .env: MYSQL_USER / MYSQL_PASSWORD / MYSQL_HOST / MYSQL_PORT and
MYSQL_TEST_DATABASE (default "trackvision_test"), or one full TEST_DATABASE_URL.

The test database's tables are created with create_all() and emptied after every test, so the
fixtures refuse to run on a database whose name does not contain "test".
The real application database uses Alembic migrations instead.
"""
import io
import os

from pathlib import Path

import pytest
from dotenv import load_dotenv
from PIL import Image
from sqlalchemy.engine import make_url

# Same .env as the app; real environment variables win.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")
os.environ.setdefault("FLASK_ENV_NAME", "testing")

from backend.app import create_app  # noqa: E402
from backend.extensions import db  # noqa: E402


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    application = create_app("testing")
    application.config["STORAGE_ROOT"] = tmp_path_factory.mktemp("storage")
    database_name = make_url(application.config["SQLALCHEMY_DATABASE_URI"]).database or ""
    if "test" not in database_name.lower():
        pytest.exit(f"Refusing to run: test database '{database_name}' does not contain 'test'. "
                    "Tests delete all data, so point MYSQL_TEST_DATABASE / TEST_DATABASE_URL at a separate database.",
                    returncode=2)
    with application.app_context():
        db.drop_all()
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture(autouse=True)
def clean_database(app):
    from backend.services import login_throttle
    login_throttle.reset_all()
    yield
    with app.app_context():
        db.session.rollback()
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.commit()
        db.session.remove()


class ApiClient:
    """Test client that sends the CSRF header automatically (like frontend/js/api.js)."""

    def __init__(self, flask_client):
        self.client = flask_client

    def _headers(self):
        cookie = self.client.get_cookie("csrf_access_token")
        return {"X-CSRF-TOKEN": cookie.value} if cookie else {}

    def get(self, url, **kwargs):
        return self.client.get(url, **kwargs)

    def post(self, url, json=None, data=None, **kwargs):
        if data is not None:
            return self.client.post(url, data=data, headers=self._headers(), content_type="multipart/form-data",
                                    **kwargs)
        return self.client.post(url, json=json if json is not None else {}, headers=self._headers(), **kwargs)

    def put(self, url, json=None, **kwargs):
        return self.client.put(url, json=json or {}, headers=self._headers(), **kwargs)

    def delete(self, url, **kwargs):
        return self.client.delete(url, headers=self._headers(), **kwargs)


def make_png(width=512, height=512, colour=(47, 93, 70), pattern=True):
    image = Image.new("RGB", (width, height), colour)
    if pattern and min(width, height) >= 64:
        from PIL import ImageDraw
        draw = ImageDraw.Draw(image)
        draw.rectangle([width // 4, height // 4, width * 3 // 4, height * 3 // 4], fill=(200, 137, 62))
        draw.ellipse([10, 10, width // 5, height // 5], fill=(242, 235, 221))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def new_client(app):
    def factory():
        return ApiClient(app.test_client())
    return factory


def register(client, email="admin@acme.test", company="Acme Logistics", password="Password123", name="Admin User"):
    return client.post("/api/auth/register", json={"full_name": name, "email": email, "company_name": company,
                                                   "password": password})


@pytest.fixture
def admin(new_client):
    client = new_client()
    response = register(client)
    assert response.status_code == 201, response.get_json()
    return client


def add_member(admin_client, new_client, email, role):
    """Admin creates a colleague; returns a logged-in client for that colleague."""
    response = admin_client.post("/api/settings/users", json={"full_name": f"{role.title()} User", "email": email,
                                                              "role": role})
    assert response.status_code == 201, response.get_json()
    password = response.get_json()["data"]["temporary_password"]
    client = new_client()
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return client


@pytest.fixture
def editor(admin, new_client):
    return add_member(admin, new_client, "editor@acme.test", "editor")


@pytest.fixture
def reviewer(admin, new_client):
    return add_member(admin, new_client, "reviewer@acme.test", "reviewer")


def create_brand(client, name="Evergreen", primary="#2F5D46", style="flat vector illustration"):
    response = client.post("/api/brands", json={
        "name": name, "description": "Calm courier", "tone": "calm, friendly", "illustration_style": style,
        "primary": primary, "secondary": "#F2EBDD", "accent": "#C8893E",
    })
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]


@pytest.fixture
def brand(admin):
    return create_brand(admin)


def generate(client, brand_id, event_code="in_transit", **settings):
    body = {"brand_id": brand_id, "event_code": event_code, "num_candidates": 2, "seed": 1234,
            "inference_steps": 20, "guidance_scale": 7.5, "width": 512, "height": 512}
    body.update(settings)
    return client.post("/api/generation/jobs", json=body)
