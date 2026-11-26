"""Shipments and their verified event history."""
from backend.extensions import db
from backend.models.base import EVENT_SOURCES, TimestampMixin, in_list_check, iso
from ml_engine.prompt_engine.event_templates import EVENT_CODES, EVENTS_BY_CODE


class Shipment(TimestampMixin, db.Model):
    __tablename__ = "shipments"
    __table_args__ = (
        in_list_check("status", EVENT_CODES, "ck_shipment_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brands.id", ondelete="SET NULL"), nullable=True, index=True)
    tracking_id = db.Column(db.String(32), nullable=False, unique=True)
    status = db.Column(db.String(40), nullable=False, default="order_confirmed")
    origin = db.Column(db.String(120), nullable=False)
    destination = db.Column(db.String(120), nullable=False)
    current_location = db.Column(db.String(120), nullable=True)
    estimated_delivery = db.Column(db.Date, nullable=True)
    # Private customer data: never returned by the public tracking API.
    recipient_name = db.Column(db.String(120), nullable=True)
    recipient_email = db.Column(db.String(255), nullable=True)
    is_sample = db.Column(db.Boolean, nullable=False, default=False)

    brand = db.relationship("Brand")
    events = db.relationship("ShipmentEvent", back_populates="shipment", cascade="all, delete-orphan",
                             order_by="ShipmentEvent.occurred_at")

    def to_dict(self, include_events=False):
        data = {
            "id": self.id,
            "tracking_id": self.tracking_id,
            "status": self.status,
            "status_label": EVENTS_BY_CODE[self.status]["label"],
            "origin": self.origin,
            "destination": self.destination,
            "current_location": self.current_location,
            "estimated_delivery": iso(self.estimated_delivery),
            "recipient_name": self.recipient_name,
            "recipient_email": self.recipient_email,
            "brand_id": self.brand_id,
            "brand_name": self.brand.name if self.brand else None,
            "is_sample": self.is_sample,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }
        if include_events:
            data["events"] = [e.to_dict() for e in self.events]
        return data


class ShipmentEvent(TimestampMixin, db.Model):
    __tablename__ = "shipment_events"
    __table_args__ = (
        in_list_check("event_code", EVENT_CODES, "ck_shipment_event_code"),
        in_list_check("source", EVENT_SOURCES, "ck_shipment_event_source"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shipment_id = db.Column(db.Integer, db.ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True)
    event_code = db.Column(db.String(40), nullable=False)
    location = db.Column(db.String(120), nullable=True)
    note = db.Column(db.String(255), nullable=True)
    occurred_at = db.Column(db.DateTime, nullable=False)
    source = db.Column(db.String(30), nullable=False, default="manual")
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    shipment = db.relationship("Shipment", back_populates="events")

    def to_dict(self):
        return {
            "id": self.id,
            "event_code": self.event_code,
            "label": EVENTS_BY_CODE[self.event_code]["label"],
            "location": self.location,
            "note": self.note,
            "occurred_at": iso(self.occurred_at),
            "source": self.source,
        }
