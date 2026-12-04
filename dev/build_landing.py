#!/usr/bin/env python3
"""Build landing/index.html, the self contained landing page.

Usage:
  python3 dev/build_landing.py             fill landing/landing.src.html and write landing/index.html
  python3 dev/build_landing.py --capture   first retake the slide pictures from examples/sample-story.html

The page is 1 file with its pictures inside it, so it can be placed on any website. The form
link lives in FORM_URL below. --capture needs playwright, pillow and a Chrome or Chromium
binary (set CHROME to its path, default /usr/bin/google-chrome).
"""
import argparse, base64, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "landing/landing.src.html"
OUT = ROOT / "landing/index.html"
SLIDES = ROOT / "landing/slides"
STORY = ROOT / "examples/sample-story.html"
FORM_URL = "https://tally.so/r/dbxKrA"
# Picture name: slide number in the sample story, counted from 0.
SHOTS = {"count": 1, "clock": 3, "topics": 5, "quotes": 8, "medals": 10, "persona": 11, "systems": 13}
W, H = 360, 640


def capture():
    from playwright.sync_api import sync_playwright
    from PIL import Image
    chrome = os.environ.get("CHROME", "/usr/bin/google-chrome")
    SLIDES.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        pg.goto(STORY.resolve().as_uri()); pg.wait_for_timeout(4200)
        pg.add_style_tag(content=".reel{scroll-snap-type:none!important}")
        for name, i in SHOTS.items():
            pg.evaluate(f"document.getElementById('reel').scrollTo({{left:{i}*{W}}})")
            pg.wait_for_timeout(9000)  # long enough for the pixels to settle and the numbers to finish counting
            png = SLIDES / f"{name}.png"
            pg.screenshot(path=str(png))
            Image.open(png).convert("RGB").save(SLIDES / f"{name}.webp", "WEBP", quality=80, method=6)
            png.unlink()
            print("captured", name)
        b.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capture", action="store_true")
    a = ap.parse_args()
    if a.capture: capture()
    html = SRC.read_text(encoding="utf-8")

    def picture(m):
        f = SLIDES / f"{m.group(1)}.webp"
        if not f.exists(): sys.exit(f"Missing {f}. Run with --capture.")
        return "data:image/webp;base64," + base64.b64encode(f.read_bytes()).decode()
    html = re.sub(r"\{\{slide:([a-z]+)\}\}", picture, html).replace("{{FORM_URL}}", FORM_URL)
    left = re.findall(r"\{\{[^}]*\}\}", html)
    if left: sys.exit(f"Unfilled placeholders: {left}")
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
