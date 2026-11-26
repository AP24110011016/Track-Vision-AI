"""
Product journey access + post-login welcome scene.

1. The landing journey is reachable from the login page, the sidebar and the user menu, and logout lands on it.
2. While logged in, the landing page offers "Open dashboard" instead of "Log in".
3. The sidebar's last link (Settings) is fully visible on a 775px-tall window.
4. The welcome scene plays once after login (with a Skip button), shows the real summary numbers,
   does not replay on reload, and is static (no Skip button) with reduced motion.
"""
from playwright.sync_api import sync_playwright

from _config import BASE, launch

VIEWPORT = {"width": 1190, "height": 775}
errors = []


def login(page):
    page.goto(BASE + "/login.html")
    page.wait_for_timeout(700)
    page.fill("#login-email", "admin@northwind-sample.test")
    page.fill("#login-password", "SampleAdmin123")
    page.click("button[type=submit]")
    page.wait_for_url("**/dashboard.html")


def check(label, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + label + (f"  ({detail})" if detail else ""))
    if not ok:
        errors.append(label)


with sync_playwright() as p:
    browser = launch(p)
    page = browser.new_page(viewport=VIEWPORT)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

    page.goto(BASE + "/login.html")
    check("login page links to the product journey", page.locator("a.journey-link").count() == 1)

    login(page)
    page.wait_for_selector(".welcome")      # rendered once the dashboard data has loaded
    check("welcome scene animates after login (Skip shown)", page.locator(".welcome__skip").count() == 1)
    page.wait_for_timeout(4500)
    summary = page.evaluate("fetch('/api/dashboard/summary').then(r => r.json()).then(d => d.data)")
    shown = page.locator(".welcome-stop__count").all_text_contents()
    expected = [str(summary["total_brands"]), str(summary["shipment_count"]), str(summary["pending_approvals"])]
    check("welcome numbers match the database", shown == expected, f"{shown} vs {expected}")
    check("Skip button removed when finished", page.locator(".welcome__skip").count() == 0)

    page.reload()
    page.wait_for_timeout(1500)
    check("welcome does not replay on reload", page.locator(".welcome__skip").count() == 0)

    settings = page.locator('.nav-link:has-text("Settings")')
    settings.scroll_into_view_if_needed()
    box, footer = settings.bounding_box(), page.locator(".sidebar__footer").bounding_box()
    check("Settings link fully above the sidebar footer", box["y"] + box["height"] <= footer["y"] + 1)

    page.click('.nav-link:has-text("Product journey")')
    page.wait_for_url(BASE + "/")
    page.wait_for_timeout(2500)
    check("landing says 'Open dashboard' while logged in", page.locator(".landing-nav__login").inner_text() == "Open dashboard")
    page.click(".landing-nav__login")
    page.wait_for_url("**/dashboard.html")
    page.wait_for_timeout(1000)

    page.click("#user-menu-btn, .user-chip, [aria-haspopup=menu]")
    page.wait_for_timeout(400)
    check("user menu has Product journey", page.locator('.dropdown__item:has-text("Product journey")').count() == 1)
    page.click("#logout-btn")
    page.wait_for_url(BASE + "/")
    page.wait_for_timeout(1200)
    check("logout lands on the journey with a note", page.locator(".landing-note").count() == 1)
    check("landing says 'Log in' after logout", page.locator(".landing-nav__login").inner_text() == "Log in")

    reduced = browser.new_page(viewport=VIEWPORT, reduced_motion="reduce")
    login(reduced)
    reduced.wait_for_timeout(1500)
    check("reduced motion: welcome is static (no Skip)", reduced.locator(".welcome__skip").count() == 0)
    browser.close()

print("\n".join(errors) or "NO ERRORS")
