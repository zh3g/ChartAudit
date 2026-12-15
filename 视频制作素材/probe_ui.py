"""Probe real ChartAudit UI interactions to verify selectors before recording."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PDF = r"E:\zh3g\Desktop\Soochow_University\graduate_third_one\机器视觉\demo\论文\Rudgalvyte-et-al-eLife-103497.pdf"
XLSX = r"E:\zh3g\Desktop\Soochow_University\graduate_third_one\机器视觉\demo\论文\elife-103497-fig2-data1.xlsx"
BASE = "http://127.0.0.1:8872"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    page.goto(BASE, wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(1500)
    files = page.locator('input[type=file]')
    print("file_inputs:", files.count(), flush=True)
    print("start_buttons:", page.get_by_role("button", name="开始三方核验").count(), flush=True)
    files.nth(0).set_input_files(PDF)
    files.nth(1).set_input_files(XLSX)
    page.wait_for_timeout(800)
    print("after upload, pdf name visible:", "Rudgalvyte" in page.content(), flush=True)
    print("start btn enabled:", page.get_by_role("button", name="开始三方核验").is_enabled(), flush=True)
    # do NOT submit in probe; just verify selectors
    browser.close()
print("probe done", flush=True)
