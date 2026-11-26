"""
Public customer tracking API (no login).

Only the minimum needed by a customer is returned: tracking ID, verified
status, city-level location, ETA, the event timeline and brand styling.
Recipient details, company records, prompts, scores and approval data are
never included. Only APPROVED artwork can be served.
"""
from flask import Blueprint, send_file

from backend.models import GeneratedAsset, Shipment, TrackingPageConfig
from backend.models.base import iso
from backend.services.file_storage import resolve_storage_path
from backend.utils.responses import ApiError, ok
from backend.utils.validation import TRACKING_ID_PATTERN
from ml_engine.prompt_engine.event_templates import EVENTS_BY_CODE

tracking_bp = Blueprint("tracking", __name__, url_prefix="/api/tracking")


def _find_shipment(tracking_id):
    tracking_id = (tracking_id or "").strip().upper()
    if not TRACKING_ID_PATTERN.match(tracking_id):
        raise ApiError("Tracking ID not found.", 404, "not_found")
    shipment = Shipment.query.filter_by(tracking_id=tracking_id).first()
    if shipment is None:
        raise ApiError("Tracking ID not found.", 404, "not_found")
    return shipment


def approved_illustration(shipment):
    """Most recent APPROVED asset of the shipment's brand for its CURRENT status."""
    if shipment.brand_id is None:
        return None
    return (GeneratedAsset.query
            .filter_by(brand_id=shipment.brand_id, event_code=shipment.status, status="approved")
            .order_by(GeneratedAsset.updated_at.desc(), GeneratedAsset.id.desc()).first())


@tracking_bp.get("/<tracking_id>")
def public_tracking(tracking_id):
    shipment = _find_shipment(tracking_id)
    brand = shipment.brand
    illustration = approved_illustration(shipment)
    status_event = EVENTS_BY_CODE[shipment.status]
    palette = brand.palette if brand else None

    return ok({
        "tracking_id": shipment.tracking_id,
        "status": shipment.status,
        "status_label": status_event["label"],
        "status_description": status_event["description"],
        "is_problem": status_event["is_problem"],
        "is_delivered": shipment.status == "delivered",
        "current_location": shipment.current_location,
        "origin": shipment.origin,
        "destination": shipment.destination,
        "estimated_delivery": iso(shipment.estimated_delivery),
        "last_updated": iso(shipment.events[-1].occurred_at) if shipment.events else None,
        "history": [{
            "event_code": e.event_code,
            "label": EVENTS_BY_CODE[e.event_code]["label"],
            "location": e.location,
            "occurred_at": iso(e.occurred_at),
        } for e in reversed(shipment.events)],
        "brand": {
            "name": brand.name,
            "primary": palette.primary_hex if palette else None,
            "secondary": palette.secondary_hex if palette else None,
            "accent": palette.accent_hex if palette else None,
            "logo_url": f"/api/tracking/{shipment.tracking_id}/logo" if brand.logo_path else None,
        } if brand else None,
        "illustration": {
            "url": f"/api/tracking/{shipment.tracking_id}/illustration",
            "is_fallback": illustration is None,
            # Honest labelling if a development placeholder was approved for a demo.
            "is_placeholder": bool(illustration and illustration.is_placeholder),
            "alt": f"Illustration for the status: {status_event['label']}",
        },
        "page": _page_design(shipment),
        "is_sample": shipment.is_sample,
        "disclaimer": "Shipment status, location and dates come from recorded shipment events. "
                      "The illustration is decorative and is not proof of delivery.",
    })


def _page_design(shipment):
    """Presentation settings from the Tracking Page Composer (defaults if none saved)."""
    config = TrackingPageConfig.query.filter_by(brand_id=shipment.brand_id).first() if shipment.brand_id else None
    data = config.to_dict() if config else dict(TrackingPageConfig.DEFAULTS)
    data.pop("brand_id", None)
    data.pop("updated_at", None)
    return data


@tracking_bp.get("/<tracking_id>/illustration")
def public_illustration(tracking_id):
    shipment = _find_shipment(tracking_id)
    illustration = approved_illustration(shipment)
    if illustration is None:
        raise ApiError("No approved illustration.", 404, "not_found")
    response = send_file(resolve_storage_path(illustration.file_path, must_exist=True), mimetype=illustration.mime_type)
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


@tracking_bp.get("/<tracking_id>/logo")
def public_logo(tracking_id):
    shipment = _find_shipment(tracking_id)
    if shipment.brand is None or not shipment.brand.logo_path:
        raise ApiError("No logo.", 404, "not_found")
    return send_file(resolve_storage_path(shipment.brand.logo_path, must_exist=True), mimetype=shipment.brand.logo_mime or "image/png")

