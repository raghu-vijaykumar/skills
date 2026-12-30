"""Build and verify the single, illustrated review copy of an authored story."""
import hashlib
from functools import lru_cache
from html import escape
import io
import json
import math
from pathlib import Path
import runpy
import unicodedata

TEMP = runpy.run_path(str(Path(__file__).resolve().parents[3] / "shared/task_temp.py"))
SEQUENCE = runpy.run_path(str(Path(__file__).with_name("storyboard_sequence.py")))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def required(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing storyboard {field}")
    return value.strip()


def lines(scene):
    """Never silently turn a missing script into a silent shot."""
    rows = scene.get("narration")
    if isinstance(rows, str):
        rows = [{"speaker": "Narrator", "text": rows}]
    if not rows and scene.get("silent_reason"):
        rows = [{"cue": "Silent · " + required(scene["silent_reason"], "silence reason")}]
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{scene['id']} needs narration or an explicit silent_reason")
    spoken = False
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Use speaker/text or cue for each storyboard line")
        if "cue" in row and not ({"speaker", "text"} & row.keys()):
            yield "", required(row["cue"], "direction")
        else:
            spoken = True
            yield required(row.get("speaker"), "speaker"), required(row.get("text"), "text")
    if spoken == bool(scene.get("silent_reason")):
        raise ValueError("Declare silent_reason only for intentionally unvoiced scenes")


def inputs(source):
    raw = source.read_bytes()
    plan = json.loads(raw.decode("utf-8-sig"))
    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Storyboard needs scenes")
    images, hashes = {}, {}
    # A single storyboard sheet can supply several different camera angles.
    read = lru_cache(maxsize=None)(Path.read_bytes)
    for scene in scenes:
        key = required(scene.get("id"), "scene id")
        duration = scene.get("duration_seconds")
        if key in hashes or type(duration) not in (float, int) or not math.isfinite(duration) or duration <= 0:
            raise ValueError(f"Duplicate id or invalid duration for {key}")
        SEQUENCE["sequence"](scene, len(list(lines(scene))))
        refs = []
        for i, shot in enumerate(scene.get("shots", [{}])):
            ref = shot.get("image", scene.get("image"))
            image = (source.parent / required(ref, f"image for {key}")).resolve()
            if not image.is_relative_to(source.parent.resolve()):
                raise ValueError("Keep storyboard references inside the draft")
            data = read(image)
            images[key, i] = data
            refs.append(digest(data))
        hashes[key] = refs if "shots" in scene else refs[0]
    return plan, images, {"input": digest(raw), "images": hashes}


def stamp(source, pdf):
    # The workflow can replay evidence without importing any rendering libraries.
    _, _, hashes = inputs(source)
    hashes["pdf"] = digest(pdf.read_bytes())
    if json.loads(pdf.with_suffix(".review.json").read_text("utf-8")) != hashes:
        raise ValueError("Stale storyboard. Rebuild the same PDF and review it again.")
    return hashes


def proxy(data, bound=768):
    from PIL import Image, ImageOps
    # Encode only a draft-size copy. Do not change source pixels on disk.
    with Image.open(io.BytesIO(data)) as original:
        image = ImageOps.exif_transpose(original)
        image.thumbnail((bound, bound))
        canvas = Image.new("RGB", image.size, "#fffaf1")
        rgba = image.convert("RGBA")
        canvas.paste(rgba, mask=rgba.getchannel("A"))
        out = io.BytesIO()
        canvas.save(out, "JPEG", quality=48, optimize=True)
        return out.getvalue()


def clock(t):
    m, s = divmod(round(t), 60)
    return f"{m:02}:{s:02}"


def compose(doc, plan, images):
    import pymupdf as fitz
    start = 0
    names = {}
    toc = []
    preview = lru_cache(maxsize=16)(proxy)
    for i, scene in enumerate(plan["scenes"], 1):
        title = scene.get("title") or scene.get("label") or scene["id"]
        end = start + scene["duration_seconds"]
        toc.append([1, title, i])
        if "shots" in scene:
            SEQUENCE["draw"](doc, plan, scene, title, start, i, list(lines(scene)), names, images, preview)
            start = end
            continue
        page = doc.new_page(width=630, height=900)
        page.draw_rect(page.rect, fill=(1, .985, .953), color=None)

        def box(rect, html, minimum=.8):
            left, _ = page.insert_htmlbox(fitz.Rect(*rect), html, scale_low=minimum,
                                          css="body{color:#242739;font-family:serif;margin:0}")
            if left < 0:
                raise ValueError(f"Split or shorten scene {scene['id']} for readable review")

        def label(rect, text, align="left"):
            box(rect, f'<div style="text-align:{align};font:10pt sans-serif;color:#79432c">'
                      f'{escape(text)}</div>')

        label((34, 24, 470, 45), plan.get("topic") or "Story review")
        label((470, 24, 596, 45), f"SCENE   {i:02}   /   {len(plan['scenes']):02}", "right")
        box((34, 48, 450, 85), f'<div style="font-size:24pt">{escape(title)}</div>')
        label((457, 59, 596, 84), f"{clock(start)} – {clock(end)}", "right")
        page.insert_image((34, 95, 596, 412), stream=preview(images[scene["id"].strip(), 0]))
        rows = []
        for speaker, text in lines(scene):
            color = "#984123" if not speaker or names.setdefault(speaker, len(names)) % 2 == 0 else "#215470"
            body = escape(text) if speaker else f'<i style="color:#625966">{escape(text)}</i>'
            rows.append(f'<tr><td style="width:78pt;padding-top:5pt;color:{color};font: bold 11pt sans-serif">'
                        f'{escape(speaker) or "—"}</td><td style="padding:3pt 0">{body}</td></tr>')
        size = 18 if len(rows) <= 6 else 15
        box((32, 432, 598, 846), f'<table style="width:100%;font-size:{size}pt;'
            f'border-spacing: 3pt 6pt">{"".join(rows)}</table>', .81)
        page.draw_line((34, 853), (596, 853), color=(.8, .75, .69), width=.6)
        label((34, 864, 345, 888), scene.get("source") or scene["id"])
        label((346, 864, 596, 888), plan.get("timing_note", "Review draft · Estimated timing"), "right")
        start = end
    doc.set_toc(toc)


def normalized(text):
    return "".join(unicodedata.normalize("NFKC", text).split())


def render(source, pdf):
    import pymupdf as fitz
    if pdf.with_suffix(".review.json").resolve() == source.resolve():
        raise ValueError("Choose a separate storyboard source and review manifest")
    plan, images, hashes = inputs(source)
    # A repeat request for unchanged material must not invalidate human review.
    if pdf.exists() and pdf.with_suffix(".review.json").exists():
        try:
            if json.loads(pdf.with_suffix(".review.json").read_text("utf-8")) == {
                    **hashes, "pdf": digest(pdf.read_bytes())}:
                return
        except json.JSONDecodeError:
            pass  # A broken manifest can be recovered by rebuilding the board.
    with TEMP["scratch"]("storyboard") as folder:
        temp = Path(folder) / "review.pdf"
        with fitz.open() as doc:
            compose(doc, plan, images)
            doc.subset_fonts()
            doc.save(temp, garbage=4, deflate=True)
        # Verify the encoded file before replacing a previously readable copy.
        with fitz.open(temp) as doc:
            for scene, page in zip(plan["scenes"], doc, strict=True):
                actual = normalized(page.get_text())
                if len(page.get_image_info()) < len(scene.get("shots", [None])):
                    raise ValueError(f"Missing illustration for {scene['id']}")
                if "shots" in scene:
                    expected = [scene["transition"]]
                    for shot in scene["shots"]:
                        expected.append(shot["action"])
                        expected.extend(cue["detail"] for cue in shot["sound"])
                    if not all(normalized(value) in actual for value in expected):
                        raise ValueError(f"Missing storyboard direction or sound in {scene['id']}")
                for speaker, text in lines(scene):
                    for field in (speaker, text):
                        if field:
                            _, found, actual = actual.partition(normalized(field))
                            if not found:
                                raise ValueError(f"Unreadable line in {scene['id']}: {field}")
        hashes["pdf"] = digest(temp.read_bytes())
        manifest = temp.with_suffix(".json")
        manifest.write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
        pdf.parent.mkdir(parents=True, exist_ok=True)
        TEMP["promote"](temp, pdf)
        TEMP["promote"](manifest, pdf.with_suffix(".review.json"))
