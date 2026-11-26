"""Brand lookups (always scoped to the current company) and Brand DNA helpers."""
from flask import g

from backend.extensions import db
from backend.models import Brand, BrandPalette
from backend.services.file_storage import resolve_storage_path
from backend.utils.responses import ApiError
from ml_engine.brand_intelligence.colour_analyser import hue_histogram
from ml_engine.brand_intelligence.palette_extractor import (
    extract_dominant_colours,
    load_rgb_array,
    suggest_brand_roles,
)


def get_company_brand(brand_id):
    """
    Return the brand only if it belongs to the logged-in user's company.
    A brand from another company returns 404 (not 403) so we do not even
    reveal that it exists.
    """
    brand = db.session.get(Brand, brand_id)
    if brand is None or brand.company_id != g.company_id:
        raise ApiError("Brand not found.", 404, "not_found")
    return brand


def brand_dna(brand):
    """Plain dict used by the prompt builder."""
    palette = brand.palette
    return {
        "name": brand.name,
        "description": brand.description,
        "tone": brand.tone,
        "illustration_style": brand.illustration_style,
        "composition_notes": brand.composition_notes,
        "primary_hex": palette.primary_hex if palette else None,
        "secondary_hex": palette.secondary_hex if palette else None,
        "accent_hex": palette.accent_hex if palette else None,
    }


def ensure_palette(brand):
    if brand.palette is None:
        brand.palette = BrandPalette(source="manual")
    return brand.palette


def extract_palette_for_brand(brand, source="logo", reference_id=None, k=5):
    """
    Run OpenCV dominant-colour extraction on the logo or a reference image,
    store the extracted colours and suggest primary/secondary/accent.
    Suggested colours only fill empty slots unless overwrite is requested by
    the caller (the user reviews them in Brand Studio before saving).
    """
    if source == "logo":
        if not brand.logo_path:
            raise ApiError("Upload a logo before extracting colours.", 422, "validation_error")
        path = resolve_storage_path(brand.logo_path)
    else:
        reference = next((r for r in brand.references if r.id == reference_id), None)
        if reference is None:
            raise ApiError("Reference image not found.", 404, "not_found")
        path = resolve_storage_path(reference.file_path)

    try:
        colours = extract_dominant_colours(path, k=k)
        rgb, _mask = load_rgb_array(path)
    except (OSError, ValueError):
        raise ApiError("Could not analyse this image.", 422, "invalid_file")

    suggestion = suggest_brand_roles(colours)
    palette = ensure_palette(brand)
    palette.extracted_colours = colours
    palette.hue_histogram = hue_histogram(rgb)
    palette.source = "extracted"
    return {"colours": colours, "suggested": suggestion, "hue_histogram": palette.hue_histogram}
