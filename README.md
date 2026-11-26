# TrackVision AI

**Brand-Conditioned Generative AI for Semantically Consistent Logistics Tracking Experiences**

A full-stack academic project (B.Tech CSE, AI & ML): logistics companies build an editable *Brand DNA*,
turn shipment events into controlled prompts for a pretrained text-to-image diffusion model, evaluate the
candidates with computer vision, approve them through human review, and show only approved artwork next to
**verified** shipment data on a branded customer tracking page.

> **Research question.** Can brand information incorporated into text-conditioned diffusion prompts improve
> visual consistency of generated logistics tracking illustrations compared with generic shipment prompts?
> Experiment status: **pending** — the framework is implemented, no diffusion results are claimed
> (see [docs/experiments.md](docs/experiments.md)).

---

## 1. Problem statement
Tracking pages explain shipment progress with generic icons that ignore a company's logo, colours, illustration
style and personality. Commissioning art for ten shipment stages for every brand is slow. TrackVision generates
brand-conditioned candidates, but keeps one strict rule:

**Shipment facts and illustrations are separate.** Tracking ID, status, location, history, timestamps, ETA and
delivery confirmation always come from shipment events stored in MySQL. The diffusion model only draws pictures;
a "delivered" illustration is never evidence of delivery. If there is no approved image, a safe fallback is shown.

## 2. Main features (12 modules)
| Module | What it does |
|---|---|
| Landing page | Reachable any time: sidebar → **Product journey**, user menu, login/register pages, and after logout; shows "Open dashboard" when logged in. Product story: intro, **Package Universe** route with the Living Package, workflow rail, Brand DNA demo, prompt assembly, pinned **storyline** of the ten stages, visual-consistency tabs, "what the AI never decides" (GSAP + ScrollTrigger) |
| Authentication | Register (creates a workspace, password strength guide), login (brute-force limit), logout with server-side token revocation (lands on the product journey), JWT in HttpOnly cookies + CSRF header, roles: admin / editor / reviewer |
| Dashboard | **Welcome scene after login** (greeting, delivery truck passing your real counts, next steps worked out from your data; plays once per login, skippable, still under reduced motion), ledger of real counts, **logistics world** (shipments per stage, click to filter), brand performance + stage coverage, charts, recent jobs, activity |
| Brand Studio | Brands CRUD, logo / reference / guideline uploads with progress, **OpenCV k-means palette extraction (Lab space)**, editable Brand DNA, **Brand DNA Galaxy** (colours as planets, roles as moons), hue histogram, live preview, prompt preview |
| Event Translator | Ten fixed events with a stage scene preview → **Prompt Architect**: reorder / switch off / edit prompt blocks, wires to the output, 77-token meter, fixed constraints; every prompt is built and fact-checked by the server |
| Generation Studio | Real job records (queued → running → completed/failed), seed/steps/guidance/size, candidate gallery, **spotlight with colour evaluation**, fullscreen inspector, compare slider, save, retry (reuses the original prompt) / regenerate, revision history per stage, manual Colab import |
| Journey Builder | Ten-milestone SVG journey from recorded events, interactive milestone cards (approved art or the standard stage scene in brand colours), record next event (only valid transitions), sorting-hub animation |
| Visual Intelligence Lab | Brand colour similarity (ΔE), histogram consistency, resolution, aspect ratio, sharpness, event rules, TVS score ring, human ratings, ranking-vs-human Spearman ρ, experiment summary |
| Asset Library | Grid or **by-stage** view, hover metadata, fullscreen inspector, version track, search / filter / sort, details with prompt, generation metadata, evaluation, version and approval history |
| Approval Center | Reviewer queue, side-by-side comparison with other candidates, fullscreen inspector, approve / reject with reason, revoke approvals, decision history, approval stamp |
| Tracking Composer | Per-brand page design (headline, support message, layout, sections, brand colours) with live preview; stage-specific fallback art; public URL `/track/<id>` exposes minimal data |
| Settings & Integrations | **Control room** connection diagram, workspace defaults, profile, brand settings (default brand), users & roles, generation service status, integration on/off, **clearly labelled simulated webhook** |

## 3. Architecture
```
Browser (HTML/CSS/vanilla JS, GSAP, Chart.js)
   │  fetch + HttpOnly JWT cookie + X-CSRF-TOKEN
   ▼
Flask (backend/) ── routes → services → models (Flask-SQLAlchemy) ──► MySQL
   │                    │
   │                    └── ml_engine/ (OpenCV + Pillow + NumPy)
   │                          brand_intelligence · prompt_engine · evaluation
   │
   └── generation adapter ── placeholder (dev, NOT AI)   or
                             HTTP ──► Colab GPU service (Diffusers, pretrained model)
                             or manual export/import of PNGs
```
Details: [docs/architecture.md](docs/architecture.md).

## 4. Technology stack
HTML5, CSS3, vanilla JavaScript (ES modules), SVG, GSAP 3.13 + ScrollTrigger, Chart.js 4.5 (vendored), "Sage × Muted Lavender × Cream" theme ([docs/design-system.md](docs/design-system.md)) ·
Python 3.11, Flask 3.1, Flask-SQLAlchemy, Flask-JWT-Extended, Flask-CORS, Flask-Migrate (Alembic), PyMySQL ·
MySQL 8.0.16+ · OpenCV, Pillow, NumPy · PyTorch + Hugging Face Diffusers (Colab only) · pytest · Git/GitHub.

## 5. Folder structure
```
TrackVision-AI/
├── frontend/      index.html, login.html, register.html, pages/ (10 app pages + track.html),
│                  css/ (tokens, components, animations, pages/), js/ (api, auth, navigation,
│                  common, animations, charts, timeline, pages/), assets/ (icons, fallback art, vendor libs)
├── backend/       app.py, config.py, extensions.py, seed.py, models/, routes/, services/, utils/, tests/
├── ml_engine/     brand_intelligence/, prompt_engine/, diffusion/, evaluation/
├── migrations/    Alembic migrations (initial schema … tracking page composer)
├── dataset/       3 fictional brands (logo + 5 references each), event definitions, annotation template
├── experiments/   run_experiment.py, summarize_experiment.py, baseline/ + prompt_variations/ configs, results/ (pending)
├── notebooks/     diffusion_inference_colab.ipynb
├── scripts/       create_dataset.py
├── storage/       uploads/, generated/, approved/ (git-ignored contents)
├── docs/          architecture, database, API, installation, generation setup, experiments, testing, security,
│                  deployment, implementation checklist, 12-week roadmap, design system,
│                  audit.md (Phase 1), creative-proposal.md (Phase 2), schema.sql
├── requirements.txt, requirements-ml.txt, .env.example, pytest.ini, run.py
```

## 6. Screenshots
No screenshots are committed. Add your own after running the app locally (e.g. `docs/screenshots/`).

## 7. Installation (macOS, short version)
Full guide: [docs/installation.md](docs/installation.md).
```bash
brew install python@3.11 mysql
brew services start mysql
cd TrackVision-AI
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 8. Environment configuration
```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # run twice: SECRET_KEY and JWT_SECRET_KEY
```
Fill `SECRET_KEY`, `JWT_SECRET_KEY` and the `MYSQL_*` values in `.env`. The app refuses to start without the secrets.

## 9. Database setup
```bash
mysql -u root -p
  CREATE DATABASE trackvision CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  CREATE USER 'trackvision'@'localhost' IDENTIFIED BY 'choose-a-password';
  GRANT ALL PRIVILEGES ON trackvision.* TO 'trackvision'@'localhost';
  FLUSH PRIVILEGES;
flask --app run db upgrade      # creates all 19 tables from migrations/
flask --app run seed            # optional: fictional sample workspace
```

## 10. Application startup
```bash
python run.py                   # http://127.0.0.1:5000
```
Sample logins created by `seed` (fictional, local use only — delete before any deployment):

| Role | Email | Password |
|---|---|---|
| Administrator | admin@northwind-sample.test | SampleAdmin123 |
| Editor | editor@northwind-sample.test | SampleEditor123 |
| Reviewer | reviewer@northwind-sample.test | SampleReviewer123 |
| Admin of a second company (isolation demo) | admin@bluepeak-sample.test | SampleAdmin123 |

Public tracking examples: `http://127.0.0.1:5000/track/TVSAMPLE0001` … `TVSAMPLE0006`.

## 11. Diffusion setup
* **Development placeholder mode** (default, `GENERATION_MODE=placeholder`): Pillow draws simple images labelled
  *"DEVELOPMENT PLACEHOLDER – NOT AI-GENERATED"*; assets are flagged `is_placeholder` everywhere.
* **Real inference mode** (`GENERATION_MODE=remote`): run `notebooks/diffusion_inference_colab.ipynb` on a Colab GPU;
  it prints a temporary URL + token for `.env`.
* **Manual import**: no tunnel needed — download a job manifest, run the notebook's batch cell, upload the PNGs.

Guide and API contract: [docs/generation-setup.md](docs/generation-setup.md).

## 12. Testing
Tests run on MySQL only, in a separate `trackvision_test` database (created in installation step 4).
They read the same `.env` as the app:
```bash
pytest                                  # uses MYSQL_TEST_DATABASE (default trackvision_test)
```
Executed results (148 tests on MySQL-compatible MariaDB) and the manual browser checklist are in [docs/testing.md](docs/testing.md).

## 13. Limitations (honest summary)
* **No diffusion experiments have been run yet**; all research results are pending. Placeholder images score
  very high on colour metrics because they are drawn in brand colours — they are not research data.
* The real-inference path was tested against a fake pipeline (contract test), not on a real GPU in this build environment.
* Colour metrics measure colour usage only; they cannot judge semantic content or brand "feel".
  Event suitability relies on simple rules plus human ratings.
* TVS weights (0.35/0.25/0.20/0.20) are an initial hypothesis, not tuned.
* Colab is not a permanent server: sessions end and tunnel URLs change.
* Generation jobs run in an in-process background thread — fine for a demo, not for production load
  (a job queue such as RQ/Celery would be the next step). A job interrupted by a server restart is marked
  *failed (interrupted)* once it exceeds the timeout, and can be retried.
* One user belongs to one workspace. No email verification or password reset by email.
* No real carrier integration — only the labelled simulated webhook.
* Requires MySQL 8.0.16+. Tested with MariaDB 10.11 (MySQL-compatible) and Python 3.11 on Linux; a real MySQL 8
  server and a Mac were not available in the build sandbox, so run `pytest` once on your own MySQL to confirm.
* Login brute-force limits are kept in memory (reset on restart, per process) — fine for one Flask process.

## 14. Status and roadmap
Acceptance checklist with evidence: [docs/implementation-checklist.md](docs/implementation-checklist.md).
Twelve-week plan and the remaining work only you can do (GPU runs, human study): [docs/roadmap.md](docs/roadmap.md).

## 15. Future improvements
Job queue + worker, object storage for images, rate limiting (Flask-Limiter), email-based password reset,
multi-workspace users, real carrier webhooks with signature verification, larger human-evaluation study,
weight fitting for TVS against human preference, model comparison (SD 1.5 vs SDXL).

## 16. Git & GitHub
```bash
git init && git add . && git commit -m "Initial TrackVision AI project"
git branch -M main
git remote add origin https://github.com/<your-username>/TrackVision-AI.git
git push -u origin main
```
`.env`, storage contents and experiment outputs are git-ignored. See [docs/deployment.md](docs/deployment.md).
