"""Landing page: hero, Brand DNA demo and storyline at desktop and mobile size; checks for errors and overflow."""
from playwright.sync_api import sync_playwright

from _config import BASE, OUT, launch
B = BASE; errs=[]
with sync_playwright() as p:
    b=launch(p)
    for w,h,name in [(1440,900,"desk"),(390,844,"mob")]:
        pg=b.new_page(viewport={"width":w,"height":h})
        pg.on("pageerror",lambda e: errs.append(f"{name}: {e}"))
        pg.on("console",lambda m: errs.append(f"{name}: {m.text}") if m.type=="error" and "TUNNEL" not in m.text else None)
        pg.goto(B+"/"); pg.wait_for_timeout(4500)
        pg.screenshot(path=f"{OUT}/landing-{name}-hero.png")
        if name=="desk":
            pg.click('[data-brand="harbor"]'); pg.wait_for_timeout(1300)
            pg.locator("#brand-dna").scroll_into_view_if_needed(); pg.wait_for_timeout(600)
            pg.screenshot(path=f"{OUT}/landing-dna.png")
            pg.evaluate("document.querySelector('#journey').scrollIntoView()"); pg.mouse.wheel(0,1400); pg.wait_for_timeout(1500)
            pg.screenshot(path=f"{OUT}/landing-journey.png")
            pg.click('[data-palette="saffron"]'); pg.locator("#consistency").scroll_into_view_if_needed(); pg.wait_for_timeout(900)
            pg.screenshot(path=f"{OUT}/landing-consistency.png")
        print(name,"overflow:",pg.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
        pg.screenshot(path=f"{OUT}/landing-{name}-full.png", full_page=True)
    b.close()
print(errs or "NO ERRORS")
