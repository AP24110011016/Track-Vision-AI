"""Checks the creative-module features: gallery stage view, comparison, viewer, control room, composer save, strength meter."""
from playwright.sync_api import sync_playwright

from _config import BASE, OUT, launch
errors = []
def watch(page):
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"console: {m.text}") if m.type == "error" and "fonts.g" not in m.location.get("url", "") else None)
with sync_playwright() as p:
    b = launch(p)
    pg = b.new_context(viewport={"width": 1440, "height": 950}).new_page(); watch(pg)
    # Layout regression: the Log in button once stayed 10px low after its entrance animation and covered
    # the "No workspace yet?" line. The button must end above that line, and keep no leftover transform.
    for path, below in (("/login.html", "No workspace yet?"), ("/register.html", "Already registered?")):
        pg.goto(BASE + path); pg.wait_for_timeout(1500)
        btn = pg.locator("form button[type=submit]").bounding_box()
        line = pg.locator(f".auth-panel > p:has-text('{below}')").bounding_box()
        stuck = pg.evaluate("getComputedStyle(document.querySelector('form button[type=submit]')).transform")
        assert btn["y"] + btn["height"] + 8 <= line["y"], (path, btn, line)
        assert stuck in ("none", "matrix(1, 0, 0, 1, 0, 0)"), (path, stuck)
        print(f"{path}: gap below button {line['y'] - btn['y'] - btn['height']:.0f}px, transform {stuck}")
    pg.goto(BASE + "/register.html"); pg.fill("#reg-password", "abc"); pg.wait_for_timeout(200)
    print("strength weak:", pg.get_attribute("#strength", "data-level"))
    pg.fill("#reg-password", "Abcdefgh1234!"); pg.wait_for_timeout(200)
    print("strength strong:", pg.get_attribute("#strength", "data-level"))
    pg.goto(BASE + "/login.html"); pg.fill("#login-email", "admin@northwind-sample.test"); pg.fill("#login-password", "SampleAdmin123")
    pg.click("button[type=submit]"); pg.wait_for_url("**/dashboard.html")
    pg.goto(BASE + "/pages/asset-library.html"); pg.wait_for_timeout(1500)
    pg.click('[data-view="stages"]'); pg.wait_for_timeout(1500)
    print("stage rows:", pg.locator(".stage-row").count())
    pg.screenshot(path=f"{OUT}/c-library-stages.png", full_page=True)
    pg.locator(".asset-tile").first.click(); pg.wait_for_timeout(1200)
    print("version dots:", pg.locator(".version-dot").count())
    pg.click("#asset-fullscreen"); pg.wait_for_timeout(800)
    print("viewer open:", pg.locator(".viewer").count() > 0)
    pg.screenshot(path=f"{OUT}/c-viewer.png")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
    pg.goto(BASE + "/pages/settings.html"); pg.wait_for_timeout(1000)
    pg.click("#t-generation"); pg.wait_for_timeout(2500)
    print("control desc:", pg.text_content("#control-desc"))
    pg.locator(".control-room").screenshot(path=f"{OUT}/c-control.png")
    pg.goto(BASE + "/pages/tracking-composer.html"); pg.wait_for_timeout(2000)
    pg.fill("#d-headline", "Your parcel story"); pg.click('label:has-text("Art above status")'); pg.wait_for_timeout(600)
    print("preview headline:", pg.text_content(".tp-headline"), "| top layout:", pg.locator(".tp-hero--top").count())
    pg.fill("#d-support", "Arrives by 5pm tomorrow"); pg.click("#design-save"); pg.wait_for_timeout(1000)
    print("fact rejected:", pg.text_content("#design-form .field--invalid .field-error") if pg.locator("#design-form .field--invalid").count() else "NO")
    pg.fill("#d-support", "Questions? Reply to your order email."); pg.click("#design-save"); pg.wait_for_timeout(2000)
    tid = pg.input_value("#composer-shipment")
    pg.goto(f"{BASE}/track/{tid}"); pg.wait_for_timeout(1800)
    print("public headline:", pg.text_content(".tp-headline"), "| support:", pg.text_content(".tp-support"))
    pg.screenshot(path=f"{OUT}/c-public.png", full_page=True)
    b.close()
print("\n".join(errors) or "NO ERRORS")
