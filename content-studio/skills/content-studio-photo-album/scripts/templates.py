"""Book-wide styles. Layout names and photo counts stay stable when switching."""
import re
from PIL import Image, ImageDraw

# Paper, main type and ornaments. Keep occasion suggestions independent of layout.
PALETTES = {
    "rosewood": ("#FFF6ED", "#572135", "#943C48"),
    "lagoon": ("#E9F5F1", "#103B43", "#166561"),
    "lilac": ("#F5EFFB", "#41254F", "#794892"),
    "champagne": ("#171E32", "#FFF4DA", "#EBC483"),
    "sage": ("#F2F5E6", "#25463A", "#50683B"),
    "papaya": ("#FFF1D4", "#632515", "#A43B19"),
}

TEMPLATES = {
    "heirloom": {
        "cover": ([(185, 84, 630, 590)], (90, 723, 820, 199)),
        "vista": ([(63, 100, 874, 580)], (80, 730, 840, 190)),
        "portrait": ([(470, 85, 455, 830)], (65, 350, 380, 480)),
        "echo": ([(67, 114, 415, 562), (518, 114, 415, 562)], (90, 722, 820, 200)),
        "keepsake": ([(238, 96, 524, 534)], (122, 696, 756, 218)),
    },
    "editorial": {
        "cover": ([(0, 0, 1000, 678)], (64, 726, 875, 226)),
        "vista": ([(0, 260, 1000, 740)], (63, 49, 880, 190)),
        "portrait": ([(0, 0, 580, 1000)], (626, 302, 330, 620)),
        "echo": ([(0, 0, 575, 692), (590, 130, 410, 562)], (58, 746, 890, 210)),
        "keepsake": ([(70, 0, 860, 604)], (70, 683, 860, 270)),
    },
}

# Keep the lead photo first, followed by supporting details in reading order.
# Portrait books can show a whole landscape without forcing it into a tall slot.
INTERIORS = {
    "duet": ([(45, 100, 485, 464), (550, 215, 405, 387)], (80, 668, 840, 260)),
    "folio": ([(65, 44, 870, 817)], (65, 880, 870, 114)),
    "shore": ([(0, 0, 1000, 520), (580, 565, 360, 380)], (55, 605, 480, 335)),
    "passage": ([(432, 0, 568, 1000), (55, 100, 322, 298)], (55, 485, 328, 445)),
    "sequence": ([(52, 50, 538, 545), (615, 50, 333, 330), (615, 400, 333, 440)],
                 (52, 666, 520, 285)),
    "letter": ([(60, 55, 880, 454), (60, 537, 385, 405)], (492, 600, 453, 335)),
    "plate": ([(0, 0, 1000, 824)], (57, 856, 886, 128)),
    "crossing": ([(56, 54, 888, 406), (56, 611, 888, 335)], (56, 481, 888, 116)),
}
for layouts in TEMPLATES.values():
    layouts.update(INTERIORS)


def colors(palette):
    if isinstance(palette, str) and palette in PALETTES:
        return PALETTES[palette]
    if isinstance(palette, dict) and set(palette) == {"paper", "ink", "accent"}:
        values = [palette[k] for k in ("paper", "ink", "accent")]
        if all(isinstance(c, str) and re.fullmatch("#[0-9a-fA-F]{6}", c) for c in values):
            def luminance(c):
                rgb = [int(c[i:i+2], 16)/255 for i in (1, 3, 5)]
                linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
                return sum(a*b for a, b in zip(linear, (.2126, .7152, .0722))) + .05
            bg, ink, accent = map(luminance, values)
            if all(max(bg, v)/min(bg, v) >= 4.5 for v in (ink, accent)):
                return tuple(values)
            raise ValueError("Increase paper contrast with both ink and accent to at least 4.5:1")
    raise ValueError("Choose a named palette or paper, ink and accent in #RRGGBB")


def mount(canvas, frame, pos, template, layout, accent, scale):
    # A semicircular crown changes the visible crop. Keep wide vistas rectangular.
    if template != "heirloom" or layout == "vista" or layout in INTERIORS:
        canvas.paste(frame, pos)
        return
    w, h = frame.size
    crown = min(w, h)
    mask = Image.new("L", frame.size)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, w-1, crown), fill=255)
    draw.rectangle((0, crown//2, w, h), fill=255)
    canvas.paste(frame, pos, mask)
    x, y = pos
    gap = scale(9)
    outline = ImageDraw.Draw(canvas)
    outline.arc((x-gap, y-gap, x+w+gap, y+crown+gap), 180, 360, fill=accent, width=max(1, scale(1)))
    for edge in (x-gap, x+w+gap):
        outline.line((edge, y+crown//2, edge, y+h), fill=accent, width=max(1, scale(1)))


def decorate(canvas, template, bounds, label, accent, small, scale, layout=None):
    draw = ImageDraw.Draw(canvas)
    x, y, w, _ = bounds
    if template == "heirloom":
        pad = scale(30)
        # Avoid drawing a border through photographs that reach a page edge.
        if layout not in INTERIORS:
            draw.rectangle((pad, pad, canvas.width-pad, canvas.height-pad), outline=accent,
                           width=max(1, scale(1)))
        mid = x+w//2
        r = scale(6)
        draw.polygon([(mid-r,y), (mid,y-r), (mid+r,y), (mid,y+r)], fill=accent)
        for direction in (-1, 1):
            draw.line((mid+direction*2*r,y,mid+direction*10*r,y), fill=accent, width=max(1,scale(1)))
        draw.text((mid, y+scale(19)), label, font=small, fill=accent, anchor="mt")
    else:
        length = scale(118 if template else 40)
        draw.rectangle((x, y, x+length, y+scale(5 if template else 3)), fill=accent)
        draw.text((x, y+scale(15)), label, font=small, fill=accent, anchor="lt")
