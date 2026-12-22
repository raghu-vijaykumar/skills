"""Verify the raw-folder default stops at an individual-clip handoff."""

import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "prepare_clips.py"


class PrepareClipsTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg unavailable")
    def test_raw_folder_handoff_does_not_join_or_autocut(self):
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch)
            for index, color in enumerate(("red", "blue"), start=1):
                source = folder / f"camera-{index}.mp4"
                made = subprocess.run([
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                    "-i", f"color=c={color}:s=320x180:r=10", "-f", "lavfi",
                    "-i", "anullsrc=channel_layout=stereo:sample_rate=48000", "-t", "1",
                    "-c:v", "mpeg4", "-c:a", "aac", "-shortest", str(source)],
                    capture_output=True, text=True)
                self.assertEqual(made.returncode, 0, made.stderr[-400:])
            # File identity distinguishes an in-place rename from a copied import bin.
            originals = {f.name: (f.stat().st_ino, f.read_bytes()) for f in folder.glob("*.mp4")}
            manual = folder / f"{folder.name}-manual-edit.mp4"
            manual.write_bytes(b"existing export")
            # Synthetic media is safe to process without a production approval.
            result = subprocess.run([sys.executable, str(SCRIPT), "--folder", str(folder),
                                     "--utc-offset", "+00:00", "--denoise", "off",
                                     "--speech-gain", "off", "--no-auto-tune"],
                                    capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-1400:])
            def check_import():
                with (folder / ".content-studio" / "_timeline.csv").open(newline="") as fh:
                    rows = list(csv.DictReader(fh))
                self.assertEqual({r["original_name"] for r in rows}, set(originals))
                self.assertEqual(len(rows), 2)
                self.assertFalse((folder / "original").exists())
                self.assertFalse((folder / "Kdenlive-Import").exists())
                self.assertEqual(manual.read_bytes(), b"existing export")
                self.assertEqual(sum(p.is_file() for p in folder.rglob("*.mp4")), 3)
                for index, row in enumerate(rows, 1):
                    path = folder / row["new_name"]
                    self.assertEqual(path.name, f"{index:03d} - {row['original_name']}")
                    self.assertEqual((path.stat().st_ino, path.read_bytes()), originals[row["original_name"]])
                    self.assertEqual(path.stat().st_nlink, 1)

            check_import()
            self.assertTrue((folder / ".content-studio" / "_timeline.csv").is_file())
            review = folder / ".content-studio" / "analysis" / "source-review"
            reports = list(review.rglob("report.json"))
            self.assertEqual(len(reports), 2)
            for report in reports:
                data = json.loads(report.read_text(encoding="utf-8"))
                self.assertEqual(data["status"], "analysis_only")
                self.assertEqual(data["delivery_timeline"]["status"],
                                 "pending_human_selection")
                self.assertTrue((report.parent / "review.csv").is_file())
            chosen = reports[0].parent / "review.csv"
            chosen.write_text(chosen.read_text(encoding="utf-8") + "# reviewed\n",
                              encoding="utf-8")
            repeated = subprocess.run([sys.executable, str(SCRIPT), "--folder", str(folder),
                                       "--utc-offset", "+00:00"],
                                      capture_output=True, text=True, timeout=120)
            self.assertEqual(repeated.returncode, 0, repeated.stderr[-500:])
            check_import()
            self.assertIn("# reviewed", chosen.read_text(encoding="utf-8"))
            self.assertFalse([item for item in review.rglob("*.mp4") if item.is_file()])
            self.assertFalse(list((folder / ".content-studio" / "processed-clips").rglob("processed.*")))
            self.assertFalse(list(folder.glob("*-preprocessed.mp4")))
            self.assertFalse(list(folder.glob("*-rough-cut.mp4")))
            self.assertFalse(list(folder.glob("*-final.mp4")))


if __name__ == "__main__":
    unittest.main()
