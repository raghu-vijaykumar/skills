"""Render offline palette comparisons from a small set of approved photos."""
import argparse
import base64
from io import BytesIO
import json
from pathlib import Path

from album import compose, dimensions
from templates import TEMPLATES, PALETTES


def compare(root, pages, pixels, output, credits=None, number=1):
    data = []
    for page in pages:
        choices = {}
        for color in PALETTES:
            pair = []
            for template in TEMPLATES:
                # Use the real compositor to preserve crops and line wrapping.
                pic, _ = compose(root, page, None, pixels, number, template, color)
                buf = BytesIO()
                pic.save(buf, format="JPEG", quality=88)
                pair.append(base64.b64encode(buf.getvalue()).decode("ascii"))
            choices[color] = pair
        preferred = page.get("palette")
        data.append(dict(label=page["label"], choices=choices,
                         palette=preferred if isinstance(preferred, str) and preferred in PALETTES else "rosewood"))
    if not data:
        raise ValueError("Select at least one page")
    payload = json.dumps([data, PALETTES, credits or []]).replace("<", "\\u003c")
    html = Path(__file__).with_name("compare.html").read_text(encoding="utf8")
    with output.open("x", encoding="utf8") as stream:
        stream.write(html.replace("/*DATA*/", payload))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--page", type=int, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    width, height = dimensions(plan.get("page_size"), 100)
    if not 1 <= args.page <= len(plan["pages"]):
        parser.error("Select an existing page starting at 1")
    ratio = min(1, 900 / max(width, height))
    compare(args.root.resolve(), [plan["pages"][args.page-1]],
            (round(width*ratio), round(height*ratio)), args.output, number=args.page)
