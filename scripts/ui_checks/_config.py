"""Shared settings for the browser checks (Playwright + Chromium)."""
import os
from pathlib import Path

BASE = os.environ.get("TRACKVISION_URL", "http://127.0.0.1:5000")
OUT = Path(os.environ.get("UI_SHOTS_DIR", Path(__file__).parent / "shots"))
OUT.mkdir(parents=True, exist_ok=True)
OUT = str(OUT)


def launch(playwright):
    """Use CHROMIUM_PATH if set, otherwise the browser installed by `playwright install chromium`."""
    path = os.environ.get("CHROMIUM_PATH")
    return playwright.chromium.launch(executable_path=path) if path else playwright.chromium.launch()
