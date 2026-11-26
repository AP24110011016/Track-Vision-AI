"""Generation Studio API: jobs, real status, candidates, retry and manual Colab import."""
from flask import Blueprint, current_app, g, request

from backend.extensions import db
from backend.models import GenerationJob
from backend.routes.prompts import read_prompt_options
from backend.services.activity import log_activity
from backend.services.auth_service import require_permission
from backend.services.brand_service import brand_dna, get_company_brand
from backend.services.generation_service import create_job, dispatch_job, import_manual_results, recover_stale_jobs
from backend.utils.responses import ApiError, ok
from backend.utils.validation import Validator, get_json_body, paginate, pagination_args
from ml_engine.diffusion.model_config import DEFAULT_SETTINGS, LIMITS, MODEL_NOTES
from ml_engine.evaluation.candidate_ranking import rank_candidates
from ml_engine.prompt_engine.event_templates import EVENT_CODES

generation_bp = Blueprint("generation", __name__, url_prefix="/api/generation")


def _get_company_job(job_id):
    job = db.session.get(GenerationJob, job_id)
    if job is None or job.company_id != g.company_id:
        raise ApiError("Generation job not found.", 404, "not_found")
    return job


def _read_settings(v):
    return {
        "seed": v.integer("seed", minimum=0, maximum=2**32 - 1),
        "guidance_scale": v.number("guidance_scale", default=DEFAULT_SETTINGS["guidance_scale"]),
        "inference_steps": v.integer("inference_steps", default=DEFAULT_SETTINGS["inference_steps"]),
        "width": v.integer("width", default=DEFAULT_SETTINGS["width"]),
        "height": v.integer("height", default=DEFAULT_SETTINGS["height"]),
        "num_candidates": v.integer("num_candidates", default=DEFAULT_SETTINGS["num_candidates"]),
    }


@generation_bp.get("/config")
@require_permission("view")
def generation_config():
    config = current_app.config
    return ok({
        "mode": config["GENERATION_MODE"],
        "mode_label": "Development placeholder (not AI-generated)" if config["GENERATION_MODE"] == "placeholder"
                      else "Real GPU diffusion service",
        "service_configured": bool(config["GENERATION_SERVICE_URL"]),
        "configured_model_id": config["DIFFUSION_MODEL_ID"] or None,
        "defaults": DEFAULT_SETTINGS,
        "limits": {k: list(v) for k, v in LIMITS.items()},
        "model_notes": MODEL_NOTES,
    })


@generation_bp.get("/jobs")
@require_permission("view")
def list_jobs():
    recover_stale_jobs(g.company_id)
    page, per_page = pagination_args(default_per_page=10)
    query = GenerationJob.query.filter_by(company_id=g.company_id)
    if request.args.get("brand_id", type=int):
        query = query.filter_by(brand_id=request.args.get("brand_id", type=int))
    if request.args.get("event_code") in EVENT_CODES:
        query = query.filter_by(event_code=request.args["event_code"])
    if request.args.get("status") in ("queued", "running", "completed", "failed", "cancelled"):
        query = query.filter_by(status=request.args["status"])
    items, meta = paginate(query.order_by(GenerationJob.created_at.desc(), GenerationJob.id.desc()), page, per_page)
    return ok([j.to_dict() for j in items], meta=meta)


@generation_bp.post("/jobs")
@require_permission("create_generation")
def submit_job():
    body = get_json_body()
    v = Validator(body)
    brand_id = v.integer("brand_id", required=True, minimum=1)
    event_code = v.choice("event_code", EVENT_CODES, required=True)
    art_direction = v.string("art_direction", max_length=400, default="")
    prompt_override = v.string("prompt", max_length=1000)
    manual = v.boolean("manual_import", default=False)
    settings = _read_settings(v)
    prompt_options = read_prompt_options(v)
    v.raise_if_errors()

    brand = get_company_brand(brand_id)
    job = create_job(brand, g.user, event_code, settings, art_direction, prompt_override,
                     mode="manual_import" if manual else None, prompt_options=prompt_options)
    dispatch_job(job)
    db.session.refresh(job)
    return ok(job.to_dict(), 202)


@generation_bp.get("/jobs/<int:job_id>")
@require_permission("view")
def get_job(job_id):
    recover_stale_jobs(g.company_id)
    return ok(_get_company_job(job_id).to_dict())


@generation_bp.post("/jobs/<int:job_id>/retry")
@require_permission("create_generation")
def retry_job(job_id):
    """
    Retry = same settings and seed (for failed jobs).
    Regenerate = same settings with a new random seed (send {"new_seed": true}).
    """
    original = _get_company_job(job_id)
    body = get_json_body()
    new_seed = bool(body.get("new_seed"))
    if original.status in ("queued", "running"):
        raise ApiError("This job is still in progress.", 409, "invalid_state")
    if original.status == "completed" and not new_seed:
        raise ApiError("Completed jobs can only be regenerated with a new seed.", 409, "invalid_state")
    settings = {
        "seed": None if new_seed else original.seed,
        "guidance_scale": original.guidance_scale,
        "inference_steps": original.inference_steps,
        "width": original.width,
        "height": original.height,
        "num_candidates": original.num_candidates,
    }
    # Reuse the exact original prompt (it was validated when first submitted), so a retry
    # or regeneration is directly comparable - only the seed may change.
    job = create_job(original.brand, g.user, original.event_code, settings, original.art_direction or "",
                     original.prompt, mode=original.mode, retry_of=original, trusted_prompt=True)
    job.prompt_version = original.prompt_version
    db.session.commit()
    dispatch_job(job)
    db.session.refresh(job)
    return ok(job.to_dict(), 202)


@generation_bp.post("/jobs/<int:job_id>/cancel")
@require_permission("create_generation")
def cancel_job(job_id):
    """Only jobs that have not started can be cancelled (e.g. waiting for a manual import)."""
    job = _get_company_job(job_id)
    if job.status != "queued":
        raise ApiError("Only queued jobs can be cancelled.", 409, "invalid_state")
    job.status = "cancelled"
    log_activity("generation.cancelled", f"Job #{job.id} cancelled", "generation_job", job.id)
    db.session.commit()
    return ok(job.to_dict())


@generation_bp.get("/jobs/<int:job_id>/candidates")
@require_permission("view")
def job_candidates(job_id):
    job = _get_company_job(job_id)
    candidates = []
    for asset in job.assets:
        evaluation = asset.latest_evaluation
        item = asset.to_dict()
        item["evaluation"] = evaluation.to_dict() if evaluation else None
        item["brand_colour_score"] = evaluation.brand_colour_score if evaluation else None
        item["quality_score"] = evaluation.quality_score if evaluation else None
        candidates.append(item)
    return ok({"job": job.to_dict(), "candidates": rank_candidates(candidates)})


@generation_bp.get("/jobs/<int:job_id>/manifest")
@require_permission("create_generation")
def job_manifest(job_id):
    """Colab batch manifest for a manual-import job (see notebooks/)."""
    job = _get_company_job(job_id)
    return ok([{
        "item_id": f"job{job.id}",
        "prompt": job.prompt,
        "negative_prompt": job.negative_prompt,
        "seed": job.seed,
        "guidance_scale": job.guidance_scale,
        "inference_steps": job.inference_steps,
        "width": job.width,
        "height": job.height,
        "num_images": job.num_candidates,
    }])


@generation_bp.post("/jobs/<int:job_id>/import")
@require_permission("create_generation")
def import_images(job_id):
    job = _get_company_job(job_id)
    try:
        generation_time_ms = int(request.form.get("generation_time_ms") or 0) or None
    except ValueError:
        raise ApiError("Generation time must be a whole number of milliseconds.", 422, "validation_error")
    job = import_manual_results(job, request.files.getlist("files"), (request.form.get("model_id") or "").strip(),
                                (request.form.get("model_version") or "").strip(), generation_time_ms, g.user)
    return ok(job.to_dict())


@generation_bp.get("/brand-preview/<int:brand_id>")
@require_permission("view")
def brand_preview(brand_id):
    """Brand DNA summary used by the generation workspace sidebar."""
    brand = get_company_brand(brand_id)
    return ok({"brand": brand.to_dict(include_details=True), "dna": brand_dna(brand)})
