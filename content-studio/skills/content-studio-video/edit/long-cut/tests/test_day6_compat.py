"""Exercise the Day 6 review gates and the real SDR picture-review encode."""

from __future__ import annotations

import csv
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "day6_compat.py"
SPEC = importlib.util.spec_from_file_location("day6_compat", SCRIPT)
compat = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(compat)


def media(path: Path, size: str = "160x90") -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                    "-t", "1.2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(path)], check=True, capture_output=True)


class Day6CompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.draft = Path(self.temp.name) / "draft"
        self.original = self.draft / "original"
        self.original.mkdir(parents=True)
        self.internal = self.draft / ".content-studio"
        self.internal.mkdir()
        self.video = self.original / "001 - IMG_1.MOV"
        self.live = self.original / "002 - IMG_2.MP4"
        media(self.video)
        media(self.live, "90x160")
        with (self.internal / "_timeline.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=["order", "new_name", "original_name"])
            writer.writeheader()
            writer.writerows([
                {"order": 1, "new_name": self.video.name, "original_name": "IMG_1.MOV"},
                {"order": 2, "new_name": self.live.name, "original_name": "IMG_2.MP4"},
            ])
        self.analysis = self.internal / "analysis" / "source-review" / "IMG_1.MOV"
        self.analysis.mkdir(parents=True)
        (self.analysis / "report.json").write_text(json.dumps({
            "source_sha256": compat.digest(self.video)}), encoding="utf-8")
        with (self.analysis / "review.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=["id", "start", "end", "score"])
            writer.writeheader()
            writer.writerow({"id": "blur-0001", "start": "0.1", "end": "0.3",
                             "score": "0.4"})
        self.excluded = self.internal / "analysis" / "long-cut" / "excluded-v001.json"
        self.proposal = self.internal / "analysis" / "long-cut" / "proposal-v001.json"
        self.review = self.internal / "analysis" / "long-cut" / "review-v001.json"

    def make_proposal(self):
        result = compat.isolation(self.draft, ".MP4", 3.25, self.excluded)
        self.assertEqual(result["excluded"], 1)
        with patch.object(compat, "scan_frames", return_value=([], [])):
            report = compat.scan(self.draft, self.excluded, 4, 1, 10, self.proposal)
        self.assertEqual(report["sources"], 1)
        self.assertEqual(report["candidates"], 1)
        shutil.copyfile(self.proposal, self.review)
        return json.loads(self.review.read_text(encoding="utf-8"))

    def test_isolate_preserves_bytes_and_resumes(self):
        original_hash = compat.digest(self.live)
        first = compat.isolation(self.draft, ".MP4", 3.25, self.excluded)
        second = compat.isolation(self.draft, ".MP4", 3.25, self.excluded)
        target = self.internal / "live-captures-review" / self.live.name
        self.assertFalse(self.live.exists())
        self.assertEqual(compat.digest(target), original_hash)
        self.assertEqual(first["excluded"], 1)
        self.assertTrue(second["resumed"])

    def test_review_requires_human_and_detects_tampering(self):
        selected = self.make_proposal()
        with self.assertRaisesRegex(ValueError, "Source still needs review"):
            compat.reviewed_sources(self.review)
        item = selected["sources"][0]
        item.update(source_decision="include", source_actor="human",
                    source_reviewer="Raghu", source_note="Keep the opening")
        candidate = item["candidates"][0]
        candidate.update(decision="keep", actor="human", reviewer="Raghu",
                         review_note="Intentional movement")
        self.review.write_text(json.dumps(selected), encoding="utf-8")
        _, sources = compat.reviewed_sources(self.review)
        self.assertEqual(len(sources), 1)
        selected["sources"][0]["candidates"][0]["start_s"] = 0.5
        self.review.write_text(json.dumps(selected), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Detector candidate changed"):
            compat.reviewed_sources(self.review)

    def test_build_keeps_camera_audio_and_1080p_canvas(self):
        selected = self.make_proposal()
        item = selected["sources"][0]
        item.update(source_decision="include", source_actor="human",
                    source_reviewer="Raghu", source_note="Keep the opening")
        item["candidates"][0].update(decision="keep", actor="human",
                                     reviewer="Raghu", review_note="Keep natural shot")
        self.review.write_text(json.dumps(selected), encoding="utf-8")
        out = self.internal / "long-cut" / "picture-v001.mp4"
        with patch.object(compat, "MIN_FREE_BYTES", 0):
            result = compat.build(self.draft, self.review, 1920, 1080, 30,
                                  "blur", "hlg-to-bt709-mobius", out)
        self.assertEqual(result["sha256"], compat.digest(out))
        info = compat.probe(out)
        self.assertEqual((info["display_width"], info["display_height"]), (1920, 1080))
        self.assertTrue(info["audio"])
        self.assertTrue(out.with_suffix(".mp4.render.json").is_file())


if __name__ == "__main__":
    unittest.main()
