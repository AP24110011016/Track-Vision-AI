"""Dashboard numbers. Every figure is a real COUNT from the database."""
from datetime import timedelta

from flask import Blueprint, current_app, g, request
from sqlalchemy import func

from backend.extensions import db
from backend.models import ActivityLog, AssetEvaluation, Brand, GeneratedAsset, GenerationJob, Shipment
from backend.models.base import utc_now
from backend.services.auth_service import require_permission
from backend.utils.responses import ok
from ml_engine.prompt_engine.event_templates import EVENTS_BY_CODE

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@dashboard_bp.get("/summary")
@require_permission("view")
def summary():
    company_id = g.company_id
    asset_counts = dict(
        db.session.query(GeneratedAsset.status, func.count(GeneratedAsset.id))
        .filter(GeneratedAsset.company_id == company_id).group_by(GeneratedAsset.status).all()
    )
    job_counts = dict(
        db.session.query(GenerationJob.status, func.count(GenerationJob.id))
        .filter(GenerationJob.company_id == company_id).group_by(GenerationJob.status).all()
    )
    shipment_status = dict(
        db.session.query(Shipment.status, func.count(Shipment.id))
        .filter(Shipment.company_id == company_id).group_by(Shipment.status).all()
    )

    # Assets created per day for the last 14 days (for the line chart).
    since = utc_now() - timedelta(days=13)
    daily_rows = (db.session.query(func.date(GeneratedAsset.created_at), func.count(GeneratedAsset.id))
                  .filter(GeneratedAsset.company_id == company_id, GeneratedAsset.created_at >= since.date())
                  .group_by(func.date(GeneratedAsset.created_at)).all())
    daily_map = {str(day): count for day, count in daily_rows}
    daily = []
    for offset in range(14):
        day = (since + timedelta(days=offset)).date().isoformat()
        daily.append({"date": day, "count": daily_map.get(day, 0)})

    # Brand performance: real counts per brand plus the mean of each asset's latest TVS.
    brand_performance = []
    for brand in Brand.query.filter_by(company_id=company_id).order_by(Brand.name).all():
        assets = GeneratedAsset.query.filter_by(company_id=company_id, brand_id=brand.id).all()
        scored = [a for a in assets if a.latest_evaluation and a.latest_evaluation.tvs_score is not None]
        scores = [a.latest_evaluation.tvs_score for a in scored]
        approved_events = {a.event_code for a in assets if a.status == "approved"}
        brand_performance.append({
            "brand_id": brand.id,
            "name": brand.name,
            "primary": brand.palette.primary_hex if brand.palette else None,
            "assets": len(assets),
            "approved": sum(1 for a in assets if a.status == "approved"),
            "pending": sum(1 for a in assets if a.status == "pending_review"),
            "rejected": sum(1 for a in assets if a.status == "rejected"),
            "mean_tvs": round(sum(scores) / len(scores), 1) if scores else None,
            # Honesty flags for that mean: unrated (provisional) scores, or demo drawings rather than AI output.
            "tvs_provisional": any(a.latest_evaluation.tvs_is_provisional for a in scored),
            "tvs_includes_demo": any(a.is_placeholder for a in scored),
            "stages_with_approved_art": len(approved_events),   # out of 10
        })

    recent_jobs = (GenerationJob.query.filter_by(company_id=company_id)
                   .order_by(GenerationJob.created_at.desc()).limit(5).all())

    total_assets = sum(asset_counts.values())
    evaluated_assets = (db.session.query(func.count(func.distinct(AssetEvaluation.asset_id)))
                        .join(GeneratedAsset).filter(GeneratedAsset.company_id == company_id).scalar())
    return ok({
        "total_brands": Brand.query.filter_by(company_id=company_id).count(),
        "total_assets": total_assets,
        "pending_approvals": asset_counts.get("pending_review", 0),
        "approved_assets": asset_counts.get("approved", 0),
        "rejected_assets": asset_counts.get("rejected", 0),
        "evaluated_assets": evaluated_assets,
        "shipment_count": sum(shipment_status.values()),
        "approval_rate": round(100 * asset_counts.get("approved", 0) / total_assets, 1) if total_assets else None,
        "job_status_counts": job_counts,
        "shipment_status_counts": [
            {"event_code": code, "label": EVENTS_BY_CODE[code]["label"], "count": shipment_status.get(code, 0)}
            for code in EVENTS_BY_CODE
        ],
        "assets_per_day": daily,
        "recent_jobs": [job.to_dict() for job in recent_jobs],
        "brand_performance": brand_performance,
        "generation_mode": current_app.config["GENERATION_MODE"],
    })


@dashboard_bp.get("/activity")
@require_permission("view")
def activity():
    try:
        limit = min(50, max(1, int(request.args.get("limit", 15))))
    except ValueError:
        limit = 15
    entries = (ActivityLog.query.filter_by(company_id=g.company_id)
               .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(limit).all())
    return ok([e.to_dict() for e in entries])
