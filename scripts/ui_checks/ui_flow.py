"""End-to-end UI flow: extract palette, build prompt, generate, evaluate/rate, approve, check tracking page, mobile overflow."""
from playwright.sync_api import sync_playwright

from _config import BASE, OUT, launch

errors = []


def watch(page, label):
    page.on("pageerror", lambda e: errors.append(f"[{label}] pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"[{label}] console: {m.text}") if m.type == "error" and "TUNNEL" not in m.text else None)
    page.on("response", lambda r: errors.append(f"[{label}] HTTP {r.status}: {r.url}") if r.status >= 400 else None)


def login(ctx, email, password):
    page = ctx.new_page()
    watch(page, email.split("@")[0])
    page.goto(BASE + "/login.html")
    page.fill("#login-email", email)
    page.fill("#login-password", password)
    page.click("button[type=submit]")
    page.wait_for_url("**/dashboard.html", timeout=10000)
    return page


with sync_playwright() as p:
    browser = launch(p)
    editor_ctx = browser.new_context(viewport={"width": 1440, "height": 950})
    page = login(editor_ctx, "editor@northwind-sample.test", "SampleEditor123")

    # Brand Studio: extract palette from logo
    page.goto(BASE + "/pages/brand-studio.html")
    page.wait_for_selector("#extract-btn")
    page.click("#extract-btn")
    page.wait_for_selector("#extracted-swatches .swatch", timeout=10000)
    page.wait_for_timeout(1200)
    page.screenshot(path=f"{OUT}/flow-1-palette.png")
    print("swatches:", page.locator("#extracted-swatches .swatch").count())

    # Event translator
    page.goto(BASE + "/pages/event-translator.html")
    page.click('.event-card[data-code="out_for_delivery"]')
    page.fill("#art-direction", "tracking number 12345")
    page.wait_for_timeout(900)
    print("art error shown:", page.inner_text("#art-error"))
    page.fill("#art-direction", "soft morning light")
    page.wait_for_timeout(900)
    page.click("#build-btn")
    page.wait_for_selector("#architect:not(.hidden) .block")
    # Prompt Architect: move lighting up, switch mood off, edit background
    page.click('.block[data-key="lighting"] [data-move="-1"]')
    page.wait_for_timeout(700)
    page.click('.block[data-key="mood"] .toggle__track')
    page.wait_for_timeout(700)
    page.fill('[data-edit="background"]', "quiet warehouse shelves")
    page.wait_for_timeout(1200)
    order = page.eval_on_selector_all(".block", "els => els.map(e => e.dataset.key)")
    prompt = page.input_value("#prompt-text")
    assert order.index("lighting") < order.index("background"), order
    assert "quiet warehouse shelves" in prompt, prompt
    print("architect order", order)
    page.wait_for_timeout(1500)
    page.screenshot(path=f"{OUT}/flow-2-translator.png", full_page=True)
    page.click("#send-btn")
    page.wait_for_url("**/generation-studio.html*")

    # Generation studio
    page.wait_for_timeout(1500)
    page.click("#generate-btn")
    page.wait_for_selector(".candidate img", timeout=20000)
    page.wait_for_timeout(2500)
    page.screenshot(path=f"{OUT}/flow-3-studio.png", full_page=True)
    print("candidates:", page.locator(".candidate").count(), "| job text:", page.inner_text("#job-card .job-status")[:80])
    page.locator('.candidate [data-action="compare"]').nth(0).click()
    page.locator('.candidate [data-action="compare"]').nth(1).click()
    page.wait_for_timeout(600)
    print("compare visible:", page.is_visible("#compare"))

    # Reviewer: rate in visual lab and approve
    reviewer_ctx = browser.new_context(viewport={"width": 1440, "height": 950})
    rpage = login(reviewer_ctx, "reviewer@northwind-sample.test", "SampleReviewer123")
    rpage.goto(BASE + "/pages/visual-lab.html")
    rpage.wait_for_selector("#detail:not(.hidden)", timeout=10000)
    rpage.click('label[for="brand-4"]')
    rpage.click('label[for="event-5"]')
    rpage.click("#rating-form button[type=submit]")
    rpage.wait_for_timeout(2000)
    rpage.screenshot(path=f"{OUT}/flow-4-lab.png", full_page=True)
    rpage.goto(BASE + "/pages/approval-center.html")
    rpage.wait_for_selector("#approve-btn", timeout=10000)
    rpage.click("#approve-btn")
    rpage.wait_for_timeout(500)
    rpage.screenshot(path=f"{OUT}/flow-5-approve.png")
    rpage.wait_for_timeout(1500)

    # Tracking composer (editor). Shipment TVSAMPLE0006 is order_confirmed; check the out_for_delivery one isn't wrongly shown.
    page.goto(BASE + "/pages/tracking-composer.html")
    page.wait_for_selector("#tracking-page", timeout=10000)
    page.wait_for_timeout(1500)
    page.screenshot(path=f"{OUT}/flow-6-composer.png", full_page=True)
    print("composer status:", page.inner_text("#composer-art-status")[:120])

    # Mobile overflow check on several pages
    mobile = browser.new_context(viewport={"width": 390, "height": 844})
    mpage = login(mobile, "admin@northwind-sample.test", "SampleAdmin123")
    for name in ["dashboard", "brand-studio", "generation-studio", "journey-builder", "visual-lab", "asset-library", "approval-center", "settings"]:
        mpage.goto(f"{BASE}/pages/{name}.html")
        mpage.wait_for_timeout(1500)
        overflow = mpage.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        if overflow > 2:
            print(f"MOBILE OVERFLOW {name}: {overflow}px")
    mpage.goto(f"{BASE}/pages/journey-builder.html")
    mpage.wait_for_timeout(1500)
    mpage.screenshot(path=f"{OUT}/mobile-journey.png")
    mpage.goto(f"{BASE}/track/TVSAMPLE0004")
    mpage.wait_for_timeout(1500)
    print("track overflow:", mpage.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
    mpage.screenshot(path=f"{OUT}/mobile-track.png", full_page=True)
    browser.close()

print("\n".join(errors) or "NO ERRORS")
