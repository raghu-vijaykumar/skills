import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import intro


class IntroColourTest(unittest.TestCase):
    def test_hlg_is_not_converted_twice(self):
        lead = dict(transfer="arib-std-b67", primaries="bt2020",
                    matrix="bt2020nc", range="tv")
        self.assertNotIn("zscale", intro.hlg_intro_filter(lead, 320, 180))
        for bad in (dict(range="pc"), dict(transfer="smpte2084")):
            with self.assertRaises(ValueError):
                intro.hlg_intro_filter({**lead, **bad}, 320, 180)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_channel_white_and_main_picture(self):
        # Check actual encoded levels, since HLG tags alone missed a dim ident.
        def run(*args):
            return subprocess.check_output(["ffmpeg", "-v", "error", *map(str, args)])

        capabilities = run("-encoders") + run("-filters")
        if not all(name in capabilities for name in (b"libx265", b"libx264", b"zscale")):
            self.skipTest("needs x264, x265 and zscale")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logo, film = root / "logo.mp4", root / "film.mp4"
            run("-f", "lavfi", "-i", "color=white:s=160x90:d=0.8",
                "-vf", "scale=out_range=full", "-pix_fmt", "yuvj420p",
                "-colorspace", "bt470bg", "-c:v", "libx264", logo)
            run("-f", "lavfi", "-i", "color=gray:s=160x90:d=0.8",
                "-pix_fmt", "yuv420p10le", "-color_trc", "arib-std-b67",
                "-colorspace", "bt2020nc", "-color_primaries", "bt2020",
                "-color_range", "tv", "-c:v", "libx265", "-x265-params",
                "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:log-level=error", film)

            def luma(at):
                raw = run("-ss", at, "-i", film, "-map", "0:v:0", "-frames:v", 1,
                          "-pix_fmt", "yuv420p10le", "-f", "rawvideo", "-")
                return int.from_bytes(raw[:2], "little")

            original = luma(0.4)
            self.assertEqual(intro.apply(film, logo, root, False, print), 0)
            self.assertAlmostEqual((luma(0.4) - 64) / 876, .75, delta=.012)
            self.assertAlmostEqual(luma(1.2), original, delta=4)
            self.assertTrue(intro.probe(film)["has_audio"])
