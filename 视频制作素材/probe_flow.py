"""Probe end-to-end real UI flow: upload -> verify -> result -> source evidence."""
from pathlib import Path
from playwright.sync_api import sync_playwright

PDF = r"E:\zh3g\Desktop\Soochow_University\graduate_third_one\机器视觉\demo\论文\Rudgalvyte-et-al-eLife-103497.pdf"
XLSX = r"E:\zh3g\Desktop\Soochow_University\graduate_third_one\机器视觉\demo\论文\elife-103497-fig2-data1.xlsx"
BASE = "http://127.0.0.1:8872"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    page.goto(BASE, wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(1000)
    files = page.locator('input[type=file]')
    files.nth(0).set_input_files(PDF)
    files.nth(1).set_input_files(XLSX)
    page.wait_for_timeout(600)
    btn = page.get_by_role("button", name="开始三方核验")
    print("three-way btn:", btn.count(), btn.is_enabled() if btn.count() else None, flush=True)
    btn.click()
    page.wait_for_timeout(3000)
    print("url after submit:", page.url, flush=True)
    # Wait for audit to reach a review/done state
    for i in range(30):
        txt = page.content()
        if "图 2 子图 B" in txt or "核验通过" in txt:
            print("result visible at", i, flush=True)
            break
        page.wait_for_timeout(2000)
    body = page.content()
    print("has 图2:", "图 2 子图 B" in body, flush=True)
    print("has 待复核:", "待复核" in body, flush=True)
    # Try clicking the result card by text fragment
    try:
        card = page.locator("button", has_text="图 2 子图 B").first
        card.click(timeout=6000)
        print("clicked result card", flush=True)
    except Exception as e:
        print("card click failed:", str(e)[:200], flush=True)
    page.wait_for_timeout(1000)
    # Try source cells
    try:
        cell = page.locator("button", has_text="Figure 2a P4:P109").first
        cell.click(timeout=6000)
        print("clicked source locator", flush=True)
    except Exception as e:
        print("source locator failed:", str(e)[:200], flush=True)
    page.screenshot(path=str(Path(__file__).parent / "probe-flow-result.png"))
    browser.close()
print("flow probe done", flush=True)
