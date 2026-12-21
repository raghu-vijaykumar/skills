"""Keep selection explicit and protect legacy projects."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


def script(name):
    path = Path(__file__).parents[1] / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


themes = script("themes")
overlay = script("overlay")


class ThemeTest(unittest.TestCase):
    def setUp(self):
        self.data = {"events": [
            {"kind": "location", "label": "Miracle Garden", "start": 0, "end": 4, "evidence": "sign"},
            {"kind": "cta", "start": 4, "end": 8},
        ]}

    def test_catalog_and_legacy(self):
        old = overlay.ass(self.data)
        self.assertIn("&H003A3E17&", old)
        catalog = themes.catalog()
        self.assertEqual(len(catalog["themes"]), 10)
        for key in catalog["themes"]:
            selected = themes.resolve(key)
            self.assertEqual(selected["scale"], .74)
            rendered = overlay.ass(dict(self.data, theme=key))
            self.assertIn(overlay.ass_color(selected["background"]), rendered)
            self.assertIn("Subscribe", rendered)
            self.assertNotIn("COOK", rendered)
        with self.assertRaises(ValueError):
            overlay.ass(dict(self.data, theme="unknown"))

    def test_gallery_embeds_private_sample(self):
        with patch.object(themes.subprocess, "run") as run:
            run.return_value.stdout = b"x"*2000
            page = themes.gallery()
        self.assertIn("data:video/mp4;base64,", page)
        self.assertNotIn("THEME_CATALOG", page)
        for key in themes.catalog()["themes"]:
            self.assertIn(key, page)

    def test_checklist_limits_and_offset(self):
        event = {"kind": "checklist", "start": 0, "end": 7, "evidence": "itinerary",
                 "items": [{"at": 2+i/2, "label": str(i)} for i in range(6)]}
        with tempfile.TemporaryDirectory() as temp, patch.object(overlay, "probe") as probe:
            probe.return_value = {"format": {"duration": 10}, "streams": [{"codec_type": "video"}]}
            source = Path(temp)/"input.mp4"
            source.touch()
            data = dict(source=str(source), theme="glass-modern", events=[event])
            overlay.validate(data)
            self.assertEqual(overlay.ass(data, offset=1, length=2).count("✓"), 2)
            event["items"].append({"at": 6, "label": "Extra"})
            with self.assertRaisesRegex(ValueError, "Checklist"):
                overlay.validate(data)
