"""Record a genuine continuous screen video of real ChartAudit UI operations.

Uses Playwright video recording: the browser is actually driven through
file upload, submission, result selection, PDF evidence, and source-table
navigation. The recorded .webm is a real frame-by-frame screen capture,
not a slideshow of screenshots.
"""
from __future__ import annotations

from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8872"
D = Path(__file__).resolve().parent
PDF = r"E:\zh3g\Desktop\Soochow_University\graduate_third_one\机器视觉\demo\论文\Rudgalvyte-et-al-eLife-103497.pdf"
XLSX = r"E:\zh3g\Desktop\Soochow_University\graduate_third_one\机器视觉\demo\论文\elife-103497-fig2-data1.xlsx"
VIDEO_DIR = D / "recordings"
VIDEO_DIR.mkdir(parents=True, exist_ok=True)


def snap(page, name: str) -> None:
    page.screenshot(path=str(D / f"v4-{name}.png"))
    print("[snap]", name, flush=True)


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            viewport={"width": 1600, "height": 900},
            record_video_dir=str(VIDEO_DIR),
            record_video_size={"width": 1600, "height": 900},
        )
        page = ctx.new_page()

        # 1) Land on the homepage and show the upload area
        page.goto(BASE, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1800)
        snap(page, "01-home")

        # 2) Actually select the paper and source workbook through real file inputs
        files = page.locator('input[type=file]')
        files.nth(0).set_input_files(PDF)
        page.wait_for_timeout(1200)
        snap(page, "02-pdf-selected")
        files.nth(1).set_input_files(XLSX)
        page.wait_for_timeout(1200)
        snap(page, "03-source-selected")

        # 3) Submit a real three-way audit through the UI
        page.get_by_role("button", name="开始三方核验").click(timeout=10000)
        page.wait_for_timeout(2500)
        snap(page, "04-submitted")

        # 4) Wait until clickable finding cards are actually rendered
        cards = page.locator("button.finding-card")
        for i in range(60):
            n = cards.count()
            if n >= 5:
                print("[wait] finding cards ready at", i, "count", n, flush=True)
                break
            page.wait_for_timeout(2000)
        page.wait_for_timeout(1500)
        snap(page, "05-results")
        print("[cards]", cards.count(), flush=True)

        # 5) Click a review finding, then the passing 图2 finding
        if cards.count() > 0:
            cards.nth(0).click(timeout=8000)
            page.wait_for_timeout(1200)
            snap(page, "06-review-finding")
        if cards.count() > 1:
            cards.nth(1).click(timeout=8000)
            page.wait_for_timeout(1200)
            snap(page, "07-pass-finding")

        # 6) Click the PDF evidence chip and the source-cell locator
        try:
            page.locator(".evidence-pane button", has_text="P6 · cmk-1(lf) (T60) 柱").first.click(timeout=8000)
            page.wait_for_timeout(1200)
            snap(page, "08-pdf-evidence")
        except Exception as e:
            print("[warn] pdf chip:", str(e)[:160], flush=True)
        try:
            page.locator(".evidence-pane button", has_text="Figure 2a P4:P109").first.click(timeout=8000)
            page.wait_for_timeout(1200)
            snap(page, "09-source-evidence")
        except Exception as e:
            print("[warn] source chip:", str(e)[:160], flush=True)
        try:
            page.locator(".evidence-pane button", has_text="定位证据区域").first.click(timeout=8000)
            page.wait_for_timeout(1200)
            snap(page, "10-source-located")
        except Exception as e:
            print("[warn] locate region:", str(e)[:160], flush=True)

        # 7) Switch source worksheet tabs and then a review filter
        try:
            page.locator(".evidence-pane button", has_text="Figure 2b").first.click(timeout=8000)
            page.wait_for_timeout(900)
            snap(page, "11-sheet-2b")
        except Exception as e:
            print("[warn] sheet tab:", str(e)[:160], flush=True)
        try:
            page.locator("button.filter-pill", has_text="待复核").first.click(timeout=8000)
            page.wait_for_timeout(1000)
            snap(page, "12-review-filter")
        except Exception as e:
            print("[warn] filter:", str(e)[:160], flush=True)

        page.wait_for_timeout(1500)
        video = page.video
        ctx.close()
        browser.close()
        if video:
            src = Path(video.path())
            dst = D / "chartaudit-real-ui.webm"
            dst.write_bytes(src.read_bytes())
            print("[video]", dst, dst.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
