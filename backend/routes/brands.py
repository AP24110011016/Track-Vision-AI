"""Brand Studio API: brands, uploads, palette extraction and Brand DNA."""
from flask import Blueprint, g, request, send_file

from backend.extensions import db
from backend.models import Brand, BrandGuideline, BrandReferenceImage, GeneratedAsset
from backend.services.activity import log_activity
from backend.services.auth_service import require_permission
from backend.services.brand_service import ensure_palette, extract_palette_for_brand, get_company_brand
from backend.services.file_storage import (
    delete_stored_file,
    resolve_storage_path,
    save_guideline_file,
    save_uploaded_image,
)
from backend.utils.responses import ApiError, ok
from backend.utils.validation import Validator, get_json_body, paginate, pagination_args

brands_bp = Blueprint("brands", __name__, url_prefix="/api/brands")

MAX_REFERENCES_PER_BRAND = 12


def _brand_fields(validator, partial=False):
    """Validate the editable text fields of a brand."""
    fields = {
        "name": validator.string("name", required=not partial, min_length=2, max_length=120),
        "description": validator.string("description", max_length=2000),
        "tone": validator.string("tone", max_length=255),
        "illustration_style": validator.string("illustration_style", max_length=255),
        "composition_notes": validator.string("composition_notes", max_length=500),
    }
    return {k: v for k, v in fields.items() if k in validator.data}


@brands_bp.get("")
@require_permission("view")
def list_brands():
    page, per_page = pagination_args()
    query = Brand.query.filter_by(company_id=g.company_id)
    search = request.args.get("q", "").strip()
    if search:
        query = query.filter(Brand.name.ilike(f"%{search[:60]}%"))
    sort = request.args.get("sort", "name")
    query = query.order_by(Brand.created_at.desc() if sort == "newest" else Brand.name.asc())
    items, meta = paginate(query, page, per_page)
    return ok([b.to_dict() for b in items], meta=meta)


@brands_bp.post("")
@require_permission("manage_brands")
def create_brand():
    v = Validator(get_json_body())
    fields = _brand_fields(v)
    primary = v.hex_colour("primary")
    secondary = v.hex_colour("secondary")
    accent = v.hex_colour("accent")
    v.raise_if_errors()
    if Brand.query.filter_by(company_id=g.company_id, name=fields["name"]).first():
        raise ApiError("A brand with this name already exists.", 409, "duplicate", {"name": "Name already used."})

    brand = Brand(company_id=g.company_id, **fields)
    palette = ensure_palette(brand)
    palette.primary_hex, palette.secondary_hex, palette.accent_hex = primary, secondary, accent
    db.session.add(brand)
    db.session.flush()
    log_activity("brand.created", f"Brand {brand.name} created", "brand", brand.id)
    db.session.commit()
    return ok(brand.to_dict(include_details=True), 201)


@brands_bp.get("/<int:brand_id>")
@require_permission("view")
def get_brand(brand_id):
    return ok(get_company_brand(brand_id).to_dict(include_details=True))


@brands_bp.put("/<int:brand_id>")
@require_permission("manage_brands")
def update_brand(brand_id):
    brand = get_company_brand(brand_id)
    v = Validator(get_json_body())
    fields = _brand_fields(v, partial=True)
    v.raise_if_errors()
    if "name" in fields and fields["name"] != brand.name:
        if Brand.query.filter_by(company_id=g.company_id, name=fields["name"]).first():
            raise ApiError("A brand with this name already exists.", 409, "duplicate", {"name": "Name already used."})
    for key, value in fields.items():
        setattr(brand, key, value)
    log_activity("brand.updated", f"Brand {brand.name} updated", "brand", brand.id)
    db.session.commit()
    return ok(brand.to_dict(include_details=True))


@brands_bp.delete("/<int:brand_id>")
@require_permission("manage_brands")
def delete_brand(brand_id):
    brand = get_company_brand(brand_id)
    # Collect file paths first, then delete rows, then delete files.
    paths = [brand.logo_path] + [r.file_path for r in brand.references] + [gl.file_path for gl in brand.guidelines]
    paths += [a.file_path for a in GeneratedAsset.query.filter_by(brand_id=brand.id).all()]
    name = brand.name
    db.session.delete(brand)
    log_activity("brand.deleted", f"Brand {name} deleted", "brand", brand_id)
    db.session.commit()
    for path in paths:
        if path:
            delete_stored_file(path)
    return ok({"deleted": True})


# ---------- uploads ----------

@brands_bp.post("/<int:brand_id>/logo")
@require_permission("manage_brands")
def upload_logo(brand_id):
    brand = get_company_brand(brand_id)
    stored = save_uploaded_image(request.files.get("file"), f"uploads/company_{g.company_id}/brand_{brand.id}")
    old_path = brand.logo_path
    brand.logo_path = stored["relative_path"]
    brand.logo_mime = stored["mime_type"]
    log_activity("brand.logo", f"Logo uploaded for {brand.name}", "brand", brand.id)
    db.session.commit()
    if old_path:
        delete_stored_file(old_path)
    return ok(brand.to_dict(include_details=True), 201)


@brands_bp.get("/<int:brand_id>/logo")
@require_permission("view")
def get_logo(brand_id):
    brand = get_company_brand(brand_id)
    if not brand.logo_path:
        raise ApiError("This brand has no logo.", 404, "not_found")
    return send_file(resolve_storage_path(brand.logo_path, must_exist=True), mimetype=brand.logo_mime or "image/png")


@brands_bp.post("/<int:brand_id>/references")
@require_permission("manage_brands")
def upload_references(brand_id):
    brand = get_company_brand(brand_id)
    files = request.files.getlist("files") or ([request.files["file"]] if "file" in request.files else [])
    if not files:
        raise ApiError("Choose at least one image.", 422, "validation_error", {"files": "No files uploaded."})
    if len(brand.references) + len(files) > MAX_REFERENCES_PER_BRAND:
        raise ApiError(f"A brand can have at most {MAX_REFERENCES_PER_BRAND} reference images.", 422,
                       "validation_error")
    source = (request.form.get("source") or "Uploaded by workspace user").strip()[:255]
    licence = (request.form.get("licence") or "Owned or permissioned by the uploader").strip()[:120]
    created = []
    for file in files:
        stored = save_uploaded_image(file, f"uploads/company_{g.company_id}/brand_{brand.id}/references")
        reference = BrandReferenceImage(
            brand=brand, file_path=stored["relative_path"], display_name=stored["display_name"],
            mime_type=stored["mime_type"], width=stored["width"], height=stored["height"],
            file_size=stored["file_size"], source=source, licence=licence,
        )
        db.session.add(reference)
        created.append(reference)
    log_activity("brand.references", f"{len(created)} reference image(s) added to {brand.name}", "brand", brand.id)
    db.session.commit()
    return ok([r.to_dict() for r in created], 201)


@brands_bp.get("/<int:brand_id>/references/<int:reference_id>/image")
@require_permission("view")
def get_reference_image(brand_id, reference_id):
    brand = get_company_brand(brand_id)
    reference = next((r for r in brand.references if r.id == reference_id), None)
    if reference is None:
        raise ApiError("Reference image not found.", 404, "not_found")
    return send_file(resolve_storage_path(reference.file_path, must_exist=True), mimetype=reference.mime_type)


@brands_bp.delete("/<int:brand_id>/references/<int:reference_id>")
@require_permission("manage_brands")
def delete_reference(brand_id, reference_id):
    brand = get_company_brand(brand_id)
    reference = next((r for r in brand.references if r.id == reference_id), None)
    if reference is None:
        raise ApiError("Reference image not found.", 404, "not_found")
    path = reference.file_path
    db.session.delete(reference)
    db.session.commit()
    delete_stored_file(path)
    return ok({"deleted": True})


@brands_bp.post("/<int:brand_id>/guidelines")
@require_permission("manage_brands")
def upload_guideline(brand_id):
    brand = get_company_brand(brand_id)
    stored = save_guideline_file(request.files.get("file"), f"uploads/company_{g.company_id}/brand_{brand.id}/guidelines")
    guideline = BrandGuideline(brand=brand, file_path=stored["relative_path"], display_name=stored["display_name"],
                               mime_type=stored["mime_type"], file_size=stored["file_size"],
                               notes=(request.form.get("notes") or "").strip()[:2000] or None)
    db.session.add(guideline)
    log_activity("brand.guideline", f"Guideline uploaded for {brand.name}", "brand", brand.id)
    db.session.commit()
    return ok(guideline.to_dict(), 201)


@brands_bp.get("/<int:brand_id>/guidelines/<int:guideline_id>/file")
@require_permission("view")
def get_guideline(brand_id, guideline_id):
    brand = get_company_brand(brand_id)
    guideline = next((x for x in brand.guidelines if x.id == guideline_id), None)
    if guideline is None:
        raise ApiError("Guideline not found.", 404, "not_found")
    return send_file(resolve_storage_path(guideline.file_path, must_exist=True), mimetype=guideline.mime_type,
                     as_attachment=True, download_name=guideline.display_name)


@brands_bp.delete("/<int:brand_id>/guidelines/<int:guideline_id>")
@require_permission("manage_brands")
def delete_guideline(brand_id, guideline_id):
    brand = get_company_brand(brand_id)
    guideline = next((x for x in brand.guidelines if x.id == guideline_id), None)
    if guideline is None:
        raise ApiError("Guideline not found.", 404, "not_found")
    path = guideline.file_path
    db.session.delete(guideline)
    db.session.commit()
    delete_stored_file(path)
    return ok({"deleted": True})


# ---------- Brand DNA ----------

@brands_bp.post("/<int:brand_id>/extract-palette")
@require_permission("manage_brands")
def extract_palette(brand_id):
    brand = get_company_brand(brand_id)
    v = Validator(get_json_body())
    source = v.choice("source", ("logo", "reference"), default="logo")
    reference_id = v.integer("reference_id", required=(source == "reference"), minimum=1)
    k = v.integer("k", minimum=2, maximum=8, default=5)
    v.raise_if_errors()
    result = extract_palette_for_brand(brand, source, reference_id, k)
    log_activity("brand.palette", f"Colours extracted for {brand.name} from {source}", "brand", brand.id)
    db.session.commit()
    return ok({**result, "brand": brand.to_dict(include_details=True)})


@brands_bp.put("/<int:brand_id>/brand-dna")
@require_permission("manage_brands")
def save_brand_dna(brand_id):
    brand = get_company_brand(brand_id)
    v = Validator(get_json_body())
    primary = v.hex_colour("primary", required=True)
    secondary = v.hex_colour("secondary")
    accent = v.hex_colour("accent")
    text_fields = _brand_fields(v, partial=True)
    text_fields.pop("name", None)
    v.raise_if_errors()

    palette = ensure_palette(brand)
    palette.primary_hex, palette.secondary_hex, palette.accent_hex = primary, secondary, accent
    if palette.source == "extracted":
        palette.source = "edited"
    for key, value in text_fields.items():
        setattr(brand, key, value)
    log_activity("brand.dna", f"Brand DNA saved for {brand.name}", "brand", brand.id)
    db.session.commit()
    return ok(brand.to_dict(include_details=True))
