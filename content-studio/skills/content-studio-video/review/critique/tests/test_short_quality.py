import json
import sys
import tempfile
import unittest
from pathlib import Path

video = Path(__file__).resolve().parents[3]
for folder in ("review/quality/scripts", "review/critique/scripts"):
    sys.path.insert(0, str(video / folder))
sys.path.insert(0, str(video.parent / "content-studio-workflow/scripts"))
sys.path.insert(0, str(video / "timeline/scripts"))
import compiler
import preflight
import score_artifacts as score
import short_quality as quality
import scan_ranges
import numpy as np


class ShortTests(unittest.TestCase):
    def test_roll_and_sweep(self):
        # A stationary but tilted opener passed the old frame-difference check.
        y, x = np.indices((256, 144))
        slant = (127 + 120*np.sin((y + .35*x)/3)).astype("uint8")
        self.assertIn("tilt", scan_ranges.measure(np.stack([slant]*15), 0)["flags"])
        texture = np.random.default_rng(23).integers(0, 255, (256, 144), dtype=np.uint8)
        self.assertIn("pan", scan_ranges.measure(np.stack(
            [np.roll(texture, 6*i, axis=1) for i in range(16)]), 0)["flags"])

    def test_missing_research_and_empty_visual_description(self):
        ledger = dict(genre="travel", stops=["Hue"])
        with self.assertRaisesRegex(ValueError, "Research"):
            quality.research(ledger)
        ledger["research"] = {"Hue": dict(cue="3", fact="mosaic", source="https://example.org",
            viewer_gain="context", gain_type="description", line="Look up at the ceiling")}
        with self.assertRaisesRegex(ValueError, "visual description"):
            quality.research(ledger)
        ledger["research"]["Hue"]["gain_type"] = "context"
        with self.assertRaisesRegex(ValueError, "missing"):
            quality.research(ledger, "Other line")

    def test_full_workflow(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "raw").mkdir()
            episode = dict(script="story.txt", master="output.mp4",
                           script_ledger="before.json", master_ledger="after.json")
            plan = dict(kind="edited", goal="make Shorts", inputs=["raw"], deliverables=["output.mp4"])
            with self.assertRaises(ValueError):
                preflight.shorts_plan(plan)
            plan["shorts"] = [episode]
            for stage in ("script", "master"):
                artifact = root / episode[stage]
                artifact.write_text(stage)
                source = root / "raw/original.mov" if stage == "script" else artifact
                source.write_text(stage)
                scan = root / (stage+".json")
                scan.write_text(json.dumps(dict(version=scan_ranges.VERSION, source=str(source),
                    sha256=quality.digest(source), timeline_sha256="cuts", fps=30, frames=60,
                    ranges=[dict(start=0, end=30, flags=[]), dict(start=30, end=60, flags=[])])))
                items = [dict(kind=k, id=k, state="scored", evidence="shot evidence", retest="retry",
                              ratings={axis: dict(score=5, observation="0s clear")
                                       for axis in score.ARTIFACT_AXES[k]})
                         for k in ("script" if stage == "script" else "narration", "virality", "video_quality")]
                items[1]["checks"] = {k: dict(status="reviewed", evidence="checked") for k in score.SHORT_CHECKS}
                reviews = [dict(decision=d, defects=[], observation="steady", scores=dict.fromkeys(quality.WEIGHTS, 5))
                           for d in ("opening", "ending")]
                items[2]["scans"] = [dict(path=scan.name, sha256=quality.digest(scan), reviews=reviews)]
                ledger = dict(genre="other", inputs=["raw"], scope="one", audience="test", format="short",
                              stage=stage, render_sha256=quality.digest(artifact), artifacts=items)
                current = root / episode[stage+"_ledger"]
                current.write_text(json.dumps(ledger))
            verify = lambda phase: preflight.verify_shorts(root, plan, checklist, phase)
            checklist = {}
            with self.assertRaisesRegex(ValueError, "before-render"):
                verify("complete")
            checklist["before_render"] = verify("before-render")
            verify("complete")
            plan_path = root / "plan.json"
            plan_path.write_text(json.dumps(plan))
            timeline = dict(plan_file=str(plan_path))
            snapshot = root / "checklist.json"
            snapshot.write_text("{}")
            with self.assertRaisesRegex(ValueError, "before-render"):
                compiler.require_short_review(timeline, root / "output.mp4")
            snapshot.write_text(json.dumps(dict(**checklist, before_render_root=str(root))))
            compiler.require_short_review(timeline, root / "output.mp4")
            with self.assertRaisesRegex(ValueError, "outside"):
                compiler.require_short_review(timeline, root / "other.mp4")
            reviews[0]["defects"] = ["tilt"]
            current.write_text(json.dumps(ledger))
            with self.assertRaisesRegex(ValueError, "Revise"):
                verify("complete")
            (root / "raw/unseen.mp4").touch()
            with self.assertRaisesRegex(ValueError, "inventory"):
                verify("before-render")
