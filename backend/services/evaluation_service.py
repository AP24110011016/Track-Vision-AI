"""Runs the ml_engine evaluation on a stored asset and saves the results."""
import numpy as np

from backend.extensions import db
from backend.models import AssetEvaluation, AssetVersion, GeneratedAsset
from backend.services.file_storage import resolve_storage_path
from backend.utils.responses import ApiError
from ml_engine.brand_intelligence.palette_extractor import load_rgb_array
from ml_engine.evaluation.image_quality import quality_report
from ml_engine.evaluation.similarity import brand_colour_similarity, colour_consistency, reference_similarity
from ml_engine.evaluation.trackvision_score import (
    combine_event_score,
    compute_tvs,
    event_rule_checks,
    rating_to_score,
)
from ml_engine.prompt_engine.event_templates import EVENTS_BY_CODE

MAX_COMPARISON_IMAGES = 10


def _load_rgb(relative_path):
    try:
        rgb, _ = load_rgb_array(resolve_storage_path(relative_path))
        return rgb
    except (OSError, ValueError, ApiError):
        return None


def to_plain(value):
    """
    Convert NumPy values (np.bool_, np.float64, arrays …) into plain Python types, recursively.
    JSON columns can only store plain types; OpenCV/NumPy maths often returns NumPy ones.
    """
    if isinstance(value, dict):
        return {key: to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):      # any NumPy scalar
        return value.item()
    return value


def add_version(asset, change_type, note, user_id=None, snapshot=None):
    """Append a version-history entry and bump the asset's version number."""
    asset.current_version = (asset.current_version or 0) + 1 if asset.versions else 1
    version = AssetVersion(
        asset=asset,
        version_number=asset.current_version,
        change_type=change_type,
        note=note,
        snapshot=to_plain(snapshot or {"status": asset.status}),
        created_by_id=user_id,
    )
    db.session.add(version)
    return version


def evaluate_asset(asset, user_id=None):
    """Compute all automatic metrics for one asset and store a new evaluation row."""
    previous = asset.latest_evaluation
    report = quality_report(resolve_storage_path(asset.file_path))
    details = {"metric_notes": {
        "brand_colour_score": "Colour usage only (Lab Delta E). Does not measure semantic brand identity.",
        "histogram_similarity": "Hue-Saturation histogram similarity to brand reference images.",
        "colour_consistency": "Histogram similarity to other assets of the same brand.",
        "quality_score": "40% sharpness + 35% resolution + 25% aspect ratio.",
        "event_score": "Explicit rules; a human event rating is weighted 70% once given.",
    }}

    evaluation = AssetEvaluation(asset=asset, file_valid=report["file_valid"])
    db.session.add(evaluation)
    if not report["file_valid"]:
        evaluation.quality_score = 0.0
        details["error"] = report["reason"]
    else:
        rgb = report["rgb"]
        evaluation.width = report["width"]
        evaluation.height = report["height"]
        evaluation.aspect_ratio = report["aspect"]["aspect_ratio"]
        evaluation.sharpness_variance = report["sharpness"]["laplacian_variance"]
        evaluation.quality_score = report["quality_score"]
        details["quality"] = {k: report[k] for k in ("resolution_score", "aspect", "sharpness")}

        brand = asset.brand
        hexes = brand.palette.brand_hexes() if brand.palette else []
        brand_result = brand_colour_similarity(rgb, hexes)
        if brand_result:
            evaluation.brand_colour_score = brand_result["score"]
            details["brand_colour"] = brand_result

        references = [_load_rgb(r.file_path) for r in brand.references[:MAX_COMPARISON_IMAGES]]
        references = [r for r in references if r is not None]
        evaluation.histogram_similarity = reference_similarity(rgb, references)

        siblings = (GeneratedAsset.query
                    .filter(GeneratedAsset.brand_id == asset.brand_id, GeneratedAsset.id != asset.id,
                            GeneratedAsset.status != "rejected")
                    .order_by(GeneratedAsset.created_at.desc()).limit(MAX_COMPARISON_IMAGES).all())
        sibling_images = [img for img in (_load_rgb(s.file_path) for s in siblings) if img is not None]
        evaluation.colour_consistency = colour_consistency(rgb, sibling_images)
        details["comparison_counts"] = {"references": len(references), "sibling_assets": len(sibling_images)}

        rule_score, rules = event_rule_checks(rgb, EVENTS_BY_CODE[asset.event_code])
        evaluation.event_rule_score = rule_score
        details["event_rules"] = rules

    # Human ratings are kept across re-evaluations.
    if previous:
        evaluation.human_brand_rating = previous.human_brand_rating
        evaluation.human_event_rating = previous.human_event_rating
        evaluation.rated_by_id = previous.rated_by_id
    evaluation.details = to_plain(details)
    _recompute_scores(evaluation)
    add_version(asset, "evaluated", f"Automatic evaluation, TVS {evaluation.tvs_score}", user_id,
                {"status": asset.status, "tvs_score": evaluation.tvs_score})
    return evaluation


def _recompute_scores(evaluation):
    if not evaluation.file_valid:
        evaluation.event_score = 0.0
        evaluation.human_score = rating_to_score(evaluation.human_brand_rating)
        evaluation.tvs_score, evaluation.tvs_is_provisional = 0.0, False
        return
    evaluation.event_score = combine_event_score(evaluation.event_rule_score or 0.0, evaluation.human_event_rating)
    evaluation.human_score = rating_to_score(evaluation.human_brand_rating)
    evaluation.tvs_score, provisional = compute_tvs(
        evaluation.brand_colour_score, evaluation.quality_score, evaluation.event_score, evaluation.human_score)
    # Also provisional until a human rated event suitability.
    evaluation.tvs_is_provisional = provisional or evaluation.human_event_rating is None


def record_human_rating(asset, brand_rating, event_rating, user_id):
    evaluation = asset.latest_evaluation
    if evaluation is None:
        evaluation = evaluate_asset(asset, user_id)
    evaluation.human_brand_rating = brand_rating
    evaluation.human_event_rating = event_rating
    evaluation.rated_by_id = user_id
    _recompute_scores(evaluation)
    add_version(asset, "rated", f"Human rating: brand {brand_rating}/5, event {event_rating}/5", user_id,
                {"status": asset.status, "tvs_score": evaluation.tvs_score})
    return evaluation


def brand_consistency_summary(brand_id, company_id):
    """Per-event mean scores for one brand's assets (used by the Visual Lab charts)."""
    assets = (GeneratedAsset.query.filter_by(brand_id=brand_id, company_id=company_id)
              .filter(GeneratedAsset.status != "rejected").all())
    per_event = {}
    for asset in assets:
        evaluation = asset.latest_evaluation
        if not evaluation or not evaluation.file_valid:
            continue
        bucket = per_event.setdefault(asset.event_code, {"brand": [], "quality": [], "consistency": [], "tvs": []})
        bucket["brand"].append(evaluation.brand_colour_score)
        bucket["quality"].append(evaluation.quality_score)
        bucket["consistency"].append(evaluation.colour_consistency)
        bucket["tvs"].append(evaluation.tvs_score)

    def mean(values):
        values = [v for v in values if v is not None]
        return round(float(np.mean(values)), 2) if values else None

    rows = []
    for code, event in EVENTS_BY_CODE.items():
        bucket = per_event.get(code)
        rows.append({
            "event_code": code,
            "event_label": event["label"],
            "asset_count": len(bucket["tvs"]) if bucket else 0,
            "mean_brand_colour": mean(bucket["brand"]) if bucket else None,
            "mean_quality": mean(bucket["quality"]) if bucket else None,
            "mean_consistency": mean(bucket["consistency"]) if bucket else None,
            "mean_tvs": mean(bucket["tvs"]) if bucket else None,
        })
    return rows
