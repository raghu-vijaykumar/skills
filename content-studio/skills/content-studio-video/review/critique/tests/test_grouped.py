"""A packet never acts as a shared grade or a human approval."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import grouped
import incremental as inc


class PacketTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "frame.png").write_bytes(b"fixture")
        self.rows = {k: dict(scope="pose", subject="hand", role="actor", context="touch", view="close",
                             location="frame 9", criterion=k, style="anime", representation="2d",
                             method="ai", modality="image", inputs=["picture"], applicable=True)
                     for k in ("thumb", "wrist", "count", "little-tip")}
        self.spec = dict(evaluator="test model 3", rubric="test 1",
                         inputs=dict(picture=dict(path="frame.png")), requirements=self.rows)

    def adapter(self, req):
        return [dict(key=r["key"], token=r["token"], location="frame 9", score=4 if r["key"] == "thumb" else 4.5,
                     status="rated", observation=r["key"] + " fixture observation", defect=False)
                for r in req["checks"]]

    def run_case(self, **kwargs):
        return grouped.run(self.root, self.spec, {}, **kwargs)[0]

    def test_equivalence_on_mixed_results(self):
        one = self.run_case(adapter=self.adapter, limit=1)
        many = self.run_case(adapter=self.adapter)
        self.assertEqual((one["grouped"]["adapter_calls"], many["grouped"]["adapter_calls"]), (4, 1))
        self.assertEqual((many["verified"], many["failing"], many["ready"]), (3, 1, False))
        for key in self.rows:
            self.assertEqual(one["results"][key]["status"], many["results"][key]["status"])
        # Passing evidence may be reused. A previous failure needs fresh inspection.
        follow = self.run_case(adapter=self.adapter, previous=many)
        self.assertEqual((follow["reused"], follow["grouped"]["independent_ai_checks"]), (3, 1))

    def test_split_only_unresolved_and_exhaust(self):
        def partial(req):
            answers = self.adapter(req)
            if req["attempt"] == 0:
                return [answers[0], answers[1], answers[1], dict(answers[2], status="unresolved")]
            return [x for x in answers if x["key"] != "count"]
        report = self.run_case(adapter=partial)
        self.assertEqual((report["failing"], report["verified"], report["open"]), (1, 2, 1))
        history = report["grouped"]["history"]
        self.assertEqual([len(x["keys"]) for x in history], [4, 1, 1, 1, 1])
        self.assertEqual(history[-1]["keys"], ["count"])
        self.assertEqual(report["grouped"]["retry_calls"], 4)
        self.assertEqual(self.run_case(adapter=partial, max_calls=1)["open"], 3)

    def test_separate_scope_and_routes(self):
        common = self.rows["thumb"]
        for key, value in (("subject", "elbow"), ("context", "release"), ("view", "rear"),
                           ("modality", "audio"), ("location", "frame 10"), ("evaluator", "other")):
            self.rows[key] = dict(common, **{key: value})
        for method in ("specialist", "deterministic", "human"):
            self.rows[method] = dict(common, method=method)
        self.rows["mandatory"] = dict(common, human=True)
        self.rows["clip"] = dict(common, scope="movement")
        self.rows["skip"] = dict(common, applicable=False, conditional=True, reason="Out of frame")
        report = self.run_case()
        self.assertEqual(report["grouped"]["initial_packets"], 7)
        self.assertEqual(report["grouped"]["adapter_calls"], 0)
        self.assertEqual(report["grouped"]["routed"], dict(specialist=1, deterministic=1, human=2, missing=1))
        self.assertEqual(report["excluded"], 1)

    def test_bad_values_and_blanket_judgments_never_pass(self):
        for bad in ({"score": True}, {"score": 7}, {"defect": None}, {"token": "old"},
                    {"observation": "One rating for the whole group"}, {"location": "wrong frame"}):
            report = self.run_case(adapter=lambda req: [dict(x, **bad) for x in self.adapter(req)], retries=0)
            self.assertEqual(report["open"], 4)
        with self.assertRaises(ValueError):
            self.run_case(limit=17)

    def test_input_change_during_call(self):
        def alter(req):
            (self.root / "frame.png").write_bytes(b"changed")
            return self.adapter(req)
        with self.assertRaisesRegex(ValueError, "Inputs changed"):
            self.run_case(adapter=alter)

    def test_native_binding_keeps_views_and_human_reviews_separate(self):
        palm = "hand/open/camera/palm"
        wrist = "hand/open/camera/wrist"
        recall = "scene/x/playback.first_viewer_retell/whole"
        matrix = dict(axes=[recall], structure=[palm, wrist], plan_sha256="p",
                      inventory=dict(style="anime", detailed_reviews=[
                          dict(id="hand", structure="hand", representation="2d")]))
        evidence = dict(keys=[palm, wrist, recall], inputs=["picture"], view="camera",
                        modality="image", context="open", location="frame 9")
        binding = dict(output="picture", render_sha256="r", inputs=self.spec["inputs"],
                       evaluator="test", stage="proof", evidence=[evidence])
        jobs = grouped.bind_authored(matrix, binding)
        report, _ = grouped.run(self.root, jobs, {}, adapter=self.adapter)
        self.assertEqual((report["verified"], report["open"]), (2, 1))
        self.assertEqual(report["grouped"]["routes"]["human"], [recall])
        evidence["view"] = "detail"
        with self.assertRaisesRegex(ValueError, "interchanged"):
            grouped.bind_authored(matrix, binding)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            inc.parse('{"a": 5, "a": 4}')
