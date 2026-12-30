"""Verify pose estimation without fitting the feature under review."""
from pathlib import Path
import importlib.util
import unittest

SPEC = importlib.util.spec_from_file_location("portrait_view", Path(__file__).resolve().parents[1]/"scripts/portrait_view.py")
camera = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(camera)


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.model = dict(a=[1,2,1], b=[2,1,1], c=[3,1,3], d=[-1,2,4], nose=[0,-1,2])
        self.anchors = list("abcd")
        self.guide = {}
        for key, point in self.model.items():
            x, y = camera.project(point, 32, -8)
            self.guide[key] = [300+40*x-12*y, 275+12*x+40*y]

    def test_recovers_camera_and_exposes_independent_defect(self):
        self.guide["nose"][0] += 18
        answer = camera.fit(self.model, self.guide, self.anchors, [10,50], [-15,15])
        self.assertEqual((answer["yaw"],answer["elevation"]), (32,-8))
        self.assertLess(answer["anchor_rms"],1e-8)
        self.assertAlmostEqual(answer["residuals"]["nose"]["distance"],18)
        self.assertFalse(answer["boundary"])
        self.assertTrue(camera.fit(self.model,self.guide,self.anchors,[32,40],[-15,15])["boundary"])

    def test_requires_independent_and_finite_landmarks(self):
        for anchors in [list("abc"), list("aabc"), list(self.model)]:
            with self.assertRaises(ValueError):
                camera.fit(self.model,self.guide,anchors,[0,20],[-10,10])
        self.guide["nose"][0] = float("nan")
        with self.assertRaises(ValueError):
            camera.fit(self.model,self.guide,self.anchors,[0,20],[-10,10])

    def test_tradeoff_and_in_sample_fit_cannot_authorize_a_change(self):
        self.guide["nose"][0] += 5
        first = camera.fit(self.model,self.guide,self.anchors,[32,32],[-8,-8])
        self.guide["nose"] = [self.guide["nose"][0]-10, self.guide["nose"][1]]
        other = camera.fit(self.model,self.guide,self.anchors,[32,32],[-8,-8])
        args = dict(depth=20,height=15,step=.01)
        conflict = camera.depth_search({"a":first,"b":other},"nose",self.model["nose"],**args)
        self.assertIsNone(conflict["proposal"])
        self.assertEqual(conflict["non_regressing"],1)
        accept = camera.depth_search({"a":first},"nose",self.model["nose"],**args)
        self.assertGreater(accept["proposal"]["minimum_gain"],0)
        self.assertFalse(accept["approval"])
        with self.assertRaises(ValueError):
            camera.depth_search({"a":first},"a",self.model["a"],**args)
        with self.assertRaises(ValueError):
            camera.depth_search({"a":first},"nose",self.model["nose"],depth=1000)
