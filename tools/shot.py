"""Dev helper: screenshot local HTML files / URLs at 1280px (uses Playwright, not needed to run the demo)."""
import sys
from playwright.sync_api import sync_playwright
url, out = sys.argv[1], sys.argv[2]
h = int(sys.argv[3]) if len(sys.argv) > 3 else 720
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": h})
    pg.goto(url); pg.wait_for_timeout(800)
    pg.screenshot(path=out, full_page=len(sys.argv) > 4)
    b.close()
