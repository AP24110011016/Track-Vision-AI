# Browser checks (optional)

Headless Chromium walkthroughs used to verify the UI. They need a running, **seeded** app
(`flask --app run seed`) because they log in with the fictional sample accounts.

```bash
pip install playwright        # not in requirements.txt: only needed for these checks
playwright install chromium
flask --app run run           # in another terminal
cd scripts/ui_checks
python ui_smoke.py            # every page: console errors, failed requests, screenshots
python ui_flow.py             # palette → Prompt Architect → generation → rating → approval → tracking
python ui_creative.py         # gallery stage view, inspector, control room, composer, strength meter
python ui_journey.py          # product journey links, logout → journey, welcome scene (numbers = database)
python ui_landing.py          # landing page at 1440 px and 390 px
python ui_settings.py         # brand settings + integration toggle
```

`ui_flow.py` and `ui_creative.py` create jobs, approvals and a saved page design, so run them on demo data
only. `seed` skips when sample data exists, so for a clean database drop and recreate it, then run
`flask --app run db upgrade` and `flask --app run seed` again (see docs/installation.md).

Settings (environment variables): `TRACKVISION_URL` (default `http://127.0.0.1:5000`),
`CHROMIUM_PATH` (use a specific browser), `UI_SHOTS_DIR` (default `scripts/ui_checks/shots/`).
