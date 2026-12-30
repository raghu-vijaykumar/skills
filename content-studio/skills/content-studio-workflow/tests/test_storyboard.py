"""Check paired review on actual PDF bytes and changes to individual inputs."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import preflight

board = preflight.storyboard_engine()


class Storyboard(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "storyboard.json"
        self.pdf = self.root / "storyboard.pdf"
        self.scene = dict(id="water", duration_seconds=8, image="lake.png", narration=[
            {"cue": "A ripple."}, {"speaker": "One", "text": "What changed?"},
            {"speaker": "Two", "text": "Look at the water."}])
        self.plan = dict(storyboard_review=dict(step="S02", input=self.source.name, pdf=self.pdf.name))
        preflight.write_json(self.root / preflight.PLAN_DIR / "plan.json", self.plan)
        self.checklist = dict(items=[dict(id=k, status="pending") for k in ("S01", "S02", "S03")])

    def refresh(self):
        preflight.write_json(self.source, {"scenes": [self.scene]})
        preflight.main(["--folder", str(self.root), "storyboard"])

    def review(self):
        preflight.check_storyboard(self.root, self.plan, self.checklist, "S02",
                                    [self.pdf.name], "Creator decision fixture")
        self.checklist["items"][1]["status"] = "done"

    def test_require_pairs_and_local_references(self):
        with self.assertRaises(FileNotFoundError):
            preflight.write_json(self.source, {"scenes": [self.scene]})
            board["inputs"](self.source)
        for bad in (None, "", [{"cue": "Only a stage direction"}], [{"text": "No speaker"}]):
            with self.assertRaises(ValueError):
                list(board["lines"](dict(self.scene, narration=bad)))
        with self.assertRaisesRegex(ValueError, "input path"):
            preflight.storyboard_paths(self.root, dict(input="../story.json", pdf="review.pdf"))
        with self.assertRaisesRegex(ValueError, "creator decision"):
            preflight.check_storyboard(self.root, self.plan, self.checklist, "S02", ["note"])
        with self.assertRaisesRegex(ValueError, "before continuing"):
            preflight.check_storyboard(self.root, self.plan, self.checklist, "S03")

    def test_revision_and_review(self):
        import pymupdf
        from PIL import Image
        image = self.root / "lake.png"
        Image.new("RGB", (1600, 900), "navy").save(image)
        original = image.read_bytes()
        self.refresh()
        with pymupdf.open(self.pdf) as doc:
            self.assertEqual(len(doc), 1)
            page = doc[0]
            self.assertEqual(page.get_image_info()[0]["width"], 768)
            self.assertLess(page.search_for("One")[0].x1, page.search_for("What changed?")[0].x0)
            self.assertIn("Look at the water.", page.get_text())
        self.assertEqual(image.read_bytes(), original)
        self.review()
        self.refresh()
        preflight.check_storyboard(self.root, self.plan, self.checklist)
        self.checklist["items"][2]["status"] = "done"
        old = self.pdf.read_bytes()
        self.scene["narration"] = "Too long. " * 500
        with self.assertRaisesRegex(ValueError, "shorten"):
            self.refresh()
        self.assertEqual(self.pdf.read_bytes(), old)
        with self.assertRaisesRegex(ValueError, "Stale"):
            preflight.check_storyboard(self.root, self.plan, self.checklist)
        self.scene["narration"] = "A new line."
        self.refresh()
        self.assertNotEqual(self.pdf.read_bytes(), old)
        with self.assertRaisesRegex(ValueError, "changed"):
            preflight.check_storyboard(self.root, self.plan, self.checklist)
        self.review()
        self.assertEqual(self.checklist["items"][2]["status"], "pending")
        Image.new("RGB", (180, 320), "red").save(image)
        with self.assertRaisesRegex(ValueError, "Stale"):
            preflight.check_storyboard(self.root, self.plan, self.checklist)
        self.scene.pop("narration")
        self.scene["silent_reason"] = "Let the splash play alone."
        self.refresh()
        self.review()
        self.pdf.write_bytes(old)
        with self.assertRaisesRegex(ValueError, "Stale"):
            preflight.check_storyboard(self.root, self.plan, self.checklist)
