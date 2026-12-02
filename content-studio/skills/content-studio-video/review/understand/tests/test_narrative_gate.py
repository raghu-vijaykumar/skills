"""Check the reusable vlog narration stance and repetition screening."""

import importlib.util
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "narrative_gate.py"
spec = importlib.util.spec_from_file_location("narrative_gate", SOURCE)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class NarrativeGateTests(unittest.TestCase):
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

    def test_distinct_scene_led_script_passes_mechanical_checks(self):
        script = {"segments": [
            {"id": "a", "chapter": "market", "text": "The entrance opens into a long street of stalls."},
            {"id": "b", "chapter": "market", "text": "Lighting changes how a gem appears."},
            {"id": "c", "chapter": "market", "text": "Fragrance develops after its first note."},
            {"id": "d", "chapter": "market", "text": "A carved pattern reveals careful repetition."},
            {"id": "e", "chapter": "market", "text": "The final gate brings the journey to a close."},
        ]}
        self.assertEqual(gate.audit(script, {})["status"], "pass")


if __name__ == "__main__":
    unittest.main()
