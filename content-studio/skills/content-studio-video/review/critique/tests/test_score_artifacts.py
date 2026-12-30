"""Exercise rubric coverage, scope changes, and prior-cut comparisons."""

import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from score_artifacts import ARTIFACT_AXES, SHORT_CHECKS, VIRALITY_WEIGHTS, retest_checklist, summarize


class ArtifactScoreTests(unittest.TestCase):
    def setUp(self):
        self.script = {
            "id": "script", "kind": "script", "state": "scored", "evidence": "script v1, beats 1–20",
            "ratings": {axis: {"score": 4.5, "observation": "00:04, reviewed"} for axis in ARTIFACT_AXES["script"]},
            "retest": "Read the revised opening and check that beat 20 delivers the promise.",
        }
        self.audio = {"id": "mix", "kind": "audio", "state": "not_generated", "reason": "Silent proof"}
        self.ledger = {"scope": "Assembly proof", "audience": "High school", "artifacts": [self.script, self.audio]}

    def test_missing_audio_counts_as_unscored(self):
        report = summarize(self.ledger)
        self.assertEqual(report["counts"]["not_generated"], 1)
        self.assertNotIn("average", report["artifacts"][1])
        self.audio["ratings"] = {}
        with self.assertRaisesRegex(ValueError, "no ratings"):
            summarize(self.ledger)

    def test_rehooks_and_variety_are_independent(self):
        self.script["ratings"]["hook"]["score"] = 5
        self.script["ratings"]["rehooks"]["score"] = 2
        self.script["ratings"]["variety"]["score"] = 2
        row = summarize(self.ledger)["artifacts"][0]
        self.assertEqual(row["status"], "revise")
        self.assertEqual(row["below_floor"], ["rehooks", "variety"])

    def test_require_complete_axis_set(self):
        del self.script["ratings"]["payoff"]
        with self.assertRaisesRegex(ValueError, "each axis"):
            summarize(self.ledger)

    def test_compare_same_scope_and_kind(self):
        before = summarize(copy.deepcopy(self.ledger))
        self.script["ratings"]["payoff"]["score"] = 5
        self.assertEqual(summarize(self.ledger, before)["artifacts"][0]["axis_change"]["payoff"], 0.5)
        self.ledger["scope"] = "Final master"
        with self.assertRaisesRegex(ValueError, "scope stable"):
            summarize(self.ledger, before)

    def test_required_narration_windows_cannot_disappear_on_retest(self):
        pending = {"id": "opening.voice", "kind": "narration", "state": "pending",
                   "reason": "Listen to the recorded opening with picture."}
        self.ledger["required_ids"] = [self.script["id"], pending["id"]]
        self.ledger["artifacts"].append(pending)
        before = summarize(self.ledger)
        self.assertIn("opening.voice — pending", retest_checklist(before))
        self.ledger["required_ids"] = [self.script["id"]]
        self.ledger["artifacts"].remove(pending)
        with self.assertRaisesRegex(ValueError, r"Missing required reviews: opening\.voice"):
            summarize(self.ledger, before)

    def test_clear_but_redundant_explainer_beat_needs_rewrite(self):
        beat = {"kind": "script_beat", "state": "scored", "id": "brake",
                "evidence": "00:03, wheel stops", "retest": "Explain friction and heat",
                "ratings": {axis: {"score": 5, "observation": "Clear opening"}
                            for axis in ARTIFACT_AXES["script_beat"]}}
        beat["ratings"]["added_value"] = {"score": 3, "observation": "Only says the wheel stops"}
        self.ledger["artifacts"].append(beat)
        self.assertEqual(summarize(self.ledger)["artifacts"][-1]["below_floor"], ["added_value"])

    def test_retest_includes_weak_script_beat_and_above_floor_voice_regression(self):
        beat = {
            "id": "chapter-2.script", "kind": "script_beat", "state": "scored",
            "evidence": "script.md:35", "retest": "Lead with the unanswered heat question.",
            "ratings": {axis: {"score": 4, "observation": "Chapter 2 transition"}
                        for axis in ARTIFACT_AXES["script_beat"]},
        }
        voice = {
            "id": "chapter-2.voice", "kind": "narration", "state": "scored",
            "evidence": "narrated-proof.mp4#02:16–02:31",
            "ratings": {axis: {"score": 5, "observation": "02:16–02:31, reviewed"}
                        for axis in ARTIFACT_AXES["narration"]},
        }
        self.ledger["artifacts"].extend([beat, voice])
        before = summarize(copy.deepcopy(self.ledger))
        beat["ratings"]["story_progress"].update(score=2, observation="Line 35 repeats the setup.")
        voice["ratings"]["variety"].update(score=4.5, observation="02:20 and 02:24 have the same stress.")
        retests = retest_checklist(summarize(self.ledger, before))
        self.assertIn("story_progress (2/5)", retests)
        self.assertIn("Lead with the unanswered heat question.", retests)
        self.assertIn("chapter-2.voice — variety (4.5/5)", retests)
        self.assertIn("02:20 and 02:24", retests)

    def add_scene_review(self):
        scene = {
            "id": "wake", "kind": "scene_interaction", "state": "scored", "evidence": "proof.mp4#00:14–00:18",
            "ratings": {axis: {"score": 5, "observation": "00:14, wake follows the hull"}
                        for axis in ARTIFACT_AXES["scene_interaction"]},
        }
        self.ledger["artifacts"].append(scene)
        self.ledger["render_sha256"] = "a" * 64
        return scene

    def test_scene_review_requires_exact_render_and_is_retained_as_required(self):
        scene = self.add_scene_review()
        with self.assertRaisesRegex(ValueError, "reviewed render"):
            summarize(self.ledger, render_sha256="b" * 64)
        before = summarize(self.ledger, render_sha256=self.ledger["render_sha256"])
        self.assertIn(scene["id"], before["required_ids"])
        self.ledger["artifacts"].remove(scene)
        with self.assertRaisesRegex(ValueError, "Missing required reviews: wake"):
            summarize(self.ledger, before)

    def test_scene_half_point_floor_and_explicit_axis_exclusion(self):
        scene = self.add_scene_review()
        del scene["ratings"]["contact"]
        with self.assertRaisesRegex(ValueError, "each axis"):
            summarize(self.ledger, render_sha256=self.ledger["render_sha256"])
        scene["not_applicable_axes"] = {"contact": "This shot isolates a wind effect before any object contact."}
        scene["ratings"]["reaction_origin"]["score"] = 4.5
        scene["ratings"]["reaction_timing_and_settling"]["score"] = 4
        scene["retest"] = "Check that the motion starts with the gust."
        report = summarize(self.ledger, render_sha256=self.ledger["render_sha256"])
        self.assertEqual(report["artifacts"][-1]["below_floor"], ["reaction_timing_and_settling"])
        self.assertIn("Check that the motion starts with the gust.", retest_checklist(report))

    def test_scene_regression_stays_open_until_restored(self):
        scene = self.add_scene_review()
        before = summarize(copy.deepcopy(self.ledger), render_sha256=self.ledger["render_sha256"])
        scene["ratings"]["reaction_origin"]["score"] = 4.5
        changed = summarize(copy.deepcopy(self.ledger), before, self.ledger["render_sha256"])
        repeat = summarize(copy.deepcopy(self.ledger), changed, self.ledger["render_sha256"])
        self.assertEqual(repeat["artifacts"][-1]["status"], "revise")
        self.assertIn("Restore reaction_origin to 5/5.", retest_checklist(repeat))
        scene["ratings"]["reaction_origin"]["score"] = 5
        fixed = summarize(self.ledger, repeat, self.ledger["render_sha256"])
        self.assertEqual(fixed["artifacts"][-1]["status"], "ready_for_review")
        self.assertEqual(retest_checklist(fixed), "# Artifact retests\n\nNo open retests.\n")

    def short_review(self, stage="script", voice="script"):
        def item(kind):
            return {**self.script, "id": kind, "kind": kind, "ratings": {
                key: {"score": 4.5, "observation": "00:02, tested opening"}
                for key in ARTIFACT_AXES[kind]}}
        appeal = item("virality")
        appeal["checks"] = {key: {"status": "reviewed", "evidence": "00:02 reviewed against plan"}
                            for key in SHORT_CHECKS}
        return {**self.ledger, "format": "Shorts", "stage": stage, "render_sha256": "abc",
                "artifacts": [item(voice), appeal, item("video_quality")]}

    def test_quality_cannot_be_averaged_away(self):
        ledger = self.short_review()
        picture = ledger["artifacts"][-1]
        picture["ratings"]["level"]["score"] = 4
        report = summarize(ledger, None, "abc")
        self.assertEqual(report["artifacts"][-1]["average"], 4.425)
        self.assertEqual(report["short_gate"], "revise")
        ledger["artifacts"].pop()
        with self.assertRaisesRegex(ValueError, "video_quality"):
            summarize(ledger, None, "abc")

    def test_weighted_short_examples_and_floor(self):
        self.assertEqual(sum(VIRALITY_WEIGHTS.values()), 100)
        ledger = self.short_review()
        ratings = ledger["artifacts"][1]["ratings"]
        ratings["share_save"]["score"] = 5
        ratings["replay"]["score"] = 4
        report = summarize(ledger, None, "abc")
        self.assertEqual(report["artifacts"][1]["average"], 4.525)
        self.assertEqual(report["short_gate"], "revise")
        self.assertEqual(report["artifacts"][0]["average"], 4.5)
        ratings["first_three_seconds"]["score"] = ratings["ending"]["score"] = 5
        self.assertEqual(summarize(ledger, None, "abc")["artifacts"][1]["weighted_score"], 4.625)
        ratings["scroll_stop"]["score"] = ratings["retention"]["score"] = 4
        self.assertEqual(summarize(ledger, None, "abc")["short_gate"], "revise")

    def test_checks_require_evidence_and_flag_revisions(self):
        ledger = self.short_review("master", "narration")
        checks = ledger["artifacts"][1]["checks"]
        checks["channel_history"] = {"status": "unavailable", "evidence": "No comparable uploads"}
        self.assertEqual(summarize(ledger, None, "abc")["short_gate"], "pass")
        checks["loop"]["status"] = "revise"
        report = summarize(ledger, None, "abc")
        self.assertEqual(report["short_gate"], "revise")
        self.assertIn("loop", retest_checklist(report))
        checks["loop"]["evidence"] = ""
        with self.assertRaisesRegex(ValueError, "loop"):
            summarize(ledger, None, "abc")
        del checks["loop"]
        with self.assertRaisesRegex(ValueError, "Shorts checks"):
            summarize(ledger, None, "abc")

    def test_shorts_independent_means_and_boundary(self):
        for index in (0, 1):
            ledger = self.short_review()
            self.assertEqual(summarize(ledger, None, "abc")["short_gate"], "pass")
            for rating in ledger["artifacts"][1-index]["ratings"].values():
                rating["score"] = 5
            ledger["artifacts"][index]["ratings"][("clarity", "ending")[index]]["score"] = 4
            report = summarize(ledger, None, "abc")
            self.assertEqual(report["short_gate"], "revise")
            self.assertIn("below 4.5", retest_checklist(report))

    def test_shorts_missing_changed_or_pending(self):
        ledger = self.short_review()
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            summarize(ledger, None, "changed")
        ledger["artifacts"].pop(1)
        with self.assertRaisesRegex(ValueError, "virality"):
            summarize(ledger, None, "abc")
        ledger["artifacts"].append(dict(id="appeal", kind="virality", state="pending", reason="unseen"))
        with self.assertRaisesRegex(ValueError, "virality"):
            summarize(ledger, None, "abc")

    def test_shorts_require_heard_master_and_opening(self):
        ledger = self.short_review("master")
        with self.assertRaisesRegex(ValueError, "narration"):
            summarize(ledger, None, "abc")
        ledger["voiceless"] = True
        self.assertEqual(summarize(ledger, None, "abc")["short_gate"], "pass")
        ledger = self.short_review("master", "narration")
        ratings = ledger["artifacts"][1]["ratings"]
        ratings["first_three_seconds"]["score"] = 4
        ratings["ending"]["score"] = 5
        self.assertEqual(summarize(ledger, None, "abc")["short_gate"], "revise")
