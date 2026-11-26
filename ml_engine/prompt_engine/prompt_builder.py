"""
Controlled prompt construction.

The prompt is assembled from fixed, labelled sections:

    [subject]      from the event template (what to draw)
    [style]        brand illustration style
    [colours]      brand palette, converted from hex to words
    [mood]         brand tone + event tone hint
    [composition]  default composition rules + user art direction

Users can only edit the art-direction text, and that text is checked so it
cannot smuggle shipment facts (tracking numbers, dates, ETAs, addresses)
into the image. A negative prompt asks the model to avoid text and numbers,
because a picture must never look like it states a shipment fact.
"""
import re

from ml_engine.brand_intelligence.colour_analyser import describe_colour
from ml_engine.prompt_engine.event_templates import EVENTS_BY_CODE

PROMPT_VERSION = "v1.3"

BASE_COMPOSITION = "centered subject, generous empty space, 1:1 square illustration"
DEFAULT_BACKGROUND = "clean simple background"
DEFAULT_LIGHTING = "soft even daylight"

# Prompt Architect: the order of these blocks is user-adjustable. Order matters because
# the CLIP text encoder reads at most 77 tokens - blocks at the end are cut first.
SECTION_KEYS = ("subject", "style", "colours", "background", "lighting", "mood", "composition")
REQUIRED_SECTIONS = ("subject",)          # the shipment event can never be removed
USER_EDITABLE_SECTIONS = ("background", "lighting")  # free text, checked for shipment facts
NEGATIVE_PROMPT = (
    "text, letters, words, numbers, digits, watermark, signature, logo text, barcode, qr code, "
    "photorealistic, photo, blurry, distorted, deformed, extra limbs, cluttered, dark, gloomy, "
    "neon, glowing, violent, scary"
)
GENERIC_STYLE = "simple flat illustration"

# Stable Diffusion v1.x text encoders (CLIP tokenizer) read at most 77 tokens.
# Anything after that is silently cut off, so we warn early.
TOKEN_LIMIT = 77

ART_DIRECTION_MAX_LENGTH = 300
# A whole (edited) prompt is longer than the art-direction field: built prompts are ~330-380 characters.
PROMPT_MAX_LENGTH = 1000

# Patterns that look like shipment facts. These are blocked in art direction.
_FORBIDDEN_FACT_PATTERNS = [
    (re.compile(r"\d{3,}"), "long numbers (they look like tracking IDs or dates)"),
    (re.compile(r"\b\d{1,2}[/.-]\d{1,2}([/.-]\d{2,4})?\b"), "dates"),
    (re.compile(r"\b\d{1,2}:\d{2}\b"), "times"),
    (re.compile(r"\b(eta|tracking|track(ing)? (id|number)|awb|waybill|address|postcode|zip ?code)\b", re.I),
     "tracking or address details"),
    (re.compile(r"\b(arrives?|arriving|delivered on|deliver(ed)? by|estimated|expected (on|by))\b", re.I),
     "delivery promises or dates"),
    (re.compile(r"\b(write|written|text|caption|label(led)? with|words?|letters?|says?)\b", re.I),
     "text inside the image"),
    (re.compile(r"https?://|www\.|@", re.I), "links or email addresses"),
]


class PromptValidationError(ValueError):
    def __init__(self, errors):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


def check_art_direction(text):
    """Return a list of problems found in user art direction (empty = OK)."""
    problems = []
    if not text:
        return problems
    if len(text) > ART_DIRECTION_MAX_LENGTH:
        problems.append(f"Art direction must be at most {ART_DIRECTION_MAX_LENGTH} characters.")
    for pattern, description in _FORBIDDEN_FACT_PATTERNS:
        if pattern.search(text):
            problems.append(f"Art direction may only describe visuals; remove {description}.")
    return problems


def check_prompt_text(text):
    """
    Problems in a whole, hand-edited prompt (empty list = OK). Same "visuals only" fact rules as
    art direction, but with the prompt-length limit: checking it against the 300-character
    art-direction limit rejected every edited prompt.
    """
    problems = []
    if not text:
        return problems
    if len(text) > PROMPT_MAX_LENGTH:
        problems.append(f"The prompt must be at most {PROMPT_MAX_LENGTH} characters.")
    for pattern, description in _FORBIDDEN_FACT_PATTERNS:
        if pattern.search(text):
            problems.append(f"The prompt may only describe visuals; remove {description}.")
    return problems


def estimate_token_count(prompt):
    """
    Rough CLIP token estimate: words plus punctuation. The real tokenizer
    splits rare words into several tokens, so this is a lower bound.
    """
    return len(re.findall(r"[A-Za-z]+|[0-9]|[^\sA-Za-z0-9]", prompt))


def _clean(text):
    return re.sub(r"\s+", " ", (text or "").strip()).strip(" ,.")


def _colour_phrase(brand_dna):
    parts = []
    for role in ("primary", "secondary", "accent"):
        hex_value = brand_dna.get(f"{role}_hex")
        if hex_value:
            parts.append(describe_colour(hex_value))
    # remove duplicates while keeping order
    seen, unique = set(), []
    for item in parts:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    if not unique:
        return ""
    if len(unique) == 1:
        return f"colour palette of {unique[0]}"
    return "colour palette of " + ", ".join(unique[:-1]) + f" and {unique[-1]}"


def validate_options(options):
    """Check Prompt Architect options: order, excluded blocks and free-text blocks."""
    errors = {}
    if not options:
        return errors
    if not isinstance(options, dict):
        return {"prompt_options": "Must be an object."}
    order = options.get("order")
    if order is not None:
        # check types first: unknown or non-text entries would break the duplicate check below
        if not isinstance(order, list) or any(not isinstance(k, str) or k not in SECTION_KEYS for k in order):
            errors["order"] = f"Order must be a list of prompt blocks: {', '.join(SECTION_KEYS)}."
        elif len(set(order)) != len(order):
            errors["order"] = "Order must list each prompt block at most once."
    exclude = options.get("exclude") or []
    if not isinstance(exclude, list) or any(not isinstance(k, str) or k not in SECTION_KEYS for k in exclude):
        errors["exclude"] = "Unknown prompt block."
    elif any(k in REQUIRED_SECTIONS for k in exclude):
        errors["exclude"] = "The shipment event block cannot be removed."
    for key in USER_EDITABLE_SECTIONS:
        text = options.get(key)
        if text is None:
            continue
        if not isinstance(text, str) or len(text) > 120:
            errors[key] = "Must be text of at most 120 characters."
        elif check_art_direction(text):
            errors[key] = " ".join(check_art_direction(text))
    return errors


def validate_inputs(event_code, brand_dna, art_direction, variant="brand_aware", options=None):
    errors = validate_options(options or {})
    if event_code not in EVENTS_BY_CODE:
        errors["event_code"] = "Unknown shipment event."
    if variant not in ("brand_aware", "generic"):
        errors["variant"] = "Variant must be brand_aware or generic."
    if variant == "brand_aware":
        if not brand_dna:
            errors["brand"] = "A brand is required."
        else:
            if not brand_dna.get("primary_hex"):
                errors["primary_hex"] = "Brand DNA needs at least a primary colour."
            if not _clean(brand_dna.get("illustration_style")):
                errors["illustration_style"] = "Brand DNA needs an illustration style."
    problems = check_art_direction(art_direction)
    if problems:
        errors["art_direction"] = " ".join(problems)
    return errors


def build_prompt(event_code, brand_dna=None, art_direction="", variant="brand_aware", options=None):
    """
    Build the prompt. `brand_dna` is a plain dict with keys:
    name, description, tone, illustration_style, composition_notes,
    primary_hex, secondary_hex, accent_hex.

    Returns a dict with the final prompt, the negative prompt, the labelled
    sections (for the UI) and warnings. Raises PromptValidationError.
    """
    brand_dna = brand_dna or {}
    options = options or {}
    errors = validate_inputs(event_code, brand_dna, art_direction, variant, options)
    if errors:
        raise PromptValidationError(errors)

    event = EVENTS_BY_CODE[event_code]
    sections = [{"key": "subject", "label": "Event scene", "text": event["visual_scene"]}]

    if variant == "generic":
        sections.append({"key": "style", "label": "Style", "text": GENERIC_STYLE})
    else:
        sections.append({"key": "style", "label": "Brand style", "text": _clean(brand_dna.get("illustration_style"))})
        colour_text = _colour_phrase(brand_dna)
        if colour_text:
            sections.append({"key": "colours", "label": "Brand colours", "text": colour_text})
        mood_bits = [_clean(brand_dna.get("tone")), event["tone_hint"]]
        mood = ", ".join(bit for bit in mood_bits if bit)
        sections.append({"key": "mood", "label": "Mood", "text": f"{mood} mood"})

    background = _clean(options.get("background")) or DEFAULT_BACKGROUND
    lighting = _clean(options.get("lighting")) or DEFAULT_LIGHTING
    sections.append({"key": "background", "label": "Background", "text": background})
    sections.append({"key": "lighting", "label": "Lighting", "text": lighting})

    composition_bits = [BASE_COMPOSITION]
    if variant == "brand_aware" and _clean(brand_dna.get("composition_notes")):
        composition_bits.append(_clean(brand_dna.get("composition_notes")))
    if _clean(art_direction):
        composition_bits.append(_clean(art_direction))
    sections.append({"key": "composition", "label": "Composition", "text": ", ".join(composition_bits)})

    # Apply the Prompt Architect order and removed blocks.
    excluded = set(options.get("exclude") or [])
    sections = [sec for sec in sections if sec["key"] not in excluded and sec["text"]]
    order = options.get("order") or list(SECTION_KEYS)
    rank = {key: index for index, key in enumerate(order)}
    sections.sort(key=lambda sec: rank.get(sec["key"], len(rank) + SECTION_KEYS.index(sec["key"])))

    prompt = ", ".join(sec["text"] for sec in sections)
    warnings = []
    token_estimate = estimate_token_count(prompt)
    if token_estimate > TOKEN_LIMIT:
        warnings.append(
            f"Prompt is about {token_estimate} tokens; Stable Diffusion v1.x reads only the first "
            f"{TOKEN_LIMIT}. Shorten the brand style or art direction so the end is not ignored."
        )

    return {
        "prompt": prompt,
        "negative_prompt": NEGATIVE_PROMPT,
        "sections": sections,
        "prompt_version": PROMPT_VERSION,
        "variant": variant,
        "event_code": event_code,
        "token_estimate": token_estimate,
        "warnings": warnings,
        "constraints": NEGATIVE_PROMPT.split(", "),
        "options": {"order": [sec["key"] for sec in sections], "exclude": sorted(excluded),
                    "background": background, "lighting": lighting},
        "colour_hexes": [brand_dna.get(k) for k in ("primary_hex", "secondary_hex", "accent_hex")
                         if brand_dna.get(k)] if variant == "brand_aware" else [],
    }
