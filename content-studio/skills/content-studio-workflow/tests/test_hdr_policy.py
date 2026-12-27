"""Regression coverage for masters derived from SDR proxies of HDR originals."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hdr_policy as hdr


class HDRTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.plan = dict(kind="edited", stage="edited-render", inputs=["proxy.mp4"],
                         deliverables=["final.mp4"], system_profile={}, steps=[])
        self.proxy = self.root / "proxy.mp4"
        self.proxy.touch()
        self.source = self.root / "original" / "a.mov"
        self.source.parent.mkdir()
        self.source.touch()

    def stream(self, path):
        return dict(path=str(path), size=0, modified_ns=str(path.stat().st_mtime_ns),
                    hdr=path != self.proxy, transfer="bt709" if path == self.proxy else "arib-std-b67",
                    primaries="bt2020", matrix="bt2020nc", format="yuv420p10le")

    def test_hidden_camera_blocks_sdr_and_retagged_proxy(self):
        with patch.object(hdr, "inspect", self.stream):
            self.plan["hdr_policy"] = hdr.inventory(self.root, self.plan)
        self.assertEqual(self.plan["hdr_policy"]["output_transfer"], "arib-std-b67")
        for args in (["-i", "proxy.mp4", "-color_trc", "arib-std-b67"],
                     ["-i", "original/a.mov", "-pix_fmt", "yuv420p"],
                     ["-i", "original/a.mov", "-vf", "tonemap=hable,format=yuv420p"]):
            self.plan["steps"] = [dict(id="S05", command=["ffmpeg", *args, "final.mp4"])]
            with self.assertRaisesRegex(ValueError, "SDR"):
                hdr.check(self.root, self.plan)
        self.plan["steps"] = [dict(id="S05", command=["ffmpeg", "-i", "original/a.mov", "-c:v", "copy", "final.mp4"])]
        hdr.check(self.root, self.plan)
        self.source.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "inventory changed"):
            hdr.check(self.root, self.plan)

    def test_twelve_bit_hdr_and_audio_only_handoff(self):
        self.plan["system_profile"]["sample"] = dict(hdr_or_dv=True, color_transfer="arib-std-b67",
                                                    pixel_format="yuv422p12le")
        with patch.object(hdr, "inspect", self.stream):
            self.plan["hdr_policy"] = hdr.inventory(self.root, self.plan)
            (self.root / "final.mp4").touch()
            with self.assertRaisesRegex(ValueError, "12-bit"):
                hdr.check(self.root, self.plan, True)
            self.plan["deliverables"] = ["voice.wav"]
            hdr.check(self.root, self.plan, True)

    def test_kdenlive_and_revision_folder(self):
        draft = self.root / ".content-studio" / "version"
        draft.mkdir(parents=True)
        other = self.root / "elsewhere.mp4"
        other.touch()
        (self.root / "film.kdenlive").write_text('<mlt><chain><property name="resource">elsewhere.mp4</property></chain></mlt>')
        self.assertEqual(set(hdr.sources(draft, self.plan)), {self.source, other})

    def test_mixed_transfers_require_decision_and_sdr_requires_request(self):
        self.plan["system_profile"]["sample"] = dict(hdr_or_dv=True, color_transfer="smpte2084")
        with patch.object(hdr, "inspect", self.stream):
            policy = self.plan["hdr_policy"] = hdr.inventory(self.root, self.plan)
        with self.assertRaisesRegex(ValueError, "HLG or PQ"):
            hdr.check(self.root, self.plan)
        policy["output_transfer"] = "smpte2084"
        hdr.check(self.root, self.plan)
        policy["mode"] = "explicit-sdr"
        with self.assertRaises(ValueError):
            hdr.check(self.root, self.plan)
        policy["creator_request"] = "Please deliver a tone-mapped SDR version."
        hdr.check(self.root, self.plan)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_exact_master_and_package_reject_sdr_or_eight_bit(self):
        def make(path, transfer, pix):
            trc = {"arib-std-b67": 18, "smpte2084": 16, "bt709": 1}[transfer]
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                            "testsrc2=size=64x64:rate=1", "-frames:v", "1", "-c:v", "libx265",
                            "-x265-params", "pools=1:log-level=error", "-pix_fmt", pix,
                            "-color_primaries", "bt2020", "-colorspace", "bt2020nc",
                            "-color_trc", transfer, "-bsf:v",
                            f"hevc_metadata=colour_primaries=9:transfer_characteristics={trc}:matrix_coefficients=9",
                            str(path)], check=True, capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(hdr.inspect(path)["transfer"], transfer)
        make(self.source, "arib-std-b67", "yuv420p10le")
        make(self.proxy, "bt709", "yuv420p")
        self.plan["hdr_policy"] = hdr.inventory(self.root, self.plan)
        final = self.root / "final.mp4"
        shutil.copyfile(self.source, final)
        hdr.check(self.root, self.plan, True)
        for transfer, pix in [("arib-std-b67", "yuv420p"), ("smpte2084", "yuv420p10le"), ("bt709", "yuv420p")]:
            make(final, transfer, pix)
            with self.assertRaisesRegex(ValueError, "HDR preservation failed"):
                hdr.check(self.root, self.plan, True)
        shutil.copyfile(self.source, final)
        folder = self.root / ".content-studio/preflight"
        folder.mkdir(parents=True)
        (folder / "plan.json").write_text(json.dumps(self.plan))
        p = subprocess.run([sys.executable, "-B", hdr.__file__, str(self.root), str(self.proxy)],
                           capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertIn(b"HDR preservation failed", p.stderr)
