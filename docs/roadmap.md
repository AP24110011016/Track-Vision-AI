# Twelve-week roadmap

The code for every week below already exists in this repository. Use the plan to **re-build understanding**
week by week (read, run, modify, explain), to schedule the remaining research work, and to present progress
to your evaluators. "Status" says what is done and what is still yours to do.

| Week | Focus | Files to study / extend | Status | Your deliverable |
|---|---|---|---|---|
| 1 | GitHub, Python env, Flask setup, MySQL connection, initial frontend | `run.py`, `backend/app.py`, `config.py`, `extensions.py`, `index.html` | ✅ code | repo on GitHub, app running on your Mac |
| 2 | Relationships, registration, login, JWT, protected APIs | `models/`, `migrations/`, `routes/auth.py`, `services/auth_service.py` | ✅ code + tests | explain cookie + CSRF flow, ER diagram |
| 3 | Frontend shell, dashboard, navigation, Brand Studio UI | `js/navigation.js`, `css/`, `pages/dashboard.html`, `pages/brand-studio.html` | ✅ | walkthrough of the design system |
| 4 | Uploads, OpenCV palette extraction, Brand DNA, preview | `services/file_storage.py`, `ml_engine/brand_intelligence/` | ✅ + tests | explain k-means in Lab space, ΔE |
| 5 | Event Translator, templates, prompt builder, validation | `ml_engine/prompt_engine/`, `routes/prompts.py` | ✅ + tests | explain fact-blocking rules, 77-token limit |
| 6 | Colab GPU, pretrained diffusion, baseline generation, integration | `notebooks/`, `ml_engine/diffusion/inference.py`, `generation_client.py` | ✅ code · ⏳ **run on GPU** | first real images + model id/revision recorded |
| 7 | Generation Studio, candidate storage, Journey Builder, ten stages | `services/generation_service.py`, `pages/generation-studio.html`, `pages/journey-builder.html` | ✅ | demo of real job states |
| 8 | Evaluation, colour similarity, quality metrics, ranking | `ml_engine/evaluation/`, `services/evaluation_service.py` | ✅ + tests | metric justification table |
| 9 | Experiments, human review, results | `experiments/`, `dataset/annotations/` | ✅ framework · ⏳ **run EXP1-4, rate images** | `summary.json` per experiment, results chapter |
| 10 | Asset Library, Approval Center, version history | `routes/assets.py`, `services/approval_service.py` | ✅ + tests | approval workflow demo |
| 11 | Customer tracking page, shipment data, integration tests, security review | `routes/tracking.py`, `js/pages/tracking.js`, `docs/security.md` | ✅ + tests | privacy explanation of the public API |
| 12 | Final testing, documentation, README, deployment, presentation | `docs/`, README | ✅ docs · ⏳ screenshots, slides | presentation + screenshots |

## MVP order (as specified)
1 Authentication → 2 Brand Studio → 3 Event Translator → 4 Diffusion integration → 5 Basic evaluation →
6 Approval → 7 Customer tracking page; then the remaining modules. All seven are complete.

## Remaining work that only you can do
1. Run the notebook on a Colab GPU and generate real candidates (week 6).
2. Run `experiments/run_experiment.py` for EXP1-EXP4 with `GENERATION_MODE=remote` (week 9).
3. Collect blind human ratings (≥ 2 raters) and run `experiments/summarize_experiment.py --annotations ...`.
4. Write up results with n, mean ± std and the threats to validity in `docs/experiments.md`.
5. Add real screenshots to the README.
