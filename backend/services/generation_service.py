"""
The generation adapter: turns a validated request into stored, evaluated
candidate images, while keeping a truthful job status in MySQL.

Workflow (matches the project specification):
   1. receive validated request        (route)
   2. verify brand ownership           (route -> get_company_brand)
   3. verify event                     (prompt builder)
   4. retrieve Brand DNA               (brand_service.brand_dna)
   5. build the controlled prompt      (create_job)
   6. validate model settings          (create_job)
   7. submit inference request         (run_job)
   8. generate candidates              (generator.generate)
   9. validate outputs                 (file_storage.save_image_bytes)
  10. store image files                (file_storage)
  11. save metadata                    (GeneratedAsset rows)
  12. update job status                (queued -> running -> completed/failed)
  13. return candidates for evaluation (evaluate_asset + candidates endpoint)
"""
import logging
import secrets
import threading

from flask import current_app

from backend.extensions import db
from backend.models import AppSetting, GeneratedAsset, GenerationJob
from backend.models.base import utc_now
from backend.services.activity import log_activity
from backend.services.brand_service import brand_dna
from backend.services.evaluation_service import add_version, evaluate_asset
from backend.services.file_storage import save_image_bytes
from backend.utils.responses import ApiError
from ml_engine.diffusion.generation_client import GenerationError, GenerationRequest, get_generator
from ml_engine.diffusion.model_config import validate_settings
from ml_engine.prompt_engine.event_templates import EVENTS_BY_CODE
from ml_engine.prompt_engine.prompt_builder import PromptValidationError, build_prompt, check_prompt_text

logger = logging.getLogger(__name__)


def create_job(brand, user, event_code, settings, art_direction="", prompt_override=None, mode=None,
               retry_of=None, variant="brand_aware", trusted_prompt=False, prompt_options=None):
    """Create a job in the 'queued' state. Raises ApiError on invalid input."""
    mode = mode or current_app.config["GENERATION_MODE"]
    if mode not in ("placeholder", "remote", "manual_import"):
        raise ApiError("Unknown generation mode.", 422, "validation_error")

    try:
        built = build_prompt(event_code, brand_dna(brand), art_direction, variant, prompt_options)
    except PromptValidationError as exc:
        raise ApiError("The prompt could not be built.", 422, "validation_error", exc.errors)

    prompt = built["prompt"]
    if prompt_override:
        # An edited prompt is allowed, but it must still pass the "no facts" rules.
        # trusted_prompt=True is only used by the offline experiment script (e.g. the
        # hex-colour prompt variant) and is never reachable from the HTTP API.
        problems = [] if trusted_prompt else check_prompt_text(prompt_override)
        if problems:
            raise ApiError("The edited prompt contains disallowed content.", 422, "validation_error",
                           {"prompt": " ".join(problems)})
        prompt = prompt_override.strip()

    if settings.get("seed") is None:
        settings["seed"] = secrets.randbelow(2**32)
    errors = validate_settings(settings)
    if errors:
        raise ApiError("Invalid generation settings.", 422, "validation_error", errors)

    job = GenerationJob(
        company_id=brand.company_id,
        brand_id=brand.id,
        created_by_id=user.id,
        retry_of_id=retry_of.id if retry_of else None,
        event_code=event_code,
        prompt=prompt,
        negative_prompt=built["negative_prompt"],
        prompt_version=built["prompt_version"] + ("-generic" if variant == "generic" else "")
        + ("-edited" if prompt_override else ""),
        art_direction=art_direction or None,
        mode=mode,
        model_id=current_app.config.get("DIFFUSION_MODEL_ID") or None if mode == "remote" else None,
        seed=settings["seed"],
        guidance_scale=settings["guidance_scale"],
        inference_steps=settings["inference_steps"],
        width=settings["width"],
        height=settings["height"],
        num_candidates=settings["num_candidates"],
        status="queued",
    )
    db.session.add(job)
    db.session.flush()
    log_activity("generation.queued", f"Generation job #{job.id} queued for {EVENTS_BY_CODE[event_code]['label']}",
                 "generation_job", job.id, company_id=brand.company_id, user_id=user.id)
    db.session.commit()
    return job


def _store_candidates(job, images, user_id):
    """Validate + store images, create asset rows and evaluate them. Returns assets."""
    assets = []
    for index, (seed, png_bytes) in enumerate(images):
        stored = save_image_bytes(png_bytes, f"generated/company_{job.company_id}/job_{job.id}")
        asset = GeneratedAsset(
            company_id=job.company_id, brand_id=job.brand_id, job=job, event_code=job.event_code,
            file_path=stored["relative_path"], mime_type=stored["mime_type"], width=stored["width"],
            height=stored["height"], file_size=stored["file_size"], seed=seed, candidate_index=index,
            is_placeholder=(job.mode == "placeholder"), status="pending_review",
        )
        db.session.add(asset)
        db.session.flush()
        add_version(asset, "created", f"Candidate {index + 1} from job #{job.id}", user_id,
                    {"status": asset.status, "seed": seed})
        assets.append(asset)
    db.session.flush()
    if _auto_evaluate_enabled(job.company_id):
        for asset in assets:
            evaluate_asset(asset, user_id)
    return assets


def _auto_evaluate_enabled(company_id):
    """Workspace setting 'auto_evaluate' (default on). If off, reviewers run evaluation manually."""
    setting = AppSetting.query.filter_by(company_id=company_id, key="auto_evaluate").first()
    return True if setting is None else bool(setting.value)


def run_job(job_id):
    """Execute a queued job. Safe to call from a background thread inside an app context."""
    job = db.session.get(GenerationJob, job_id)
    if job is None or job.status != "queued":
        return job
    job.status = "running"
    job.started_at = utc_now()
    db.session.commit()  # the browser can now see "running"

    config = current_app.config
    try:
        generator = get_generator(job.mode, config["GENERATION_SERVICE_URL"], config["GENERATION_SERVICE_TOKEN"],
                                  config["GENERATION_TIMEOUT_SECONDS"])
        palette = job.brand.palette
        request = GenerationRequest(
            prompt=job.prompt, negative_prompt=job.negative_prompt, seed=job.seed,
            guidance_scale=job.guidance_scale, inference_steps=job.inference_steps,
            width=job.width, height=job.height, num_images=job.num_candidates,
            event_label=EVENTS_BY_CODE[job.event_code]["label"],
            brand_colours=palette.brand_hexes() if palette else [],
        )
        result = generator.generate(request)
        if len(result.images) == 0:
            raise GenerationError("The generation service returned no images.")
        job.model_id = result.model_id
        job.model_version = result.model_version
        job.generation_time_ms = result.generation_time_ms
        _store_candidates(job, result.images, job.created_by_id)
        job.status = "completed"
        job.finished_at = utc_now()
        log_activity("generation.completed", f"Job #{job.id} produced {len(result.images)} candidate(s)",
                     "generation_job", job.id, company_id=job.company_id, user_id=job.created_by_id)
        db.session.commit()
    except (GenerationError, ApiError) as exc:
        db.session.rollback()
        _mark_failed(job_id, getattr(exc, "message", None) or str(exc))
    except Exception:  # never leak internal errors to users; log them for developers
        logger.exception("Generation job %s failed unexpectedly", job_id)
        db.session.rollback()
        _mark_failed(job_id, "Generation failed because of an internal error. Check the server log.")
    return db.session.get(GenerationJob, job_id)


def _mark_failed(job_id, message):
    job = db.session.get(GenerationJob, job_id)
    job.status = "failed"
    job.error_message = message[:500]
    job.finished_at = utc_now()
    log_activity("generation.failed", f"Job #{job.id} failed: {message[:150]}", "generation_job", job.id,
                 company_id=job.company_id, user_id=job.created_by_id)
    db.session.commit()


def recover_stale_jobs(company_id):
    """
    A job runs in a background thread. If Flask restarts mid-job, that thread is gone
    and the row would stay 'running' forever. Any job running longer than the service
    timeout plus a minute is marked failed, so the UI never shows a fake 'running' state.
    """
    from datetime import timedelta
    limit = utc_now() - timedelta(seconds=current_app.config["GENERATION_TIMEOUT_SECONDS"] + 60)
    stale = (GenerationJob.query.filter_by(company_id=company_id, status="running")
             .filter(GenerationJob.started_at < limit).all())
    for job in stale:
        job.status = "failed"
        job.error_message = "The job was interrupted (server restart or timeout). Please retry."
        job.finished_at = utc_now()
        log_activity("generation.failed", f"Job #{job.id} marked failed: interrupted", "generation_job", job.id,
                     company_id=company_id, user_id=job.created_by_id)
    if stale:
        db.session.commit()
    return len(stale)


def dispatch_job(job):
    """Run synchronously (tests) or in a background thread (normal use)."""
    if job.mode == "manual_import":
        return  # waits for images to be imported from Colab
    app = current_app._get_current_object()
    if app.config["GENERATION_RUN_SYNC"]:
        run_job(job.id)
        return

    def worker(job_id):
        with app.app_context():
            try:
                run_job(job_id)
            finally:
                db.session.remove()   # always give the connection back to the pool

    threading.Thread(target=worker, args=(job.id,), daemon=True).start()


def import_manual_results(job, files, model_id, model_version, generation_time_ms, user):
    """Manual Colab workflow: attach exported PNG files to a waiting job."""
    if job.mode != "manual_import" or job.status not in ("queued", "failed"):
        raise ApiError("Only queued manual-import jobs can receive images.", 409, "invalid_state")
    if not files:
        raise ApiError("Attach at least one PNG image.", 422, "validation_error")
    if len(files) > 4:
        raise ApiError("At most 4 images can be imported per job.", 422, "validation_error")
    if not model_id:
        raise ApiError("Enter the model identifier used in Colab.", 422, "validation_error",
                       {"model_id": "Required for reproducibility."})
    job.status = "running"
    job.started_at = utc_now()
    images = []
    for index, file in enumerate(files):
        images.append((job.seed + index, file.read()))
    try:
        job.model_id = model_id[:200]
        job.model_version = (model_version or "")[:100] or None
        job.generation_time_ms = generation_time_ms
        _store_candidates(job, images, user.id)
        job.status = "completed"
        job.error_message = None
        job.finished_at = utc_now()
        log_activity("generation.imported", f"Imported {len(images)} image(s) into job #{job.id}",
                     "generation_job", job.id)
        db.session.commit()
    except ApiError:
        db.session.rollback()
        _mark_failed(job.id, "One of the imported files is not a valid image.")
        raise
    return job
