# Deployment notes

This project runs locally for academic evaluation. **It is not production-ready just because it runs locally.**
No hosting provider or deployment URL is assumed. Below is what a production deployment would need.

| Area | What to do |
|---|---|
| HTTPS | Terminate TLS at a reverse proxy (e.g. Nginx/Caddy). Redirect HTTP → HTTPS. |
| App server | Run with a WSGI server, e.g. `gunicorn -w 3 -b 127.0.0.1:8000 run:app` (add `gunicorn` to requirements). Never use `python run.py` or `FLASK_DEBUG=1` in production. |
| Config | `FLASK_ENV_NAME=production` (sets `DEBUG=False`, `JWT_COOKIE_SECURE=True`). |
| Secrets | Long random `SECRET_KEY`, `JWT_SECRET_KEY`, DB password, service token from the platform's secret store, not files in the repo. Rotate if leaked. |
| Secure cookies | HTTPS + `JWT_COOKIE_SECURE=true`; keep SameSite=Lax and CSRF protection on. |
| Database | Dedicated MySQL user with privileges only on the app schema; not exposed to the internet; run `flask --app run db upgrade` on deploy. |
| Backups | Daily MySQL dump (`mysqldump --single-transaction trackvision`) + copy of `STORAGE_ROOT`; test restores. |
| File storage | Persistent volume or object storage for `STORAGE_ROOT`; directory owned by the app user, mode `750`; not served directly by the web server. |
| Background jobs | Replace the in-process thread with a queue (RQ/Celery + Redis) so jobs survive restarts and scale. |
| Logging | `LOG_LEVEL=INFO`, ship logs to a central place; never log passwords or tokens. |
| Error handling | Already returns generic messages; add monitoring/alerting for 5xx. |
| CORS | Leave `CORS_ORIGINS` empty if frontend and API share an origin; otherwise list exact origins. |
| CSRF | Keep `JWT_COOKIE_CSRF_PROTECT=True`. |
| Rate limiting | Add Flask-Limiter on login and public tracking endpoints. |
| GPU inference | Colab is not suitable for production; use a managed GPU endpoint implementing the same `/generate` contract. |
| Data | Remove the sample accounts and fictional companies (`is_sample = 1`). |

## Git / GitHub checklist
```bash
git status            # .env, storage/*, experiments/results/* must not appear
git add . && git commit -m "..."
git push
```
If a secret was ever committed, rotate it — deleting the file in a later commit does not remove it from history.
