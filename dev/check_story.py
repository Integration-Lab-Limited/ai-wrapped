#!/usr/bin/env python3
"""Check a built AI Wrapped story in a headless browser.

Usage: python3 dev/check_story.py examples/sample-story.html [--out /tmp/story-check]

Reports, at 3 screen sizes: page errors, slides whose content overflows once
settled, and whether the share button produces a PNG. Writes one contact sheet
per size so the slides can be looked at.

Needs: pip install playwright pillow, and a Chrome or Chromium binary
(set CHROME to its path, default /usr/bin/google-chrome).
"""
import argparse, os, sys
from pathlib import Path

SIZES = [(390, 760), (360, 560), (1280, 800)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--out", default="/tmp/story-check")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    from PIL import Image

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    url = Path(a.story).resolve().as_uri()
    chrome = os.environ.get("CHROME", "/usr/bin/google-chrome")
    failed = False
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        for w, h in SIZES:
            pg = b.new_page(viewport={"width": w, "height": h})
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(url); pg.wait_for_timeout(4200)
            n = pg.evaluate("document.querySelectorAll('.slide').length")
            pg.add_style_tag(content=".reel{scroll-snap-type:none!important}")
            step = pg.evaluate("document.querySelector('.slide').getBoundingClientRect().width")
            shots, over = [], []
            for i in range(n):
                if i:
                    pg.evaluate(f"document.getElementById('reel').scrollTo({{left:{i}*{step}}})")
                    pg.wait_for_timeout(5200)
                f = out / f"{w}x{h}-{i:02d}.png"; pg.screenshot(path=str(f)); shots.append(f)
                d = pg.evaluate(f"(()=>{{const b=document.querySelectorAll('.slide')[{i}].querySelector('.body');return b.scrollHeight-b.clientHeight}})()")
                if d > 1: over.append((i, d))
            png = "not tested"
            try:
                # Headless Chrome has no share sheet, so the button falls through to a download.
                with pg.expect_download(timeout=12000) as dl:
                    pg.click("#save")
                f = out / f"{w}x{h}-saved.png"; dl.value.save_as(str(f))
                png = "%dx%d" % Image.open(f).size
            except Exception as e:
                png = "FAILED: " + str(e).splitlines()[0]
            ims = [Image.open(f).convert("RGB") for f in shots]
            cols = 8; rows = (len(ims) + cols - 1) // cols
            sheet = Image.new("RGB", (w * cols, h * rows), "white")
            for i, im in enumerate(ims): sheet.paste(im, ((i % cols) * w, (i // cols) * h))
            s = min(1.0, 2400 / sheet.width)
            sheet.resize((int(sheet.width * s), int(sheet.height * s))).save(out / f"sheet-{w}x{h}.png")
            print(f"{w}x{h}: {n} slides, errors={errs or 'none'}, overflow={over or 'none'}, saved PNG={png}")
            if errs or over or png.startswith("FAILED"): failed = True
            pg.close()
        b.close()
    print("Contact sheets in", out)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
