"""Shipment Event Translator: build and validate controlled prompts."""
from flask import Blueprint

from backend.services.auth_service import require_permission
from backend.services.brand_service import brand_dna, get_company_brand
from backend.utils.responses import ApiError, ok
from backend.utils.validation import Validator, get_json_body
from ml_engine.prompt_engine.prompt_builder import (
    PromptValidationError,
    build_prompt,
    check_prompt_text,
    validate_inputs,
)

prompts_bp = Blueprint("prompts", __name__, url_prefix="/api/prompts")


def _read_request(require_event=True):
    v = Validator(get_json_body())
    brand_id = v.integer("brand_id", required=True, minimum=1)
    event_code = v.string("event_code", required=require_event, max_length=40, default="")
    art_direction = v.string("art_direction", max_length=400, default="")
    variant = v.choice("variant", ("brand_aware", "generic"), default="brand_aware")
    options = read_prompt_options(v)
    v.raise_if_errors()
    brand = get_company_brand(brand_id)
    return brand, event_code, art_direction, variant, options


def read_prompt_options(validator):
    """Prompt Architect options (order, removed blocks, background, lighting). Shape-checked here,
    content-checked in prompt_builder.validate_options."""
    options = validator.data.get("prompt_options") or {}
    if not isinstance(options, dict):
        validator.errors["prompt_options"] = "Must be an object."
        return {}
    return {k: options[k] for k in ("order", "exclude", "background", "lighting") if k in options}


@prompts_bp.post("/build")
@require_permission("view")
def build():
    brand, event_code, art_direction, variant, options = _read_request()
    try:
        result = build_prompt(event_code, brand_dna(brand), art_direction, variant, options)
    except PromptValidationError as exc:
        raise ApiError("The prompt could not be built.", 422, "validation_error", exc.errors)
    result["brand"] = {"id": brand.id, "name": brand.name}
    return ok(result)


@prompts_bp.post("/validate")
@require_permission("view")
def validate():
    """Report every missing/invalid input without raising, so the UI can show a checklist."""
    brand, event_code, art_direction, variant, options = _read_request(require_event=False)
    errors = validate_inputs(event_code, brand_dna(brand), art_direction, variant, options)
    body = get_json_body()
    edited_prompt = body.get("prompt")
    if isinstance(edited_prompt, str) and edited_prompt.strip():
        problems = check_prompt_text(edited_prompt)
        if problems:
            errors["prompt"] = " ".join(problems)
    return ok({"valid": not errors, "errors": errors})
