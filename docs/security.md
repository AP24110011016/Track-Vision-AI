# Security and data handling

## Authentication
* Passwords: Werkzeug `generate_password_hash` (scrypt, salted). Min 8 chars with a letter and a digit.
* Sessions: JWT (Flask-JWT-Extended) in an **HttpOnly, SameSite=Lax** cookie; `Secure` in production.
  Expiry: `JWT_ACCESS_HOURS` (default 8 h).
* CSRF: double-submit pattern — readable `csrf_access_token` cookie must be echoed as `X-CSRF-TOKEN` on every
  unsafe request (tested in `test_csrf_header_required_for_unsafe_requests`).
* Logout revokes the token's `jti` in `token_blocklist`; a copied old token is rejected (tested).
* Login returns the same error **and takes the same time** for unknown email and wrong password (no account
  enumeration). Unknown emails are checked against a dummy scrypt hash; before this fix an unknown email answered
  in ~1 ms and a real one in ~62 ms, which revealed registered emails. Covered by `test_auth.py`.
* Brute-force limit: 5 failed logins per email + IP address in 15 minutes → HTTP 429 until the window passes
  (`LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_MINUTES`; `backend/services/login_throttle.py`). Counters live in memory:
  they reset on restart and are per process, which suits this single-process app.
* Logout revokes the token in `token_blocklist` and deletes rows whose tokens have already expired.
* `next=` redirects after login accept only same-site relative paths (no open redirect).

## Authorisation and company isolation
* Role and company are loaded from the database on **every** request using the user id in the signed token;
  browser-supplied `company_id`/`role` are ignored (tested).
* Every lookup by id goes through `get_company_*` helpers which return **404** for records of other companies.
* Permission matrix lives in `backend/services/auth_service.py` (mirrored in the UI only for hiding buttons).

## Files
* Extension allow-list **and** content check: Pillow `verify()` + full `load()`; PDFs need `%PDF-`; text must be UTF-8.
* Size limit `MAX_UPLOAD_MB` (413), image sides 32-4096 px, `Image.MAX_IMAGE_PIXELS` against decompression bombs.
* Images are re-encoded to PNG (drops embedded payloads/metadata); names are random UUIDs; display names are
  sanitised and never used as paths.
* Stored paths are relative; `resolve_storage_path` refuses anything outside `STORAGE_ROOT`.
* Files are served only through authorised endpoints; the public endpoint serves approved images only.

## API
* Input validation with field-level errors (`backend/utils/validation.py`).
* Generic error responses; stack traces and SQL errors go only to the server log.
* Security headers: `Content-Security-Policy` (`script-src 'self'`), `X-Frame-Options: DENY`,
  `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Cache-Control: no-store` on API JSON.
* CORS disabled by default (same origin); enable only listed origins via `CORS_ORIGINS`.
* Frontend escapes all user data before inserting HTML (`escapeHtml`).
* **Recommended for production:** shared rate limiting (MySQL/Redis or Flask-Limiter) across servers, and on `/api/tracking/*`.

## Data integrity
* Shipment status changes only through validated transitions (`ALLOWED_TRANSITIONS`); time order enforced.
* Approval transitions validated; rejecting/revoking needs a reason; approved assets cannot be deleted.
* Unapproved assets are never shown publicly; public API exposes minimal fields (tested for private data leaks).
* Audit: `activity_logs`, `approval_records`, `asset_versions`, append-only `shipment_events`.
* The generation prompt cannot contain tracking numbers, dates, ETAs, addresses or text requests; the
  negative prompt discourages text/numbers in images.

## Secrets
* Only in `.env` (git-ignored). `.env.example` has names only. The generation service token is never sent to
  the browser (Settings shows only whether it is configured and the host name).
* The sample accounts from `flask seed` are for local demos; delete them before any deployment.
