"""
Central configuration for TrackVision AI.

All secrets and environment-specific values are read from environment
variables (loaded from a local `.env` file by run.py). Nothing secret is
hard-coded here.
"""
import os
from datetime import timedelta
from pathlib import Path

# Project root = the folder that contains backend/, frontend/, ml_engine/ ...
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _bool_env(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


# TrackVision AI supports exactly one database: MySQL 8 (utf8mb4) through the PyMySQL driver.
MYSQL_URL_PREFIX = "mysql+pymysql://"


def _build_mysql_url(url_variable="DATABASE_URL", database_variable="MYSQL_DATABASE", default_database="trackvision"):
    """Build a SQLAlchemy URL for MySQL from separate env variables (or use the full URL variable)."""
    explicit_url = os.environ.get(url_variable)
    if explicit_url:
        return explicit_url
    user = os.environ.get("MYSQL_USER", "trackvision")
    password = os.environ.get("MYSQL_PASSWORD", "")
    host = os.environ.get("MYSQL_HOST", "127.0.0.1")
    port = os.environ.get("MYSQL_PORT", "3306")
    database = os.environ.get(database_variable, default_database)
    return f"{MYSQL_URL_PREFIX}{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"


def require_mysql(url):
    """Stop with a clear message if the configured database is not MySQL."""
    if not url.startswith(MYSQL_URL_PREFIX):
        scheme = url.split(":", 1)[0] or "(empty)"
        raise RuntimeError(
            f"TrackVision AI only supports MySQL. The database URL uses '{scheme}'. "
            f"Use {MYSQL_URL_PREFIX}user:password@host:3306/database?charset=utf8mb4 "
            "(see .env.example and docs/installation.md)."
        )


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "")

    SQLALCHEMY_DATABASE_URI = _build_mysql_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}

    # --- JWT in HttpOnly cookies, with double-submit CSRF protection ---
    JWT_TOKEN_LOCATION = ["cookies"]
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=int(os.environ.get("JWT_ACCESS_HOURS", "8")))
    JWT_COOKIE_SECURE = _bool_env("JWT_COOKIE_SECURE", False)  # True in production (HTTPS)
    JWT_COOKIE_SAMESITE = "Lax"
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_CSRF_IN_COOKIES = True
    JWT_ACCESS_COOKIE_PATH = "/"

    # --- File storage (controlled directories only) ---
    STORAGE_ROOT = Path(os.environ.get("STORAGE_ROOT", str(PROJECT_ROOT / "storage")))
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "8")) * 1024 * 1024
    MAX_IMAGE_PIXELS = 4096 * 4096
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
    ALLOWED_GUIDELINE_EXTENSIONS = {"pdf", "txt", "md"}

    # --- Generation service ---
    # "placeholder" = development mode, draws clearly-labelled sample images
    # "remote"      = calls the GPU diffusion service (e.g. Colab notebook)
    GENERATION_MODE = os.environ.get("GENERATION_MODE", "placeholder")
    GENERATION_SERVICE_URL = os.environ.get("GENERATION_SERVICE_URL", "")
    GENERATION_SERVICE_TOKEN = os.environ.get("GENERATION_SERVICE_TOKEN", "")
    GENERATION_TIMEOUT_SECONDS = int(os.environ.get("GENERATION_TIMEOUT_SECONDS", "300"))
    DIFFUSION_MODEL_ID = os.environ.get("DIFFUSION_MODEL_ID", "")
    # When True, jobs run inside the request (used by tests). Otherwise a
    # background thread runs them so the browser can poll real status.
    GENERATION_RUN_SYNC = _bool_env("GENERATION_RUN_SYNC", False)

    # Brute-force protection for login (see backend/services/login_throttle.py)
    LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", "5"))
    LOGIN_WINDOW_MINUTES = int(os.environ.get("LOGIN_WINDOW_MINUTES", "15"))

    CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
    FRONTEND_DIR = PROJECT_ROOT / "frontend"
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    JWT_COOKIE_SECURE = True


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key-not-for-production-0123456789"
    JWT_SECRET_KEY = "test-jwt-secret-not-for-production-0123456789"
    # A SEPARATE MySQL database: the tests empty every table after each test.
    SQLALCHEMY_DATABASE_URI = _build_mysql_url("TEST_DATABASE_URL", "MYSQL_TEST_DATABASE", "trackvision_test")
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    GENERATION_MODE = "placeholder"
    GENERATION_RUN_SYNC = True
    JWT_COOKIE_CSRF_PROTECT = True


CONFIG_BY_NAME = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
