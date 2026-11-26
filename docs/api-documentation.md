# API documentation

Base URL: `http://127.0.0.1:5000`. All bodies are JSON unless marked *multipart*.

## Conventions
**Success:** `{"ok": true, "data": ..., "meta": {...}}` — `meta` holds pagination `{page, per_page, total, pages}`.
**Error:** `{"ok": false, "error": {"code": "validation_error", "message": "...", "fields": {"name": "..."}}}`.

| Status | Meaning |
|---|---|
| 200 / 201 / 202 | OK / created / accepted (generation job created) |
| 401 | not logged in, expired, revoked, or missing CSRF header |
| 403 | logged in but role not allowed |
| 404 | not found **or belongs to another company** (existence is not revealed) |
| 409 | conflict / invalid state transition / duplicate |
| 413 | upload larger than `MAX_UPLOAD_MB` |
| 422 | validation error (`fields` lists problems) |
| 500 | generic server error (details only in the server log) |

**Authentication.** Login/register set an HttpOnly `access_token_cookie` and a readable `csrf_access_token`
cookie. Every POST/PUT/DELETE on a protected endpoint must send header `X-CSRF-TOKEN: <csrf cookie value>`.
The company is always taken from the logged-in user; `company_id` or `role` in a request body are ignored.

**Roles.** *view* = any member. *brands/shipments/generation* = admin, editor. *review* = admin, reviewer.
*users/settings/delete assets* = admin.

Pagination: `?page=1&per_page=20` (max 100) where noted.

---

## Authentication
| Method & URL | Auth | Request | Response | Errors |
|---|---|---|---|---|
| `POST /api/auth/register` | public | `full_name` (2-120), `email`, `company_name` (2-120), `password` (8-128, letter+digit) | 201 `{user}`; creates company, user becomes admin; sets cookies | 422 fields, 409 `email_taken` |
| `POST /api/auth/login` | public | `email`, `password` | 200 `{user}`; sets cookies | 422, 401 `invalid_credentials` (same message for unknown email), 403 disabled, 429 `too_many_attempts` (5 failures per email + IP in 15 min) |
| `GET /api/auth/session` | public | – | 200 `{logged_in: false}` or `{logged_in: true, full_name}` — never 401; used by the public landing page | – |
| `POST /api/auth/logout` | member + CSRF | – | 200 `{logged_out}`; token added to blocklist, cookies cleared | 401 |
| `GET /api/auth/me` | member | – | `{user: {id, email, full_name, role, company}}` | 401 |

## Dashboard
| `GET /api/dashboard/summary` | view | – | `total_brands, total_assets, evaluated_assets, pending_approvals, approved_assets, rejected_assets, shipment_count, approval_rate, job_status_counts, shipment_status_counts[10], assets_per_day[14], recent_jobs[5], generation_mode, brand_performance[{brand_id,name,primary,assets,approved,pending,rejected,mean_tvs,tvs_provisional,tvs_includes_demo,stages_with_approved_art}]` (`tvs_provisional`: some scores lack a human rating; `tvs_includes_demo`: some images are demo drawings, not AI) | 401 |
|---|---|---|---|---|
| `GET /api/dashboard/activity?limit=15` | view | limit 1-50 | list of `{action, message, user, created_at}` | 401 |

## Brands
| Method & URL | Auth | Request | Response | Errors |
|---|---|---|---|---|
| `GET /api/brands?q=&sort=name\|newest&page=` | view | – | paginated brands (with palette) | – |
| `POST /api/brands` | brands | `name`* , `description`, `tone`, `illustration_style`, `composition_notes`, `primary`/`secondary`/`accent` (`#RRGGBB`) | 201 brand with details | 422, 409 duplicate name |
| `GET /api/brands/{id}` | view | – | brand + `references[]` + `guidelines[]` | 404 |
| `PUT /api/brands/{id}` | brands | any text field above | brand | 422, 404, 409 |
| `DELETE /api/brands/{id}` | brands | – | `{deleted}`; cascades rows + files | 404 |
| `POST /api/brands/{id}/logo` | brands | *multipart* `file` (PNG/JPG/WEBP ≤ 8 MB, 32-4096 px, verified by Pillow) | 201 brand | 422 `invalid_file`, 413 |
| `GET /api/brands/{id}/logo` | view | – | image/png | 404 |
| `POST /api/brands/{id}/references` | brands | *multipart* `files[]`, `source`, `licence` (max 12 per brand) | 201 list of references | 422 |
| `GET /api/brands/{id}/references/{rid}/image` · `DELETE /api/brands/{id}/references/{rid}` | view · brands | – | image · `{deleted}` | 404 |
| `POST /api/brands/{id}/guidelines` | brands | *multipart* `file` (PDF with `%PDF-` signature, UTF-8 TXT/MD), `notes` | 201 guideline | 422 |
| `GET /api/brands/{id}/guidelines/{gid}/file` · `DELETE …/{gid}` | view · brands | – | download · `{deleted}` | 404 |
| `POST /api/brands/{id}/extract-palette` | brands | `source`: `logo`\|`reference`, `reference_id` (if reference), `k` 2-8 | `{colours: [{hex, rgb, hsv, percentage, name}], suggested: {primary, secondary, accent}, hue_histogram[18], brand}` | 422 no logo / unreadable, 404 |
| `PUT /api/brands/{id}/brand-dna` | brands | `primary`* , `secondary`, `accent`, optional text fields | brand (palette source → `edited` after extraction) | 422 |

## Shipments and events
| Method & URL | Auth | Request | Response | Errors |
|---|---|---|---|---|
| `GET /api/events` | view | – | `{events[10], transitions{status: [next…]}, initial}` | – |
| `GET /api/shipments?status=&brand_id=&q=&page=` | view | – | paginated shipments (includes private recipient fields – internal only) | – |
| `POST /api/shipments` | shipments | `origin`*, `destination`*, `brand_id`, `estimated_delivery` (YYYY-MM-DD), `tracking_id` (optional, `[A-Z0-9-]{6,32}`, auto `TV…`), `recipient_name`, `recipient_email`. If `brand_id` is omitted the workspace default brand is used; send `null` for no brand | 201 shipment with first event `order_confirmed` | 422, 409 duplicate ID, 404 brand |
| `GET /api/shipments/{id}` | view | – | shipment + events | 404 |
| `PUT /api/shipments/{id}` | shipments | `destination`, `estimated_delivery`, `recipient_*`, `brand_id` — **not** `status` | shipment | 422 if `status` sent |
| `POST /api/shipments/{id}/events` | shipments | `event_code`*, `location`, `note`, `occurred_at` (ISO, not earlier than last event) | 201 shipment | 409 `invalid_transition` (message lists allowed next events), 422 |

## Prompt builder
| `POST /api/prompts/build` | view | `brand_id`*, `event_code`*, `art_direction` (≤300, visual only), `variant` `brand_aware`\|`generic`, `prompt_options` (see below) | `{prompt, negative_prompt, constraints[], sections[{key,label,text}], prompt_version, token_estimate, warnings[], colour_hexes, options}` | 422 (unknown event, missing primary colour / style, forbidden art direction), 404 brand |
|---|---|---|---|---|
| `POST /api/prompts/validate` | view | same + optional edited `prompt` | `{valid, errors{}}` (never 422 for content problems) | 404 brand |

**`prompt_options`** (Prompt Architect, all optional):
`order` — list of section keys (`subject, style, colours, background, lighting, mood, composition`), unique;
`exclude` — keys to leave out (`subject` can never be excluded);
`background`, `lighting` — free text ≤120 characters, checked with the same fact rules as art direction.
Invalid options return 422 with field errors. Prompt version is **v1.3**.

Art direction (≤300 characters) and hand-edited whole prompts (≤1000 characters; built prompts are ~330-380) may not contain: 3+ digit numbers, dates, times, tracking/ETA/address words,
delivery promises, requests for text in the image, URLs or emails.

## Generation
| Method & URL | Auth | Request | Response | Errors |
|---|---|---|---|---|
| `GET /api/generation/config` | view | – | `{mode, mode_label, service_configured, configured_model_id, defaults, limits, model_notes}` | – |
| `GET /api/generation/jobs?brand_id=&event_code=&status=&page=` | view | – | paginated jobs (filter by stage for revision history) | – |
| `POST /api/generation/jobs` | generation | `brand_id`*, `event_code`*, `art_direction`, `prompt` (edited, re-checked), `seed` (0-2³²-1, random if empty), `guidance_scale` 1-15, `inference_steps` 10-60, `width`/`height` 256-1024 multiple of 64, `num_candidates` 1-4, `manual_import` bool, `prompt_options` | 202 job (`queued`; in tests already `completed`) | 422 settings/prompt, 404 brand |
| `GET /api/generation/jobs/{id}` | view | – | (jobs `running` longer than the timeout + 60 s are first marked `failed`/interrupted) job: status, model_id, model_version, seed, guidance, steps, size, generation_time_ms, error_message, timestamps | 404 |
| `POST /api/generation/jobs/{id}/retry` | generation | `new_seed` bool | 202 new job (`retry_of_id` set) that **reuses the original prompt and prompt version**. Failed → same seed; completed requires `new_seed` | 409 in progress / completed without new seed |
| `POST /api/generation/jobs/{id}/cancel` | generation | – | job `cancelled` (only `queued`) | 409 |
| `GET /api/generation/jobs/{id}/candidates` | view | – | `{job, candidates[]}` ranked by TVS (ties: brand colour, quality, id), each with `evaluation` | 404 |
| `GET /api/generation/jobs/{id}/manifest` | generation | – | Colab batch manifest list | 404 |
| `POST /api/generation/jobs/{id}/import` | generation | *multipart* `files[]` (≤4 PNG), `model_id`*, `model_version`, `generation_time_ms` | job `completed` | 409 not a queued manual job, 422 invalid files |
| `GET /api/generation/brand-preview/{brand_id}` | view | – | `{brand, dna}` | 404 |

Job states: `queued → running → completed | failed`, `queued → cancelled`.

## Assets, evaluation, approval
| Method & URL | Auth | Request | Response | Errors |
|---|---|---|---|---|
| `GET /api/assets?brand_id=&event_code=&status=&saved=true&q=&sort=newest\|oldest\|score&page=` | view | – | paginated assets with latest TVS | – |
| `GET /api/assets/{id}` | view | – | asset + `job` + `evaluation` + `approvals[]` | 404 |
| `GET /api/assets/{id}/image` | view | – | image/png | 404 |
| `DELETE /api/assets/{id}` | admin | – | `{deleted}` | 409 if approved |
| `GET /api/assets/{id}/versions` | view | – | version history | 404 |
| `POST /api/assets/{id}/save` | generation | – | toggles `is_saved` | 404 |
| `POST /api/assets/{id}/evaluate` | admin/editor/reviewer | – | 201 new evaluation (human ratings carried over) | 404 |
| `GET /api/assets/{id}/evaluation` | view | – | `{evaluation, history[]}` | 404 not evaluated |
| `POST /api/assets/{id}/ratings` | review | `brand_rating` 1-5*, `event_rating` 1-5* | evaluation with recomputed E, H, TVS | 422 |
| `POST /api/assets/{id}/approve` | review | `reason` (optional) | `{asset, approval}` | 409 invalid transition / not evaluated |
| `POST /api/assets/{id}/reject` | review | `reason`* | `{asset, approval}` | 422 no reason, 409 |
| `GET /api/approvals?decision=approved\|rejected&page=` | view | – | approval records with asset summary, `meta.can_review` | – |
| `GET /api/evaluation/brands/{id}/consistency` | view | – | per-event means (brand colour, quality, consistency, TVS) for 10 events | 404 |
| `GET /api/evaluation/ranking-agreement?brand_id=` | view | – | `{pairs[], n, spearman_rho, note}` | – |
| `GET /api/experiments` | view | – | `{summary[], runs[]}` from `experiment_runs`; summary includes current human ratings (`human_brand`, `human_event`, `n_human_rated`) | – |

Approval transitions: `pending_review → approved | rejected`, `approved → rejected` (revoke, reason required),
`rejected` is final.

## Public tracking (no login)
| `GET /api/tracking/{tracking_id}` | public | – | `tracking_id, status, status_label, status_description, is_problem, is_delivered, current_location, origin, destination, estimated_delivery, last_updated, history[{event_code,label,location,occurred_at}], brand{name,primary,secondary,accent,logo_url}, illustration{url,is_fallback,is_placeholder,alt}, page{headline,support_message,layout,show_timeline,show_history,use_brand_colours}, is_sample, disclaimer` | 404 (also for malformed IDs) |
|---|---|---|---|---|
| `GET /api/tracking/{tracking_id}/illustration` | public | – | latest **approved** image for current status | 404 if none |
| `GET /api/tracking/{tracking_id}/logo` | public | – | brand logo | 404 |

Never returned publicly: recipient name/email, internal ids, prompts, scores, reviewer data, unapproved images.
Production recommendation: rate-limit this endpoint (tracking IDs are guessable by brute force otherwise).

## Tracking page design (Tracking Composer)
| Method & URL | Auth | Request | Response | Errors |
|---|---|---|---|---|
| `GET /api/tracking-pages/{brand_id}` | view | – | saved config, or defaults with `is_default: true` | 404 foreign/unknown brand |
| `PUT /api/tracking-pages/{brand_id}` | manage_brands | `headline` 3-80*, `support_message` ≤200, `layout` `illustration_left`\|`illustration_top`, `show_timeline`, `show_history`, `use_brand_colours` (bool) | saved config | 422 (text with dates, numbers, times or delivery promises), 403 role, 404 |

The design is presentation only; it can never add shipment facts.

## Settings & integrations
| Method & URL | Auth | Request | Response | Errors |
|---|---|---|---|---|
| `GET /api/settings` | view | – | `company, user, role, permissions, settings{default_guidance_scale, default_inference_steps, default_num_candidates, auto_evaluate, default_brand_id}, limits, brands[] (summary), generation{mode, service_host, token_configured, model_id}`, `users[]` (admins) | – |
| `PUT /api/settings` | admin | `company_name`, `contact_email`, `default_guidance_scale`, `default_inference_steps`, `default_num_candidates`, `auto_evaluate`, `default_brand_id` (own brand or `null`) | `{company, settings}` | 422, 404 foreign brand |
| `PUT /api/settings/profile` | member | `full_name`, `current_password` + `new_password` | user | 422 wrong password / weak password |
| `POST /api/settings/users` | admin | `full_name`*, `email`*, `role`* | 201 `{user, temporary_password}` (shown once) | 409, 422 |
| `PUT /api/settings/users/{id}` | admin | `role`, `is_active` | user | 404, 409 demoting/deactivating yourself |
| `GET /api/integrations/status` | view | – | `{database, generation_service{status: development_mode\|connected\|unreachable,…}, integrations[], real_logistics_integrations: []}` | – |
| `PUT /api/integrations/simulated_webhook` | admin | `is_enabled` bool | integration | 404 unknown provider |
| `POST /api/integrations/webhook-test` | shipments | `tracking_id`*, `event_code`*, `location` | 201 `{simulated: true, shipment}` – event stored with `source = simulated_webhook` | 404, 409 invalid transition / `integration_disabled` |

## GPU service contract (Colab → used by the backend)
See [generation-setup.md](generation-setup.md#service-api-contract).
