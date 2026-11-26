# Phase 1 — Project Audit

This audit was written before the creative redesign (prompt "Ultimate Master Prompt — Creative Design,
Full-Stack Development, Generative AI and Animations"). The prompt asked for an approval gate after the
audit and after the creative proposal. The owner asked for **one complete ZIP in one pass**, so the
gates were skipped. The proposal is in `docs/creative-proposal.md`, and the shortlist was implemented.

## 1. What already existed (kept)

| Area | State before redesign |
|---|---|
| Stack | Flask + Flask-SQLAlchemy + Alembic, MySQL 8 (utf8mb4), vanilla HTML/CSS/JS ES modules, OpenCV/Pillow/NumPy, Chart.js, GSAP. Kept unchanged. |
| Colour theme | "Sage × Muted Lavender × Cream" in `frontend/css/variables.css`. **Source of truth — not changed.** Every new component uses these variables or `color-mix()` tints of them. |
| Auth | JWT in HttpOnly cookies + CSRF header, roles admin / editor / reviewer, company isolation (foreign records return 404). |
| Ten stages | Fixed in `backend/constants.py` (order_confirmed … delivered), with DB CHECK constraints. |
| Generation | Adapter: `PlaceholderGenerator` (demo, every image labelled "NOT AI-GENERATED") or `RemoteDiffusionClient` (Colab notebook, `/health` + `/generate`). Manual import path. |
| Evaluation | k-means palette in Lab space, ΔE76 brand colour score, sharpness/quality, event rules, human ratings, TVS = 0.35B + 0.25Q + 0.20E + 0.20H (provisional when parts are missing). |
| Approval | Only `approved` assets reach the public tracking API; revocation supported; full decision history. |
| Tests | 103 pytest tests (then runnable on SQLite or MySQL; now MySQL only), Playwright UI scripts. |

## 2. Findings

### Strengths
- Honest labelling of demo mode was already consistent across the backend and UI.
- Shipment facts and illustrations are separated at the API level (`/api/tracking` returns facts from events, art only if approved).
- The prompt builder already blocked numbers, dates, addresses and text-in-image requests.

### Weaknesses found
1. **Landing page was a plain marketing page.** It did not tell the product story (brand → stage → prompt → generation → evaluation → approval → tracking).
2. **Dashboard was generic stat cards.** Users could not see *where* shipments were across the ten stages.
3. **Brand DNA was a list of swatches.** The link between extracted colours and assigned roles was hard to see.
4. **The prompt was a single text box.** Users could not see which part came from where, or reorder or exclude parts. They also could not see which words fell past CLIP's 77-token limit.
5. **No stage-specific fallback art.** When no approved image existed, the tracking page showed one generic parcel for every stage.
6. **Tracking page design was fixed.** There was no way to set a headline, support message, layout or visible sections per brand.
7. **Generation Studio had no revision history per stage** and no large view tied to the colour evaluation.
8. **Asset Library had no stage-level overview** to show which of the ten stages still lacked approved art.
9. **Approval Center showed one image at a time.** Reviewers could not compare it against the other candidates.
10. **Settings showed connection status as text only.**
11. **Retry regenerated the prompt** from the current Brand DNA instead of reusing the original prompt (not reproducible).
12. No password strength guidance on registration.

### Risks checked (no change needed)
- `.env` is excluded from the ZIP; `.env.example` holds names only.
- The CSP (`script-src 'self'`) blocks inline scripts; all new code uses external modules.
- No real carrier integration is claimed; the webhook is labelled simulated.

## 3. Constraints carried into the redesign
- Do not change the palette, stack or folder structure. Do not add React or other frameworks, CLIP embeddings, ControlNet, LoRA or 3D libraries.
- Diffusion makes illustrations only; facts come only from shipment events.
- Never invent metrics: every number on screen comes from the database or a measurement.
- Reduced motion, keyboard access and readable student-level code.
