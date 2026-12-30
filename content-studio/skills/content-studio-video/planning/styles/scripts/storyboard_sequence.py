"""Timed, printable storyboard rows for the illustrated review PDF."""
from html import escape
import io
import math


def sequence(scene, count):
    """Line numbers are one-based. Repeated starts make space for wordless action."""
    if "shots" not in scene:
        return
    shots = scene["shots"]
    if not isinstance(shots, list) or not 1 <= len(shots) <= 4:
        raise ValueError("Use one to four shots per page. Split longer scenes into beats.")
    duration = scene["duration_seconds"]
    previous, line = -1, 1

    def number(t):
        return type(t) in (int, float) and math.isfinite(t)

    def text(value):
        return isinstance(value, str) and value.strip()

    for i, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValueError("Each shot needs a timing, image and action")
        at, first = shot.get("at"), shot.get("line")
        if (not number(at) or not previous < at < duration or type(first) != int
                or not line <= first <= count + 1 or (not i and (at != 0 or first != 1))):
            raise ValueError("Start at zero and line 1. Check shot times and line order.")
        if not text(shot.get("action")):
            raise ValueError("Describe the visible change")
        cell = shot.get("cell")
        if cell is not None:
            if not isinstance(cell, list) or len(cell) != 3 or not all(type(n) is int and n > 0 for n in cell):
                raise ValueError("Use [columns, rows, cell number] for a storyboard sheet")
            if cell[2] > cell[0] * cell[1]:
                raise ValueError("No such storyboard cell")
        if not isinstance(shot.get("sound"), list) or not shot["sound"]:
            raise ValueError("Describe the sound or planned quiet")
        last = at
        for cue in shot["sound"]:
            if not isinstance(cue, dict):
                raise ValueError("Each sound cue needs an onset, end and detail")
            t, end = cue.get("at"), cue.get("end")
            if not number(t) or not number(end) or not last <= t < end <= duration or not text(cue.get("detail")):
                raise ValueError("Invalid sound timing or description")
            last = t
        previous, line = at, first
    for a, b in zip(shots, shots[1:]):
        if a["sound"][-1]["at"] >= b["at"]:
            raise ValueError("Start the cue in its matching shot")
    if not text(scene.get("transition")):
        raise ValueError("Describe how this scene ends or connects to the next")


def timecode(value):
    # Permit subsecond effects without rounding them to the next spoken beat.
    minutes, rest = divmod(round(value * 1000), 60000)
    return f"{minutes:02}:{rest / 1000:06.3f}".rstrip("0").rstrip(".")


def draw(doc, plan, scene, title, start, index, rows, names, images, proxy):
    import pymupdf as fitz
    from PIL import Image
    shots = scene["shots"]
    page = doc.new_page(width=1140, height=832)
    ink, rust, teal = "#242739", "#914022", "#09605c"
    cream = (1, .985, .957)
    page.draw_rect(page.rect, color=None, fill=cream)

    def box(x, y, w, h, markup, size=13, color=ink, minimum=.88):
        html = f'<div style="font-size:{size}pt;color:{color}">{markup}</div>'
        spare, _ = page.insert_htmlbox((x, y, x+w, y+h), html, scale_low=minimum,
                                       css="body{margin:0;font-family:sans-serif;line-height:1.2}")
        if spare < 0:
            raise ValueError(f"Split or shorten {scene['id']} near {markup[:60]}")

    finish = start + scene["duration_seconds"]
    box(32, 19, 790, 25, escape(plan.get("topic") or "Story review"), 12, rust)
    box(32, 39, 800, 43, f'<span style="font-family:serif">{escape(title)}</span>', 26)
    box(861, 19, 250, 21, f'<div align="right">SCENE   {index:02}   /   {len(plan["scenes"]):02}</div>', 12, rust)
    box(835, 45, 276, 29, f'<div align="right">{timecode(start)} – {timecode(finish)}</div>', 17)
    page.draw_rect((0, 85, 1140, 116), color=None, fill=(.128, .185, .25))
    for x, label in [(32, "FRAME"), (301, "PICTURE  /  SOUND CUES"), (620, "DIALOGUE  /  DIRECTION")]:
        box(x, 93, 300, 20, label, 11, "#ffffff")

    height = 620 / len(shots)
    for i, shot in enumerate(shots):
        y = 116 + height * i
        if i:
            page.draw_line((32, y), (1108, y), color=(.82, .78, .73), width=.65)
        nxt = shots[i+1] if i+1 < len(shots) else {"line": len(rows)+1, "at": scene["duration_seconds"]}
        # Clip the PDF view to a single tile. Preserve the complete source sheet.
        key = (scene["id"].strip(), i)
        tile = shot.get("cell", (1, 1, 1))
        cols, nrows, k = tile
        row, col = divmod(k-1, cols)
        rect = fitz.Rect(32, y+10, 282, y+height-10)
        data = proxy(images[key], 480*max(cols,nrows))
        with Image.open(io.BytesIO(data)) as preview:
            w_sheet, h_sheet = preview.size
        width, h = w_sheet/cols, h_sheet/nrows
        with fitz.open() as sheet:
            surface = sheet.new_page(width=w_sheet, height=h_sheet)
            surface.insert_image(surface.rect, stream=data)
            # Trim a thin internal gutter only on sheets, preserving portrait framing.
            margin = min(3, .01*min(width, h)) if k or cols*nrows > 1 else 0
            clip = fitz.Rect(col*width+margin, row*h+margin, (col+1)*width-margin, (row+1)*h-margin)
            page.show_pdf_page(rect, sheet, 0, clip=clip)
        span = f'{timecode(start+shot["at"])} – {timecode(start+nxt["at"])}'
        box(301, y+11, 301, 21, f'<b>{index:02}{chr(65+i)} &nbsp; / &nbsp; {span}</b>', 12, rust)
        block = escape(shot["action"])
        for cue in shot["sound"]:
            when = f'{timecode(start+cue["at"])}–{timecode(start+cue["end"])}'
            block += (f'<div style="color:{teal};margin-top:6pt;font-size:12pt">'
                      f'<b>SFX &nbsp;{when}</b> &nbsp; {escape(cue["detail"])}</div>')
        box(301, y+34, 298, height-39, block, 13.5)
        dialogue = []
        for name, text in rows[shot["line"]-1:nxt["line"]-1]:
            color = rust if not name or names.setdefault(name, len(names)) % 2 == 0 else "#215470"
            body = escape(text) if name else f'<i style="color:#625966">{escape(text)}</i>'
            dialogue.append(f'<tr><td style="width:70pt;font:bold 12pt sans-serif;color:{color};padding-top:3pt">'
                            f'{escape(name) or "—"}</td><td style="font-family:serif">{body}</td></tr>')
        table = '<table style="width:100%;border-spacing:1pt 4pt">' + "".join(dialogue) + "</table>"
        box(620, y+9, 493, height-14, table if dialogue else "<i>Hold without dialogue.</i>", 15.5, minimum=.79)

    page.draw_rect((0, 736, 1140, 783), color=None, fill=(.91, .94, .93))
    box(32, 748, 1076, 31, '<b>TRANSITION</b> &nbsp; '+escape(scene["transition"]), 13, teal)
    box(32, 797, 490, 23, escape(scene.get("source") or scene["id"]), 11, rust)
    note = plan.get("timing_note", "Draft images · Estimated timing and proposed sound")
    box(525, 797, 583, 23, f'<div align="right">{escape(note)}</div>', 11, rust)
