"""Make the pictures of the quick guide (web/guide).

Run this after a change to the look of the page. Start the tool first, then:
    python server.py --no-browser &
    python tools/make_guide.py http://localhost:8765/
Needs: pip install playwright pillow, and Chrome.
"""
import io
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "guide")
SIZES = {"wide": (960, 560), "tall": (390, 500)}

# scroll the framed part into view, dim the rest and draw the frame
FRAME = """([sel, above, tall]) => {
  document.querySelectorAll('.gring').forEach((e) => e.remove());
  const t = document.querySelector(sel); if (!t) throw new Error('not found: ' + sel);
  scrollTo(0, t.getBoundingClientRect().top + scrollY - above);
  const r = t.getBoundingClientRect(), p = 6, e = document.createElement('div'); e.className = 'gring';
  const l = Math.max(5, r.left - p), rt = Math.min(innerWidth - 5, r.right + p), tp = Math.max(5, r.top - p), bt = Math.min(innerHeight - 5, r.bottom + p);
  e.style.cssText = `position:fixed;z-index:999;border-radius:12px;pointer-events:none;outline:3px solid #FF5F05;box-shadow:0 0 0 200vmax rgba(12,24,48,.42);left:${l}px;top:${tp}px;width:${rt - l}px;height:${bt - tp}px`;
  document.body.append(e); if (document.activeElement) document.activeElement.blur();
}"""


def shoot(pg, size, n, sel, above=70, broad=False):
    if broad and size == "wide":  # for parts that need a wider page
        pg.set_viewport_size({"width": 1200, "height": 700})
        pg.wait_for_timeout(300)
    pg.evaluate(FRAME, [sel, above if size == "wide" else 16, size == "tall"])
    pg.wait_for_timeout(250)
    im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    if im.width > 1536:
        im = im.resize((1536, 896), Image.LANCZOS)
    im.save(os.path.join(OUT, f"{n}-{size}.webp"), quality=82, method=6)
    pg.evaluate("document.querySelectorAll('.gring').forEach((e) => e.remove())")
    pg.set_viewport_size({"width": SIZES[size][0], "height": SIZES[size][1]})


def tab(pg, name):
    pg.locator("#app button").filter(has_text=name).first.click()
    pg.wait_for_timeout(700)


def tag(pg, js):
    """Mark the part to frame, found with a line of JavaScript."""
    pg.evaluate(f"(() => {{ document.querySelectorAll('.gtarget').forEach((e) => e.classList.remove('gtarget')); ({js}).classList.add('gtarget'); }})()")


CARD = "[...document.querySelectorAll('#app .card')].find((c) => c.textContent.startsWith('%s'))"

with sync_playwright() as p:
    os.makedirs(OUT, exist_ok=True)
    b = p.chromium.launch(executable_path=os.environ.get("CHROME"), channel=None if os.environ.get("CHROME") else "chrome", args=["--no-sandbox"])
    for size, (w, h) in SIZES.items():
        c = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1.6 if size == "wide" else 2)
        c.add_init_script("localStorage.setItem('bdt.guide', '1')")
        # work on a copy in the page: nothing is written to the example mix
        c.route("**/api/save", lambda r: r.fulfill(status=200, content_type="application/json", body='{"ok": true, "file": "Example_SMA_12.5_synthetic.json"}'))
        pg = c.new_page()
        pg.goto(URL)
        pg.locator("button").filter(has_text="Example SMA 12.5").first.click()
        pg.wait_for_timeout(2500)
        pg.add_style_tag(content="#topbar,.tabs{position:static!important}.toast{display:none!important}*{caret-color:transparent!important}")
        tab(pg, "Stockpiles")
        tag(pg, "document.querySelector('.stocktable .gridwrap')")
        shoot(pg, size, 1, ".gtarget", 90, broad=True)
        tab(pg, "Criteria")
        tag(pg, CARD % "Volumetric targets")
        shoot(pg, size, 2, ".gtarget", 90, broad=True)
        tab(pg, "Trials")
        pg.locator('#app button:has-text("Test and results")').first.click()
        pg.wait_for_timeout(700)
        tag(pg, "document.querySelector('.testpair')")
        shoot(pg, size, 3, ".gtarget", 260, broad=True)
        pg.locator(".railact summary").click()
        pg.locator(".menulist button").first.click()
        pg.locator(".scard").first.wait_for(timeout=60000)
        pg.wait_for_timeout(1500)
        shoot(pg, size, 4, ".sugg", 90, broad=True)
        pg.locator(".sugg button, .sugg [role=button]").filter(has_text="Recommended").first.click()
        pg.wait_for_timeout(2500)
        tab(pg, "Compare")
        tag(pg, "document.querySelector('#app .gridwrap')")
        shoot(pg, size, 5, ".gtarget", 120, broad=True)
    b.close()
print({f: f"{os.path.getsize(os.path.join(OUT, f)) // 1000} kB" for f in sorted(os.listdir(OUT))})
