"""Run after starting the production dashboard, API and isolated sandbox."""

from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import os

shots = Path("docs/screenshots")
shots.mkdir(parents=True, exist_ok=True)
expect.set_options(timeout=30000)
with sync_playwright() as p:
    browser = p.chromium.launch(
        channel=os.getenv("BROWSER_CHANNEL", "chrome"), headless=True
    )
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    page.set_default_timeout(30000)
    page.on("pageerror", lambda e: print("Page error", e))

    def click(label):
        page.get_by_text(label, exact=True).first.click()

    def capture(label):
        page.screenshot(path=str(shots / (label + ".png")), full_page=True)

    page.goto("http://127.0.0.1:3000", wait_until="networkidle")
    capture("overview")
    click("Try the NOT NULL demo →")
    editor = page.locator("#editor")
    editor.fill("ALTER TABLE")
    click("Analyze Migration")
    expect(page.locator("main [role=alert]")).to_be_visible()
    editor.fill("CREATE INDEX sample ON public.orders(amount);")
    click("Analyze Migration")
    expect(page.locator("article")).to_contain_text("PG001")
    click("Generate Safe Rewrite")
    expect(page.locator("main")).to_contain_text("CONCURRENTLY")
    page.locator("select").select_option("03_null")
    click("Read-only database settings")
    click("Connect sandbox")
    expect(page.locator("main")).to_contain_text("Catalog connected")
    click("Generate Safe Rewrite")
    expect(page.locator("main")).to_contain_text("VALIDATE CONSTRAINT")
    expect(page.locator("article").first).to_contain_text("PG003")
    capture("rewrite")
    click("ACCESS EXCLUSIVE ↗")
    expect(page.locator(".matrix td")).to_have_count(64)
    expect(page.locator(".matrix .active td.bad")).to_have_count(8)
    capture("matrix")
    page.locator("aside button").nth(2).click()
    click("Unsafe Migration")
    page.locator(".edge").nth(1).wait_for()
    capture("queue")
    expect(page.locator("main")).to_contain_text("Committed")
    expect(page.locator("main")).to_contain_text("Finished")
    click("Safe Rewrite")
    expect(page.get_by_text("Committed", exact=True)).to_have_count(2)
    capture("comparison")
    click("Reset sandbox")
    expect(page.locator("main")).to_contain_text("Ready for a run")
    browser.close()
    print("Browser journey passed")
