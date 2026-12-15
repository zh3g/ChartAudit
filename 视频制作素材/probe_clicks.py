"""Verify precise selectors cause real visible state changes on audit page."""
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8872"
AUDIT = "2180217d2bb04d8da55923f2a068d792"
D = Path(__file__).parent

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    page.goto(f"{BASE}/#/audit/{AUDIT}", wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(2000)
    cards = page.locator("button.finding-card")
    print("finding cards:", cards.count(), flush=True)
    page.screenshot(path=str(D / "probe-click-0.png"))
    # click first card (图1 review)
    cards.nth(0).click(timeout=8000)
    page.wait_for_timeout(700)
    page.screenshot(path=str(D / "probe-click-1.png"))
    # click 图2 pass card
    cards.nth(1).click(timeout=8000)
    page.wait_for_timeout(700)
    page.screenshot(path=str(D / "probe-click-2.png"))
    # inspect evidence chip buttons
    chips = page.locator("button.ev-chip, .ev-chip button, .source-ev button, .evidence-chips button")
    print("chip candidates:", chips.count(), flush=True)
    # list all buttons with short text in evidence pane
    labels = page.evaluate("""() => Array.from(document.querySelectorAll('.evidence-pane button')).map(b => (b.textContent||'').trim().slice(0,40))""")
    for i,l in enumerate(labels[:30]):
        print("evbtn", i, repr(l), flush=True)
    browser.close()
print("click probe done", flush=True)
