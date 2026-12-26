"""Local photo index and page compositor. Originals are opened read-only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
import hashlib
from io import BytesIO
import json
from pathlib import Path

from page_size import dimensions
from templates import INTERIORS, TEMPLATES, colors, decorate, mount
from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps, ImageStat, ImageFilter

# Page regions use thousandths of each axis. Type scales with the shorter edge.
THEMES = {
    "atlas": ("#f6f1e5", "#173d3d", "#a34325", "georgia.ttf"),
    "vow": ("#fff8f5", "#502f39", "#8a4a56", "georgiai.ttf"),
    "nocturne": ("#142032", "#fff7e6", "#efbc78", "arialbd.ttf"),
}
# Each layout reserves a separate copy area, independent of photo brightness.
LAYOUTS = {
    "cover": ([(65, 65, 870, 615)], (65, 724, 870, 215)),
    "vista": ([(0, 0, 1000, 758)], (60, 790, 880, 180)),
    "portrait": ([(410, 0, 590, 1000)], (48, 300, 316, 600)),
    "echo": ([(50, 60, 536, 702), (606, 264, 344, 498)], (50, 800, 900, 170)),
    "keepsake": ([(170, 60, 660, 660)], (170, 758, 660, 202)),
}


def font(name, size):
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.truetype("DejaVuSans.ttf" if name.startswith("arial")
                                  else "DejaVuSerif.ttf", size)


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


# HEIF is optional for existing JPEG workflows. Let libheif apply container rotation.
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pillow_heif = None


def inspect_photo(pair):
    root, path = pair
    item = {"file": path.relative_to(root).as_posix()}
    heif = path.suffix.lower() in {".heic", ".heif"}
    if heif and not pillow_heif:
        return dict(item, error="Install pillow-heif to decode HEIC"), None
    if not heif and path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}:
        return dict(item, status="unsupported"), None
    try:
        item["sha256"] = digest(path)
        # Embedded thumbnails keep large phone libraries practical. Always render from the original.
        container = pillow_heif.open_heif(path) if heif else None
        if container and container.info.get("thumbnails"):
            pic = container[container.primary_index].get_thumbnail(0).to_pillow().convert("RGB")
            item["size"] = container.size
            if (pic.width > pic.height) != (container.size[0] > container.size[1]):
                # A rotated thumbnail can mislead the crop review. Decode the original instead.
                pic = container.to_pillow().convert("RGB")
            item["preview"] = "embedded"
            with Image.open(path) as src:
                exif = src.getexif()
        else:
            with Image.open(path) as src:
                exif = src.getexif()
                pic = ImageOps.exif_transpose(src).convert("RGB")
                item["size"] = pic.size
        item["taken"] = exif.get_ifd(34665).get(36867) or exif.get(306)
        pic.thumbnail((300, 218))
        gray = pic.convert("L")
        # Horizontal gradients identify similar compositions for review, never automatic deletion.
        tiny = gray.resize((9, 8), Image.Resampling.LANCZOS)
        bits = sum((tiny.getpixel((x,y)) > tiny.getpixel((x+1,y))) << (y*8+x)
                   for y in range(8) for x in range(8))
        item["dhash"] = f"{bits:016x}"
        if min(gray.size) > 4:
            edge = gray.filter(ImageFilter.FIND_EDGES)
            item["edge"] = round(ImageStat.Stat(edge.crop((2,2,edge.width-2,edge.height-2))).mean[0], 2)
        return item, pic
    except (OSError, ValueError, RuntimeError, IndexError, Image.DecompressionBombError) as error:
        return dict(item, error=str(error)), None


def inventory(root, pattern):
    paths = ((root, p) for p in sorted(root.glob(pattern)) if p.is_file() and p.resolve().is_relative_to(root))
    # Bound decoded images in flight and preserve IDs in file order.
    with ThreadPoolExecutor(max_workers=4) as workers:
        while batch := list(islice(paths, 32)):
            yield from workers.map(inspect_photo, batch)


def scan(root, out, pattern="**/*"):
    records, seen, sheets = [], {}, 0
    hashes = []
    for item, pic in inventory(root, pattern):
        records.append(item)
        if pic is None:
            continue
        key = item["sha256"]
        if key in seen:
            item["duplicate_of"] = seen[key]
            continue
        value = int(item["dhash"], 16)
        matches = [(value ^ old).bit_count() for old in hashes]
        if matches and min(matches) <= 7:
            item["similar_to"] = matches.index(min(matches)) + 1
        hashes.append(value)
        i = len(seen)
        seen[key] = item["id"] = i + 1
        if i % 16 == 0:
            sheet = Image.new("RGB", (1280, 1040), "#f6f1e5")
            sheets += 1
        x, y = i % 4 * 320, i % 16 // 4 * 260
        sheet.paste(pic, (x + (320-pic.width)//2, y + (222-pic.height)//2))
        ImageDraw.Draw(sheet).text((x+10, y+224), f"{i+1:03}    {item['size'][0]} x {item['size'][1]}",
                                   font=font("arial.ttf", 18), fill="#173d3d")
        if i % 16 == 15:
            sheet.save(out / f"sheet-{sheets:03}.jpg", quality=92)
    if len(seen) % 16:
        sheet.save(out / f"sheet-{sheets:03}.jpg", quality=92)
    save_json(out / "index.json", records)
    print(f"{len(seen)} unique images, {len(records)-len(seen)} duplicates or skipped files")


def compose(root, page, theme, dimensions_px, number, template=None, palette=None):
    if template is None:
        if palette is not None:
            raise ValueError("Select a template when using a palette")
        paper, ink, accent, face = THEMES[theme]
        slots, copy = LAYOUTS[page["layout"]]
    else:
        if template not in TEMPLATES or theme is not None:
            raise ValueError("Use heirloom or editorial with palette and omit theme")
        paper, ink, accent = colors(palette)
        face = "georgia.ttf" if template == "heirloom" else "arialbd.ttf"
        if page["layout"] in INTERIORS:
            face = "georgiai.ttf" if template == "heirloom" else "georgia.ttf"
        slots, copy = TEMPLATES[template][page["layout"]]
    if len(page["photos"]) != len(slots):
        raise ValueError(f"Page {number} needs {len(slots)} photos")
    canvas = Image.new("RGB", dimensions_px, paper)
    sx = lambda n: round(n * canvas.width / 1000)
    sy = lambda n: round(n * canvas.height / 1000)
    scale = lambda n: round(n * min(dimensions_px) / 1000)
    evidence = []
    for photo, (x, y, w, h) in zip(page["photos"], slots):
        path = (root / photo["file"]).resolve()
        if not path.is_relative_to(root) or digest(path) != photo["sha256"]:
            raise ValueError(f"Check source on page {number}")
        focus = photo.get("focus", [0.5, 0.5])
        if len(focus) != 2 or not all(0 <= v <= 1 for v in focus):
            raise ValueError("Invalid focus")
        with Image.open(path) as src:
            pic = ImageOps.exif_transpose(src).convert("RGB")
            # Retain the appearance of wide-gamut phone photos on sRGB pages.
            profile = src.info.get("icc_profile")
            if profile and src.mode in ("RGB", "RGBA"):
                pic = ImageCms.profileToProfile(pic, BytesIO(profile), ImageCms.createProfile("sRGB"))
            pixels = (sx(x+w)-sx(x), sy(y+h)-sy(y))
            factor = max(pixels[0]/pic.width, pixels[1]/pic.height)
            evidence.append({"file": photo["file"], "enlarged": factor > 1,
                             "retained_area": round(pixels[0]*pixels[1]/(factor**2*pic.width*pic.height), 3)})
            frame = ImageOps.fit(pic, pixels, Image.Resampling.LANCZOS, centering=focus)
            mount(canvas, frame, (sx(x), sy(y)), template, page["layout"], accent, scale)
    draw = ImageDraw.Draw(canvas)
    x, y, w, h = sx(copy[0]), sy(copy[1]), sx(copy[2]), sy(copy[3])
    label = f"{number:02}    /    " + page["label"].upper()
    small = font("arialbd.ttf", scale(17 if template else 14))
    if draw.textlength(label, small) > w:
        raise ValueError(f"Shorten label on page {number}")
    decorate(canvas, template, (x, y, w, h), label, accent, small, scale, page["layout"])
    # Fit the actual glyph bounds. Reject overflow instead of clipping a quote.
    words = page["text"].split()
    cover_size = {"editorial": 91, "heirloom": 73, None: 65}[template]
    start_size = 37 if page["layout"] in INTERIORS else 44
    for size in range(cover_size if page["layout"] == "cover" else start_size, 25, -1):
        style = font(face, scale(size))
        lines = []
        for word in words:
            if lines and draw.textlength(lines[-1]+" "+word, style) <= w:
                lines[-1] += " " + word
            else:
                lines.append(word)
        text = "\n".join(lines)
        align = "center" if template == "heirloom" else "left"
        left, top, right, bottom = draw.multiline_textbbox((0, 0), text, font=style, spacing=scale(6), align=align)
        if words and right-left <= w and bottom-top <= h-scale(54):
            offset = (w-right+left)//2 if align == "center" else 0
            draw.multiline_text((x-left+offset, y+scale(54)-top), text, font=style, fill=ink,
                                spacing=scale(6), align=align)
            return canvas, evidence
    raise ValueError(f"Rewrite text on page {number}")


def check_unique(pages):
    """Reject exact repeats and require review for visually close pairs."""
    seen = {}
    for page in pages:
        for photo in page["photos"]:
            key = photo["sha256"]
            if key in seen:
                raise ValueError(f"Repeated photo: {photo['file']}")
            value = int(photo["dhash"], 16)
            for other in seen.values():
                if (value ^ int(other["dhash"], 16)).bit_count() <= 7:
                    raise ValueError(f"Similar photos: {other['file']} and {photo['file']}")
            seen[key] = photo


def render(root, out, plan, proof):
    dpi = 100 if proof else 300
    pixels = dimensions(plan.get("page_size"), dpi)
    if not plan["pages"]:
        raise ValueError("Empty album")
    if plan.get("unique_photos"):
        check_unique(plan["pages"])
    report = []
    for number, page in enumerate(plan["pages"], 1):
        canvas, evidence = compose(root, page, plan.get("theme"), pixels, number,
                                   plan.get("template"), plan.get("palette"))
        name = out / f"page-{number:03}.jpg"
        canvas.save(name, quality=96, subsampling=0, dpi=(dpi, dpi))
        # Append one page at a time to bound memory for long trips.
        canvas.save(out / "album.pdf", append=number > 1, resolution=dpi,
                    quality=96, subsampling=0)
        report.append({"page": number, "sha256": digest(name), "photos": evidence})
    save_json(out / "review.json", {"proof": proof, "page_size": plan["page_size"], "pixels": pixels,
                                    "template": plan.get("template"), "palette": plan.get("palette"),
                                    "dpi": dpi, "pages": report, "pdf": digest(out / "album.pdf")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["scan", "proof", "render"])
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--glob", default="**/*", help="Scan only matching relative paths")
    args = parser.parse_args()
    root, out = args.root.resolve(), args.out.resolve()
    if not root.is_dir() or out.is_relative_to(root):
        parser.error("Use an existing photo folder and a new output folder outside it")
    if args.action != "scan" and not args.plan:
        parser.error("Supply --plan")
    if args.action != "scan":
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        try:
            dimensions(plan.get("page_size"), 300)
        except ValueError as error:
            parser.error(str(error))
    out.mkdir(parents=True)
    if args.action == "scan":
        scan(root, out, args.glob)
    else:
        render(root, out, plan, args.action == "proof")
