"""A rotating blade must clear both floor and water surface through 360 degrees."""

import importlib.util
import unittest
from pathlib import Path


path = Path(__file__).resolve().parents[1] / "scripts" / "check_sweep_clearance.py"
spec = importlib.util.spec_from_file_location("check_sweep_clearance", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SweepClearanceTests(unittest.TestCase):
    def check(self, pivot_y, plane_y, side, margin):
        return {"id": f"rotor-{side}", "pivot": [0, pivot_y, .67],
                "axis": [0, 0, 1], "radius": 1.28, "axial_half_extent": .08,
                "plane": {"normal": [0, 1, 0], "offset": plane_y},
                "side": side, "margin": margin,
                "geometry_evidence": "blade tip radius in scene source"}

    def test_repaired_rotor_clears_seabed_and_surface(self):
        report = module.score_manifest({"checks": [
            self.check(1.54, .06, "positive", .18),
            self.check(1.54, 3.23, "negative", .30),
        ]})
        self.assertEqual(report["status"], "pass")
        self.assertAlmostEqual(report["checks"][0]["clearance"], .20)
        self.assertAlmostEqual(report["checks"][1]["clearance"], .41)

    def test_pre_repair_blade_intersection_fails(self):
        report = module.score_manifest({"checks": [self.check(.87, .06, "positive", .18)]})
        self.assertEqual(report["status"], "review")
        self.assertLess(report["checks"][0]["clearance"], 0)

    def test_axis_aligned_to_plane_normal_has_no_disc_extent(self):
        check = self.check(1.54, .06, "positive", .18)
        check["axis"] = [0, 4, 0]
        self.assertAlmostEqual(module.score_check(check)["clearance"], 1.40)

    def test_source_trace_and_unique_ids_are_required(self):
        check = self.check(1.54, .06, "positive", .18)
        check["geometry_evidence"] = ""
        with self.assertRaisesRegex(ValueError, "trace"):
            module.score_check(check)
        check["geometry_evidence"] = "source"
        with self.assertRaisesRegex(ValueError, "unique"):
            module.score_manifest({"checks": [check, check]})


if __name__ == "__main__":
    unittest.main()
