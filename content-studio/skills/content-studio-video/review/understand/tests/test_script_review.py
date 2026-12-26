"""The default narration review must be complete before voice generation."""

import importlib.util
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
spec = importlib.util.spec_from_file_location("script_review", SCRIPTS / "script_review.py")
reviewer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reviewer)


class ScriptReviewTests(unittest.TestCase):
    def script(self):
        return {"source_sha256": "p" * 64, "segments": [
            {"id": "a", "paragraph": "question", "chapter": "opening", "start": 0, "end": 4,
             "text": "What will we discover here?"},
            {"id": "b", "paragraph": "question", "chapter": "opening", "start": 5, "end": 9,
             "text": "The first answer changes our plan."},
            {"id": "c", "paragraph": "craft", "chapter": "market", "start": 10, "end": 14,
             "text": "We found another kind of craft."},
            {"id": "d", "paragraph": "craft", "chapter": "market", "start": 15, "end": 19,
             "text": "That discovery made the evening memorable."},
        ]}

    def scene(self):
        cues = []
        for segment in self.script()["segments"]:
            cues.append({
                "id": segment["id"], "start": segment["start"],
                "end": segment["end"], "visual_start": segment["start"],
                "visual_end": segment["end"], "visual_description": "Reviewed picture beat",
                "scene_match": "match",
                "frames": [{"role": role, "path": f"{segment['id']}-{role}.jpg"}
                           for role in ("before", "start", "middle", "end", "after")],
            })
        return {"script_sha256": "s" * 64, "picture_sha256": "p" * 64,
                "cues": cues}

    def reviewed(self):
        card = reviewer.prepare(self.script(), "s" * 64, "r" * 64,
                                "n" * 64, "c" * 64, "p" * 64)
        card["creator_context"] = "The creator liked both locations."
        card["language_plan"] = "Conversational English with original place names."
        card["strongest_chapter"] = "opening"
        for row, adds in zip(card["cue_value"], [
                "Sets up the mystery of the visit", "Explains why the route changed",
                "Contrasts two techniques", "Pays off the original question"]):
            row.update(kind="story", adds=adds)
        for chapter in card["chapters"]:
            chapter.update(viewer_question="What will this place reveal?",
                           new_information="A verified craft fact advances the visit.",
                           experience_or_mechanism="The creator's observed experience.",
                           payoff="The visit answers the opening curiosity.",
                           evidence="Boundary, middle and ending frames reviewed.",
                           research_attempt="Searched the named place on its official site.",
                           research_outcome="sourced",
                           research_sources=[{
                               "url": "https://example.org/official-place",
                               "supports": "General place context, not a personal action.",
                               "version_or_date": "Visit edition checked",
                               "cue_ids": [chapter["cue_ids"][0]],
                           }])
            if chapter["id"] != "opening":
                chapter["comparison_to_strongest"] = "Adds a distinct discovery after the opening."
        for rating in card["ratings"].values():
            rating.update(score=4.6, evidence="Cues a–d advance the visit without literal filler.",
                          cue_ids=["a", "d"])
        return card

    def audit(self, card):
        return reviewer.audit(self.script(), self.scene(), self.screen(), card,
                              script_hash="s" * 64, scene_hash="r" * 64,
                              screen_hash="n" * 64, context_hash="c" * 64)

    def screen(self):
        return {"status": "pass", "cue_count": 4,
                "script_sha256": "s" * 64,
                "creator_context_sha256": "c" * 64, "findings": []}

    def test_missing_or_reopened_paragraph_stops_review(self):
        script = self.script()
        script["segments"][1].pop("paragraph")
        script["segments"][3]["paragraph"] = "question"
        self.script = lambda: script
        errors = self.audit(self.reviewed())["errors"]
        self.assertTrue(any("nonempty paragraph" in e for e in errors))
        self.assertTrue(any("must be contiguous" in e for e in errors))

    def test_complete_scene_bound_review_passes_default_45_gate(self):
        report = self.audit(self.reviewed())
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["average"], 4.6)
        self.assertEqual(report["cue_count"], 4)

    def test_hook_and_unrounded_average_are_independent_floors(self):
        card = self.reviewed()
        hook = card["ratings"]["opening_hook"]
        hook["score"] = 4.49
        self.assertEqual(self.audit(card)["status"], "fail")
        hook.update(score=5, cue_ids=["a"])
        self.assertEqual(self.audit(card)["status"], "fail")
        hook["cue_ids"].append("d")
        for item in card["ratings"].values():
            item["score"] = 4.5
        self.assertEqual(self.audit(card)["status"], "pass")
        card["ratings"]["variety"]["score"] = 4.499
        self.assertEqual(self.audit(card)["status"], "fail")

    def test_high_average_cannot_hide_filler_or_missing_cue_review(self):
        for patch in ({"kind": "visible_action"}, {"adds": ""}, {"adds": "Reviewed picture beat"},
                      {"adds": "What will we discover here?"}, {"kind": "pending"}):
            card = self.reviewed()
            card["cue_value"][0].update(patch)
            self.assertEqual(self.audit(card)["status"], "fail")
        card = self.reviewed()
        card["cue_value"].pop()
        self.assertEqual(self.audit(card)["status"], "fail")

    def test_external_claim_needs_a_source_for_that_cue(self):
        for kind in ("fact", "folklore"):
            card = self.reviewed()
            card["cue_value"][1]["kind"] = kind
            self.assertEqual(self.audit(card)["status"], "fail")
            card["chapters"][0]["research_sources"][0]["cue_ids"].append("b")
            self.assertEqual(self.audit(card)["status"], "pass")

    def test_low_score_and_unresolved_issue_stop_synthesis(self):
        card = self.reviewed()
        card["ratings"]["added_value"]["score"] = 3.5
        card["unresolved"] = ["c: repeats visible shopping action"]
        report = self.audit(card)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("axis floor" in item for item in report["errors"]))
        self.assertTrue(any("resolve all" in item for item in report["errors"]))

    def test_missing_research_attempt_or_version_stops_review(self):
        card = self.reviewed()
        card["chapters"][1]["research_attempt"] = ""
        card["chapters"][1]["research_sources"][0]["version_or_date"] = ""
        report = self.audit(card)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("internet research attempt" in item for item in report["errors"]))
        self.assertTrue(any("version_or_date" in item for item in report["errors"]))

    def test_no_relevant_source_can_pass_with_reason_and_no_claim(self):
        card = self.reviewed()
        chapter = card["chapters"][1]
        chapter["research_outcome"] = "no_relevant_source"
        chapter["research_sources"] = []
        chapter["research_note"] = "No reliable source explains this filmed act; leave it to the show's sound."
        self.assertEqual(self.audit(card)["status"], "pass")

    def test_source_must_link_to_a_claim_and_chapter_cue(self):
        card = self.reviewed()
        card["chapters"][1]["research_sources"][0].update(
            url="search results", cue_ids=["a"])
        report = self.audit(card)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("direct URL" in item for item in report["errors"]))
        self.assertTrue(any("chapter cue IDs" in item for item in report["errors"]))

    def test_stale_review_and_missing_chapter_cue_fail(self):
        card = self.reviewed()
        card["script_sha256"] = "old"
        card["chapters"][1]["cue_ids"] = ["c"]
        report = self.audit(card)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("exact script" in item for item in report["errors"]))
        self.assertTrue(any("cover every cue" in item for item in report["errors"]))

    def test_malformed_chapter_returns_review_errors(self):
        card = self.reviewed()
        card["chapters"][1] = "not a chapter"
        report = self.audit(card)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("must be an object" in item for item in report["errors"]))

    def test_unreviewed_scene_blocks_high_editorial_score(self):
        card = self.reviewed()
        scene = self.scene()
        scene["cues"][2]["scene_match"] = "pending"
        report = reviewer.audit(self.script(), scene, self.screen(), card,
                                script_hash="s" * 64, scene_hash="r" * 64,
                                screen_hash="n" * 64, context_hash="c" * 64)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("picture and narration meaning" in item
                            for item in report["errors"]))

    def test_average_below_45_fails_even_when_each_axis_is_at_least_four(self):
        card = self.reviewed()
        for rating in card["ratings"].values():
            rating["score"] = 4.4
        report = self.audit(card)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("overall" in item for item in report["errors"]))

    def test_stale_or_failed_narrative_screen_stops_a_high_score(self):
        card = self.reviewed()
        screen = self.screen()
        screen["status"] = "review"
        report = reviewer.audit(self.script(), self.scene(), screen, card,
                                script_hash="s" * 64, scene_hash="r" * 64,
                                screen_hash="n" * 64, context_hash="c" * 64)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("narrative screen" in item for item in report["errors"]))

    def test_creator_correction_invalidates_older_scorecard(self):
        card = self.reviewed()
        report = reviewer.audit(self.script(), self.scene(), self.screen(), card,
                                script_hash="s" * 64, scene_hash="r" * 64,
                                screen_hash="n" * 64, context_hash="new" * 21 + "x")
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("latest creator context" in item for item in report["errors"]))

    def test_return_to_a_location_gets_a_distinct_chapter_id(self):
        segments = [{"id": "a", "chapter": "market"},
                    {"id": "b", "chapter": "show"},
                    {"id": "c", "chapter": "market"}]
        self.assertEqual([item["id"] for item in reviewer.chapter_groups(segments)],
                         ["market", "show", "market-2"])

    def test_prepare_and_check_cli_bind_the_saved_review(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            script_path = root / "script.json"
            scene_path = root / "scene.json"
            context_path = root / "context.json"
            screen_path = root / "screen.json"
            card_path = root / "review.json"
            report_path = root / "report.json"
            script_path.write_text(json.dumps(self.script()), encoding="utf-8")
            script_hash = hashlib.sha256(script_path.read_bytes()).hexdigest()
            scene = self.scene()
            scene["script_sha256"] = script_hash
            for cue in scene["cues"]:
                for frame in cue["frames"]:
                    (root / frame["path"]).write_bytes(b"synthetic frame evidence")
            scene_path.write_text(json.dumps(scene), encoding="utf-8")
            context_path.write_text(json.dumps({"creator_stances": []}), encoding="utf-8")
            screen = self.screen()
            screen["script_sha256"] = script_hash
            screen["creator_context_sha256"] = hashlib.sha256(
                context_path.read_bytes()).hexdigest()
            screen_path.write_text(json.dumps(screen), encoding="utf-8")
            common = ["--script", str(script_path), "--scene-review", str(scene_path),
                      "--narrative-screen", str(screen_path),
                      "--creator-context", str(context_path)]
            subprocess.run([sys.executable, str(SCRIPTS / "script_review.py"),
                            "prepare", *common, "--out", str(card_path)],
                           check=True, capture_output=True)
            card = json.loads(card_path.read_text(encoding="utf-8"))
            complete = self.reviewed()
            for field in ("creator_context", "language_plan", "strongest_chapter",
                          "chapters", "ratings", "cue_value"):
                card[field] = complete[field]
            card_path.write_text(json.dumps(card), encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPTS / "script_review.py"),
                            "check", *common, "--review", str(card_path),
                            "--out", str(report_path)], check=True, capture_output=True)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "pass")

            reviewer.verify_for_voice(script_path, report_path)
            context_path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "stale creator_context"):
                reviewer.verify_for_voice(script_path, report_path)
            script_path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "stale script"):
                reviewer.verify_for_voice(script_path, report_path)


if __name__ == "__main__":
    unittest.main()
