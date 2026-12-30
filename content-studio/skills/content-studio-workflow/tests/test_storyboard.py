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

    def fixture(self):
        # Synthetic boundary scores only. No template should ever suggest a passing grade.
        card = preflight.SCENES["template"]({"scenes": [self.scene]}, board["stamp"](self.source, self.pdf), board["lines"])
        card.update(reviewer="Fixture", method="separate-passes")
        row = card["scenes"][0]
        row["retell"] = "Watch a ripple form."
        if "dialogue" in row:
            row["dialogue"]["quote"] = next(text for who, text in board["lines"](self.scene) if who)
        for group in [card["arc"], *(v for v in row.values() if isinstance(v, dict))]:
            group.update(evidence="The ripple appears in the water.", scores=dict.fromkeys(group["scores"], 4.5))
        return card

    def review(self):
        preflight.write_json(self.pdf.with_suffix(".scores.json"), self.fixture())
        preflight.check_storyboard(self.root, self.plan, self.checklist, "S02",
                                    [self.pdf.name], "Creator decision fixture")
        self.checklist["items"][1]["status"] = "done"

    def test_weakest_and_missing_scores_block_creator_and_resume(self):
        from PIL import Image
        Image.new("RGB", (160, 90), "blue").save(self.root / "lake.png")
        self.refresh()
        args = ["--folder", str(self.root), "storyboard-review"]
        path = self.pdf.with_suffix(".scores.json")
        with self.assertRaisesRegex(ValueError, "Missing scene scores"):
            preflight.main(args)
        preflight.main(args + ["--prepare"])
        with self.assertRaises(FileExistsError):
            preflight.main(args + ["--prepare"])
        with self.assertRaisesRegex(ValueError, "missing evidence"):
            preflight.main(args)
        for bad in (4.49, None, float("nan"), 6, True, {"omission": "n/a"}):
            card = self.fixture()
            card["scenes"][0]["picture"]["scores"]["anatomy"] = bad
            preflight.write_json(path, card)
            with self.assertRaisesRegex(ValueError, "water/anatomy"):
                preflight.check_storyboard(self.root, self.plan, self.checklist, "S02", [self.pdf.name], "Yes")
        for change in (lambda c: c.update(scenes=[]), lambda c: c["arc"]["scores"].pop("payoff"),
                       lambda c: c["scenes"][0]["dialogue"].update(quote="invented"),
                       lambda c: c["scenes"][0]["story"].update(evidence="")):
            card = self.fixture()
            change(card)
            preflight.write_json(path, card)
            with self.assertRaises(ValueError):
                preflight.main(args)
        self.review()
        card = self.fixture()
        card["scenes"][0]["picture"]["scores"]["anatomy"] = {"omission": "Water alone fills the frame."}
        preflight.write_json(path, card)
        self.assertEqual(preflight.main(args), 0)
        with self.assertRaisesRegex(ValueError, "changed"):
            preflight.check_storyboard(self.root, self.plan, self.checklist, "S03")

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

    def test_shared_sheet_keeps_scene_and_panel_order(self):
        import pymupdf
        from PIL import Image

        # Distinct fixture colours catch a repeated first row or swapped grid axes.
        sheet = Image.new("RGB", (480, 360))
        scenes = []
        for row in range(4):
            shots = []
            for col in range(3):
                n = row * 3 + col + 1
                sheet.paste((50 * row, 80 * col, 128),
                            (160 * col, 90 * row, 160 * (col + 1), 90 * (row + 1)))
                shots.append(dict(at=col, line=col + 1, cell=[3, 4, n], action=f"View {n}",
                                  sound=[dict(at=col, end=col + 1, detail="Wind")]))
            scenes.append(dict(self.scene, id=f"scene-{row}", duration_seconds=3, shots=shots,
                               transition="Follow the water."))
        sheet.save(self.root / "lake.png")
        preflight.write_json(self.source, {"scenes": scenes})
        preflight.main(["--folder", str(self.root), "storyboard"])
        with pymupdf.open(self.pdf) as doc:
            self.assertEqual(len(doc), 4)
            for row, page in enumerate(doc):
                pixels = page.get_pixmap()
                self.assertEqual(len(page.get_image_info()), 3)
                for col in range(3):
                    # Sample beside the matching shot label in the rendered PDF.
                    label = page.search_for(f"{row + 1:02}{chr(65 + col)}")[0]
                    red, green, _ = pixels.pixel(150, int(label.y0 + 70))
                    self.assertAlmostEqual(red, row * 50, delta=8)
                    self.assertAlmostEqual(green, col * 80, delta=8)

    def test_timed_shots_and_sound(self):
        import pymupdf
        from PIL import Image
        # Two different halves of the same sheet must produce distinct frames.
        sheet = Image.new("RGB", (640, 180), "red")
        sheet.paste("blue", (320, 0, 640, 180))
        sheet.save(self.root / "lake.png")
        self.scene.update(transition="Match the ripple to the sun.", shots=[
            dict(at=0, line=1, cell=[2, 1, 1], action="Hold the water.",
                 sound=[dict(at=1.5, end=6, detail="A bell rings across the cut.")]),
            dict(at=4, line=3, cell=[2, 1, 2], action="Follow the leaf.",
                 sound=[dict(at=6, end=8, detail="Leave room for quiet.")])])
        self.refresh()
        self.review()
        with pymupdf.open(self.pdf) as doc:
            page = doc[0]
            self.assertEqual(len(page.get_image_info()), 2)
            for value in ("00:01.5", "A bell rings", "Follow the leaf.", "Match the ripple"):
                self.assertIn(value, page.get_text())
            pixels = page.get_pixmap()
            self.assertGreater(pixels.pixel(150, 270)[0], 200)
            self.assertGreater(pixels.pixel(150, 580)[2], 200)
        self.scene["shots"][1]["sound"][0]["detail"] = "Leaves rustle."
        preflight.write_json(self.source, {"scenes": [self.scene]})
        with self.assertRaisesRegex(ValueError, "Stale"):
            preflight.check_storyboard(self.root, self.plan, self.checklist)
        for field, bad in (("line", 5), ("cell", [2, 1, 3]), ("at", 0), ("sound", []),
                           ("sound", [dict(at=7, end=9, detail="Overruns")])):
            with self.subTest(field=field, bad=bad):
                row = self.scene["shots"][1]
                previous, row[field] = row[field], bad
                with self.assertRaises(ValueError):
                    self.refresh()
                row[field] = previous
