#!/usr/bin/env python3
"""Build the AI Wrapped HTML story from a wrapped.json data file.

Usage:
  python3 build_story.py wrapped.json --out ai-wrapped.html
"""
import argparse
import json
import os
import sys

PLACEHOLDER = "__WRAPPED_DATA__"
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
TEMPLATE = os.path.join(ASSETS, "story-template.html")
CTA = os.path.join(ASSETS, "cta.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("data", help="path to wrapped.json")
    parser.add_argument("--out", default="ai-wrapped.html", help="output HTML file")
    parser.add_argument("--template", default=TEMPLATE, help="story template to fill")
    args = parser.parse_args()

    with open(args.data, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or "meta" not in data:
        sys.exit("wrapped.json must be an object with a 'meta' section.")
    if not data.get("volume") and not data.get("topics"):
        sys.exit("wrapped.json needs at least a 'volume' or 'topics' section.")

    # The closing invitation from the publisher. Edit assets/cta.json to change it.
    if "cta" not in data and os.path.exists(CTA):
        with open(CTA, encoding="utf-8") as fh:
            data["cta"] = json.load(fh)

    with open(args.template, encoding="utf-8") as fh:
        template = fh.read()
    if PLACEHOLDER not in template:
        sys.exit("Template is missing the data placeholder.")

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(template.replace(PLACEHOLDER, payload))
    print(f"Wrote {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()
