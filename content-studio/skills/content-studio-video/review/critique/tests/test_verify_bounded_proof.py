"""Regressions for exact-frame narrated proof and audio-identity gates."""

import importlib.util
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np


path = Path(__file__).resolve().parents[1] / "scripts" / "verify_bounded_proof.py"
spec = importlib.util.spec_from_file_location("verify_bounded_proof", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def media(frames: int, duration: float) -> dict:
    return {"format": {"duration": str(duration)}, "streams": [
        {"codec_type": "video", "r_frame_rate": "30/1", "nb_read_frames": str(frames),
         "duration": str(duration)},
        {"codec_type": "audio", "start_time": "0.0", "duration": str(duration)},
    ]}


class BoundedProofTests(unittest.TestCase):
    def test_exact_half_open_range_and_matching_audio_pass(self):
        report = module.assess(media(288, 9.6), media(20159, 671.966667),
                               1389, 1677, Fraction(30), 0.99, 0)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["expected_frames"], 288)

    def test_requested_frame_count_cannot_hide_one_missing_decoded_frame(self):
        report = module.assess(media(287, 9.566667), media(20159, 671.966667),
                               1389, 1677, Fraction(30), 0.99, 0)
        self.assertEqual(report["status"], "REVIEW")
        self.assertTrue(any("287 != expected 288" in issue for issue in report["issues"]))

    def test_wrong_audio_or_more_than_one_frame_offset_stays_open(self):
        report = module.assess(media(288, 9.6), media(20159, 671.966667),
                               1389, 1677, Fraction(30), 0.3, 150)
        self.assertEqual(report["status"], "REVIEW")
        self.assertTrue(any("correlation" in issue for issue in report["issues"]))
        self.assertTrue(any("offset" in issue for issue in report["issues"]))

    def test_requested_range_cannot_exceed_master(self):
        short_master = media(100, 3.333333)
        short_master["streams"][0]["nb_frames"] = "100"
        report = module.assess(media(288, 9.6), short_master,
                               1389, 1677, Fraction(30), 0.99, 0)
        self.assertEqual(report["status"], "REVIEW")
        self.assertTrue(any("exceeds the master" in issue for issue in report["issues"]))

    def test_correlation_recovers_small_audio_shift(self):
        rng = np.random.default_rng(7)
        reference = rng.standard_normal(6000)
        candidate = np.concatenate((np.zeros(40), reference[:-40]))
        score, lag = module.correlate_audio(reference, candidate, 80)
        self.assertGreater(score, 0.999)
        self.assertEqual(lag, -40)


if __name__ == "__main__":
    unittest.main()
