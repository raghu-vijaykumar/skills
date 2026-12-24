"""Check the reusable vlog narration stance and repetition screening."""

import importlib.util
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "narrative_gate.py"
spec = importlib.util.spec_from_file_location("narrative_gate", SOURCE)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class NarrativeGateTests(unittest.TestCase):
    def test_first_person_means_direct_experience_even_with_we(self):
        for line in ("ಅದರ ಮೇಲೆ ನಕ್ಷತ್ರದ ಥರ ಕಾಣುತ್ತಲ್ಲಾ ಅಂತ ಅಲ್ಲೇ ಮಾತಾಡ್ಕೊಳ್ತಾ ಇದ್ವಿ.",
                     "We were talking about how those dots look like stars.",
                     "The vlogger notices white spots on the cow."):
            script = {"segments": [{"id": "cow", "text": line}]}
            self.assertIn("conversation_recap", {x["kind"] for x in gate.audit(script, {})["findings"]})
            script["narration_perspective"] = "third_person"
            self.assertFalse(gate.viewpoint_findings(script))

    def test_keep_direct_address_and_other_peoples_claims(self):
        for line in ("ಈ ಹಸುವಿನ ಮೈ ಮೇಲಿರೋ ಚುಕ್ಕೆಗಳನ್ನ ನೋಡಿ. ನನಗಂತೂ ನಕ್ಷತ್ರಗಳ ಥರ ಕಾಣಿಸ್ತಿವೆ.",
                     "Look at those dots. They look like stars to me!",
                     "The seller says we can exchange this pair tomorrow.",
                     "ಒಂದು ಕ್ಯಾಂಡಿಗೆ ಹತ್ತು ರೂಪಾಯಿ ಅಂತ ಬೋರ್ಡ್ ಮೇಲಿದೆ."):
            self.assertEqual(gate.audit({"segments": [{"text": line}]}, {})["findings"], [])

    def test_single_visible_action_in_english_or_kannada(self):
        for line in ("I'm waving my hand.", "We are standing in the queue.",
                     "ನಾನು ಕೈ ಬೀಸ್ತಾ ಇದ್ದೀನಿ.", "ನಾವು ಕ್ಯೂನಲ್ಲಿ ನಿಂತಿದ್ದೀವಿ."):
            result = gate.audit({"segments": [{"text": line}]}, {})
            self.assertIn("visible_action_only", {f["kind"] for f in result["findings"]}, line)
        # A gesture can have a narrative consequence.
        self.assertEqual(gate.audit({"segments": [
            {"text": "I’m waving because this is the last bus home."}]}, {})["status"], "pass")

    def test_itinerary_requires_spoken_stops_and_purposes_in_opening(self):
        for opening in ("We planned to visit three places.",
                        "ನಾವು ಮೂರು ಕಡೆ ಹೋಗಿ ಬರೋಣ ಅಂತ ಪ್ಲಾನ್ ಮಾಡಿದ್ವಿ."):
            self.assertEqual(gate.audit({"segments": [{"text": opening}]}, {})["findings"][0]["kind"],
                             "count_only_opening")
        context = {"opening_stops": [{"name": "ತಲಕಾಡ", "purpose": "ಕಾವೇರಿ"},
                                     {"name": "Hill", "purpose": "shrine"}]}
        script = {"segments": [{"text": "We planned two stops.", "notes": "Hill shrine"},
                               {"text": "ತಲಕಾಡಲ್ಲಿ ಕಾವೇರಿ ದಡಕ್ಕೆ."},
                               {"text": "Next, Hill."}, {"text": "Hill shrine"}]}
        self.assertEqual(gate.audit(script, context)["findings"][0]["kind"], "missing_stop_purpose")
        script["segments"][2]["text"] = "Next, the shrine on Hill."
        self.assertEqual(gate.audit(script, context)["status"], "pass")

    def test_creator_correction_flags_old_show_narration(self):
        script = {"segments": [
            {"id": "s1", "chapter": "show", "text": "Fast Live wasn't our favourite stop."},
            {"id": "s2", "chapter": "show", "text": "Now you see us walking past the arena."},
        ]}
        context = {"creator_stances": [
            {"subject": "FAST LIVE", "aliases": ["Fast Live", "the show"], "stance": "liked"}]}
        report = gate.audit(script, context)
        self.assertEqual(report["status"], "review")
        self.assertIn("creator_stance_conflict", {item["kind"] for item in report["findings"]})
        self.assertIn("literal_action", {item["kind"] for item in report["findings"]})

    def test_repeated_chapter_time_moral_is_surfaced(self):
        cues = [{"id": f"g{index}", "chapter": "market",
                 "text": f"The market took more time and our time was running out at stall {index}."}
                for index in range(6)]
        report = gate.audit({"segments": cues}, {"allowed_repeated_terms": ["market"]})
        self.assertTrue(any(item.get("term") == "time" for item in report["findings"]))

    def test_disliked_stop_flags_positive_narration(self):
        script = {"segments": [
            {"id": "s1", "chapter": "show", "text": "We enjoyed the stunt show."},
        ]}
        context = {"creator_stances": [
            {"subject": "stunt show", "aliases": ["stunt show"], "stance": "disliked"}]}
        report = gate.audit(script, context)
        self.assertIn("creator_stance_conflict", {item["kind"] for item in report["findings"]})

    def test_later_creator_correction_supersedes_older_stance(self):
        context = {"creator_stances": [
            {"subject": "stunt show", "stance": "disliked"},
            {"subject": "stunt show", "stance": "liked"},
        ]}
        script = {"segments": [{"id": "s1", "text": "We enjoyed the stunt show."}]}
        report = gate.audit(script, context)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["creator_stances_used"], [
            {"subject": "stunt show", "stance": "liked"}])

    def test_distinct_scene_led_script_passes_mechanical_checks(self):
        script = {"segments": [
            {"id": "a", "chapter": "market", "text": "The entrance opens into a long street of stalls."},
            {"id": "b", "chapter": "market", "text": "Lighting changes how a gem appears."},
            {"id": "c", "chapter": "market", "text": "Fragrance develops after its first note."},
            {"id": "d", "chapter": "market", "text": "A carved pattern reveals careful repetition."},
            {"id": "e", "chapter": "market", "text": "The final gate brings the journey to a close."},
        ]}
        self.assertEqual(gate.audit(script, {})["status"], "pass")

    def test_cli_binds_pass_to_exact_script_and_creator_context(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            script = root / "voiceover.json"
            context = root / "context.json"
            output = root / "screen.json"
            script.write_text(json.dumps({"segments": [
                {"id": "a", "text": "A new place gave us a question."}]}),
                encoding="utf-8")
            context.write_text(json.dumps({"creator_stances": []}), encoding="utf-8")
            subprocess.run([sys.executable, str(SOURCE), "--script", str(script),
                            "--creator-context", str(context), "--out", str(output)],
                           check=True, capture_output=True)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["script_sha256"], hashlib.sha256(script.read_bytes()).hexdigest())
            self.assertEqual(report["creator_context_sha256"],
                             hashlib.sha256(context.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
