# Database schema (MySQL)

Managed with Flask-Migrate / Alembic: `migrations/versions/*_initial_schema.py` creates every table.
`create_all()` is used only for the throwaway test database. Tested on MariaDB 10.11 (MySQL-compatible);
CHECK constraints are enforced by MySQL ≥ 8.0.16 and MariaDB ≥ 10.2.

## Entity relationships
```
companies 1─* company_memberships *─1 users          (a user belongs to exactly one company: UNIQUE user_id)
companies 1─* brands 1─1 brand_palettes
                    brands 1─* brand_reference_images
                    brands 1─* brand_guidelines
                    brands 1─1 tracking_pages        (customer page design, optional)
companies 1─* shipments 1─* shipment_events          shipments *─1 brands (SET NULL on delete)
companies 1─* generation_jobs *─1 brands             generation_jobs ─ retry_of → generation_jobs
generation_jobs 1─* generated_assets *─1 brands
generated_assets 1─* asset_evaluations
generated_assets 1─* approval_records *─1 users (reviewer)
generated_assets 1─* asset_versions
companies 1─* experiment_runs ─ asset_id → generated_assets
companies 1─* app_settings / integration_configs / activity_logs
users 1─* token_blocklist
```

## Tables
| # | Table | Purpose | Notable constraints |
|---|---|---|---|
| 1 | `users` | accounts (scrypt password hash) | UNIQUE email |
| 2 | `companies` | workspaces; `is_sample` marks fictional data | UNIQUE slug |
| 3 | `company_memberships` | user ↔ company + role | UNIQUE user_id, CHECK role IN (admin, editor, reviewer) |
| 4 | `brands` | brand text DNA, logo path | UNIQUE (company_id, name), index company_id |
| 5 | `brand_reference_images` | reference art + source/licence | FK brand (CASCADE) |
| 6 | `brand_guidelines` | PDF/TXT/MD guideline files | FK brand (CASCADE) |
| 7 | `brand_palettes` | primary/secondary/accent + extracted colours JSON + hue histogram | UNIQUE brand_id |
| 8 | `shipments` | verified shipment record; private recipient fields | UNIQUE tracking_id, CHECK status IN 10 events |
| 9 | `shipment_events` | append-only history; `source` = manual / simulated_webhook / seed | CHECK event_code, CHECK source |
| 10 | `generation_jobs` | prompt, negative prompt, prompt version, mode, model id/version, seed, guidance, steps, size, status, safe error, timing | CHECK status, mode, event_code; index (company_id, created_at) |
| 11 | `generated_assets` | stored image metadata, `is_placeholder`, status | CHECK status IN (pending_review, approved, rejected); indexes (company_id,status), (brand_id,event_code) |
| 12 | `asset_evaluations` | metrics, human ratings, TVS, `details` JSON | FK asset (CASCADE) |
| 13 | `approval_records` | reviewer, decision, previous/new status, reason, timestamp | CHECK decision |
| 14 | `asset_versions` | append-only change history | UNIQUE (asset_id, version_number) |
| 15 | `app_settings` | per-company key/value settings | UNIQUE (company_id, key) |
| 16 | `integration_configs` | integration status; `is_simulated` flag; no secrets | UNIQUE (company_id, provider) |
| 17 | `activity_logs` | audit trail | index (company_id, created_at) |
| 18 | `token_blocklist` | revoked JWT IDs (logout) | UNIQUE jti |
| 19 | `experiment_runs` | reproducible experiment rows (variant, seed, settings, prompt, metrics) | index experiment_key |
| 20 | `tracking_pages` | per-brand customer page design: headline, support message, layout, show_timeline, show_history, use_brand_colours, updated_by | UNIQUE brand_id (CASCADE), CHECK layout IN (illustration_left, illustration_top) |

The MySQL 8 DDL generated from the migrations (`flask --app run db upgrade --sql`) is in `docs/schema.sql` (reference; Alembic migrations are the source of truth).

All tables (except the blocklist and activity log, which have their own timestamps) carry `created_at` and
`updated_at` (UTC).

## Normalisation notes
* Palette is split from `brands` (1:1) because it has its own lifecycle (extracted → edited).
* Shipment status is a denormalised copy of the latest event for fast filtering; it is only ever changed by
  `shipment_service.add_event`, which validates the transition first.
* Evaluation history is kept (multiple rows per asset); the latest row is the current one.
* JSON columns hold variable-shape data (extracted colours, metric details, experiment settings) that is never
  filtered on in SQL.

## Files
Only relative paths under `STORAGE_ROOT` are stored (e.g. `uploads/company_1/brand_3/ab12….png`).
`file_storage.resolve_storage_path` rejects any path that would leave the storage root.

## Data retention and deletion
* Deleting a brand deletes its palette, references, guidelines, jobs, assets, evaluations, approvals, versions
  (FK CASCADE) and their files; shipments keep existing with `brand_id = NULL`.
* Approved assets cannot be deleted until the approval is revoked (keeps tracking pages consistent).
* Shipment events and approval records are never edited, only appended (audit history).
* Revoked tokens can be purged after `expires_at`.
