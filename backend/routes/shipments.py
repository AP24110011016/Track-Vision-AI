"""Shipment records and their verified event history (Editor / Admin)."""
import secrets
import string

from flask import Blueprint, g, request

from backend.extensions import db
from backend.models import AppSetting, Shipment
from backend.services.activity import log_activity
from backend.services.auth_service import require_permission
from backend.services.brand_service import get_company_brand
from backend.services.shipment_service import add_event, get_company_shipment
from backend.utils.responses import ApiError, ok
from backend.utils.validation import TRACKING_ID_PATTERN, Validator, get_json_body, paginate, pagination_args
from ml_engine.prompt_engine.event_templates import ALLOWED_TRANSITIONS, EVENT_CODES, SHIPMENT_EVENTS

shipments_bp = Blueprint("shipments", __name__, url_prefix="/api")


def _new_tracking_id():
    alphabet = string.ascii_uppercase + string.digits
    while True:
        candidate = "TV" + "".join(secrets.choice(alphabet) for _ in range(10))
        if not Shipment.query.filter_by(tracking_id=candidate).first():
            return candidate


@shipments_bp.get("/events")
@require_permission("view")
def list_events():
    """The ten supported shipment events and which events may follow each one."""
    return ok({
        "events": SHIPMENT_EVENTS,
        "transitions": {str(k): list(v) for k, v in ALLOWED_TRANSITIONS.items() if k is not None},
        "initial": list(ALLOWED_TRANSITIONS[None]),
    })


@shipments_bp.get("/shipments")
@require_permission("view")
def list_shipments():
    page, per_page = pagination_args()
    query = Shipment.query.filter_by(company_id=g.company_id)
    status = request.args.get("status")
    if status in EVENT_CODES:
        query = query.filter_by(status=status)
    brand_id = request.args.get("brand_id", type=int)
    if brand_id:
        query = query.filter_by(brand_id=brand_id)
    search = request.args.get("q", "").strip().upper()
    if search:
        query = query.filter(Shipment.tracking_id.like(f"%{search[:32]}%"))
    query = query.order_by(Shipment.updated_at.desc(), Shipment.id.desc())
    items, meta = paginate(query, page, per_page)
    return ok([s.to_dict() for s in items], meta=meta)


@shipments_bp.post("/shipments")
@require_permission("manage_shipments")
def create_shipment():
    v = Validator(get_json_body())
    tracking_id = v.string("tracking_id", max_length=32)
    origin = v.string("origin", required=True, max_length=120)
    destination = v.string("destination", required=True, max_length=120)
    brand_id = v.integer("brand_id", minimum=1)
    eta = v.date_value("estimated_delivery")
    recipient_name = v.string("recipient_name", max_length=120)
    recipient_email = v.email("recipient_email")
    if tracking_id:
        tracking_id = tracking_id.upper()
        if not TRACKING_ID_PATTERN.match(tracking_id):
            v.errors["tracking_id"] = "6-32 characters: capital letters, digits and dashes."
    v.raise_if_errors()
    if tracking_id and Shipment.query.filter_by(tracking_id=tracking_id).first():
        raise ApiError("This tracking ID already exists.", 409, "duplicate", {"tracking_id": "Already used."})
    if brand_id is None and "brand_id" not in v.data:
        # fall back to the workspace's default brand (Settings > Workspace)
        default = AppSetting.query.filter_by(company_id=g.company_id, key="default_brand_id").first()
        brand_id = default.value if default and default.value else None
    if brand_id:
        get_company_brand(brand_id)  # ownership check

    shipment = Shipment(company_id=g.company_id, brand_id=brand_id, tracking_id=tracking_id or _new_tracking_id(),
                        origin=origin, destination=destination, current_location=origin,
                        estimated_delivery=eta, recipient_name=recipient_name, recipient_email=recipient_email)
    db.session.add(shipment)
    db.session.flush()
    add_event(shipment, "order_confirmed", location=origin, user_id=g.user.id, company_id=g.company_id)
    log_activity("shipment.created", f"Shipment {shipment.tracking_id} created", "shipment", shipment.id)
    db.session.commit()
    return ok(shipment.to_dict(include_events=True), 201)


@shipments_bp.get("/shipments/<int:shipment_id>")
@require_permission("view")
def get_shipment(shipment_id):
    return ok(get_company_shipment(shipment_id).to_dict(include_events=True))


@shipments_bp.put("/shipments/<int:shipment_id>")
@require_permission("manage_shipments")
def update_shipment(shipment_id):
    """Edit descriptive fields. Status can only change by adding an event."""
    shipment = get_company_shipment(shipment_id)
    body = get_json_body()
    if "status" in body:
        raise ApiError("Status changes must be recorded as shipment events.", 422, "validation_error",
                       {"status": "Add an event instead."})
    v = Validator(body)
    updates = {}
    if "destination" in body:
        updates["destination"] = v.string("destination", required=True, max_length=120)
    if "estimated_delivery" in body:
        updates["estimated_delivery"] = v.date_value("estimated_delivery")
    if "recipient_name" in body:
        updates["recipient_name"] = v.string("recipient_name", max_length=120)
    if "recipient_email" in body:
        updates["recipient_email"] = v.email("recipient_email")
    if "brand_id" in body:
        updates["brand_id"] = v.integer("brand_id", minimum=1)
    v.raise_if_errors()
    if updates.get("brand_id"):
        get_company_brand(updates["brand_id"])
    for key, value in updates.items():
        setattr(shipment, key, value)
    log_activity("shipment.updated", f"Shipment {shipment.tracking_id} updated", "shipment", shipment.id)
    db.session.commit()
    return ok(shipment.to_dict(include_events=True))


@shipments_bp.post("/shipments/<int:shipment_id>/events")
@require_permission("manage_shipments")
def create_event(shipment_id):
    shipment = get_company_shipment(shipment_id)
    v = Validator(get_json_body())
    event_code = v.choice("event_code", EVENT_CODES, required=True)
    location = v.string("location", max_length=120)
    note = v.string("note", max_length=255)
    occurred_at = v.datetime_value("occurred_at")
    v.raise_if_errors()
    add_event(shipment, event_code, location, note, occurred_at, "manual", g.user.id, g.company_id)
    db.session.commit()
    return ok(shipment.to_dict(include_events=True), 201)
