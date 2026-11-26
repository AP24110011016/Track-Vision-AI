# Testing

## Commands
```bash
source .venv/bin/activate
pytest                                   # all tests, on the MySQL test database
pytest -v backend/tests/test_tracking.py # one file
```
**MySQL only.** Tests use a separate MySQL database, `trackvision_test` by default (create it with the SQL in
docs/installation.md step 4). Settings come from `.env`: `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_HOST`,
`MYSQL_PORT`, `MYSQL_TEST_DATABASE`, or one full `TEST_DATABASE_URL=mysql+pymysql://…`.

The test database must be dedicated to tests: tables are created with `create_all()` and every table is
emptied after each test. As a safety net the tests **refuse to start** when the database name does not
contain "test", so they can never wipe the real `trackvision` database. A non-MySQL URL stops the app
with a clear error. Uploaded files go to a temporary folder.

## Actual results (executed while building this ZIP, 15 Nov 2026)
Environment: Python 3.11.15, pinned `requirements.txt`, Linux, MariaDB 10.11.14 (MySQL-compatible).

| Run | Result |
|---|---|
| `pytest` → MySQL-compatible MariaDB, `trackvision_test` | **148 passed** in 21.12 s |
| non-MySQL URL (`sqlite:///…`, `postgresql://…`) | refused with "TrackVision AI only supports MySQL" |
| `MYSQL_TEST_DATABASE=trackvision` | refused before any table was touched; seeded data intact |

| File | Tests | Covers |
|---|---|---|
| test_auth.py | 15 | registration, ignoring browser role/company, duplicate registration, validation, login + HttpOnly cookie, wrong password, no account enumeration, protected routes, logout revocation (re-used token rejected), CSRF header required, login throttled after 5 failures (429), success resets the counter, unknown email takes as long as a wrong password (timing leak), logout deletes expired blocklist rows, public session check never returns 401 |
| test_authorization.py | 10 | company isolation for brands / assets / jobs / approvals / shipment brand links, reviewer cannot manage brands or generate, editor cannot approve or manage users/settings, admin cannot demote self, role change applies immediately |
| test_brands.py | 14 | missing stored file returns 404, create, validate, duplicate, update, valid upload, invalid uploads (fake content, wrong extension, truncated, too small), uploaded filename not used on disk, palette extraction, extraction without logo, Brand DNA persistence and validation, guideline content check, delete |
| test_prompts.py | 30 | exactly ten events, prompt construction, generic variant, invalid event, missing Brand DNA, 5 fact-injection cases, safe art direction, API build / invalid event / missing brand / validate, events endpoint, Prompt Architect: reorder + exclude, background/lighting text, invalid options (duplicate order, unknown key, excluding subject, fact text), options through API → generation job → retry reuses the original prompt, malformed options (nested lists, wrong types) return 422 not 500, hand-edited whole prompts (~350 chars) accepted with their own 1000-char limit |
| test_generation.py | 24 | job creation + completion + metadata, queued → running observed during generation, invalid settings, failed inference, internal error not leaked, invalid generated image, retry with same seed, regenerate needs new seed, edited prompt fact check, remote client parsing, remote mode without URL, manual import, cancel |
| test_evaluation.py | 11 | histogram comparison, dimensions + aspect ratio, resolution, sharpness vs blur, invalid file, brand colour similarity ordering, ranking order/ties, Spearman ρ, TVS formula + provisional flag, evaluation API + human ratings, per-event consistency summary |
| test_approval.py | 7 | approve with reviewer recorded, reject needs reason, invalid transitions, reviewer permission, history + version numbering, approved asset cannot be deleted, library filters |
| test_tracking.py | 10 | valid ID, case-insensitive, unknown/malformed ID, accurate history, invalid transition, private data not exposed, approved artwork only (pending → fallback, approved → shown, other status → fallback), revoked art removed, simulated webhook labelled, dashboard real counts |
| test_inference_contract.py | 3 | Colab service code ↔ backend client contract (fake pipeline), wrong token, unreachable service message |
| test_creative_features.py | 15 | tracking page defaults + save, fact-like page text rejected, 6 delivery-promise phrases rejected ("Guaranteed delivery tomorrow", "Delivery by Friday" …), 3 plain phrases allowed, reviewer cannot edit + foreign brand 404, public tracking includes page design (no internal ids), dashboard brand performance numbers, job list filtered by stage |
| test_settings_and_recovery.py | 9 | default brand for shipments (+ explicit "no brand", foreign brand rejected), brand summary, integration toggle (admin only, disabled webhook refused), interrupted job → failed, recent running job untouched, evaluated-asset count with auto-evaluate off, experiment summary with human ratings, multi-rater CSV parsing |

## Browser checks (executed with headless Chromium + Playwright)
Scripts are in `scripts/ui_checks/` (see its README) and were run against the seeded MariaDB database:
* All 13 pages loaded as admin with **no JavaScript errors and no failed requests** (Google Fonts are blocked
  offline in the build sandbox and fall back to system fonts).
* Full flow as editor + reviewer: palette extraction (5 swatches) → Event Translator blocked
  "tracking number 12345" and built a prompt → Generation Studio produced 2 evaluated placeholder candidates
  with real job status → compare slider → reviewer rated in Visual Lab and approved in Approval Center
  (stamp animation) → Tracking Composer showed fallback for a status without approved art.
* Mobile viewport 390 px: no horizontal overflow on dashboard, brand studio, generation studio, journey builder,
  visual lab, asset library, approval center, settings and the public tracking page (an overflow found in the
  Journey Builder was fixed).
* `experiments/run_experiment.py` executed once in placeholder mode (pipeline check only; output deleted).
* Login/register layout (`ui_creative.py`): the submit button ends ≥8 px above the line below it and keeps no
  leftover animation transform (regression for a bug where the Log in button stayed 10 px low and covered
  "No workspace yet?"). Measured gap: 24 px on both pages.
* Product journey + welcome (`ui_journey.py`, 11 checks): journey links from login page, sidebar and user menu; logout lands
  on the journey; "Open dashboard" when logged in; welcome numbers equal `/api/dashboard/summary`; no replay on reload;
  static under reduced motion; Settings link visible on a 775 px-tall window.
* Generation regression (`test_generation.py`): generation **and** evaluation succeed for all ten stages; before the
  fix, Delivery delayed / Delivery exception jobs crashed with "bool is not JSON serializable" (NumPy bool).
* Creative modules (`ui_creative.py`): password strength guide (weak → strong), Asset Library "by stage" view
  shows 10 stage rows, version track dots, fullscreen inspector opens, Settings control room describes
  MySQL connected / generation demo / webhook simulated / carriers not connected, Tracking Composer live
  preview (headline + "art above" layout), "Arrives by 5pm tomorrow" rejected by the server (422), saved
  design appears on the public `/track/<id>` page.
* Prompt Architect (`ui_flow.py`): moving lighting above background, switching mood off and typing a
  background changed the server-built prompt; the options travelled to the Generation Studio job.
* Landing (`ui_landing.py`): hero, Brand DNA demo and storyline at 1440 px and 390 px; no errors, no overflow.
* Settings: brand-settings tab saved a default brand; integration toggle disabled the webhook and the test
  request was correctly refused (409) in the browser.

## Not tested here (requires your setup)
* Real diffusion inference on a GPU (only the contract test with a fake pipeline ran).
* macOS + MySQL 8 specifically (MariaDB was used).
* Screen-reader testing with VoiceOver/NVDA.

## Manual checklist for your demo machine
| Area | Check |
|---|---|
| Navigation | every sidebar link opens; active item highlighted; mobile menu opens/closes; Esc closes dropdowns |
| Responsive | resize to 390 px: no sideways scrolling |
| Forms | submit empty forms → field messages; wrong password → message under password |
| Uploads | drag a PNG onto the logo drop zone → progress bar → logo appears; upload a .txt renamed .png → error toast |
| Loading | skeletons on dashboard/library; spinner + real status in Generation Studio |
| API errors | stop Flask and click a button → "Cannot reach the server" toast |
| Animations | landing truck/route, scanner beam, generative reveal, journey drawing, approval stamp; enable *Reduce motion* in macOS settings → animations stop, content still visible |
| Keyboard | Tab through login, studio and approval pages; focus ring visible; modals trap focus; arrow keys switch tabs |
