import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import album
from templates import PALETTES, TEMPLATES, colors
from compare import compare


class AlbumTest(unittest.TestCase):
    @unittest.skipUnless(album.pillow_heif, "Optional HEIF codec")
    def test_phone_photo(self):
        phone = self.root / "trip.heic"
        Image.new("RGB", (400, 600), "navy").save(phone, format="HEIF")
        album.scan(self.root, self.base, "*.heic")
        item, = json.loads((self.base / "index.json").read_text())
        self.assertEqual(item["size"], [400, 600])
        self.assertEqual(len(item["dhash"]), 16)
        album.compose(self.root, dict(self.page, photos=[item]), "atlas", (300, 420), 1)

    def test_unique_selection(self):
        first = dict(self.photo, dhash="0000000000000000")
        with self.assertRaisesRegex(ValueError, "Repeated"):
            album.check_unique([dict(photos=[first]), dict(photos=[first])])
        with self.assertRaisesRegex(ValueError, "Similar"):
            album.check_unique([dict(photos=[first, dict(first, sha256="new", dhash="7f")])])
        album.check_unique([dict(photos=[first, dict(first, sha256="new", dhash="ffff")])])

    def test_portrait_interiors(self):
        for template in TEMPLATES:
            for layout, (slots, _) in album.INTERIORS.items():
                page = dict(self.page, layout=layout, photos=[self.photo]*len(slots),
                            text="A walk by the river before breakfast.")
                image, info = album.compose(self.root, page, None, (827, 1169), 12, template, "lagoon")
                self.assertEqual(image.size, (827, 1169))
                self.assertEqual(len(info), len(slots))

    def test_template_switch(self):
        for style in TEMPLATES:
            for layout, (frames, _) in album.LAYOUTS.items():
                page = dict(self.page, layout=layout, photos=[self.photo]*len(frames))
                for size in [(500, 350), (350, 500)]:
                    for name, palette in PALETTES.items():
                        pic, info = album.compose(self.root, page, None, size, 1, style, name)
                        self.assertEqual(len(info), len(frames))
                        self.assertEqual(pic.size, size)
                        if layout == "cover":
                            self.assertEqual(pic.getpixel((0, size[1]-1)), tuple(bytes.fromhex(palette[0][1:])))

    def test_custom_palette_and_comparison(self):
        palette = dict(paper="#FFFFFF", ink="#222222", accent="#573421")
        self.assertEqual(colors(palette)[1], "#222222")
        with self.assertRaises(ValueError):
            colors(dict(palette, accent="#EEEEEE"))
        with self.assertRaises(ValueError):
            colors("missing")
        target = self.base / "preview.html"
        compare(self.root, [dict(self.page, label="</script>")], (500, 500), target)
        html = target.read_text(encoding="utf8")
        self.assertEqual(html.count("</script>"), 1)
        (data, _, _), _ = json.JSONDecoder().raw_decode(html.split("credits]=", 1)[1])
        self.assertEqual(set(data[0]["choices"]), set(PALETTES))
        for pair in data[0]["choices"].values():
            self.assertEqual(len(pair), 2)
            self.assertTrue(all(photo.startswith("/9j/") for photo in pair))

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name)
        self.root = self.base / "photos"
        self.root.mkdir()
        self.path = self.root / "a.jpg"
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (600, 400), "teal").save(self.path, exif=exif)
        self.photo = {"file": "a.jpg", "sha256": album.digest(self.path)}
        self.page = {"label": "Dawn", "text": "A quiet start", "layout": "cover",
                     "photos": [self.photo]}

    def test_scan(self):
        (self.root / "b.jpg").write_bytes(self.path.read_bytes())
        (self.root / "c.jpg").write_bytes(b"broken")
        (self.root / "d.raw").touch()
        album.scan(self.root, self.base)
        items = json.loads((self.base / "index.json").read_text())
        self.assertEqual(items[0]["size"], [400, 600])
        self.assertEqual(items[1]["duplicate_of"], 1)
        self.assertIn("error", items[2])
        self.assertEqual(items[3]["status"], "unsupported")

    def test_layouts(self):
        for theme in album.THEMES:
            for layout, (slots, _) in album.LAYOUTS.items():
                page = dict(self.page, layout=layout, photos=[self.photo]*len(slots))
                canvas, info = album.compose(self.root, page, theme, (1000, 1000), 1)
                self.assertEqual(canvas.size, (1000, 1000))
                self.assertTrue(info[0]["enlarged"])
                self.assertLessEqual(info[0]["retained_area"], 1)

    def test_reject(self):
        for changes in [dict(text="x"*200), dict(layout="echo"),
                        dict(photos=[dict(self.photo, focus=[2, 0])])]:
            with self.assertRaises(ValueError):
                album.compose(self.root, dict(self.page, **changes), "atlas", (1000, 1000), 1)
        self.path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            album.compose(self.root, self.page, "atlas", (1000, 1000), 1)

    def test_size_is_explicit(self):
        for size in [None, "", "8x10", "0x10in", "500x500in"]:
            with self.assertRaises(ValueError):
                album.dimensions(size, 300)
        for proof in [True, False]:
            with self.assertRaisesRegex(ValueError, "Page size"):
                album.render(self.root, self.base, {"pages": [self.page]}, proof)
        self.assertEqual(album.dimensions("254x203.2mm", 300), (3000, 2400))
        self.assertEqual(album.dimensions("25.4x25.4cm", 100), (1000, 1000))

    def test_export(self):
        album.render(self.root, self.base, {"page_size": "8x10in", "theme": "vow", "pages": [self.page]*2}, False)
        review = json.loads((self.base / "review.json").read_text())
        self.assertEqual(review["pdf"], album.digest(self.base / "album.pdf"))
        with Image.open(self.base / "page-002.jpg") as pic:
            self.assertEqual(pic.size, (2400, 3000))
            self.assertFalse(pic.getexif())
        self.assertEqual(self.photo["sha256"], album.digest(self.path))
