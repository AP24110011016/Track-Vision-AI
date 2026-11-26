"""Tracking Page Composer: per-brand customer page design (presentation only, never shipment facts)."""
import re

from flask import Blueprint, g

from backend.extensions import db
from backend.models import TrackingPageConfig
from backend.services.activity import log_activity
from backend.services.auth_service import require_permission
from backend.services.brand_service import get_company_brand
from backend.utils.responses import ok
from backend.utils.validation import Validator, get_json_body

tracking_pages_bp = Blueprint("tracking_pages", __name__, url_prefix="/api/tracking-pages")

# Page text sits next to verified shipment data, so anything that reads like a date, time, count or
# delivery promise is refused. Only shipment events may say when a parcel arrives.
PAGE_TEXT_RULES = [
    (re.compile(r"\d"), "numbers"),
    (re.compile(r"\b(today|tonight|tomorrow|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
                r"weekend|january|february|april|june|july|august|september|october|november|december|noon|midnight)\b",
                re.I), "days or dates"),
    (re.compile(r"\b(arriv\w*|deliver(s|ed|y)?\s+(by|on|within|in|before)|guarantee\w*|eta|estimated|expected|"
                r"on[- ]time|same[- ]day|next[- ]day)\b", re.I), "delivery promises"),
]


def check_page_text(text):
    """Return the kinds of fact-like content found in page text (empty list = OK)."""
    return [label for pattern, label in PAGE_TEXT_RULES if text and pattern.search(text)]


def config_for_brand(brand):
    """Return the saved config, or the defaults when the brand has none yet (not saved)."""
    config = TrackingPageConfig.query.filter_by(brand_id=brand.id).first()
    if config is None:
        return {"brand_id": brand.id, **TrackingPageConfig.DEFAULTS, "updated_at": None, "is_default": True}
    return {**config.to_dict(), "is_default": False}


@tracking_pages_bp.get("/<int:brand_id>")
@require_permission("view")
def get_tracking_page(brand_id):
    return ok(config_for_brand(get_company_brand(brand_id)))


@tracking_pages_bp.put("/<int:brand_id>")
@require_permission("manage_brands")
def save_tracking_page(brand_id):
    brand = get_company_brand(brand_id)
    v = Validator(get_json_body())
    headline = v.string("headline", required=True, min_length=3, max_length=80)
    support_message = v.string("support_message", max_length=200)
    layout = v.choice("layout", ("illustration_left", "illustration_top"), default="illustration_left")
    show_timeline = v.boolean("show_timeline", default=True)
    show_history = v.boolean("show_history", default=True)
    use_brand_colours = v.boolean("use_brand_colours", default=True)
    # Page text is shown next to verified shipment data, so it must not look like a shipment fact.
    for field, text in (("headline", headline), ("support_message", support_message)):
        found = check_page_text(text)
        if found and field not in v.errors:
            v.errors[field] = f"Remove {', '.join(found)} — only shipment events may state dates or delivery times."
    v.raise_if_errors()

    config = TrackingPageConfig.query.filter_by(brand_id=brand.id).first()
    if config is None:
        config = TrackingPageConfig(company_id=g.company_id, brand_id=brand.id)
        db.session.add(config)
    config.headline = headline
    config.support_message = support_message or None
    config.layout = layout
    config.show_timeline = show_timeline
    config.show_history = show_history
    config.use_brand_colours = use_brand_colours
    config.updated_by_id = g.user.id
    log_activity("tracking_page.saved", f"Tracking page design saved for {brand.name}", "brand", brand.id)
    db.session.commit()
    return ok({**config.to_dict(), "is_default": False})
