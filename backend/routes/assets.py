"""Asset Library, Visual Intelligence Lab and Approval Center API."""
from flask import Blueprint, g, request, send_file
from sqlalchemy import or_

from backend.extensions import db
from backend.models import ApprovalRecord, AssetEvaluation, ExperimentRun, GeneratedAsset, GenerationJob
from backend.services.activity import log_activity
from backend.services.approval_service import decide, get_company_asset
from backend.services.auth_service import has_permission, require_permission
from backend.services.brand_service import get_company_brand
from backend.services.evaluation_service import (
    add_version,
    brand_consistency_summary,
    evaluate_asset,
    record_human_rating,
)
from backend.services.file_storage import delete_stored_file, resolve_storage_path
from backend.utils.responses import ApiError, ok
from backend.utils.validation import Validator, get_json_body, paginate, pagination_args
from ml_engine.evaluation.candidate_ranking import spearman_rank_correlation
from ml_engine.evaluation.trackvision_score import compute_tvs, rating_to_score
from ml_engine.prompt_engine.event_templates import EVENT_CODES

assets_bp = Blueprint("assets", __name__, url_prefix="/api")


@assets_bp.get("/assets")
@require_permission("view")
def list_assets():
    page, per_page = pagination_args(default_per_page=24)
    query = GeneratedAsset.query.filter(GeneratedAsset.company_id == g.company_id).join(GenerationJob)
    args = request.args
    if args.get("brand_id", type=int):
        query = query.filter(GeneratedAsset.brand_id == args.get("brand_id", type=int))
    if args.get("event_code") in EVENT_CODES:
        query = query.filter(GeneratedAsset.event_code == args["event_code"])
    if args.get("status") in ("pending_review", "approved", "rejected"):
        query = query.filter(GeneratedAsset.status == args["status"])
    if args.get("saved") == "true":
        query = query.filter(GeneratedAsset.is_saved.is_(True))
    search = args.get("q", "").strip()
    if search:
        like = f"%{search[:80]}%"
        query = query.filter(or_(GenerationJob.prompt.ilike(like), GenerationJob.art_direction.ilike(like)))

    sort = args.get("sort", "newest")
    if sort == "oldest":
        query = query.order_by(GeneratedAsset.created_at.asc(), GeneratedAsset.id.asc())
    elif sort == "score":
        # latest evaluation score via correlated subquery
        latest_score = (db.session.query(AssetEvaluation.tvs_score)
                        .filter(AssetEvaluation.asset_id == GeneratedAsset.id)
                        .order_by(AssetEvaluation.id.desc()).limit(1).correlate(GeneratedAsset).scalar_subquery())
        query = query.order_by(latest_score.desc(), GeneratedAsset.id.desc())
    else:
        query = query.order_by(GeneratedAsset.created_at.desc(), GeneratedAsset.id.desc())
    items, meta = paginate(query, page, per_page)
    return ok([a.to_dict() for a in items], meta=meta)


@assets_bp.get("/assets/<int:asset_id>")
@require_permission("view")
def get_asset(asset_id):
    asset = get_company_asset(asset_id)
    data = asset.to_dict(include_job=True)
    data["evaluation"] = asset.latest_evaluation.to_dict() if asset.latest_evaluation else None
    data["approvals"] = [a.to_dict() for a in asset.approvals]
    return ok(data)


@assets_bp.get("/assets/<int:asset_id>/image")
@require_permission("view")
def asset_image(asset_id):
    asset = get_company_asset(asset_id)
    return send_file(resolve_storage_path(asset.file_path, must_exist=True), mimetype=asset.mime_type)


@assets_bp.delete("/assets/<int:asset_id>")
@require_permission("delete_assets")
def delete_asset(asset_id):
    asset = get_company_asset(asset_id)
    if asset.status == "approved":
        raise ApiError("Approved assets may be shown to customers. Revoke (reject) the approval first.",
                       409, "invalid_state")
    path = asset.file_path
    log_activity("asset.deleted", f"Asset #{asset.id} deleted", "asset", asset.id)
    ExperimentRun.query.filter_by(asset_id=asset.id).update({"asset_id": None})
    db.session.delete(asset)
    db.session.commit()
    delete_stored_file(path)
    return ok({"deleted": True})


@assets_bp.get("/assets/<int:asset_id>/versions")
@require_permission("view")
def asset_versions(asset_id):
    asset = get_company_asset(asset_id)
    return ok([v.to_dict() for v in asset.versions])


@assets_bp.post("/assets/<int:asset_id>/save")
@require_permission("create_generation")
def save_asset(asset_id):
    """Mark/unmark a candidate as saved ("keep this one")."""
    asset = get_company_asset(asset_id)
    asset.is_saved = not asset.is_saved
    add_version(asset, "saved" if asset.is_saved else "unsaved",
                "Saved by user" if asset.is_saved else "Removed from saved", g.user.id)
    db.session.commit()
    return ok(asset.to_dict())


# ---------- evaluation ----------

@assets_bp.post("/assets/<int:asset_id>/evaluate")
@require_permission("evaluate_assets")
def run_evaluation(asset_id):
    asset = get_company_asset(asset_id)
    evaluation = evaluate_asset(asset, g.user.id)
    db.session.commit()
    return ok(evaluation.to_dict(), 201)


@assets_bp.get("/assets/<int:asset_id>/evaluation")
@require_permission("view")
def get_evaluation(asset_id):
    asset = get_company_asset(asset_id)
    if asset.latest_evaluation is None:
        raise ApiError("This asset has not been evaluated yet.", 404, "not_found")
    return ok({"evaluation": asset.latest_evaluation.to_dict(),
               "history": [{"id": e.id, "tvs_score": e.tvs_score, "created_at": e.to_dict()["created_at"]}
                           for e in asset.evaluations]})


@assets_bp.post("/assets/<int:asset_id>/ratings")
@require_permission("review_assets")
def rate_asset(asset_id):
    asset = get_company_asset(asset_id)
    v = Validator(get_json_body())
    brand_rating = v.integer("brand_rating", required=True, minimum=1, maximum=5)
    event_rating = v.integer("event_rating", required=True, minimum=1, maximum=5)
    v.raise_if_errors()
    evaluation = record_human_rating(asset, brand_rating, event_rating, g.user.id)
    log_activity("asset.rated", f"Asset #{asset.id} rated {brand_rating}/5 brand, {event_rating}/5 event",
                 "asset", asset.id)
    db.session.commit()
    return ok(evaluation.to_dict())


@assets_bp.get("/evaluation/brands/<int:brand_id>/consistency")
@require_permission("view")
def brand_consistency(brand_id):
    brand = get_company_brand(brand_id)
    return ok({"brand": {"id": brand.id, "name": brand.name, "palette": brand.palette.to_dict() if brand.palette else None},
               "events": brand_consistency_summary(brand.id, g.company_id)})


@assets_bp.get("/evaluation/ranking-agreement")
@require_permission("view")
def ranking_agreement():
    """
    Experiment 5: does the automatic ranking agree with human preference?
    automatic = TVS from B, Q and rule-based E only (no human input)
    human     = mean of the two human ratings (mapped to 0-100)
    """
    query = GeneratedAsset.query.filter_by(company_id=g.company_id)
    if request.args.get("brand_id", type=int):
        query = query.filter_by(brand_id=request.args.get("brand_id", type=int))
    pairs = []
    for asset in query.all():
        e = asset.latest_evaluation
        if not e or not e.file_valid or e.human_brand_rating is None or e.human_event_rating is None:
            continue
        automatic, _ = compute_tvs(e.brand_colour_score, e.quality_score, e.event_rule_score, None)
        human = (rating_to_score(e.human_brand_rating) + rating_to_score(e.human_event_rating)) / 2
        pairs.append({"asset_id": asset.id, "event_code": asset.event_code, "automatic": automatic, "human": human,
                      "is_placeholder": asset.is_placeholder})
    rho = spearman_rank_correlation([p["automatic"] for p in pairs], [p["human"] for p in pairs])
    return ok({"pairs": pairs, "n": len(pairs), "spearman_rho": rho,
               "note": "Needs at least 3 human-rated assets with varied ratings. Placeholder images are not "
                       "valid research data." if rho is None else
                       "Spearman rank correlation between automatic and human scores."})


@assets_bp.get("/experiments")
@require_permission("view")
def list_experiments():
    runs = ExperimentRun.query.filter_by(company_id=g.company_id).order_by(ExperimentRun.created_at.desc()).all()
    summary = {}
    for run in runs:
        key = (run.experiment_key, run.variant)
        bucket = summary.setdefault(key, {"experiment_key": run.experiment_key, "variant": run.variant,
                                          "n": 0, "brand_colour": [], "consistency": [], "quality": [],
                                          "human_brand": [], "human_event": [], "is_placeholder": False})
        bucket["n"] += 1
        bucket["is_placeholder"] = bucket["is_placeholder"] or run.is_placeholder
        metrics = run.metrics or {}
        for field, metric in (("brand_colour", "brand_colour_score"), ("consistency", "colour_consistency"),
                              ("quality", "quality_score")):
            if metrics.get(metric) is not None:
                bucket[field].append(metrics[metric])
        # human annotations are added later, so read them from the asset's current evaluation
        asset = db.session.get(GeneratedAsset, run.asset_id) if run.asset_id else None
        evaluation = asset.latest_evaluation if asset else None
        if evaluation and evaluation.human_brand_rating is not None:
            bucket["human_brand"].append(evaluation.human_brand_rating)
            bucket["human_event"].append(evaluation.human_event_rating)
    rows = []
    for bucket in summary.values():
        bucket["n_human_rated"] = len(bucket["human_brand"])
        for field in ("brand_colour", "consistency", "quality", "human_brand", "human_event"):
            values = bucket[field]
            bucket[field] = round(sum(values) / len(values), 2) if values else None
        rows.append(bucket)
    return ok({"summary": rows, "runs": [r.to_dict() for r in runs[:200]]})


# ---------- approval ----------

@assets_bp.post("/assets/<int:asset_id>/approve")
@require_permission("review_assets")
def approve(asset_id):
    asset = get_company_asset(asset_id)
    body = get_json_body()
    record = decide(asset, "approve", body.get("reason") if isinstance(body.get("reason"), str) else None, g.user)
    return ok({"asset": asset.to_dict(), "approval": record.to_dict()})


@assets_bp.post("/assets/<int:asset_id>/reject")
@require_permission("review_assets")
def reject(asset_id):
    asset = get_company_asset(asset_id)
    body = get_json_body()
    record = decide(asset, "reject", body.get("reason") if isinstance(body.get("reason"), str) else None, g.user)
    return ok({"asset": asset.to_dict(), "approval": record.to_dict()})


@assets_bp.get("/approvals")
@require_permission("view")
def approval_history():
    page, per_page = pagination_args()
    query = (ApprovalRecord.query.join(GeneratedAsset)
             .filter(GeneratedAsset.company_id == g.company_id))
    if request.args.get("decision") in ("approved", "rejected"):
        query = query.filter(ApprovalRecord.decision == request.args["decision"])
    items, meta = paginate(query.order_by(ApprovalRecord.created_at.desc(), ApprovalRecord.id.desc()), page, per_page)
    rows = []
    for record in items:
        row = record.to_dict()
        row["asset"] = {"id": record.asset.id, "event_label": record.asset.to_dict()["event_label"],
                        "brand_name": record.asset.brand.name, "image_url": record.asset.to_dict()["image_url"]}
        rows.append(row)
    meta["can_review"] = has_permission("review_assets")
    return ok(rows, meta=meta)
