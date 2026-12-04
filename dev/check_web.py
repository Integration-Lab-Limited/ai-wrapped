#!/usr/bin/env python3
"""Check the web page (index.html) in a headless browser.

Usage: python3 dev/check_web.py [--out /tmp/web-check]

Serves the repository on a local port, chooses every file in dev/fixtures on the page, and
checks that the counts on the page match the Python analyser run at the same moment, that the
page makes no request to any other host apart from the typefaces, and that the story opens
without errors. Writes screenshots of the page and of each slide so they can be looked at.

Needs: pip install playwright pillow, and a Chrome or Chromium binary
(set CHROME to its path, default /usr/bin/google-chrome).
"""
import argparse, functools, http.server, json, os, subprocess, sys, tempfile, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANALYSER = ROOT / "plugins/ai-wrapped/skills/ai-wrapped/scripts/analyse_exports.py"
FONTS = ("fonts.googleapis.com", "fonts.gstatic.com")
TZ = "Pacific/Auckland"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/web-check")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    from PIL import Image

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args): pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    fixtures = sorted(str(p) for p in (ROOT / "dev/fixtures").iterdir())
    chrome = os.environ.get("CHROME", "/usr/bin/google-chrome")
    problems = []

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        cx = b.new_context(viewport={"width": 390, "height": 760}, timezone_id=TZ, locale="en-NZ")
        pg = cx.new_page()
        errs, outside = [], []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: outside.append(r.url) if r.url.startswith("http") and not r.url.startswith(base)
              and not any(f in r.url for f in FONTS) else None)
        pg.goto(base); pg.wait_for_timeout(800)
        pg.screenshot(path=str(out / "page-start.png"), full_page=True)
        pg.set_input_files("#files", fixtures)
        pg.wait_for_selector("#result:not([hidden])", timeout=20000)
        with tempfile.TemporaryDirectory() as work:
            subprocess.run([sys.executable, str(ANALYSER), *fixtures, "--tz", TZ, "--out", work], check=True, capture_output=True)
            want = json.load(open(Path(work) / "wrapped.draft.json", encoding="utf-8"))
        got = pg.evaluate("[...document.querySelectorAll('#rows tr')].map(r => [...r.children].map(c => c.textContent))")
        expect = [[t["name"], f"{t['conversations']:,}", f"{t['messages']:,}"] for t in want["by_tool"]]
        if got != expect: problems.append(f"counts differ: page {got}, analyser {expect}")
        totals = [pg.inner_text("#totalC"), pg.inner_text("#totalM")]
        if totals != [f"{want['volume']['conversations']:,}", f"{want['volume']['messages']:,}"]: problems.append(f"totals differ: {totals}")
        pg.screenshot(path=str(out / "page-counted.png"), full_page=True)

        pg.click("#open"); pg.wait_for_timeout(4500)
        frame = pg.frame_locator("#frame")
        n = frame.locator(".slide").count()
        if n < 5: problems.append(f"story has only {n} slides")
        shots = []
        for i in range(n):
            if i:
                frame.locator("#next").click(); pg.wait_for_timeout(5200)
            f = out / f"slide-{i:02d}.png"; pg.screenshot(path=str(f)); shots.append(f)
        ims = [Image.open(f).convert("RGB") for f in shots]
        if ims:
            w, h = ims[0].size
            sheet = Image.new("RGB", (w * len(ims), h), "white")
            for i, im in enumerate(ims): sheet.paste(im, (i * w, 0))
            s = min(1.0, 2400 / sheet.width)
            sheet.resize((int(sheet.width * s), int(sheet.height * s))).save(out / "sheet-story.png")
        # The share button inside the story: headless Chrome has no share sheet, so it falls through to a download.
        png = "not tested"
        try:
            with pg.expect_download(timeout=12000) as dl: frame.locator("#save").click()
            f = out / "shared-slide.png"; dl.value.save_as(str(f)); png = "%dx%d" % Image.open(f).size
        except Exception as e:
            png = "FAILED: " + str(e).splitlines()[0]
        if png != "1080x1920": problems.append(f"shared slide PNG: {png}")
        pg.click("#back")
        with pg.expect_download(timeout=12000) as dl: pg.click("#download")
        saved = out / "downloaded-story.html"; dl.value.save_as(str(saved))
        if "__WRAPPED_DATA__" in saved.read_text(encoding="utf-8"): problems.append("downloaded story still holds the placeholder")
        if errs: problems.append(f"page errors: {errs}")
        if outside: problems.append(f"requests to other hosts: {sorted(set(outside))}")
        print(f"tools={got}, total={totals}, slides={n}, shared PNG={png}, errors={errs or 'none'}, other hosts={sorted(set(outside)) or 'none'}")
        b.close()
    server.shutdown()
    for line in problems: print("PROBLEM:", line)
    print("Screenshots in", out)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
