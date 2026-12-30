"""Run representative controls in a disposable production workspace."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import workflow
import preflight

gate = preflight.AUTHORED
gate["engine"]()
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"content-studio-video/review/critique/scripts"))


class Recovery(unittest.TestCase):
    def test_preview_union_budget_and_mixed_roots(self):
        from render_guard import locate, windows
        def policy(*ranges, budget=50):
            return dict(frames=100, preview_frame_budget=budget, previews=[
                dict(start=a, stop=b, target="iris", reason="blink") for a,b in ranges])
        self.assertEqual(len(windows(policy((70,90),(10,40),(15,25),(70,90)))), 4)
        for bad in (policy((0,49),(50,100)), policy((0,51)), policy((0,4),budget=3),
                    policy((0,1),budget=True), policy((0,1),budget=99)):
            with self.assertRaisesRegex(ValueError, "union"):
                windows(bad)
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a", Path(tmp)/"b"
            for root in (a,b):
                pf = root/".content-studio/preflight"
                pf.mkdir(parents=True)
                (pf/"plan.json").write_text("{}")
            self.assertEqual(locate(a/"scene",a/"output"),a.resolve())
            for paths in [(a,b),(b,a)]:
                with self.assertRaisesRegex(ValueError, "cross managed"):
                    locate(*paths)


    def test_resume_independent_nodes_and_changed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"in").write_text("A")
            config = root/"prompt.json"
            state = root/".content-studio/workflow/state.json"
            command = [sys.executable, "-B", "-c",
                       "from pathlib import Path; Path('out').write_text(Path('in').read_text())"]
            step = dict(id="work", command=command, inputs=["in"], outputs=["out"], plan_step="P")
            config.write_text(json.dumps(dict(workspace=tmp, steps=[
                dict(id="later", depends_on=["decision"]), step,
                dict(id="decision", approval_required=True)])))
            approval = (dict(kind="edited", steps=[dict(id="P", command=command)]),
                        dict(plan_sha256="reviewed"), dict(items=[dict(id="P", status="pending")]))
            def read():
                return json.loads(state.read_text())
            with patch.object(workflow, "approved", return_value=approval), patch.object(
                    sys, "argv", ["workflow.py", "--prompt", str(config), "--resume"]):
                with self.assertRaises(SystemExit):
                    workflow.main()
                self.assertEqual((root/"out").read_text(), "A")
                self.assertEqual(read()["steps"]["later"]["status"], "blocked")
                before = (root/"out").stat().st_mtime_ns
                with self.assertRaises(SystemExit):
                    workflow.main()
                self.assertEqual((root/"out").stat().st_mtime_ns, before)
                (root/"in").write_text("B")
                with self.assertRaises(SystemExit):
                    workflow.main()
                self.assertEqual((root/"out").read_text(), "B")
                (root/"out").write_text("C")
                with self.assertRaises(SystemExit):
                    workflow.main()
                self.assertEqual((root/"out").read_text(), "B")
                current = read()
                current["steps"]["work"]["status"] = "running"
                state.write_text(json.dumps(current))
                with self.assertRaisesRegex(SystemExit, "interrupted"):
                    workflow.main()
                approval[0]["steps"][0]["resumable"] = True
                preflight.write_json(state.parent/"approvals/decision.json", dict(
                    approved=True, fingerprint=current["steps"]["decision"]["fingerprint"]))
                workflow.main()
                self.assertTrue(all(x["status"] == "done" for x in read()["steps"].values()))
                (state.parent/"approvals/decision.json").unlink()
                with self.assertRaises(SystemExit):
                    workflow.main()
                self.assertEqual(read()["steps"]["later"]["status"], "blocked")

    def test_occlusion_candidate_and_rollback(self):
        import numpy as np
        from occlusion import repair
        subject = np.array([[[45, 20, 11, 255], [0, 0, 0, 0]]], dtype=np.uint8)
        effect = np.full_like(subject, 255)
        corrected = effect.copy()
        corrected[0, 0] = subject[0, 0]
        data = dict(subjects=subject, effect=effect, baseline=effect, rear=corrected)
        self.assertEqual(repair(data.get, "face")["action"], "review_candidate")
        data["rear"] = subject
        self.assertEqual(repair(data.get, "face")["action"], "retain_baseline")
        data["baseline"] = corrected
        self.assertEqual(repair(data.get, "face")["action"], "skip")

    def test_pinned_adapter_batches_partial_results_and_replays_without_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"frame").write_text("evidence")
            cmd = [sys.executable, "-B", "-c", """import json, sys
p=json.load(sys.stdin)
# Respond to only the first request to exercise the smaller retry.
print(json.dumps([dict(k, status='rated', location='eye', score=4.5, defect=False,
                       observation=k['key']+' aligned in test picture') for k in p['checks'][:1]]))"""]
            req = {key: dict(subject="actor", criterion=key, scope="pose", role="lead", style="anime",
                             representation="2d", context="still", location="eye", view="profile",
                             modality="image", method="ai", applicable=True, inputs=["f"])
                   for key in ("iris", "lid")}
            spec = dict(rubric="test", evaluator="mock", requirements=req, inputs=dict(f=dict(path="frame")),
                        observations="answers.json", adapter=dict(command=cmd, timeout=5, max_calls=3))
            step = dict(id="eyes", evaluation=spec, required=True)
            gate["validate_steps"](root, dict(kind="edited", steps=[step]))
            stamp = gate["step_review"](root, step, preflight.write_json, submission=True, plan_hash="test")
            with patch("subprocess.run", side_effect=AssertionError("unexpected retry")):
                gate["step_review"](root, step, preflight.write_json, prior=dict(evaluation=stamp))
            calls = json.loads((root/"answers.json.calls.json").read_text())
            self.assertEqual([len(item["keys"]) for item in calls], [2, 1])

    def test_selective_repair_ranges(self):
        from render_guard import affected
        policy = dict(frames=1000, previews=[dict(start=a, stop=a+5, target=k, reason=k)
                                           for a,k in [(12,"eye"), (45,"gaze"), (80,"sound")]])
        graph = dict(requirements={k: dict(inputs=[k]) for k in ("eye","gaze","sound")})
        before = dict(inputs=dict(eye="old", gaze="old-parent", sound="same"))
        current = dict(inputs=dict(eye="new", gaze="changed-parent", sound="same"),
                       results=dict(eye=dict(status="failing"), gaze=dict(status="open"),
                                    sound=dict(status="reused")))
        ranges = affected(policy, graph, before, current)
        self.assertEqual([r["start"] for r in ranges["windows"]], [12,45])
        self.assertEqual(ranges["needs_review"], [])

    def test_documented_gate_order(self):
        bundle = Path(__file__).resolve().parents[3]
        table = (bundle/"skills/content-studio-workflow/references/identity-review.md").read_text("utf8")
        ids = [line.split("|")[1].strip() for line in table.splitlines() if line.startswith("| S0") or line.startswith("| S10")]
        self.assertEqual(ids, [s["id"] for s in preflight.default_steps("remotion")])
        labels = [n.get("value") for n in ET.parse(bundle/"architecture.drawio").iter("mxCell") if n.get("value")]
        svg = "".join(ET.parse(bundle/"architecture.svg").getroot().itertext())
        for label in labels:
            self.assertIn(label.replace("\n", ""), svg)
