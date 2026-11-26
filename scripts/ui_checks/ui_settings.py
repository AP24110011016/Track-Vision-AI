"""Settings: default brand, integration toggle, and that the disabled simulated webhook is refused."""
from playwright.sync_api import sync_playwright

from _config import BASE, OUT, launch
B = BASE; errs=[]
with sync_playwright() as p:
    b=launch(p)
    pg=b.new_page(viewport={"width":1440,"height":950})
    pg.on("pageerror",lambda e: errs.append(str(e)))
    pg.on("response",lambda r: errs.append(f"{r.status} {r.url}") if r.status>=400 else None)
    pg.goto(B+"/login.html"); pg.fill("#login-email","admin@northwind-sample.test"); pg.fill("#login-password","SampleAdmin123")
    pg.click("button[type=submit]"); pg.wait_for_url("**/dashboard.html")
    pg.goto(B+"/pages/settings.html"); pg.wait_for_timeout(1200)
    pg.click("#t-brands"); pg.select_option("#default-brand", index=2); pg.click("#brand-settings-form button[type=submit]"); pg.wait_for_timeout(1200)
    pg.screenshot(path=f"{OUT}/settings-brands.png")
    pg.click("#t-integrations"); pg.wait_for_selector("[data-integration]"); pg.click("[data-integration] + .toggle__track"); pg.wait_for_timeout(1000)
    pg.fill("#wh-tracking","TVSAMPLE0006"); pg.click("#webhook-form button[type=submit]"); pg.wait_for_timeout(1000)
    print("webhook result:", pg.inner_text("#webhook-result"))
    pg.screenshot(path=f"{OUT}/settings-integrations.png")
    b.close()
print(errs or "NO ERRORS (apart from expected 409 above if any)")
