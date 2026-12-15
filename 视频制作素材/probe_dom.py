"""Inspect the audit page DOM to find clickable evidence selectors."""
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8872"
AUDIT = "2180217d2bb04d8da55923f2a068d792"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    page.goto(f"{BASE}/#/audit/{AUDIT}", wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(2500)
    print("text count:", page.locator("text=图 2 子图 B").count(), flush=True)
    print("button count all:", page.locator("button").count(), flush=True)
    print("heading count:", page.get_by_role("heading").count(), flush=True)
    # find any element whose text contains the phrase and print tag
    info = page.evaluate("""() => {
      const out = [];
      const all = document.querySelectorAll('*');
      for (const el of all) {
        const t = (el.textContent || '');
        if (t.includes('图 2 子图 B') && el.children.length <= 3) {
          out.push({tag: el.tagName, cls: el.className, txt: t.trim().slice(0,80)});
          if (out.length > 12) break;
        }
      }
      return out;
    }""")
    for i in info:
        print(i, flush=True)
    browser.close()
