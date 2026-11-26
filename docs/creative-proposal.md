# Phase 2 — Creative Exploration and Proposal

Everything here uses the existing palette (`frontend/css/variables.css`: sage, sage-dark, muted lavender,
cream, plus semantic warning/error). It uses GSAP + ScrollTrigger, inline SVG, CSS and Chart.js only.
Status column: **Built** = implemented in this ZIP, **Proposed** = documented for future work.

Feasibility: **E** Easy · **M** Medium · **A** Advanced · **X** Experimental.

## 1. Twenty visual concepts

| # | Concept | Where | Feas. | Status |
|---|---|---|---|---|
| 1 | **Living Package** — one friendly parcel character (box, tape, two eyes, moods default / waiting / concerned) reused everywhere | all modules | E | Built (`components/package-character.js`) |
| 2 | Package Universe route map — ten stage nodes on a winding road | landing hero | M | Built |
| 3 | Ten stage scenes — one hand-drawn SVG per stage, recoloured with brand colours | translator, tracking, journey | M | Built (`components/stage-illustrations.js`) |
| 4 | Brand DNA Galaxy — extracted colours as planets sized by share, roles as moons | Brand Studio | M | Built |
| 5 | Prompt blocks as physical cards wired to the output | Event Translator | M | Built |
| 6 | Logistics world — two-row road with packages per stage | Dashboard | M | Built |
| 7 | Ledger strip — numbers as a receipt-style band instead of cards | Dashboard | E | Built |
| 8 | Spotlight canvas — selected candidate large, with colour evaluation beside it | Generation Studio | E | Built |
| 9 | Stage rows gallery — ten rows in journey order | Asset Library | E | Built |
| 10 | Version track — dots for created / evaluated / rated / approved | Asset Library | E | Built |
| 11 | Side-by-side comparison | Approval Center | E | Built |
| 12 | Control room network diagram | Settings | M | Built |
| 13 | Layout thumbnails for the tracking page | Tracking Composer | E | Built |
| 14 | Storyline strip — horizontal scroll through ten stages | landing | M | Built |
| 15 | "What the AI never decides" promise wall | landing | E | Built |
| 16 | Paper-texture grain overlay (CSS noise) | landing | E | Proposed |
| 17 | Seasonal brand skins (palette variants per campaign) | Brand Studio | A | Proposed |
| 18 | Postmark/stamp motif for approvals | Approval Center | E | Built (existing stamp animation) |
| 19 | Illustrated empty states using the Living Package | all | E | Proposed |
| 20 | Map-style city pins for origin/destination (no real geodata) | tracking | M | Proposed |

## 2. Thirty animations

Classes: **Ess** essential (explains state), **HI** high-impact (memorable, still meaningful), **Exp** experimental.
All animations are skipped when `prefers-reduced-motion` is set (`canAnimate()` in `animations.js`).

| # | Animation | Class | Status |
|---|---|---|---|
| 1 | Intro overlay: package drops, logo fades (CSS safety fade after 2.2 s) | HI | Built |
| 2 | Package travels node to node on the hero route | HI | Built |
| 3 | Hero card swaps the stage illustration as the package arrives | HI | Built |
| 4 | Workflow rail path draws on scroll (scrub) | Ess | Built |
| 5 | Brand DNA demo: circular clip-path recolour of the scene | HI | Built |
| 6 | Prompt assembly: blocks fly into the prompt line | Ess | Built |
| 7 | Storyline: pinned section, package moves with scroll | HI | Built |
| 8 | Idle blink and bob for the Living Package | HI | Built |
| 9 | Package hop when a shipment journey is (re)drawn | Ess | Built |
| 10 | Galaxy planets orbit (pausable) | HI | Built |
| 11 | Prompt wires draw from blocks to the output | Ess | Built |
| 12 | Blocks slide in when the architect opens | Ess | Built |
| 13 | Token meter fills and turns warning colour past 77 | Ess | Built |
| 14 | Spotlight image scale-in | Ess | Built |
| 15 | Colour-closeness bars grow | Ess | Built |
| 16 | Stage rows slide in | Ess | Built |
| 17 | Version dots appear in order | Ess | Built |
| 18 | Comparison image slides in | Ess | Built |
| 19 | Control room pulses travel only on working links | Ess | Built |
| 20 | Milestone cards reveal in journey order on scroll | Ess | Built |
| 21 | Approval stamp | HI | Built (existing) |
| 22 | Delivered check mark draw | Ess | Built (existing) |
| 23 | Problem status gentle shake | Ess | Built (existing) |
| 24 | Generation reveal mask (labelled "decorative, not real denoising") | HI | Built (existing) |
| 25 | Hub sorting conveyor | HI | Built (existing) |
| 26 | Number count-up on the ledger | Ess | Built |
| 27 | Page transitions between modules (View Transitions API) | Exp | Proposed |
| 28 | Real denoising preview from intermediate latents | Exp | Proposed — needs the Colab service to stream steps |
| 29 | Magnetic buttons / custom cursor | Exp | Not built — hurts accessibility and precision; optional only |
| 30 | Lottie-style character animation | Exp | Not built — would add a library |

## 3. Thirty interactions

| # | Interaction | Status |
|---|---|---|
| 1 | Click a stage node on the dashboard → Journey Builder filtered by that status | Built |
| 2 | Click a galaxy planet (or press Enter) → select that colour | Built |
| 3 | Pause / resume galaxy orbit | Built |
| 4 | Drag prompt blocks to reorder | Built |
| 5 | Arrow buttons to reorder (keyboard equivalent) | Built |
| 6 | Toggle blocks on/off (subject locked) | Built |
| 7 | Edit background and lighting blocks inline (fact-checked by server) | Built |
| 8 | Copy prompt | Built |
| 9 | Send prompt + block options to Generation Studio | Built |
| 10 | Spotlight any candidate | Built |
| 11 | Fullscreen inspector: zoom, pan, wheel, keyboard, Fullscreen API | Built |
| 12 | Revision list per stage → open job | Built |
| 13 | Gallery view switch: grid / by stage | Built |
| 14 | Hover/focus reveals tile metadata | Built |
| 15 | Compare with other candidates of the same brand + stage | Built |
| 16 | Live tracking page preview while editing design | Built |
| 17 | Layout picker | Built |
| 18 | Section toggles (timeline, history, brand colours) | Built |
| 19 | Save design, with server rejection of dates/promises | Built |
| 20 | Expand milestone card → verified events and art source | Built |
| 21 | Desktop / mobile preview | Built (existing) |
| 22 | Password strength guide | Built |
| 23 | Intro skip (click / Esc) | Built |
| 24 | Landing consistency tabs (four brands, same stage) | Built |
| 25 | Demo tracking ID chips | Built |
| 26 | Swatch eyedropper on the brand image | Proposed |
| 27 | Undo/redo for prompt block edits | Proposed |
| 28 | Keyboard shortcuts overlay (`?`) | Proposed |
| 29 | Bulk approve with confirmation | Proposed |
| 30 | Shareable prompt recipe link | Proposed |

## 4. Fifteen data visualisations

| # | Visualisation | Data source | Status |
|---|---|---|---|
| 1 | Logistics world (shipments per stage) | `/api/dashboard/summary` | Built |
| 2 | Brand performance stacked bar (approved/pending/rejected) | `brand_performance` | Built |
| 3 | Stage coverage cells (10) per brand | `stages_with_approved_art` | Built |
| 4 | Generation activity (Chart.js, 14 days) | existing | Built |
| 5 | Galaxy (palette share) | k-means extraction | Built |
| 6 | Token meter with 77 limit marker | prompt builder | Built |
| 7 | Brand vs. image colour rows with ΔE | evaluation details | Built |
| 8 | Image palette proportion strip | evaluation details | Built |
| 9 | Version track | asset versions | Built |
| 10 | Stage rows with counts | assets API | Built |
| 11 | Control room network | `/api/integrations/status` | Built |
| 12 | TVS component radar (existing Visual Lab) | evaluation | Built (existing) |
| 13 | Automatic vs. human agreement scatter | existing Lab | Built (existing) |
| 14 | Approval funnel over time | — | Proposed |
| 15 | Time-in-stage distribution | shipment events | Proposed |

## 5. Five signature experiences

1. **Package Universe / Living Package**: landing hero route, the character reused on the dashboard, journey and tracking pages.
2. **Brand DNA Galaxy**: Brand Studio. Planet size is the measured colour share; moons say whether a role is *extracted*, *manual* or *unset*.
3. **Prompt Architect**: Event Translator. Blocks, wires and a token meter; the server builds every prompt (`prompt_options`: order, exclude, background, lighting).
4. **Generation Playground**: Generation Studio. Spotlight, colour evaluation, fullscreen inspector and revision history. Labelled **DEMO MODE** when no GPU service is connected.
5. **Storyline / Visual Universe**: landing storyline, the asset library "by stage" view, stage fallback art on tracking pages and interactive journey milestones.

## 6. Twelve-module redesign summary

| Module | Redesign |
|---|---|
| Landing | Intro, universe hero, workflow rail, Brand DNA demo, prompt assembly, storyline, consistency tabs, promise wall, module index, demo IDs |
| Auth | Password strength guide (server still enforces the rules) |
| Dashboard | Ledger strip, logistics world, brand performance |
| Brand Studio | Galaxy |
| Event Translator | Stage scene preview + Prompt Architect |
| Generation Studio | Spotlight, colour evaluation, fullscreen inspect, revisions |
| Visual Intelligence Lab | Unchanged layout; reachable from the spotlight |
| Asset Library | Grid/by-stage views, hover metadata, version track, inspector |
| Approval Center | Comparison, inspector |
| Journey Builder | Interactive milestones with stage art, scroll reveal, package hop |
| Tracking Composer + public page | Design form, live preview, saved per brand, stage fallback art |
| Settings | Control room |

## 7. Landing journey (scroll order)
Intro → Hero (route + live stage card + honest note) → Workflow rail (11 steps) → Brand DNA demo (fictional brands) → Prompt assembly → Storyline (pinned, ten stages) → Visual consistency → "What the AI never decides" → Module index → Demo tracking IDs → CTA/footer.

## 8. Animation blueprint
- **Library:** GSAP 3.13 + ScrollTrigger (vendored, no CDN at runtime).
- **Gate:** every animation checks `canAnimate()`; content is fully visible without JS animation.
- **Durations:** UI feedback 0.2–0.4 s; reveals 0.3–0.6 s; scroll scenes scrubbed.
- **Easing:** `power2.out` for entrances, `none` for scrubbed motion, `elastic` only for the problem-status nudge.
- **Performance:** transform/opacity only; the landing hero loop pauses off-screen (ScrollTrigger `onToggle`); the galaxy orbit has a pause button; infinite tweens are killed before redraw.
- **Meaning:** motion always represents state (a pulse only on a working link, a package hop when the journey is redrawn).

## 9. Technical blueprint
- New frontend components: `stages.js`, `stage-illustrations.js`, `package-character.js`, `image-viewer.js`.
- New backend: `TrackingPageConfig` model + migration `72062b4a8309`, `/api/tracking-pages/<brand_id>` (GET/PUT), `page` in the public tracking response, `prompt_options` in prompt build/validate/generation, `brand_performance` in dashboard summary, `?event_code=` on job list, retry reuses the original prompt.
- Prompt version bumped to **v1.3** (background and lighting sections).
- Tests: 148 pytest tests; Playwright scripts in `scripts/ui_checks/` (`ui_smoke`, `ui_flow`, `ui_creative`, `ui_landing`, `ui_settings`).

## 10. Prioritised shortlist (implemented)
1. Prompt Architect (core AI transparency).
2. Stage fallback illustrations + tracking page composer (customer-facing value).
3. Generation spotlight + revisions (reproducibility).
4. Dashboard logistics world + brand performance.
5. Brand DNA Galaxy.
6. Landing storyline.
7. Asset library stage view, approval comparison, control room, strength meter.

## 11. Honest limits
- Demo mode images are Pillow drawings, not diffusion output. Real inference needs the Colab notebook and a GPU.
- Stage scenes are hand-built SVG, not AI art. They are labelled "standard art".
- Page text rules (no numbers, days or delivery promises) are pattern based; unusual wording can still slip through, so a human should read saved designs.
- No real carrier integration. The webhook is simulated and labelled as such.
- The token count is an estimate; CLIP's tokenizer may split rare words further.
