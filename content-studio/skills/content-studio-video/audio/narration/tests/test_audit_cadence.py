"""Cadence regression: a legal cue span cannot conceal inserted dead air."""

import importlib.util
import math
from pathlib import Path
import shutil
import struct
import tempfile
import unittest
import wave


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_cadence.py"
SPEC = importlib.util.spec_from_file_location("audit_cadence", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def wav(path: Path, sections: list[tuple[float, bool]]) -> None:
    with wave.open(str(path), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(16000)
        for duration, voiced in sections:
            frames = [int(10000 * math.sin(2 * math.pi * 440 * i / 16000)) if voiced else 0
                      for i in range(round(duration * 16000))]
            target.writeframes(struct.pack(f"<{len(frames)}h", *frames))


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
class CadenceAuditTests(unittest.TestCase):
    def test_paragraph_breaks_follow_audible_speech(self):
        with tempfile.TemporaryDirectory() as scratch:
            take = Path(scratch) / "voice.wav"
            wav(take, [(.2, False), (.6, True), (.2, False)])

            def cue(i, start, paragraph):
                return dict(id=i, start=start, visual_end=start + 1,
                            raw_wav=str(take), placed_wav=str(take), paragraph=paragraph)

            first = cue("a", 0, "question")
            for start, group, passes in [(1.35, "question", True), (4, "question", False),
                                         (12, "new", True), (.4, "question", False),
                                         (1.7, "question", False)]:
                with self.subTest(start=start):
                    # A .7s file gap also contains .4s of recorded quiet.
                    report = MODULE.audit({"cues": [first, cue("b", start, group)]})
                    self.assertEqual(report["status"] == "pass", passes)
            with self.assertRaisesRegex(ValueError, "paragraph"):
                MODULE.audit({"cues": [first, cue("b", 4, " ")]})
            report = MODULE.audit({"cues": [first, cue("b", 4, "other"),
                                             cue("c", 8, "question")]})
            self.assertIn("noncontiguous_paragraph", report["failures"][0]["flags"])

    def test_actual_master_beats_good_looking_timestamps(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            take, master = root / "take.wav", root / "master.wav"
            wav(take, [(.6, True)])
            cues = [dict(id=str(i), paragraph="one", start=start, visual_end=start+1,
                         raw_wav=str(take)) for i, start in enumerate((0, 3))]
            wav(master, [(.6, True), (2.4, False), (.6, True)])
            report = MODULE.audit(dict(cues=cues, master=str(master)))
            self.assertIn("interrupted_paragraph", report["failures"][0]["flags"])
            with self.assertRaisesRegex(ValueError, "gap"):
                MODULE.check_track(master, cues)
            cues[1]["paragraph"] = "two"
            self.assertEqual(MODULE.check_track(master, cues), [2.4])
            cues[1].update(start=.9, paragraph="one")
            wav(master, [(.6, True), (.3, False), (.6, True)])
            self.assertEqual(MODULE.check_track(master, cues), [.3])

    def test_rejects_silence_inserted_inside_a_fitting_cue(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            raw = root / "raw.wav"
            padded = root / "padded.wav"
            second = root / "second.wav"
            wav(raw, [(.5, True), (.1, False), (.5, True)])
            wav(padded, [(.5, True), (1.6, False), (.5, True)])
            wav(second, [(1, True)])
            report = MODULE.audit({"cues": [
                {"id": "a", "paragraph": "a", "start": 0, "visual_end": 3, "raw_wav": str(raw),
                 "placed_wav": str(padded)},
                {"id": "b", "paragraph": "b", "start": 4, "visual_end": 5.5, "raw_wav": str(second),
                 "placed_wav": str(second)},
            ]})
            self.assertEqual(report["status"], "fail")
            self.assertIn("added_internal_silence", report["cues"][0]["flags"])
            self.assertIn("long_internal_pause", report["cues"][0]["flags"])
            self.assertNotIn("intercue_gap", report["cues"][1]["flags"])

    def test_accepts_natural_takes_with_scene_fit_and_audible_gap(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            take = root / "take.wav"
            wav(take, [(.5, True), (.2, False), (.5, True)])
            report = MODULE.audit({"cues": [
                {"id": "a", "paragraph": "a", "start": 0, "visual_end": 1.5,
                 "raw_wav": str(take), "placed_wav": str(take)},
                {"id": "b", "paragraph": "b", "start": 3, "visual_end": 4.5,
                 "raw_wav": str(take), "placed_wav": str(take)},
            ]})
            self.assertEqual(report["status"], "pass")
            self.assertEqual(report["failures"], [])

    def test_long_intercue_pause_is_allowed_unless_the_brief_sets_a_limit(self):
        with tempfile.TemporaryDirectory() as scratch:
            take = Path(scratch) / "take.wav"
            wav(take, [(1, True)])
            manifest = {"cues": [
                {"id": "a", "paragraph": "a", "start": 0, "visual_end": 2,
                 "raw_wav": str(take), "placed_wav": str(take)},
                {"id": "b", "paragraph": "b", "start": 12, "visual_end": 14,
                 "raw_wav": str(take), "placed_wav": str(take)},
            ]}
            ungrouped = [dict(row) for row in manifest["cues"]]
            for row in ungrouped:
                del row["paragraph"]
            with self.assertRaisesRegex(ValueError, "paragraph"):
                MODULE.audit({"cues": ungrouped})
            open_pause = MODULE.audit(manifest)
            self.assertEqual(open_pause["status"], "pass")
            self.assertAlmostEqual(open_pause["gaps"][0]["seconds"], 11, places=1)
            capped_pause = MODULE.audit(manifest, max_gap=5)
            self.assertEqual(capped_pause["status"], "fail")
            self.assertIn("intercue_gap", capped_pause["cues"][1]["flags"])

    def test_rejects_natural_take_with_delayed_final_word(self):
        with tempfile.TemporaryDirectory() as scratch:
            take = Path(scratch) / "late-word.wav"
            wav(take, [(2.0, True), (.82, False), (.25, True)])
            report = MODULE.audit({"cues": [
                {"id": "late", "start": 0, "visual_end": 4,
                 "raw_wav": str(take), "placed_wav": str(take)},
            ]})
            self.assertEqual(report["status"], "fail")
            self.assertIn("late_word_pause", report["cues"][0]["flags"])
            self.assertNotIn("added_internal_silence", report["cues"][0]["flags"])


if __name__ == "__main__":
    unittest.main()
