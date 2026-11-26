# Implementation checklist (specification §21 acceptance checklist)

Status key: ✅ implemented **and** verified (automated test or executed check) · ⚠️ implemented, verified only
partly · ⏳ pending by design (needs your GPU / study). Evidence names the test or check that ran.

## Application
| Item | Status | Evidence |
|---|---|---|
| Project starts locally | ✅ | `python run.py` served all pages during browser checks |
| Frontend communicates with backend | ✅ | Playwright flow: palette → prompt → generation → approval → tracking |
| MySQL connection works | ✅ | full suite (148 tests) on MariaDB 10.11; `db upgrade` + `seed` run |
| Database relationships work | ✅ | cascade delete (`test_brand_delete`), FK isolation tests |
| Required pages exist | ✅ | 13 pages, no console errors (headless Chromium) |
| Responsive layouts work | ✅ | 390 px viewport: no horizontal overflow on 9 pages |

## Authentication
| Item | Status | Evidence |
|---|---|---|
| Registration / login / logout | ✅ | `test_registration_*`, `test_login_and_me`, `test_logout_revokes_token_server_side` |
| Passwords hashed | ✅ | `test_registration_creates_admin_and_company` checks the hash |
| Private APIs protected | ✅ | `test_protected_routes_require_login`, CSRF test |
| Company isolation | ✅ | `test_authorization.py` (5 isolation tests) |
| Roles enforced | ✅ | reviewer/editor/admin restriction tests |

## Brand Studio
| Brand creation, upload, palette extraction, editable Brand DNA, persists in MySQL | ✅ | `test_brands.py` (13 tests) + browser flow (5 swatches extracted) |
|---|---|---|

## Event Translator
| Item | Status | Evidence |
|---|---|---|
| Exactly ten events | ✅ | `test_exactly_ten_events` |
| Invalid events rejected | ✅ | `test_invalid_event_rejected`, `test_prompt_api_invalid_event` |
| Prompt uses Brand DNA | ✅ | `test_valid_event_prompt_construction` |
| Prompt preview works | ✅ | browser flow (section chips → final prompt) |

## Generation Studio
| Item | Status | Evidence |
|---|---|---|
| Job creation | ✅ | `test_job_creation_and_completion_placeholder` |
| Development mode labelled | ✅ | label drawn in image, `is_placeholder` flag, UI badges |
| Real inference integration documented | ✅ | `docs/generation-setup.md`, notebook, contract test |
| Real inference executed on a GPU | ⏳ | needs Colab; only fake-pipeline contract test ran |
| Metadata recorded | ✅ | model id/version, prompt, negative prompt, seed, guidance, steps, size, time, status |
| Job status genuine | ✅ | `test_queued_then_running_states`; interrupted jobs → failed (`test_interrupted_running_job_is_marked_failed`) |
| Errors handled | ✅ | failed inference, unexpected error not leaked, remote without URL |
| Output images validated | ✅ | `test_invalid_generated_image_fails_job` |

## Evaluation
| Item | Status | Evidence |
|---|---|---|
| Colour metrics | ✅ | histogram + brand colour tests |
| Image quality checks | ✅ | dimensions, aspect, resolution, sharpness, invalid file tests |
| Candidate ranking | ✅ | `test_candidate_ranking_order_and_ties` |
| Human review | ✅ | ratings API test + browser rating |
| Limitations documented | ✅ | `docs/experiments.md`, README §13 |

## Assets and approval
| Asset Library, approve, reject, reviewer identity, approval history | ✅ | `test_approval.py`, browser approval with stamp |
|---|---|---|

## Tracking
| Item | Status | Evidence |
|---|---|---|
| Data from verified records only | ✅ | status changes only via validated events (`test_invalid_shipment_transition_rejected`) |
| History accurate | ✅ | `test_shipment_history_is_accurate` |
| Only approved artwork | ✅ | `test_only_approved_artwork_is_shown`, `test_rejected_artwork_is_removed_from_tracking` |
| Minimal public data | ✅ | `test_private_data_not_exposed` |
| Fallback illustration | ✅ | fallback asserted in tests; image `onerror` fallback in `tracking.js` |

## Engineering
| Item | Status | Evidence |
|---|---|---|
| Tests included and executed | ✅ | 148 passed on MySQL (MariaDB 10.11) — `docs/testing.md` |
| No credentials committed | ✅ | `.env` excluded from ZIP and git-ignored; `.env.example` has names only |
| Error handling | ✅ | consistent JSON errors; generic 500s |
| README, installation, deployment, GitHub docs | ✅ | README + `docs/` |
| Installation instructions work | ⚠️ | executed on Linux/MariaDB; macOS commands not run on a Mac |
| ZIP contains real source | ✅ | ZIP re-extracted and tested before delivery |

## Research
| Item | Status |
|---|---|
| Experiment framework (configs, runner, summariser with human ratings, DB records) | ✅ |
| Experiment results | ⏳ pending — run on a GPU, then `summarize_experiment.py` |
| Human annotation study | ⏳ pending — template in `dataset/annotations/` |

## Spec module coverage
| Module | Status | Where |
|---|---|---|
| 1 Landing | ✅ | `index.html`, `js/pages/landing.js` |
| 2 Authentication | ✅ | `login.html`, `register.html`, `routes/auth.py` |
| 3 Dashboard | ✅ | `pages/dashboard.html` |
| 4 Brand Studio | ✅ | `pages/brand-studio.html` |
| 5 Event Translator | ✅ | `pages/event-translator.html` |
| 6 Generation Studio | ✅ | `pages/generation-studio.html` |
| 7 Journey Builder | ✅ | `pages/journey-builder.html` |
| 8 Visual Intelligence Lab | ✅ | `pages/visual-lab.html` |
| 9 Asset Library | ✅ | `pages/asset-library.html` |
| 10 Approval Center | ✅ | `pages/approval-center.html` |
| 11 Tracking Page Composer | ✅ | `pages/tracking-composer.html`, public `/track/<id>` |
| 12 Settings & Integrations | ✅ | workspace, profile, **brand settings**, users & roles, generation service, integration toggle + simulated webhook |

## Creative redesign (Ultimate Master Prompt)
| Item | Status | Evidence |
|---|---|---|
| Phase 1 audit | ✅ | `docs/audit.md` |
| Phase 2 proposal (20 concepts, 30 animations, 30 interactions, 15 visualisations, 5 signature experiences, blueprints, shortlist, feasibility) | ✅ | `docs/creative-proposal.md` |
| Approval gates | ⚠️ skipped | owner asked for one complete ZIP in one pass |
| Palette unchanged | ✅ | `css/variables.css` untouched; new CSS uses its variables |
| Prompt Architect | ✅ | `test_prompts.py` architect tests, `ui_flow.py` |
| Tracking page composer + stage fallback art | ✅ | `test_creative_features.py`, `ui_creative.py` |
| Dashboard world + brand performance | ✅ | `test_creative_features.py`, smoke screenshots |
| Galaxy, spotlight, revisions, stage gallery, comparison, control room, strength meter | ✅ | `ui_creative.py`, `ui_smoke.py` (no console errors) |
| Reduced motion | ✅ | every animation behind `canAnimate()`; intro hidden by CSS |
| Mobile 390 px | ✅ | no page-level overflow on any app page |
| MySQL only (app + tests) | ✅ | non-MySQL URLs refused in `create_app`; tests use `trackvision_test`; SQLite code removed |
| Post-login welcome + reachable product journey | ✅ | `scripts/ui_checks/ui_journey.py` (11 checks) |
| Generation crash on Delayed/Exception (NumPy bool in JSON) fixed | ✅ | `test_generation_and_evaluation_succeed_for_every_stage` (all 10 stages) |
| Edited prompts accepted (own 1000-char limit) | ✅ | `test_edited_full_prompt_is_accepted` |
