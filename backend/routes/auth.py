"""Registration, login, logout and current-user endpoints."""
import re
from datetime import datetime, timezone

from flask import Blueprint, current_app, g, request
from flask_jwt_extended import create_access_token, get_jwt, set_access_cookies, unset_jwt_cookies
from werkzeug.security import check_password_hash, generate_password_hash

from backend.extensions import db
from backend.models import Company, CompanyMembership, TokenBlocklist, User
from backend.models.base import utc_now
from backend.services.activity import log_activity
from backend.services import login_throttle
from backend.services.auth_service import load_current_user
from backend.utils.responses import ApiError, ok
from backend.utils.validation import Validator, get_json_body

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

PASSWORD_RULE = "At least 8 characters with a letter and a number."

# Checked when the email is unknown, so "no such user" takes as long as "wrong password".
# Without it the fast path would reveal which emails have accounts (a timing leak).
_DUMMY_PASSWORD_HASH = generate_password_hash("not-a-real-password-0")


def _check_dummy(password):
    """Spend the same time as a real password check, then always fail."""
    check_password_hash(_DUMMY_PASSWORD_HASH, password)
    return False


def _password_errors(password):
    if not password or len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return PASSWORD_RULE
    if len(password) > 128:
        return "At most 128 characters."
    return None


def _unique_slug(name):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:100] or "company"
    slug, counter = base, 2
    while Company.query.filter_by(slug=slug).first():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


@auth_bp.post("/register")
def register():
    """Create a user AND a new company workspace; the user becomes its administrator."""
    body = get_json_body()
    v = Validator(body)
    full_name = v.string("full_name", required=True, min_length=2, max_length=120)
    email = v.email("email", required=True)
    company_name = v.string("company_name", required=True, min_length=2, max_length=120)
    password = body.get("password") if isinstance(body.get("password"), str) else ""
    password_problem = _password_errors(password)
    if password_problem:
        v.errors["password"] = password_problem
    v.raise_if_errors()

    if User.query.filter_by(email=email).first():
        raise ApiError("An account with this email already exists.", 409, "email_taken",
                       {"email": "This email is already registered."})

    company = Company(name=company_name, slug=_unique_slug(company_name), contact_email=email)
    user = User(email=email, full_name=full_name)
    user.set_password(password)
    db.session.add_all([company, user])
    db.session.flush()
    db.session.add(CompanyMembership(user_id=user.id, company_id=company.id, role="admin"))
    log_activity("auth.registered", f"{full_name} created the workspace {company_name}", "user", user.id,
                 company_id=company.id, user_id=user.id)
    db.session.commit()

    response, status = ok({"user": user.to_dict()}, 201)
    set_access_cookies(response, create_access_token(identity=str(user.id)))
    return response, status


@auth_bp.post("/login")
def login():
    body = get_json_body()
    v = Validator(body)
    email = v.email("email", required=True)
    password = v.string("password", required=True, max_length=128)
    v.raise_if_errors()

    ip = request.remote_addr or "unknown"
    wait = login_throttle.seconds_until_allowed(ip, email, current_app.config["LOGIN_MAX_ATTEMPTS"],
                                                current_app.config["LOGIN_WINDOW_MINUTES"])
    if wait:
        minutes = max(1, round(wait / 60))
        raise ApiError(f"Too many failed attempts. Try again in about {minutes} minute{'s' if minutes > 1 else ''}.",
                       429, "too_many_attempts")

    user = User.query.filter_by(email=email).first()
    # Same message AND similar time for "no such user" and "wrong password" (no account enumeration).
    password_ok = user.check_password(password or "") if user else _check_dummy(password or "")
    if user is None or not password_ok:
        login_throttle.record_failure(ip, email)
        raise ApiError("Incorrect email or password.", 401, "invalid_credentials")
    if not user.is_active or user.membership is None:
        raise ApiError("This account is disabled.", 403, "account_disabled")

    login_throttle.clear(ip, email)
    user.last_login_at = utc_now()
    db.session.commit()
    response, status = ok({"user": user.to_dict()})
    set_access_cookies(response, create_access_token(identity=str(user.id)))
    return response, status


@auth_bp.post("/logout")
def logout():
    """Revoke the current token server-side and clear the cookies."""
    load_current_user()
    claims = get_jwt()
    db.session.add(TokenBlocklist(
        jti=claims["jti"], user_id=g.user.id,
        expires_at=datetime.fromtimestamp(claims["exp"], tz=timezone.utc).replace(tzinfo=None),
    ))
    # Housekeeping: an expired token is rejected anyway, so its blocklist row is no longer needed.
    TokenBlocklist.query.filter(TokenBlocklist.expires_at < utc_now()).delete(synchronize_session=False)
    db.session.commit()
    response, status = ok({"logged_out": True})
    unset_jwt_cookies(response)
    return response, status


@auth_bp.get("/session")
def session_status():
    """
    Public "am I logged in?" check for public pages (the landing journey). Always 200, so a logged-out
    visitor's browser shows no failed request. Returns only the user's name, nothing else.
    """
    try:
        user = load_current_user()
    except Exception:   # no cookie, expired or revoked token, inactive account: all mean "not logged in"
        return ok({"logged_in": False})
    return ok({"logged_in": True, "full_name": user.full_name})


@auth_bp.get("/me")
def me():
    user = load_current_user()
    return ok({"user": user.to_dict()})
