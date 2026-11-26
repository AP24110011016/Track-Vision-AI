"""
Authentication helpers and role-based permission decorators.

Security rule: the company and role of the current user are ALWAYS loaded
from the database using the user id inside the signed JWT. Any company_id
or role sent by the browser is ignored.
"""
from functools import wraps

from flask import g
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from backend.extensions import db, jwt
from backend.models import TokenBlocklist, User
from backend.utils.responses import ApiError, error_response

# Which roles may perform which kind of action.
PERMISSIONS = {
    "manage_workspace": ("admin",),
    "manage_users": ("admin",),
    "manage_settings": ("admin",),
    "manage_brands": ("admin", "editor"),
    "manage_shipments": ("admin", "editor"),
    "create_generation": ("admin", "editor"),
    "evaluate_assets": ("admin", "editor", "reviewer"),
    "review_assets": ("admin", "reviewer"),
    "delete_assets": ("admin",),
    "view": ("admin", "editor", "reviewer"),
}


@jwt.token_in_blocklist_loader
def is_token_revoked(_jwt_header, jwt_payload):
    """Tokens are revoked on logout; this makes logout effective server-side."""
    jti = jwt_payload["jti"]
    return db.session.query(TokenBlocklist.id).filter_by(jti=jti).first() is not None


@jwt.unauthorized_loader
def missing_token(_reason):
    return error_response("Please log in to continue.", 401, "unauthorized")


@jwt.invalid_token_loader
def invalid_token(_reason):
    return error_response("Your session is invalid. Please log in again.", 401, "invalid_token")


@jwt.expired_token_loader
def expired_token(_header, _payload):
    return error_response("Your session has expired. Please log in again.", 401, "token_expired")


@jwt.revoked_token_loader
def revoked_token(_header, _payload):
    return error_response("You have been logged out. Please log in again.", 401, "token_revoked")


def load_current_user():
    """Verify the JWT cookie (and CSRF header for unsafe methods) and load the user."""
    verify_jwt_in_request()
    identity = get_jwt_identity()
    try:
        user = db.session.get(User, int(identity))
    except (TypeError, ValueError):
        user = None
    if user is None or not user.is_active or user.membership is None:
        raise ApiError("Your account is not active.", 401, "unauthorized")
    g.user = user
    g.company_id = user.membership.company_id
    g.role = user.membership.role
    return user


def require_permission(permission):
    """Decorator: user must be logged in and have the given permission."""
    allowed_roles = PERMISSIONS[permission]

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            load_current_user()
            if g.role not in allowed_roles:
                raise ApiError("You do not have permission to perform this action.", 403, "forbidden")
            return view(*args, **kwargs)
        return wrapper
    return decorator


def has_permission(permission):
    return getattr(g, "role", None) in PERMISSIONS[permission]
