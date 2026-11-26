"""Shared helpers for models."""
from datetime import datetime, timezone

from backend.extensions import db


def utc_now():
    """Naive UTC timestamp (MySQL DATETIME has no timezone)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(value):
    """Serialise a datetime/date to ISO-8601 (with Z for datetimes)."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(microsecond=0).isoformat() + "Z"
    return value.isoformat()


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)


# Allowed values, used both in CHECK constraints and in validation code.
ROLES = ("admin", "editor", "reviewer")
JOB_STATUSES = ("queued", "running", "completed", "failed", "cancelled")
ASSET_STATUSES = ("pending_review", "approved", "rejected")
EVENT_SOURCES = ("manual", "simulated_webhook", "seed")


def in_list_check(column, values, name):
    """Build a CHECK constraint 'column IN (...)' (enforced by MySQL 8.0.16+)."""
    quoted = ", ".join(f"'{v}'" for v in values)
    return db.CheckConstraint(f"{column} IN ({quoted})", name=name)
