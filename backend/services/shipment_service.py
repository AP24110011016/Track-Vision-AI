"""Shipment status changes. Status always comes from recorded events, never from images."""
from flask import g

from backend.extensions import db
from backend.models import Shipment, ShipmentEvent
from backend.models.base import utc_now
from backend.services.activity import log_activity
from backend.utils.responses import ApiError
from ml_engine.prompt_engine.event_templates import ALLOWED_TRANSITIONS, EVENTS_BY_CODE, can_transition


def get_company_shipment(shipment_id):
    shipment = db.session.get(Shipment, shipment_id)
    if shipment is None or shipment.company_id != g.company_id:
        raise ApiError("Shipment not found.", 404, "not_found")
    return shipment


def add_event(shipment, event_code, location=None, note=None, occurred_at=None, source="manual", user_id=None,
              company_id=None):
    """Validate the transition, record the event and update the shipment status."""
    if event_code not in EVENTS_BY_CODE:
        raise ApiError("Unknown shipment event.", 422, "validation_error", {"event_code": "Unknown event."})
    current = shipment.status if shipment.events else None
    if not can_transition(current, event_code):
        allowed = ", ".join(EVENTS_BY_CODE[c]["label"] for c in ALLOWED_TRANSITIONS.get(current, ())) or "none"
        raise ApiError(f"Cannot move from '{EVENTS_BY_CODE[current]['label'] if current else 'new'}' to "
                       f"'{EVENTS_BY_CODE[event_code]['label']}'. Allowed next: {allowed}.",
                       409, "invalid_transition")
    occurred_at = occurred_at or utc_now()
    if shipment.events and occurred_at < shipment.events[-1].occurred_at:
        raise ApiError("Events must be added in time order.", 422, "validation_error",
                       {"occurred_at": "Earlier than the previous event."})

    event = ShipmentEvent(shipment=shipment, event_code=event_code, location=location, note=note,
                          occurred_at=occurred_at, source=source, created_by_id=user_id)
    db.session.add(event)
    shipment.status = event_code
    if location:
        shipment.current_location = location
    log_activity("shipment.event", f"{shipment.tracking_id}: {EVENTS_BY_CODE[event_code]['label']}"
                 + (" (simulated webhook)" if source == "simulated_webhook" else ""),
                 "shipment", shipment.id, company_id=company_id or shipment.company_id, user_id=user_id)
    return event
