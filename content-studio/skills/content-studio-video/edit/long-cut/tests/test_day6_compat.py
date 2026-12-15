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


def media(path: Path, size: str = "160x90", duration: float = 1.2) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                    "-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(path)], check=True, capture_output=True)


def tagged_media(path: Path, *, hdr: bool, p3: bool = False) -> None:
    """Exercise the actual 8-bit SDR and 10-bit HLG FFmpeg filter paths."""
    codec = (["-c:v", "libx265", "-pix_fmt", "yuv420p10le",
              "-x265-params", "colorprim=bt2020:transfer=arib-std-b67:"
              "colormatrix=bt2020nc:log-level=error",
              "-color_primaries", "bt2020", "-color_trc", "arib-std-b67",
              "-colorspace", "bt2020nc"] if hdr else
             ["-c:v", "libx264", "-pix_fmt", "yuv420p",
              "-x264-params", ("colorprim=smpte432:transfer=bt709:colormatrix=smpte170m"
                               if p3 else "colorprim=bt709:transfer=bt709:colormatrix=bt709"),
              "-color_primaries", "smpte432" if p3 else "bt709",
              "-color_trc", "bt709",
              "-colorspace", "smpte170m" if p3 else "bt709",
              *(["-color_range", "pc"] if p3 else [])])
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=30:duration=1.2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=1.2",
                    *codec, "-c:a", "aac", "-shortest", str(path)],
                   check=True, capture_output=True)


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

    def test_mixed_extension_isolation_leaves_long_mp4_and_moves_short_mov(self):
        short_mov = self.original / "003 - IMG_3.MOV"
        long_mp4 = self.original / "004 - IMG_4.MP4"
        media(short_mov, duration=0.7)
        media(long_mp4, duration=3.5)
        with (self.internal / "_timeline.csv").open("a", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=["order", "new_name", "original_name"])
            writer.writerows([
                {"order": 3, "new_name": short_mov.name, "original_name": "IMG_3.MOV"},
                {"order": 4, "new_name": long_mp4.name, "original_name": "IMG_4.MP4"},
            ])
        result = compat.isolation(self.draft, "*", 3, self.excluded)
        self.assertEqual(result["excluded"], 3)
        self.assertTrue(long_mp4.is_file())
        self.assertTrue((self.internal / "live-captures-review" / short_mov.name).is_file())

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
        cache = Path(self.temp.name) / "render-cache"
        # A per-job reviewed floor overrides the normal conservative default.
        with patch.object(compat, "MIN_FREE_BYTES", 10**15), \
             patch.object(compat.shutil, "disk_usage", return_value=type("Space", (), {"free": 2 * 1024**3})()):
            result = compat.build(self.draft, self.review, 1920, 1080, 30,
                                  "blur", "hlg-to-bt709-mobius", out, cache,
                                  min_free_gib=1.5)
        self.assertEqual(result["sha256"], compat.digest(out))
        info = compat.probe(out)
        self.assertEqual((info["display_width"], info["display_height"]), (1920, 1080))
        self.assertTrue(info["audio"])
        self.assertTrue(out.with_suffix(".mp4.render.json").is_file())
        self.assertTrue((cache / "complete.txt").is_file())
        self.assertFalse((self.internal / "tmp").exists())

    def test_build_reserves_space_for_joined_master(self):
        selected = self.make_proposal()
        item = selected["sources"][0]
        item.update(source_decision="include", source_actor="human",
                    source_reviewer="Raghu", source_note="Keep the opening")
        item["candidates"][0].update(decision="keep", actor="human",
                                     reviewer="Raghu", review_note="Keep natural shot")
        self.review.write_text(json.dumps(selected), encoding="utf-8")
        out = self.internal / "long-cut" / "picture-v001.mp4"
        cache = Path(self.temp.name) / "render-cache"
        enough = type("Space", (), {"free": 10 * 1024**3})()
        exhausted = type("Space", (), {"free": 0})()
        with patch.object(compat, "MIN_FREE_BYTES", 0), \
             patch.object(compat.shutil, "disk_usage",
                          side_effect=[enough, enough, exhausted]):
            with self.assertRaisesRegex(ValueError, "estimated joined output"):
                compat.build(self.draft, self.review, 1920, 1080, 30,
                             "blur", "hlg-to-bt709-mobius", out, cache)
        self.assertTrue((cache / "0001.mp4").is_file())
        self.assertFalse(out.exists())

    def test_hdr_policy_rejects_unsupported_sources(self):
        sdr = {"color_transfer": "bt709", "color_primaries": "bt709",
               "color_space": "bt709", "pix_fmt": "yuv420p"}
        hlg = {"color_transfer": "arib-std-b67", "color_primaries": "bt2020",
               "color_space": "bt2020nc", "pix_fmt": "yuv420p10le"}
        self.assertEqual(compat.editing.output_color_policy([sdr, hlg]), "hlg")
        self.assertEqual(compat.editing.output_color_policy([sdr]), "sdr")
        dovi = {**hlg, "side_data_list": [{"side_data_type": "DOVI configuration record",
                                          "dv_profile": 8,
                                          "dv_bl_signal_compatibility_id": 4}]}
        self.assertEqual(compat.editing.output_color_policy([dovi]), "hlg")
        with self.assertRaisesRegex(compat.editing.EditError, "profile 8.4"):
            compat.editing.output_color_policy([{**dovi, "side_data_list": [
                {"side_data_type": "DOVI configuration record", "dv_profile": 5}]}])
        with self.assertRaisesRegex(compat.editing.EditError, "PQ HDR"):
            compat.editing.output_color_policy([{**hlg, "color_transfer": "smpte2084"}])
        with self.assertRaisesRegex(compat.editing.EditError, "unknown"):
            compat.editing.output_color_policy([{**sdr, "color_transfer": "unknown"}])

    def test_mixed_hdr_picture_is_ten_bit_hlg_after_join(self):
        encoder = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                                 capture_output=True, text=True)
        if "libx265" not in encoder.stdout:
            self.skipTest("libx265 required for HDR fixture")
        hlg = Path(self.temp.name) / "hlg.mp4"
        sdr = Path(self.temp.name) / "sdr.mp4"
        tagged_media(hlg, hdr=True)
        tagged_media(sdr, hdr=False)
        outputs = []
        for index, source in enumerate((hlg, sdr)):
            target = Path(self.temp.name) / f"normalized-{index}.mp4"
            compat.editing.normalized_segment(source, None, target,
                                              size=(160, 90), fit="blur",
                                              color_policy="hlg")
            outputs.append(target)
        joined = Path(self.temp.name) / "joined.mp4"
        compat.editing.join_normalized(outputs, joined, size=(160, 90),
                                       color_policy="hlg")
        duration, video, audio = compat.editing.probe(joined)
        self.assertTrue(audio)
        self.assertAlmostEqual(duration, 2.4, delta=.15)
        self.assertEqual(video["codec_name"], "hevc")
        self.assertEqual(video["pix_fmt"], "yuv420p10le")
        self.assertEqual(video["color_transfer"], "arib-std-b67")
        self.assertEqual(video["color_primaries"], "bt2020")
        self.assertEqual(video["color_space"], "bt2020nc")
        decoded = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i",
                                  str(joined), "-f", "null", "-"],
                                 capture_output=True, text=True)
        self.assertEqual(decoded.returncode, 0, decoded.stderr[-400:])

    def test_full_range_display_p3_sdr_insert_converts_to_hlg(self):
        source = Path(self.temp.name) / "display-p3.mp4"
        output = Path(self.temp.name) / "display-p3-hlg.mp4"
        tagged_media(source, hdr=False, p3=True)
        compat.editing.normalized_segment(source, None, output,
                                          size=(160, 90), fit="blur",
                                          color_policy="hlg")
        _, video, audio = compat.editing.probe(output)
        self.assertTrue(audio)
        self.assertEqual(video["pix_fmt"], "yuv420p10le")
        self.assertEqual(video["color_transfer"], "arib-std-b67")
        self.assertEqual(video["color_primaries"], "bt2020")


if __name__ == "__main__":
    unittest.main()
