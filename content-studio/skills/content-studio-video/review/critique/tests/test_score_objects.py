"""Keep appearance and motion deficits visible through revisions."""

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from score_objects import DETAIL_AXES, QUALITY_PROFILES, assess, retest_checklist, score_checkpoint, summarize


class ObjectScoreTests(unittest.TestCase):
    def row(self):
        grade = {"evidence": "paired/coin.jpg#09.2s", "observation": "Readable rim and support",
                 "appearance": {"form": 4.5, "material": 4.5, "staging": 4.5},
                 "motion": {"mechanics": 4.5, "timing": 4.5, "continuity": 4.5}}
        return {"id": "coin", "reference": grade, "candidate": copy.deepcopy(grade),
                "revision": "Render a textured raised rim and inspect the turn."}

    def test_high_motion_does_not_cancel_a_surface_deficit(self):
        row = self.row()
        row["candidate"]["appearance"]["material"] = 2
        row["candidate"]["motion"]["timing"] = 5
        verdict = assess(row)
        self.assertEqual(verdict["status"], "improve")
        self.assertEqual(verdict["deficits"], ["material"])
        self.assertEqual(verdict["category_scores"]["motion"]["candidate"], 4.67)

    def test_retest_reports_improvement_against_fixed_reference(self):
        row = self.row()
        row["candidate"]["appearance"]["material"] = 3
        prior = summarize({"objects": [row]})
        result = summarize({"objects": [self.row()]}, prior)
        self.assertEqual(result["objects"][0]["change_since_review"]["material"], 1.5)
        self.assertEqual(result["counts"]["matched"], 1)

    def test_missing_object_needs_revision(self):
        row = self.row()
        row["candidate"] = None
        self.assertEqual(assess(row)["status"], "missing")
        del row["revision"]
        with self.assertRaisesRegex(ValueError, "concrete revision"):
            assess(row)

    def test_retest_checklist_prioritizes_gaps_and_keeps_regressions(self):
        light = self.row() | {"id": "light"}
        light["candidate"]["motion"]["timing"] = 3
        large = self.row() | {"id": "rack", "film": "Study", "shot": "load", "actor": "Rack"}
        large["candidate"]["appearance"]["material"] = 1
        large["candidate"]["motion"]["timing"] = 5
        absent = self.row() | {"id": "missing-card", "candidate": None}
        matched = self.row() | {"id": "complete-phone"}
        result = summarize({"objects": [light, large, absent, matched]},
                           summarize({"objects": [self.row() | {"id": "light"}]}))
        checklist = retest_checklist(result)
        self.assertEqual(checklist.count("- [ ]"), 3)
        self.assertLess(checklist.index("missing-card"), checklist.index("Study / load / Rack"))
        self.assertLess(checklist.index("Study / load / Rack"), checklist.index("- [ ] light"))
        self.assertIn("material -3", checklist)
        self.assertIn("Lower than the preceding review on timing", checklist)
        self.assertNotIn("complete-phone", checklist)

    def test_single_photo_scores_appearance_and_keeps_motion_open(self):
        row = self.row()
        row["reference"].update(photos=[{"evidence": "front.jpg", "shows": "Profile and contact"}],
                                motion=None, motion_basis={"kind": "unverified"})
        report = summarize({"objects": [row]})
        rated = report["objects"][0]
        self.assertEqual(rated["category_scores"]["appearance"], {"reference": 4.5, "candidate": 4.5})
        self.assertEqual(rated["category_scores"]["motion"], {"reference": None, "candidate": 4.5})
        self.assertNotIn("mechanics", rated["axis_deltas"])
        self.assertEqual(report["counts"]["review"], 1)
        self.assertIn("motion evidence pending", retest_checklist(report))
        row["reference"]["motion"] = row["candidate"]["motion"].copy()
        with self.assertRaisesRegex(ValueError, "cannot supply reference motion scores"):
            assess(row)

    def test_sourced_motion_closes_pending_baseline(self):
        row = self.row()
        row["reference"].update(photos=[{"evidence": "rest.jpg", "shows": "Unpressed"}],
                                motion=None, motion_basis={"kind": "unverified"})
        prior = summarize({"objects": [row]})
        row["reference"].update(motion=row["candidate"]["motion"].copy(), motion_basis={
            "kind": "photo-sequence", "evidence": "ordered views", "states": ["Rest", "Contact"],
        })
        with self.assertRaisesRegex(ValueError, "two distinct"):
            assess(row)
        row["reference"]["photos"].append({"evidence": "pressed.jpg", "shows": "Contact closed"})
        retest = summarize({"objects": [row]}, prior)
        self.assertEqual(retest["objects"][0]["status"], "matched")
        self.assertNotIn("mechanics", retest["objects"][0]["change_since_review"])
        self.assertNotIn("motion evidence pending", retest_checklist(retest))

    def test_checkpoint_rejects_aggregate_only_review_and_wrong_render(self):
        ledger = {"objects": [self.row()], "render_sha256": "proof-hash"}
        with self.assertRaisesRegex(ValueError, "Missing inventory reviews: coin.turn"):
            score_checkpoint(ledger, {"ids": ["coin", "coin.turn"]}, "proof", "proof-hash")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            score_checkpoint(ledger, {"ids": ["coin"]}, "master", "different-hash")

    def test_composite_parts_and_exact_master_temporal_candidates(self):
        parent = self.row()
        part_a = copy.deepcopy(parent)
        part_a["id"] = "coin.face"
        part_b = copy.deepcopy(parent)
        part_b["id"] = "coin.rim"
        for row in (parent, part_a, part_b):
            row["candidate"]["appearance"] = {"form": 4.5, "material": 4.5, "staging": 4.5}
            row["candidate"]["motion"] = {"mechanics": 4.5, "timing": 4.5, "continuity": 4.5}
        ledger = {"objects": [parent, part_a, part_b], "render_sha256": "proof-hash"}
        inventory = {"ids": ["coin", "coin.face", "coin.rim"],
                     "assemblies": [{"id": "coin", "parts": ["coin.face", "coin.rim"]}],
                     "temporal_review_required": True}
        self.assertTrue(score_checkpoint(ledger, inventory, "proof", "proof-hash")["checkpoint"]["ready"])
        audit = {"render_sha256": "proof-hash", "candidates": [{"frame": 13}]}
        with self.assertRaisesRegex(ValueError, "temporal scan"):
            score_checkpoint(ledger, inventory, "master", "proof-hash")
        open_report = score_checkpoint(ledger, inventory, "master", "proof-hash", temporal_audit=audit)
        self.assertEqual(open_report["checkpoint"]["open_temporal_frames"], [13])
        self.assertFalse(open_report["checkpoint"]["ready"])
        ledger["temporal_reviews"] = [{"frame": 13, "status": "false_positive",
                                       "observation": "Intentional cutaway flash", "evidence": "frame-13.png"}]
        self.assertTrue(score_checkpoint(ledger, inventory, "master", "proof-hash", temporal_audit=audit)["checkpoint"]["ready"])
        inventory["assemblies"][0]["parts"].append("coin.edge")
        with self.assertRaisesRegex(ValueError, "declared part"):
            score_checkpoint(ledger, inventory, "proof", "proof-hash")

    def test_detailed_physical_review_cannot_hide_a_weak_subaxis_or_missing_view(self):
        row = self.row()
        row["candidate"]["appearance"] = {"form": 5, "material": 5, "staging": 5}
        row["candidate"]["motion"] = {"mechanics": 5, "timing": 5, "continuity": 5}
        row["candidate"]["detail"] = {
            category: {axis: 4.5 for axis in axes}
            for category, axes in DETAIL_AXES.items()
        }
        row["candidate"]["detail"]["construction"]["silhouette"] = 4
        row["candidate"]["proof"] = {"views": {"front": {"evidence": "front.png", "observation": "Visible"}},
                                     "states": {"contact": {"evidence": "contact.mp4", "observation": "Connected"}}}
        inventory = {"ids": ["coin"], "require_detailed_reviews": True,
                     "detailed_reviews": [{"id": "coin", "views": ["front", "rear"],
                                           "states": ["contact"], "reactive": True}]}
        ledger = {"objects": [row], "render_sha256": "master-hash"}
        report = score_checkpoint(ledger, inventory, "master", "master-hash")
        self.assertFalse(report["checkpoint"]["ready"])
        self.assertIn("construction.silhouette 4/5", str(report["checkpoint"]["open_detailed"]))
        self.assertIn("views.rear", str(report["checkpoint"]["open_detailed"]))
        row["candidate"]["detail"]["construction"]["silhouette"] = 4.5
        row["candidate"]["proof"]["views"]["rear"] = {"evidence": "rear.png", "observation": "Visible"}
        self.assertTrue(score_checkpoint(ledger, inventory, "master", "master-hash")["checkpoint"]["ready"])

    def test_physical_3d_requires_six_views_and_five_states(self):
        row = self.row()
        row["candidate"]["appearance"] = {"form": 4.5, "material": 4.5, "staging": 4.5}
        row["candidate"]["motion"] = {"mechanics": 4.5, "timing": 4.5, "continuity": 4.5}
        ledger = {"objects": [row], "render_sha256": "proof-hash"}
        requirement = {"id": "coin", "representation": "physical3d", "quality_profile": "prop",
                       "views": ["front", "right", "back", "left", "above"],
                       "states": ["rest", "act", "contact", "settle"]}
        inventory = {"ids": ["coin"], "require_detailed_reviews": True,
                     "detailed_reviews": [requirement]}
        with self.assertRaisesRegex(ValueError, "six directions and five action states"):
            score_checkpoint(ledger, inventory, "proof", "proof-hash")
        requirement["views"].append("below")
        requirement["states"].append("recover")
        report = score_checkpoint(ledger, inventory, "proof", "proof-hash")
        self.assertIn("quality_facets.complete_form", str(report["checkpoint"]["open_detailed"]))
        row["candidate"]["detail"] = {category: {axis: 4.5 for axis in axes}
                                       for category, axes in DETAIL_AXES.items()}
        row["candidate"]["quality_facets"] = {
            axis: {"score": 4.5, "evidence": f"{axis}.jpg", "observation": f"Checked {axis} in the render"}
            for axis in QUALITY_PROFILES["prop"]
        }
        row["candidate"]["proof"] = {
            "views": {view: {"evidence": view + ".jpg", "observation": "Checked", "visibility": "clear"}
                      for view in requirement["views"]},
            "states": {state: {"evidence": state + ".jpg", "observation": "Checked", "visibility": "clear"}
                       for state in requirement["states"]},
            "frames": {state: {view: {"evidence": state + "-" + view + ".jpg",
                                        "observation": "Viewed at this state and angle",
                                        "visibility": "clear",
                                        "scores": {category: 4.5 for category in
                                                   ("construction", "surface", "shot", "animation")}}
                               for view in requirement["views"]}
                       for state in requirement["states"]},
            "diagnostics": {check: {"result": "pass", "evidence": check + ".mp4",
                                   "observation": "Checked across motion"}
                            for check in ("intersection", "attachments", "camera_crop",
                                          "pivot_rotation", "contact_path")},
        }
        self.assertTrue(score_checkpoint(ledger, inventory, "proof", "proof-hash")["checkpoint"]["ready"])
        row["candidate"]["quality_facets"]["part_contact"]["score"] = 3.5
        weak = score_checkpoint(ledger, inventory, "proof", "proof-hash")["checkpoint"]
        self.assertIn("quality_facets.part_contact 3.5/5", str(weak["open_detailed"]))
        self.assertEqual(weak["quality_matrix"]["coin"]["profile_floor"],
                         {"minimum": 3.5, "weakest": ["part_contact"]})
        row["candidate"]["quality_facets"]["part_contact"]["score"] = 4.5
        row["candidate"]["proof"]["diagnostics"]["intersection"]["result"] = "fail"
        self.assertIn("diagnostics.intersection",
                      str(score_checkpoint(ledger, inventory, "proof", "proof-hash")["checkpoint"]["open_detailed"]))
        row["candidate"]["proof"]["diagnostics"]["intersection"]["result"] = "pass"
        row["candidate"]["proof"]["views"]["below"]["visibility"] = "occluded"
        self.assertIn("views.below: physical part is obscured",
                      str(score_checkpoint(ledger, inventory, "proof", "proof-hash")["checkpoint"]["open_detailed"]))
        row["candidate"]["proof"]["views"]["below"]["visibility"] = "clear"
        row["candidate"]["proof"]["frames"]["contact"]["back"]["scores"]["surface"] = 4
        self.assertIn("frames.contact.back.surface 4/5",
                      str(score_checkpoint(ledger, inventory, "proof", "proof-hash")["checkpoint"]["open_detailed"]))
        row["candidate"]["proof"]["frames"]["contact"]["back"]["scores"]["surface"] = 4.5
        del row["candidate"]["proof"]["frames"]["act"]["left"]
        self.assertIn("frames.act.left: missing rendered observation",
                      str(score_checkpoint(ledger, inventory, "proof", "proof-hash")["checkpoint"]["open_detailed"]))

    def test_incomplete_part_survey_stays_open_even_with_passing_listed_parts(self):
        row = self.row()
        row["candidate"]["appearance"] = {"form": 4.5, "material": 4.5, "staging": 4.5}
        row["candidate"]["motion"] = {"mechanics": 4.5, "timing": 4.5, "continuity": 4.5}
        ledger = {"objects": [row], "render_sha256": "proof-hash"}
        inventory = {"ids": ["coin"], "require_detailed_reviews": True,
                     "inventory_complete": False,
                     "detailed_reviews": [{"id": "coin", "views": ["front"],
                                           "states": ["held"]}]}
        report = score_checkpoint(ledger, inventory, "proof", "proof-hash")
        self.assertTrue(report["checkpoint"]["open_inventory"])
        self.assertFalse(report["checkpoint"]["ready"])
        self.assertIn("Complete the physical part and action inventory", retest_checklist(report))

    def test_production_floor_applies_even_when_a_low_reference_is_exceeded(self):
        row = self.row()
        row["reference"]["appearance"]["material"] = 2
        row["candidate"]["appearance"] = {"form": 5, "material": 4, "staging": 5}
        row["candidate"]["motion"] = {"mechanics": 5, "timing": 5, "continuity": 4}
        ledger = {"objects": [row], "render_sha256": "proof-hash"}
        inventory = {"ids": ["coin"]}
        for stage in ("proof", "master"):
            with self.subTest(stage=stage):
                report = score_checkpoint(ledger, inventory, stage, "proof-hash")
                self.assertEqual(report["checkpoint"]["minimum_axis_score"], 4.5)
                self.assertEqual(report["checkpoint"]["open_ids"], ["coin"])
                self.assertEqual(report["objects"][0]["quality_gaps"], {"material": 4, "continuity": 4})
                self.assertIn("material 4/5 below 4.5/5 minimum", retest_checklist(report))
                self.assertIn("continuity 4/5 below 4.5/5 minimum", retest_checklist(report))
        row["candidate"]["appearance"]["material"] = 4.5
        row["candidate"]["motion"]["continuity"] = 4.5
        self.assertTrue(score_checkpoint(ledger, inventory, "proof", "proof-hash")["checkpoint"]["ready"])
        for key in ("reference", "candidate"):
            row[key]["motion"] = None
        self.assertTrue(score_checkpoint(ledger, inventory, "master", "proof-hash")["checkpoint"]["ready"])

    def test_half_point_deficits_are_preserved_in_reference_retests(self):
        row = self.row()
        row["reference"]["appearance"]["form"] = 5
        row["candidate"]["appearance"]["form"] = 4.5
        self.assertIn("form -0.5", retest_checklist(summarize({"objects": [row]})))
        for value in (4.25, "4.5", True, float("nan"), 5.5):
            with self.subTest(value=value):
                row["candidate"]["appearance"]["form"] = value
                with self.assertRaisesRegex(ValueError, "half-point increments"):
                    assess(row)

    def test_occluded_actor_remains_open_without_a_candidate_grade(self):
        row = self.row() | {"candidate": None, "review_note": "Hand is occluded at contact."}
        ledger = {"objects": [row], "render_sha256": "proof-hash"}
        report = score_checkpoint(ledger, {"ids": ["coin"]}, "proof", "proof-hash")
        self.assertEqual(report["counts"]["review"], 1)
        self.assertFalse(report["checkpoint"]["ready"])
        self.assertEqual(report["objects"][0]["axis_deltas"], {})
        self.assertIn("Hand is occluded at contact.", retest_checklist(report))

    def test_checkpoint_carries_regression_target_through_failed_retries(self):
        row = self.row()
        row["reference"]["motion"]["timing"] = 4  # Better than reference can still regress.
        row["candidate"]["appearance"] = {"form": 4.5, "material": 4.5, "staging": 4.5}
        row["candidate"]["motion"] = {"mechanics": 4.5, "timing": 5, "continuity": 4.5}
        proof = score_checkpoint({"objects": [row], "render_sha256": "proof-hash"},
                                 {"ids": ["coin"]}, "proof", "proof-hash")
        current = copy.deepcopy(row)
        current["candidate"]["motion"]["timing"] = 4.5
        slow = {"objects": [current], "render_sha256": "master-hash"}
        first_retry = score_checkpoint(slow, {"ids": ["coin"]}, "master", "master-hash", proof)
        repeated = score_checkpoint(slow, {"ids": ["coin"]}, "master", "master-hash", first_retry)
        self.assertEqual(repeated["counts"]["better"], 1)
        self.assertFalse(repeated["checkpoint"]["ready"])
        self.assertIn("restore timing to 5/5", retest_checklist(repeated))
        current["candidate"]["motion"]["timing"] = 5
        corrected = score_checkpoint(slow, {"ids": ["coin"]}, "master", "master-hash", repeated)
        self.assertTrue(corrected["checkpoint"]["ready"])

    def test_cli_writes_open_report_and_retest_before_exiting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            render = root / "proof.mp4"
            render.write_bytes(b"render bytes for fingerprint validation")
            inventory = root / "inventory.json"
            inventory.write_text(json.dumps({"ids": ["coin"]}), encoding="utf-8")
            ledger = root / "ledger.json"
            ledger.write_text(json.dumps({
                "objects": [self.row() | {"candidate": None}],
                "render_sha256": hashlib.sha256(render.read_bytes()).hexdigest(),
            }), encoding="utf-8")
            report = root / "report.json"
            retests = root / "retests.md"
            script = Path(__file__).resolve().parents[1] / "scripts" / "score_objects.py"
            result = subprocess.run([sys.executable, str(script), "--checkpoint", "proof",
                                     "--inventory", str(inventory), "--render", str(render),
                                     "--ledger", str(ledger), "--out", str(report), "--retests", str(retests)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["checkpoint"]["open_ids"], ["coin"])
            self.assertIn("coin (missing,", retests.read_text(encoding="utf-8"))
