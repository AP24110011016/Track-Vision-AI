"""Small, explicit request-validation helpers (no extra framework needed)."""
import re
from datetime import date, datetime

from flask import request

from backend.utils.responses import ApiError

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
HEX_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")
TRACKING_ID_PATTERN = re.compile(r"^[A-Z0-9-]{6,32}$")


def get_json_body():
    """Return the JSON body as a dict, or raise a 400 error."""
    data = request.get_json(silent=True)
    if data is None:
        if request.data:
            raise ApiError("Request body must be valid JSON.", code="invalid_json")
        return {}
    if not isinstance(data, dict):
        raise ApiError("Request body must be a JSON object.", code="invalid_json")
    return data


class Validator:
    """
    Collects field errors so the frontend can show all of them at once.

        v = Validator(body)
        name = v.string("name", required=True, max_length=120)
        v.raise_if_errors()
    """

    def __init__(self, data):
        self.data = data or {}
        self.errors = {}

    def _missing(self, field, required):
        value = self.data.get(field)
        if value is None or (isinstance(value, str) and value.strip() == ""):
            if required:
                self.errors[field] = "This field is required."
            return True
        return False

    def string(self, field, required=False, max_length=255, min_length=0, default=None):
        if self._missing(field, required):
            return default
        value = self.data.get(field)
        if not isinstance(value, str):
            self.errors[field] = "Must be text."
            return default
        value = value.strip()
        if len(value) < min_length:
            self.errors[field] = f"Must be at least {min_length} characters."
        elif len(value) > max_length:
            self.errors[field] = f"Must be at most {max_length} characters."
        return value

    def email(self, field, required=False):
        value = self.string(field, required=required, max_length=255)
        if value and not EMAIL_PATTERN.match(value):
            self.errors[field] = "Enter a valid email address."
        return value.lower() if value else value

    def hex_colour(self, field, required=False):
        value = self.string(field, required=required, max_length=7)
        if value and not HEX_PATTERN.match(value):
            self.errors[field] = "Use a hex colour like #253B35."
            return None
        return value.upper() if value else value

    def integer(self, field, required=False, minimum=None, maximum=None, default=None):
        if self._missing(field, required):
            return default
        value = self.data.get(field)
        if isinstance(value, bool):
            self.errors[field] = "Must be a whole number."
            return default
        try:
            number = int(value)
            if isinstance(value, float) and not value.is_integer():
                raise ValueError
        except (TypeError, ValueError):
            self.errors[field] = "Must be a whole number."
            return default
        if minimum is not None and number < minimum:
            self.errors[field] = f"Must be at least {minimum}."
        elif maximum is not None and number > maximum:
            self.errors[field] = f"Must be at most {maximum}."
        return number

    def number(self, field, required=False, minimum=None, maximum=None, default=None):
        if self._missing(field, required):
            return default
        value = self.data.get(field)
        try:
            number = float(value)
        except (TypeError, ValueError):
            self.errors[field] = "Must be a number."
            return default
        if minimum is not None and number < minimum:
            self.errors[field] = f"Must be at least {minimum}."
        elif maximum is not None and number > maximum:
            self.errors[field] = f"Must be at most {maximum}."
        return number

    def choice(self, field, choices, required=False, default=None):
        if self._missing(field, required):
            return default
        value = self.data.get(field)
        if value not in choices:
            self.errors[field] = "Invalid value."
            return default
        return value

    def date_value(self, field, required=False):
        if self._missing(field, required):
            return None
        try:
            return date.fromisoformat(str(self.data.get(field))[:10])
        except ValueError:
            self.errors[field] = "Use the date format YYYY-MM-DD."
            return None

    def datetime_value(self, field, required=False):
        if self._missing(field, required):
            return None
        raw = str(self.data.get(field)).replace("Z", "")
        try:
            parsed = datetime.fromisoformat(raw)
            return parsed.replace(tzinfo=None)
        except ValueError:
            self.errors[field] = "Use an ISO date-time like 2026-01-31T14:30."
            return None

    def boolean(self, field, default=False):
        value = self.data.get(field, default)
        if isinstance(value, bool):
            return value
        self.errors[field] = "Must be true or false."
        return default

    def raise_if_errors(self, message="Please correct the highlighted fields."):
        if self.errors:
            raise ApiError(message, status=422, code="validation_error", fields=self.errors)


def pagination_args(default_per_page=20, max_per_page=100):
    """Read ?page=&per_page= safely."""
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    try:
        per_page = int(request.args.get("per_page", default_per_page))
    except ValueError:
        per_page = default_per_page
    per_page = min(max(1, per_page), max_per_page)
    return page, per_page


def paginate(query, page, per_page):
    """Return (items, meta) for a SQLAlchemy query."""
    total = query.order_by(None).count()
    items = query.limit(per_page).offset((page - 1) * per_page).all()
    pages = (total + per_page - 1) // per_page if total else 0
    return items, {"page": page, "per_page": per_page, "total": total, "pages": pages}
