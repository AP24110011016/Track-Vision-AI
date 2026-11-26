"""
Consistent JSON response helpers.

Every API response has the same shape:
    success: {"ok": true,  "data": ...,  "meta": {...optional}}
    error:   {"ok": false, "error": {"code": "...", "message": "...", "fields": {...optional}}}
"""
from flask import jsonify


class ApiError(Exception):
    """Raise this anywhere in a request to return a clean JSON error."""

    def __init__(self, message, status=400, code="bad_request", fields=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.fields = fields or {}


def ok(data=None, status=200, meta=None):
    body = {"ok": True, "data": data}
    if meta is not None:
        body["meta"] = meta
    return jsonify(body), status


def error_response(message, status=400, code="bad_request", fields=None):
    body = {"ok": False, "error": {"code": code, "message": message}}
    if fields:
        body["error"]["fields"] = fields
    return jsonify(body), status
