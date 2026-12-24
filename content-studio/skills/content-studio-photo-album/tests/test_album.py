import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import album


class AlbumTest(unittest.TestCase):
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
