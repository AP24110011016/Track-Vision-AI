# Architecture

## Overview
TrackVision AI is a modular monolith: one Flask process serves the JSON API (`/api/...`) and the static
frontend (`/`). Heavy diffusion inference runs elsewhere (Google Colab GPU) behind a small HTTP contract,
so the MacBook (M3, 8 GB) only runs Flask, MySQL and OpenCV.

```
┌──────────────────────── Browser ────────────────────────┐
│ HTML pages + CSS tokens + ES-module JS                   │
│ api.js (fetch, CSRF) · navigation.js (shared shell)     │
│ animations.js (GSAP) · charts.js (Chart.js) · timeline.js│
└───────────────┬──────────────────────────────────────────┘
                │ JSON over HTTP, JWT in HttpOnly cookie
┌───────────────▼──────────────── Flask ──────────────────┐
│ app.py (factory, error handlers, CSP, static frontend)  │
│ routes/      thin HTTP layer: parse, validate, respond   │
│ services/    business rules (auth, brands, generation,   │
│              evaluation, approval, shipments, storage)   │
│ models/      SQLAlchemy tables                            │
│ utils/       JSON responses, Validator, pagination        │
└──────┬──────────────────────┬───────────────────────────┘
       │                      │ imports
┌──────▼──────┐   ┌───────────▼──────────── ml_engine ─────────────┐
│ MySQL        │   │ brand_intelligence/ palette (k-means), colour   │
│ (Alembic     │   │   spaces, histograms                            │
│  migrations) │   │ prompt_engine/ 10 event templates, prompt build │
└──────────────┘   │ evaluation/ quality, similarity, ranking, TVS   │
                   │ diffusion/ settings, generation clients,        │
                   │   inference.py (runs on Colab)                  │
                   └───────────────┬─────────────────────────────────┘
                                   │ HTTP (Bearer token)  /  manual PNG import
                         ┌─────────▼─────────┐
                         │ Colab GPU service │  Diffusers pipeline (pretrained)
                         └───────────────────┘
```

## Layer responsibilities
| Layer | Rule |
|---|---|
| `routes/` | No business logic beyond input validation and choosing a service. Always obtains the company from `g.company_id` (set from the JWT user in `auth_service.load_current_user`). |
| `services/` | All ownership checks (`get_company_brand`, `get_company_asset`, `get_company_shipment`) return 404 for other companies' records. Status transitions live here. |
| `ml_engine/` | Pure Python + OpenCV/NumPy. No Flask imports, so it can be unit-tested and reused by the experiment script and the notebook. |
| `frontend/` | Never trusted for permissions; it only hides buttons. Every action is re-checked server-side. |

## Key flows
**Brand DNA.** Upload logo → `file_storage.save_uploaded_image` (Pillow verify + full decode, re-encode PNG,
random name) → `extract-palette` runs k-means in Lab space → user assigns roles → `PUT brand-dna` saves to `brand_palettes`.

**Generation (adapter workflow).** `POST /api/generation/jobs` → validate settings → verify brand ownership →
`build_prompt` (event template + Brand DNA, art-direction fact check) → job row `queued` → `dispatch_job`
(background thread) → `running` committed → generator (`PlaceholderGenerator` or `RemoteDiffusionClient`) →
every image validated and stored → `generated_assets` + version rows → automatic evaluation → `completed`
(or `failed` with a safe message). The browser polls `GET /jobs/{id}`; no progress is simulated.

**Approval → tracking.** Reviewer approves (`pending_review → approved`, record in `approval_records`).
`GET /api/tracking/{id}` picks the newest *approved* asset of the shipment's brand for the shipment's *current*
status, otherwise reports `is_fallback`; the image endpoint refuses anything not approved.

## Why these choices
* **Cookies + CSRF instead of localStorage tokens:** JavaScript cannot read an HttpOnly cookie, which limits XSS damage.
* **Thread instead of Celery:** keeps setup student-sized; documented as a limitation.
* **Hex → colour words in prompts:** CLIP was trained on captions, not hex codes; experiment 2 tests this.
* **Lab colour space for similarity:** Euclidean distance in Lab (ΔE76) roughly matches perceived difference.
* **Vendored GSAP/Chart.js:** works offline in a demo and allows a strict `script-src 'self'` CSP.
