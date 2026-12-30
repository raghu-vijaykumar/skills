"""Regression tests for scope, evidence identity, invalidation and bounded repair."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import preflight

gate = preflight.AUTHORED
review = gate["engine"]()
inc = review.incremental


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        inputs = {}
        for name in ("rig", "actor", "action", "sound", "film"):
            (self.root / name).write_text(name)
            inputs[name] = dict(path=name)
        inputs["actor"]["depends"] = ["rig"]
        inputs["action"]["depends"] = ["actor"]
        inputs["film"]["depends"] = ["action", "sound"]
        self.spec = dict(inputs=inputs, requirements={}, evaluator="drawing 3", rubric="1", output="film")
        self.rows = self.spec["requirements"]
        self.rows["rig1"] = dict(scope="rig", state="rise", applicable=True, subject="arm", role="joint",
                                 style="anime", representation="2d", criterion="rigging.skeleton", inputs=["rig"])
        self.rows["rig2"] = dict(self.rows["rig1"], state="fall")
        for scope in "movement contact dialogue story temporal technical master delivery audio narration pose scene shot".split():
            source = ("sound" if scope in ("audio", "narration", "dialogue") else
                      "action" if scope in ("movement", "contact", "pose") else "film")
            self.rows[scope] = dict(self.rows["rig1"], criterion="test", scope=scope,
                                    context="shot 01, 1-7", inputs=[source])

    def observe(self, spec=None):
        plan = inc.evaluate(self.root, spec or self.spec, {})
        return {key: dict(token=row["token"], score=4.5, location="frame 4", observation="attached",
                          reviewer="test", defect=False) for key, row in plan["results"].items()
                if key != "rig2" and "token" in row}

    def test_invalidation_is_transitive_and_scoped(self):
        data = self.observe()
        before = inc.evaluate(self.root, self.spec, data)
        self.assertTrue(before["ready"])
        self.assertEqual(before["reused"], 1)
        self.assertEqual(before["results"]["rig2"]["source"], "rig1")
        self.assertEqual(before["unique"], len(self.rows)-1)
        (self.root / "rig").write_text("changed")
        after = inc.evaluate(self.root, self.spec, {}, before)
        reused = {k for k, v in after["results"].items() if v["status"] == "reused"}
        self.assertEqual(reused, {"audio", "narration", "dialogue"})
        self.assertFalse(after["ready"])
        self.assertEqual(inc.evaluate(self.root, self.spec, data)["open"], len(self.rows)-3)

    def test_approval_and_failures_cannot_be_inherited(self):
        self.rows["story"]["human"] = True
        data = self.observe()
        data["contact"]["score"] = 4
        data["narration"]["defect"] = True
        before = inc.evaluate(self.root, self.spec, data)
        self.assertEqual((before["weakest"], before["failing"]), (4, 2))
        now = inc.evaluate(self.root, self.spec, {}, before)
        for key in ("contact", "narration", "story", "delivery", "master"):
            self.assertEqual(now["results"][key]["status"], "open")
        before["results"]["audio"]["observation"]["token"] = "stale"
        self.assertEqual(inc.evaluate(self.root, self.spec, {}, before)["results"]["audio"]["status"], "open")
        for field in ("evaluator", "rubric"):
            self.assertEqual(inc.evaluate(self.root, dict(self.spec, **{field: "changed"}), {}, before)["reused"], 0)

    def test_no_cross_part_or_cross_camera_credit(self):
        self.rows["other"] = dict(self.rows["rig1"], subject="elbow")
        self.rows["reverse"] = dict(self.rows["pose"], context="back, 1-7")
        data = self.observe()
        del data["other"], data["reverse"]
        self.assertEqual(inc.evaluate(self.root, self.spec, data)["open"], 2)
        self.rows["rig2"]["state"] = "same"
        self.rows["rig2"]["criterion"] = "geometry.silhouette"
        self.assertEqual(inc.evaluate(self.root, self.spec, data)["open"], 3)

    def test_unknown_and_omission_and_bad_graph(self):
        self.rows["contact"]["applicable"] = None
        self.assertEqual(inc.evaluate(self.root, self.spec, self.observe())["open"], 1)
        self.rows["contact"].update(applicable=False, conditional=True)
        with self.assertRaises(ValueError):
            self.observe()
        self.rows["contact"]["reason"] = "Actor never touches the door"
        self.assertEqual(inc.evaluate(self.root, self.spec, self.observe())["excluded"], 1)
        self.spec["inputs"]["rig"]["depends"] = ["actor"]
        with self.assertRaisesRegex(ValueError, "cyclic"):
            self.observe()

    def test_missing_exact_inputs_and_regression(self):
        old = self.observe()
        old["pose"]["score"] = 3
        old["movement"]["score"] = 5
        before = inc.evaluate(self.root, self.spec, old)
        (self.root / "rig").write_text("fixed")
        data = self.observe()
        after = inc.evaluate(self.root, self.spec, data)
        self.assertEqual(inc.compare(before, after, "pose")["action"], "retain_baseline")
        data["movement"]["score"] = 5
        self.assertEqual(inc.compare(before, inc.evaluate(self.root, self.spec, data), "pose")["action"],
                         "review_candidate")
        (self.root / "film").unlink()
        self.assertGreater(inc.evaluate(self.root, self.spec, data)["open"], 0)

    def approve_repairs(self):
        # Exercise the real preview guard even with synthetic repair commands.
        steps = preflight.default_steps("edited", "edited-render")
        steps[1]["evaluation"] = self.spec
        self.spec.setdefault("observations", "rows.json")
        windows = []
        for item in self.spec["repairs"]:
            item["preview"] = dict(start=1, stop=2)
            windows.append(dict(item["preview"], target=item["target"], reason=item["change"]))
        plan = dict(schema_version=1, kind="edited", goal="repair", inputs=["actor"],
                    deliverables=["film"], system_profile={"profile":"test"}, steps=steps,
                    render_policy=dict(frames=8, previews=windows))
        path = self.root / preflight.PLAN_DIR / "plan.json"
        preflight.write_json(path, plan)
        preflight.main(["--folder", str(self.root), "approve", "--note", "test fixture"])
        return preflight.plan_hash(path)

    def test_repair_dispatch_binds_target_command_and_hold(self):
        item = dict(command=[sys.executable, "-c", "raise AssertionError"], paths={"sound": "candidate"},
                    target="audio", change="test", timeout=5, observations="later.json")
        self.spec.update(observations="rows.json", auto_repair=True, repairs=[item])
        digest = self.approve_repairs()
        args = (self.root, digest, "S02", 1)
        gate["authorize_repair"](*args, item, "evaluation")
        for changed in (dict(command=["other"]), dict(target="pose"), dict(preview=dict(start=0, stop=8))):
            with self.assertRaisesRegex(ValueError, "differs"):
                gate["authorize_repair"](*args, dict(item, **changed), "evaluation")
        with self.assertRaisesRegex(ValueError, "changed repair plan"):
            gate["authorize_repair"](self.root, "stale", "S02", 1, item, "evaluation")
        plan = json.loads((self.root / preflight.PLAN_DIR / "plan.json").read_bytes())
        for bad in (dict(target="pose"), dict(preview=None), dict(preview=dict(start=0,stop=8)),
                    dict(preview=dict(start=True,stop=2))):
            with self.assertRaisesRegex(ValueError, "preview"):
                gate["repair_window"](plan, dict(item, **bad))
        preflight.write_json(self.root / preflight.PLAN_DIR / "render-hold.json", {})
        report = dict(results=dict(audio=dict(status="failing")))
        for name, spec in [("S02", self.spec), ("S02-identity", dict(self.spec, cast={}))]:
            with self.assertRaisesRegex(ValueError, "active hold"):
                gate["attempt_step"](self.root, spec, name, report, preflight.write_json, digest)
        self.assertFalse(list(self.root.rglob("*.log")))
        self.assertFalse(list(self.root.rglob("*-evidence-1.json")))

    def test_identity_repair_uses_signed_step_window(self):
        from test_identity import fixture
        steps = preflight.default_steps("edited", "edited-render")
        item = dict(target="asset/eyes", change="eye placement", command=["fixture-only"],
                    timeout=1, paths=dict(output="new.png"), observations="retry.json",
                    preview=dict(start=2, stop=3))
        steps[1]["identity"] = dict(stage="asset", cast=fixture(self.root), output="asset",
                                     evidence="observations.json", auto_repair=True, repairs=[item])
        window = dict(start=1, stop=4, target="other/eyes", reason="eyes")
        plan = dict(schema_version=1, kind="edited", goal="isolated eye review", inputs=["asset"],
                    deliverables=["film"], system_profile={"profile":"test"}, steps=steps,
                    render_policy=dict(frames=8, previews=[window]))
        with self.assertRaisesRegex(ValueError, "this target"):
            gate["validate_steps"](self.root, plan)
        window["target"] = item["target"]
        path = self.root / preflight.PLAN_DIR / "plan.json"
        preflight.write_json(path, plan)
        preflight.main(["--folder", str(self.root), "approve", "--note", "test fixture"])
        args = (self.root, preflight.plan_hash(path), "S02-identity", 1, item, "identity")
        gate["authorize_repair"](*args)
        preflight.write_json(path.with_name("render-hold.json"), {})
        with self.assertRaisesRegex(ValueError, "active hold"):
            gate["authorize_repair"](*args)

    def test_repair_rejects_renames_and_replays_changed_inputs(self):
        data = self.observe()
        data["pose"]["score"] = 3
        before = inc.evaluate(self.root, self.spec, data)
        item = dict(target="pose", paths={"rig": "new-rig", "sound": "new-sound"},
                    observations="new.json", change="correct elbow", command=["unused"], timeout=1)
        self.spec["repairs"] = [item]
        digest = self.approve_repairs()
        revised = dict(self.spec, inputs={k: dict(v, path=item["paths"].get(k, v["path"]))
                                         for k, v in self.spec["inputs"].items()})

        def candidate(value):
            (self.root / "new-rig").write_text(value)
            (self.root / "new-sound").write_text("different unrelated voice")
            preflight.write_json(self.root / "new.json", self.observe(revised))

        candidate("rig")
        with self.assertRaisesRegex(ValueError, "Identical target"):
            gate["evaluate_repair"](self.root, self.spec, item, before, inc)
        candidate("fixed")
        result = gate["evaluate_repair"](self.root, self.spec, item, before, inc)
        self.assertEqual(inc.compare(before, result, "pose")["action"], "review_candidate")
        journal = self.root / preflight.PLAN_DIR / "reviews" / digest / "S02-evidence-1.json"
        journal.parent.mkdir(parents=True, exist_ok=True)
        preflight.write_json(journal, dict(action="review_candidate", baseline=inc.digest(before),
                                           candidate=inc.digest(result)))
        args = (self.root, self.spec, "S02", before, preflight.write_json, digest)
        with self.assertRaisesRegex(ValueError, "awaits"):
            gate["attempt_step"](*args)
        candidate("different revision with fresh ratings")
        with self.assertRaisesRegex(ValueError, "stale"):
            gate["attempt_step"](*args)
        (self.root / "rig").write_text("unexpected change")
        with self.assertRaisesRegex(ValueError, "Baseline changed"):
            gate["evaluate_repair"](self.root, self.spec, item, before, inc)

    def test_workflow_replay_and_exhaustion(self):
        self.spec.update(observations="rows.json", auto_repair=True, repairs=[
            dict(command=[sys.executable, "-c", "raise SystemExit(1)"], paths={"sound": "candidate"},
                 target="audio", change="lower harsh consonants", timeout=5, observations="later.json")])
        step = dict(id="S02", required=True, evaluation=self.spec)
        gate["validate_steps"](self.root, dict(steps=[step]))
        digest = self.approve_repairs()
        data = self.observe()
        preflight.write_json(self.root / "rows.json", data)
        run = gate["step_review"]
        stamp = run(self.root, step, preflight.write_json)
        data["audio"].update(score=3)
        preflight.write_json(self.root / "rows.json", data)
        with self.assertRaisesRegex(ValueError, "failing"):
            run(self.root, step, preflight.write_json, dict(evaluation=stamp))
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "no further"):
                run(self.root, step, preflight.write_json, submission=True, plan_hash=digest)
        self.assertEqual(len(list(self.root.rglob("*.log"))), 1)
        self.assertEqual((self.root / "sound").read_text(), "sound")

    def test_scanner_only_reuses_pinned_bytes(self):
        with patch.object(review.scan_temporal, "scan",
                          return_value={"render_sha256": inc.fingerprint(self.root / "film")}) as mock:
            args = (self.root, "proof", self.root / "film", preflight.write_json, "")
            _, stamp, reused = gate["scan_evidence"](*args)
            self.assertFalse(reused)
            item = dict(status="done", scans=dict(proof=stamp))
            preflight.write_json(self.root / preflight.PLAN_DIR / "checklist.json", dict(items=[item]))
            self.assertTrue(gate["scan_evidence"](*args)[2])
            self.assertEqual(mock.call_count, 1)
            (self.root / preflight.PLAN_DIR / "reviews/proof-scan.json").write_text("{}")
            self.assertFalse(gate["scan_evidence"](*args)[2])

    def test_speech_roles_and_invariant_bindings(self):
        states = ["open", "hold", "close"]
        face = dict(id="f", states=states, views=["camera", "detail"], representation="2d", structure="face",
                    invariants={"rigging.skeleton": ["rig"]})
        line = dict(id="l", states=states, views=face["views"], representation="2d", structure="speech")
        actor = dict(line, id="a", structure="body")
        inv = dict(ids=["a", "f", "l"], detailed_reviews=[actor, face, line], assemblies=[dict(id="a", parts=["f","l"])],
                   evaluation_version=2, property_inputs=self.spec["inputs"], property_evaluator="drawing 3",
                   scenes=["one"], shots=["one"], style="anime", audio="dialogue", teaching=False, omissions={},
                   inventory_complete=True, require_detailed_reviews=True, temporal_review_required=True)
        matrix = review.coverage(inv)
        self.assertIn("part/l/geometry.proportions", matrix["excluded"])
        self.assertIn("part/l/acting.visemes/hold", matrix["axes"])
        self.assertIn("part/f/geometry.silhouette/hold", matrix["axes"])
        self.assertIn("l/close/camera/jaw", review.structure(inv, {}, 3)["missing"])
        plan = inc.evaluate(self.root, matrix["properties"], {})
        self.assertEqual((plan["unique_required"], plan["open"]), (1, 3))
        face["invariants"] = {"geometry.silhouette": ["rig"]}
        with self.assertRaises(ValueError):
            review.coverage(inv)
