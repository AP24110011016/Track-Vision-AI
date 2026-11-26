"""Headless browser walkthrough of every page; collects console errors and screenshots."""
from playwright.sync_api import sync_playwright

from _config import BASE, OUT, launch

PAGES = ["dashboard", "brand-studio", "event-translator", "generation-studio", "journey-builder", "visual-lab",
         "asset-library", "approval-center", "tracking-composer", "settings"]

errors = []


def watch(page, label):
    page.on("console", lambda m: errors.append(f"[{label}] console.{m.type}: {m.text} {m.location.get('url','')}") if m.type in ("error",) and "fonts.g" not in str(m.location.get("url", "")) and "TUNNEL" not in m.text else None)
    page.on("requestfailed", lambda r: errors.append(f"[{label}] requestfailed: {r.url}") if "fonts.g" not in r.url else None)
    page.on("response", lambda r: errors.append(f"[{label}] HTTP {r.status}: {r.url}") if r.status >= 400 else None)
    page.on("pageerror", lambda e: errors.append(f"[{label}] pageerror: {e}"))


with sync_playwright() as p:
    browser = launch(p)
    ctx = browser.new_context(viewport={"width": 1440, "height": 950})
    page = ctx.new_page()
    watch(page, "landing")
    page.goto(BASE + "/")
    page.wait_for_timeout(2500)
    page.screenshot(path=f"{OUT}/00-landing.png")

    page.goto(BASE + "/login.html")
    page.fill("#login-email", "admin@northwind-sample.test")
    page.fill("#login-password", "SampleAdmin123")
    page.click("button[type=submit]")
    page.wait_for_url("**/pages/dashboard.html", timeout=10000)
    for name in PAGES:
        page.goto(f"{BASE}/pages/{name}.html")
        page.wait_for_timeout(2200)
        page.screenshot(path=f"{OUT}/{name}.png", full_page=True)
    page.goto(BASE + "/track/TVSAMPLE0002")
    page.wait_for_timeout(2000)
    page.screenshot(path=f"{OUT}/track-public.png", full_page=True)
    browser.close()

print("\n".join(errors) or "NO CONSOLE ERRORS")
