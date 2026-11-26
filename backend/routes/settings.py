"""Settings and Integrations: company, profile, users/roles, generation service status, simulated webhook."""
import secrets

from flask import Blueprint, current_app, g
from sqlalchemy import text

from backend.extensions import db
from backend.models import AppSetting, Brand, CompanyMembership, IntegrationConfig, Shipment, User
from backend.models.base import ROLES, utc_now
from backend.routes.auth import _password_errors
from backend.services.activity import log_activity
from backend.services.auth_service import has_permission, load_current_user, require_permission
from backend.services.shipment_service import add_event
from backend.utils.responses import ApiError, ok
from backend.utils.validation import Validator, get_json_body
from ml_engine.diffusion.generation_client import GenerationError, RemoteDiffusionClient
from ml_engine.diffusion.model_config import DEFAULT_SETTINGS, LIMITS
from ml_engine.prompt_engine.event_templates import EVENT_CODES

settings_bp = Blueprint("settings", __name__, url_prefix="/api")

# Default values for per-company settings.
SETTING_DEFAULTS = {
    "default_guidance_scale": DEFAULT_SETTINGS["guidance_scale"],
    "default_inference_steps": DEFAULT_SETTINGS["inference_steps"],
    "default_num_candidates": DEFAULT_SETTINGS["num_candidates"],
    "auto_evaluate": True,
    "default_brand_id": None,   # brand pre-selected for new shipments
}


def _company_settings(company_id):
    stored = {s.key: s.value for s in AppSetting.query.filter_by(company_id=company_id).all()}
    return {key: stored.get(key, default) for key, default in SETTING_DEFAULTS.items()}


def _simulated_webhook(company_id):
    integration = IntegrationConfig.query.filter_by(company_id=company_id, provider="simulated_webhook").first()
    if integration is None:
        integration = IntegrationConfig(company_id=company_id, provider="simulated_webhook",
                                        display_name="Simulated logistics webhook (test harness)",
                                        is_enabled=True, is_simulated=True,
                                        config={"description": "Lets you send a fake carrier status update "
                                                               "to test the pipeline. Not a real integration."})
        db.session.add(integration)
        db.session.flush()
    return integration


@settings_bp.get("/settings")
@require_permission("view")
def get_settings():
    config = current_app.config
    data = {
        "company": g.user.membership.company.to_dict(),
        "user": g.user.to_dict(),
        "role": g.role,
        "permissions": {"manage_settings": has_permission("manage_settings"),
                        "manage_users": has_permission("manage_users")},
        "settings": _company_settings(g.company_id),
        "limits": {k: list(v) for k, v in LIMITS.items()},
        "brands": [{"id": b.id, "name": b.name, "palette": b.palette.to_dict() if b.palette else None,
                    "reference_count": len(b.references), "has_logo": bool(b.logo_path)}
                   for b in Brand.query.filter_by(company_id=g.company_id).order_by(Brand.name).all()],
        "generation": {
            "mode": config["GENERATION_MODE"],
            "service_url_configured": bool(config["GENERATION_SERVICE_URL"]),
            # Show only the host so the full URL / token are never sent to the browser.
            "service_host": config["GENERATION_SERVICE_URL"].split("//")[-1].split("/")[0]
            if config["GENERATION_SERVICE_URL"] else None,
            "token_configured": bool(config["GENERATION_SERVICE_TOKEN"]),
            "model_id": config["DIFFUSION_MODEL_ID"] or None,
            "note": "Generation mode, service URL and token are environment variables (.env). "
                    "They are not editable from the browser on purpose.",
        },
    }
    if has_permission("manage_users"):
        members = CompanyMembership.query.filter_by(company_id=g.company_id).all()
        data["users"] = [m.user.to_dict() for m in members]
    return ok(data)


@settings_bp.put("/settings")
@require_permission("manage_settings")
def update_settings():
    v = Validator(get_json_body())
    company_name = v.string("company_name", min_length=2, max_length=120)
    contact_email = v.email("contact_email")
    values = {
        "default_guidance_scale": v.number("default_guidance_scale", minimum=LIMITS["guidance_scale"][0],
                                           maximum=LIMITS["guidance_scale"][1]),
        "default_inference_steps": v.integer("default_inference_steps", minimum=LIMITS["inference_steps"][0],
                                             maximum=LIMITS["inference_steps"][1]),
        "default_num_candidates": v.integer("default_num_candidates", minimum=1, maximum=4),
    }
    if "auto_evaluate" in v.data:
        values["auto_evaluate"] = v.boolean("auto_evaluate")
    clear_default_brand = "default_brand_id" in v.data and v.data["default_brand_id"] in (None, "")
    if "default_brand_id" in v.data and not clear_default_brand:
        values["default_brand_id"] = v.integer("default_brand_id", minimum=1)
    v.raise_if_errors()
    if values.get("default_brand_id"):
        brand = db.session.get(Brand, values["default_brand_id"])
        if brand is None or brand.company_id != g.company_id:
            raise ApiError("Brand not found.", 404, "not_found")

    company = g.user.membership.company
    if company_name:
        company.name = company_name
    if contact_email is not None and "contact_email" in v.data:
        company.contact_email = contact_email
    if clear_default_brand:
        values["default_brand_id"] = None
    for key, value in values.items():
        if value is None and not (key == "default_brand_id" and clear_default_brand):
            continue
        setting = AppSetting.query.filter_by(company_id=g.company_id, key=key).first()
        if setting is None:
            setting = AppSetting(company_id=g.company_id, key=key)
            db.session.add(setting)
        setting.value = value
    log_activity("settings.updated", "Workspace settings updated", "company", g.company_id)
    db.session.commit()
    return ok({"company": company.to_dict(), "settings": _company_settings(g.company_id)})


@settings_bp.put("/settings/profile")
def update_profile():
    user = load_current_user()
    body = get_json_body()
    v = Validator(body)
    full_name = v.string("full_name", min_length=2, max_length=120)
    new_password = body.get("new_password")
    if new_password:
        if not user.check_password(body.get("current_password") or ""):
            v.errors["current_password"] = "Current password is incorrect."
        problem = _password_errors(new_password)
        if problem:
            v.errors["new_password"] = problem
    v.raise_if_errors()
    if full_name:
        user.full_name = full_name
    if new_password:
        user.set_password(new_password)
    db.session.commit()
    return ok(user.to_dict())


# ---------- users & roles (administrator) ----------

@settings_bp.post("/settings/users")
@require_permission("manage_users")
def create_user():
    """Admin adds a colleague to the workspace with a role and a one-time password."""
    v = Validator(get_json_body())
    full_name = v.string("full_name", required=True, min_length=2, max_length=120)
    email = v.email("email", required=True)
    role = v.choice("role", ROLES, required=True)
    v.raise_if_errors()
    if User.query.filter_by(email=email).first():
        raise ApiError("An account with this email already exists.", 409, "email_taken", {"email": "Already used."})
    temporary_password = secrets.token_urlsafe(9) + "7a"
    user = User(email=email, full_name=full_name)
    user.set_password(temporary_password)
    db.session.add(user)
    db.session.flush()
    db.session.add(CompanyMembership(user_id=user.id, company_id=g.company_id, role=role))
    log_activity("user.created", f"{full_name} added as {role}", "user", user.id)
    db.session.commit()
    # The temporary password is shown ONCE to the admin and never stored in plain text.
    return ok({"user": user.to_dict(), "temporary_password": temporary_password}, 201)


@settings_bp.put("/settings/users/<int:user_id>")
@require_permission("manage_users")
def update_user(user_id):
    membership = CompanyMembership.query.filter_by(user_id=user_id, company_id=g.company_id).first()
    if membership is None:
        raise ApiError("User not found.", 404, "not_found")
    v = Validator(get_json_body())
    role = v.choice("role", ROLES)
    is_active = v.boolean("is_active", default=membership.user.is_active) if "is_active" in v.data else None
    v.raise_if_errors()
    if user_id == g.user.id and ((role and role != "admin") or is_active is False):
        raise ApiError("You cannot remove your own administrator access.", 409, "invalid_state")
    if role:
        membership.role = role
    if is_active is not None:
        membership.user.is_active = is_active
    log_activity("user.updated", f"{membership.user.full_name} updated (role {membership.role})", "user", user_id)
    db.session.commit()
    return ok(membership.user.to_dict())


# ---------- integrations ----------

@settings_bp.get("/integrations/status")
@require_permission("view")
def integrations_status():
    config = current_app.config
    try:
        db.session.execute(text("SELECT 1"))
        database = {"status": "connected", "engine": db.engine.dialect.name}
    except Exception:
        database = {"status": "error", "engine": db.engine.dialect.name}

    if config["GENERATION_MODE"] == "placeholder":
        generation = {"status": "development_mode",
                      "message": "Development placeholder mode: images are labelled samples, not AI output."}
    else:
        try:
            health = RemoteDiffusionClient(config["GENERATION_SERVICE_URL"], config["GENERATION_SERVICE_TOKEN"]).health()
            generation = {"status": "connected", "model_id": health.get("model_id"),
                          "model_version": health.get("model_version"), "device": health.get("device")}
        except GenerationError as exc:
            generation = {"status": "unreachable", "message": str(exc)}

    webhook = _simulated_webhook(g.company_id)
    db.session.commit()
    return ok({"database": database, "generation_service": generation, "integrations": [webhook.to_dict()],
               "real_logistics_integrations": [],
               "note": "No real carrier integration is connected. Shipment data is entered in the app "
                       "or sent through the clearly labelled simulated webhook."})


@settings_bp.put("/integrations/<provider>")
@require_permission("manage_settings")
def update_integration(provider):
    """Enable or disable an integration. Only the simulated webhook exists in this project."""
    if provider != "simulated_webhook":
        raise ApiError("Unknown integration.", 404, "not_found")
    v = Validator(get_json_body())
    is_enabled = v.boolean("is_enabled")
    v.raise_if_errors()
    integration = _simulated_webhook(g.company_id)
    integration.is_enabled = is_enabled
    log_activity("integration.updated", f"Simulated webhook {'enabled' if is_enabled else 'disabled'}",
                 "integration", integration.id)
    db.session.commit()
    return ok(integration.to_dict())


@settings_bp.post("/integrations/webhook-test")
@require_permission("manage_shipments")
def simulated_webhook():
    """Simulate a carrier pushing a status update. Recorded with source='simulated_webhook'."""
    v = Validator(get_json_body())
    tracking_id = (v.string("tracking_id", required=True, max_length=32) or "").upper()
    event_code = v.choice("event_code", EVENT_CODES, required=True)
    location = v.string("location", max_length=120)
    v.raise_if_errors()
    shipment = Shipment.query.filter_by(tracking_id=tracking_id, company_id=g.company_id).first()
    if shipment is None:
        raise ApiError("No shipment with this tracking ID in your workspace.", 404, "not_found")
    webhook = _simulated_webhook(g.company_id)
    if not webhook.is_enabled:
        raise ApiError("The simulated webhook is disabled in Settings > Integrations.", 409, "integration_disabled")
    try:
        add_event(shipment, event_code, location, "Received from simulated webhook", None, "simulated_webhook",
                  g.user.id, g.company_id)
        webhook.last_test_result = f"OK: {tracking_id} -> {event_code}"
    except ApiError as exc:
        webhook.last_test_result = f"Rejected: {exc.message}"[:255]
        webhook.last_tested_at = utc_now()
        db.session.commit()
        raise
    webhook.last_tested_at = utc_now()
    db.session.commit()
    return ok({"simulated": True, "shipment": shipment.to_dict(include_events=True)}, 201)
