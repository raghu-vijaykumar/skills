"""Check the temporal candidate detector against isolated pops and normal edits."""

import importlib.util
import unittest
from pathlib import Path

import numpy as np


path = Path(__file__).resolve().parents[1] / "scripts" / "scan_temporal.py"
spec = importlib.util.spec_from_file_location("scan_temporal", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TemporalScanTests(unittest.TestCase):
    def test_single_frame_pop_is_located(self):
        before = np.full((40, 40), 70, dtype=np.uint8)
        current = before.copy()
        current[0:20, 20:40] = 180
        found = module.pop_tiles(before, current, before, tile=20)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["box"], [20, 0, 40, 20])

    def test_smooth_motion_and_cut_are_not_pops(self):
        before = np.full((20, 20), 20, dtype=np.uint8)
        middle = np.full((20, 20), 70, dtype=np.uint8)
        after = np.full((20, 20), 120, dtype=np.uint8)
        self.assertEqual(module.pop_tiles(before, middle, after), [])
        self.assertEqual(module.pop_tiles(before, middle, middle), [])

    def test_repeated_pops_at_one_location_form_one_review_range(self):
        rows = [{"frame": n, "tiles": [{"box": [0, 0, 20, 20], "score": score}]}
                for n, score in [(10, 6), (15, 10), (20, 7), (80, 8)]]
        groups = module.cluster_candidates(rows, fps=30)
        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]["frame"], 15)
        self.assertEqual(groups[0]["range_seconds"], [0.3333, 0.6667])
        self.assertEqual(groups[0]["frame_pops"], 3)


if __name__ == "__main__":
    unittest.main()
