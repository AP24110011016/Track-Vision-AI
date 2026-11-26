"""Human approval workflow with validated status transitions."""
from flask import g

from backend.extensions import db
from backend.models import ApprovalRecord, GeneratedAsset
from backend.services.activity import log_activity
from backend.services.evaluation_service import add_version
from backend.utils.responses import ApiError

# pending_review -> approved | rejected
# approved       -> rejected   (an approval can be revoked, with a reason)
# rejected       -> (final; generate a new candidate instead)
ALLOWED_TRANSITIONS = {
    "pending_review": {"approved", "rejected"},
    "approved": {"rejected"},
    "rejected": set(),
}


def get_company_asset(asset_id):
    asset = db.session.get(GeneratedAsset, asset_id)
    if asset is None or asset.company_id != g.company_id:
        raise ApiError("Asset not found.", 404, "not_found")
    return asset


def decide(asset, decision, reason, reviewer):
    new_status = {"approve": "approved", "reject": "rejected"}[decision]
    if new_status not in ALLOWED_TRANSITIONS[asset.status]:
        raise ApiError(f"An asset that is '{asset.status}' cannot be {new_status}.", 409, "invalid_transition")
    if new_status == "rejected" and not (reason and reason.strip()):
        raise ApiError("A reason is required when rejecting.", 422, "validation_error",
                       {"reason": "Please explain why the asset is rejected."})
    if asset.latest_evaluation is None or not asset.latest_evaluation.file_valid:
        if new_status == "approved":
            raise ApiError("Only evaluated, valid images can be approved.", 409, "invalid_transition")

    record = ApprovalRecord(asset=asset, reviewer_id=reviewer.id, decision=new_status,
                            previous_status=asset.status, new_status=new_status,
                            reason=(reason or "").strip()[:500] or None)
    previous = asset.status
    asset.status = new_status
    db.session.add(record)
    add_version(asset, new_status, f"{previous} -> {new_status}" + (f": {record.reason}" if record.reason else ""),
                reviewer.id, {"status": new_status})
    log_activity(f"asset.{new_status}", f"Asset #{asset.id} {new_status} by {reviewer.full_name}",
                 "asset", asset.id)
    db.session.commit()
    return record
