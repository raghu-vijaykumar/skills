"""Verify a broad narration survey binds rendered evidence to its master."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from survey_narrated_master import build


class NarratedMasterSurveyTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg and FFprobe")
    def test_bound_samples_and_stale_cue_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "film.mp4"
            subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                            "-f", "lavfi", "-i", "color=black:s=320x180:r=24:d=1",
                            "-f", "lavfi", "-i", "color=white:s=320x180:r=24:d=1",
                            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0", str(video)],
                           check=True, capture_output=True)
            digest = hashlib.sha256(video.read_bytes()).hexdigest()
            cues = root / "events.json"
            cues.write_text(json.dumps({"master_sha256": digest, "events": [
                {"id": "before", "world": "test", "word": "black", "sample_frame": 4},
                {"id": "after", "world": "test", "word": "white", "sample_frame": 29},
            ]}), encoding="utf-8")
            output = root / "survey"
            report = build(video, cues, output, workers=1)
            self.assertTrue(report["cues_master_match"])
            self.assertEqual(report["master_sha256"], digest)
            self.assertEqual([row["requested_frame"] for row in report["samples"]], [4, 29])
            self.assertTrue((output / "contact-01.jpg").is_file())
            values = []
            for row in report["samples"]:
                frame = output / row["file"]
                self.assertEqual(row["sha256"], hashlib.sha256(frame.read_bytes()).hexdigest())
                with Image.open(frame) as image:
                    values.append(image.convert("L").getpixel((320, 180)))
            self.assertLess(values[0], 25)
            self.assertGreater(values[1], 225)

            data = json.loads(cues.read_text(encoding="utf-8"))
            data["master_sha256"] = "0" * 64
            cues.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Cue master hash differs"):
                build(video, cues, root / "rejected", workers=1)
            self.assertFalse((root / "rejected").exists())
            stale = build(video, cues, root / "stale", allow_stale_cues=True, workers=1)
            self.assertFalse(stale["cues_master_match"])


if __name__ == "__main__":
    unittest.main()
