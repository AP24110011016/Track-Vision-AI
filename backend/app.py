"""
Flask application factory.

The same Flask process serves:
  * the JSON API under /api/...
  * the static frontend (frontend/ folder) under /
Serving both from one origin keeps the HttpOnly auth cookie simple and
means CORS is only needed if you host the frontend somewhere else.
"""
import logging
import os

from flask import Flask, request, send_from_directory
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

from backend.config import CONFIG_BY_NAME, require_mysql
from backend.extensions import cors, db, jwt, migrate
from backend.utils.responses import ApiError, error_response

logger = logging.getLogger("trackvision")

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' https://fonts.googleapis.com 'unsafe-inline'; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: blob:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


def create_app(config_name=None):
    config_name = config_name or os.environ.get("FLASK_ENV_NAME", "development")
    app = Flask(__name__, static_folder=None)
    app.config.from_object(CONFIG_BY_NAME[config_name])
    require_mysql(app.config["SQLALCHEMY_DATABASE_URI"])   # MySQL is the only supported database

    if not app.config.get("TESTING"):
        for key in ("SECRET_KEY", "JWT_SECRET_KEY"):
            if len(app.config.get(key) or "") < 32:
                raise RuntimeError(f"{key} must be set in .env (at least 32 characters). See .env.example.")

    logging.basicConfig(level=app.config["LOG_LEVEL"],
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db, directory=str(app.config["FRONTEND_DIR"].parent / "migrations"))
    if app.config["CORS_ORIGINS"]:
        cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}}, supports_credentials=True)

    # Import models so SQLAlchemy knows every table, then register blueprints.
    from backend import models  # noqa: F401
    from backend.routes import ALL_BLUEPRINTS
    from backend.services import auth_service  # noqa: F401  (registers JWT callbacks)

    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)

    _register_error_handlers(app)
    _register_frontend(app)
    _register_security_headers(app)
    _register_cli(app)
    return app


def _register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(exc):
        return error_response(exc.message, exc.status, exc.code, exc.fields)

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(exc):
        db.session.rollback()
        logger.warning("Integrity error: %s", exc.orig)
        return error_response("This change conflicts with existing data.", 409, "conflict")

    @app.errorhandler(SQLAlchemyError)
    def handle_db_error(exc):
        db.session.rollback()
        logger.exception("Database error")
        return error_response("A database error occurred. Please try again.", 500, "database_error")

    @app.errorhandler(413)
    def too_large(_exc):
        return error_response("The uploaded file is too large.", 413, "file_too_large")

    @app.errorhandler(HTTPException)
    def handle_http(exc):
        if request.path.startswith("/api/"):
            return error_response(exc.description or exc.name, exc.code, exc.name.lower().replace(" ", "_"))
        return exc

    @app.errorhandler(Exception)
    def handle_unexpected(exc):
        # Log the full stack trace on the server, show a generic message to the user.
        db.session.rollback()
        logger.exception("Unhandled error on %s %s", request.method, request.path)
        return error_response("Something went wrong on the server.", 500, "server_error")


def _register_frontend(app):
    frontend_dir = app.config["FRONTEND_DIR"]

    @app.get("/")
    def index():
        return send_from_directory(frontend_dir, "index.html")

    @app.get("/track")
    @app.get("/track/<path:_tracking_id>")
    def public_tracking_page(_tracking_id=None):
        return send_from_directory(frontend_dir / "pages", "track.html")

    @app.get("/<path:filename>")
    def frontend_files(filename):
        if filename.startswith("api/"):
            return error_response("Endpoint not found.", 404, "not_found")
        # send_from_directory refuses paths that escape frontend_dir.
        return send_from_directory(frontend_dir, filename)


def _register_security_headers(app):
    @app.after_request
    def add_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if response.mimetype == "text/html":
            response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        if request.path.startswith("/api/") and response.mimetype == "application/json":
            response.headers.setdefault("Cache-Control", "no-store")
        return response


def _register_cli(app):
    from backend.seed import seed_command
    app.cli.add_command(seed_command)
