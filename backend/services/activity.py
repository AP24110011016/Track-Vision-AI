"""Write entries to the activity / audit log."""
from flask import g

from backend.extensions import db
from backend.models import ActivityLog
from backend.models.base import utc_now


def log_activity(action, message, entity_type=None, entity_id=None, company_id=None, user_id=None):
    """
    Add an audit entry to the current session. The caller commits, so the
    log entry is saved in the same transaction as the change it describes.
    """
    entry = ActivityLog(
        company_id=company_id or g.company_id,
        user_id=user_id if user_id is not None else getattr(getattr(g, "user", None), "id", None),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        message=message[:255],
        created_at=utc_now(),
    )
    db.session.add(entry)
    return entry
