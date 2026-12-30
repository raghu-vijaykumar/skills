"""An animation cannot be completed with a note, omitted limb or stale review."""
import hashlib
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


def inventory(kind="face"):
    return dict(evaluation_version=2, ids=["hero"], scenes=["room"], shots=["close"], inventory_complete=True,
                teaching=False, audio="silent", style="anime", omissions={},
                temporal_review_required=True, require_detailed_reviews=True,
                detailed_reviews=[dict(id="hero", structure=kind, representation="2.5d",
                                       views=["camera", "detail"], states=["start", "reach", "hold"])])


def ledger(inv, digest, stage):
    # Synthetic scores exercise the validator only. They never evaluate production media.
    item = dict(frame=1, score=5, evidence="render#1", observation="Attached", visibility="clear",
                first_viewing=True, viewer="Fixture", retell="A figure reaches out.",
                defect=False, connected=True, count=1)
    obj = review.score_objects
    record = dict(evidence="render#1", observation="Aligned", appearance=dict.fromkeys(obj.APPEARANCE, 5),
                  motion=dict.fromkeys(obj.MOTION, 5))
    candidate = dict(record, detail={k: dict.fromkeys(v, 5) for k, v in obj.DETAIL_AXES.items()},
                     proof={k: {v: item for v in inv["detailed_reviews"][0][k]} for k in ("views", "states")})
    video = dict(id="quality", kind="video_quality", state="scored", evidence="render#1",
                 ratings={k: item.copy() for k in review.score_artifacts.ARTIFACT_AXES["video_quality"]})
    def observed(key):
        frame = {"start": 1, "reach": 2, "hold": 3}[key.split("/")[1]]
        return dict(item, frame=frame, evidence=f"render#{frame}")
    return dict(stage=stage, render_sha256=digest, native_playback_reviewed=True,
                playback_observation="Continuous", objects=[dict(id="hero", candidate=candidate, reference=record)],
                artifacts=[video], axes={k: item.copy() for k in review.checklist(inv)},
                structure={k: observed(k) for k in review.structure(inv, {}, 3)["missing"]})


class Authored(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inv = inventory()
        self.cfg = {"inventory": self.inv}
        self.plan = dict(schema_version=1, kind="remotion", goal="actor", inputs=["original"],
                         deliverables=["proof.mp4", "master.mp4"], system_profile={"profile": "test"},
                         steps=preflight.default_steps("remotion"), authored_review=self.cfg)
        for stage, step in (("proof", "S06"), ("master", "S09")):
            self.cfg[stage] = dict(step=step, render=stage+".mp4", ledger=stage+".json")
            (self.root/(stage+".mp4")).write_bytes(stage.encode())
            preflight.write_json(self.root/(stage+".json"), ledger(self.inv, self.digest(stage), stage))
        self.plan_file = self.root/preflight.PLAN_DIR/"plan.json"
        self.plan["storyboard_review"] = dict(step="S02", input="board.json", pdf="board.pdf")
        preflight.write_json(self.plan_file, self.plan)
        fake = patch.object(review.scan_temporal, "scan", side_effect=lambda file: dict(
            render_sha256=hashlib.sha256(file.read_bytes()).hexdigest(), frames_decoded=3, audio_present=False, candidates=[]))
        fake.start()
        self.addCleanup(fake.stop)

    def digest(self, stage):
        return hashlib.sha256(stage.encode()).hexdigest()

    def call(self, *args):
        return preflight.main(["--folder", str(self.root), *args])

    def review_board(self):
        # Exercise the real planning, scoring and creator gates before either render.
        from PIL import Image
        Image.new("RGB", (160, 90), "red").save(self.root/"room.png")
        scene = dict(id="room", title="Reach", duration_seconds=2, image="room.png",
                     silent_reason="A silent reach", transition="Cut on the movement.",
                     shots=[dict(at=0, line=1, action="Reach up.",
                                 sound=[dict(at=0, end=2, detail="Silence")])])
        preflight.write_json(self.root/"board.json", dict(scenes=[scene]))
        self.call("storyboard")
        self.call("storyboard-review", "--prepare")
        path = self.root/"board.scores.json"
        card = preflight.read_json(path)
        card.update(reviewer="Fixture", method="separate-passes")
        row = card["scenes"][0]
        row.update(retell="A figure reaches up.")
        for group in (card["arc"], row["timing"], row["story"], row["picture"]):
            group.update(evidence="The figure reaches up.", scores=dict.fromkeys(group["scores"], 5))
        preflight.write_json(path, card)
        self.call("set", "--id", "S02", "--status", "done", "--evidence", "board.pdf", "--reason", "Fixture")
        self.call("verify", "--phase", "before-render")

    def test_notes_and_stale_evidence_never_complete(self):
        with patch.dict(preflight.HDR_POLICY, {"check": lambda *a, **kw: None}):
            self.call("rubric")
            matrix = json.loads((self.plan_file.parent/"required-observations.json").read_text())
            self.assertIn("hero/hold/camera/nose", matrix["structure"])
            self.call("approve", "--note", "fixture")
            with self.assertRaisesRegex(ValueError, "before continuing"):
                self.call("set", "--id", "S06", "--status", "done", "--evidence", "looks fine")
            self.review_board()
            old = self.root/"proof.json"
            data = old.read_bytes()
            old.unlink()
            with self.assertRaisesRegex(ValueError, "proof review unavailable"):
                self.call("set", "--id", "S06", "--status", "done", "--evidence", "looks fine")
            old.write_bytes(data)
            for step in self.plan["steps"]:
                if step["id"] == "S02":
                    continue
                self.call("set", "--id", step["id"], "--status", "done", "--evidence", "checked")
            self.assertEqual(self.call("verify", "--phase", "complete"), 0)
            with (self.root/"master.json").open("a") as out:
                out.write(" ")
            with self.assertRaisesRegex(ValueError, "stale"):
                self.call("verify", "--phase", "complete")
            (self.root/"master.mp4").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "stale"):
                self.call("verify", "--phase", "complete")

    def test_legacy_authored_plan_cannot_silently_skip_checks(self):
        legacy = self.plan.copy()
        del legacy["storyboard_review"]
        with self.assertRaisesRegex(ValueError, "Missing storyboard_review"):
            preflight.validate_plan(legacy)
        del self.plan["authored_review"]
        with self.assertRaisesRegex(ValueError, "Missing authored_review"):
            gate["scope"](self.root, self.plan)
        self.plan["kind"] = "edited"
        self.assertFalse(gate["applies"](self.plan))
        self.plan["steps"][0]["method_id"] = "blender-shot"
        self.assertTrue(gate["applies"](self.plan))

    def test_first_viewer_evidence_and_speech_scope(self):
        key = "scene/room/playback.first_viewer_retell/whole"
        raw = ledger(self.inv, self.digest("proof"), "proof")
        del raw["axes"][key]["retell"]
        report = review.evaluate(self.root/"proof.mp4", self.inv, raw, "proof")
        self.assertFalse(report["ready"])
        self.assertIn(key, report["rubric"]["missing"])
        self.inv.update(audio="narration", scenes=["room", "park"], spoken_scenes=["room"])
        keys = review.checklist(self.inv)
        self.assertIn("scene/room/playback.pronunciation/whole", keys)
        self.assertNotIn("scene/park/playback.pronunciation/whole", keys)

    def test_firefly_regressions_override_perfect_aggregate(self):
        for profile, part, mutation in [
                ("face", "nose", dict(count=2)), ("face", "nose-bridge", dict(defect=True)),
                ("hand", "thumb-base", dict(connected=False)), ("arm", "wrist", dict(score=4)),
                ("hand", "index-pip", dict(score=3)), ("joint", "pivot", dict(connected=False))]:
            inv = inventory(profile)
            raw = ledger(inv, self.digest("proof"), "proof")
            key = f"hero/reach/detail/{part}"
            raw["structure"][key].update(mutation)
            report = review.evaluate(self.root/"proof.mp4", inv, raw, "proof")
            self.assertFalse(report["ready"])
            self.assertEqual(report["structure"]["failed"][0]["key"], key)

    def test_every_category_and_axis_required(self):
        self.assertEqual(len(review.AXES), 15)
        raw = ledger(self.inv, self.digest("proof"), "proof")
        for category in review.AXES:
            row = next(key for key in raw["axes"] if "/"+category+"." in key)
            for score in (4, None):
                raw["axes"][row]["score"] = score
                self.assertFalse(review.evaluate(self.root/"proof.mp4", self.inv, raw, "proof")["ready"])
            raw["axes"][row]["score"] = 5

    def test_omissions_and_assembly_links(self):
        self.inv["omissions"]["shot/close/vfx.rain"] = "Dry courtyard"
        self.assertNotIn("shot/close/vfx.rain/whole", review.checklist(self.inv))
        self.inv["omissions"]["part/hero/geometry.completeness"] = "Confidence"
        with self.assertRaisesRegex(ValueError, "required"):
            review.checklist(self.inv)
        inv = inventory("object")
        for name in ("arm", "hand"):
            inv["ids"].append(name)
            inv["detailed_reviews"].append(dict(inv["detailed_reviews"][0], id=name, structure=name))
        inv["assemblies"] = [{"id":"hero","parts":["arm","hand"]}]
        self.assertIn("hero/reach/detail/link-hand", review.structure(inv, {}, 3)["missing"])

    def test_speech_and_wrong_frame(self):
        inv = inventory("speech")
        inv["audio"] = "dialogue"
        with self.assertRaisesRegex(ValueError, "inventoried face"):
            review.checklist(inv)
        # Historical speech-only inventories must still detect wrong frames.
        inv["evaluation_version"] = 1
        raw = ledger(inv, self.digest("proof"), "proof")
        rows = raw["structure"]
        rows["hero/reach/detail/sync"]["offset_frames"] = 3
        rows["hero/start/detail/viseme"]["frame"] = 4
        result = review.structure(inv, rows, 3)
        self.assertIn("hero/start/detail/viseme", result["missing"])
        self.assertTrue(any(r["key"] == "hero/reach/detail/sync" for r in result["failed"]))

    def test_regression_keeps_baseline_and_budget_survives_restart(self):
        target = "hero/reach/detail/nose"
        path = self.root/"proof.json"
        raw = json.loads(path.read_text())
        raw["structure"][target]["score"] = 3
        preflight.write_json(path, raw)
        raw["structure"][target]["score"] = 5
        raw["structure"]["hero/reach/detail/mouth"]["score"] = 4.5
        for i in (1, 2):
            name = str(i)
            candidate = dict(raw, render_sha256=self.digest(name))
            # A fixture worker emits new files only. The gate computes its own verdict.
            preflight.write_json(self.root/(name+".input"), candidate)
            cmd = [sys.executable, "-c", "import pathlib,sys; n=sys.argv[1]; "
                   "pathlib.Path(n+'.mp4').write_bytes(n.encode()); "
                   "pathlib.Path(n+'.input').rename(n+'.json')", name]
            self.cfg["proof"].setdefault("repairs", []).append(dict(target=target, change="adjust bridge",
                timeout=10, command=cmd, render=name+".mp4", ledger=name+".json"))
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "Baseline retained"):
                gate["repair"](self.root, self.plan, "test", "proof", preflight.write_json)
        folder = self.root/preflight.PLAN_DIR/"reviews/test"
        self.assertEqual(len(list(folder.glob("*.json"))), 2)
        self.assertEqual(json.loads((folder/"proof-1.json").read_text())["regressions"],
                         ["hero/reach/detail/mouth"])
        self.assertEqual((self.root/"proof.mp4").read_bytes(), b"proof")

    def test_reused_still_and_unreviewed_temporal_event_block_proof(self):
        raw = ledger(self.inv, self.digest("proof"), "proof")
        raw["structure"]["hero/hold/camera/jaw"] = raw["structure"]["hero/start/camera/jaw"]
        with patch.object(review.scan_temporal, "scan", return_value=dict(
                render_sha256=self.digest("proof"), frames_decoded=3,
                audio_present=False, candidates=[{"frame": 1}])):
            report = review.evaluate(self.root/"proof.mp4", self.inv, raw, "proof")
        self.assertIn("unreviewed temporal candidate 1", report["open"])
        self.assertEqual(report["structure"]["failed"][0]["key"], "hero/hold/camera/jaw")

    def test_approved_improvement_waits_for_human_and_does_not_change_original(self):
        target = "hero/reach/detail/thumb-base"
        inv = inventory("hand")
        self.cfg["inventory"] = inv
        before = ledger(inv, self.digest("proof"), "proof")
        before["structure"][target]["score"] = 2
        preflight.write_json(self.root/"proof.json", before)
        preflight.write_json(self.root/"new.input", ledger(inv, self.digest("new"), "proof"))
        cmd = [sys.executable, "-c", "from pathlib import Path; "
               "Path('new.mp4').write_bytes(b'new'); Path('new.input').rename('new.json')"]
        self.cfg["proof"]["auto_repair"] = True
        self.cfg["proof"]["repairs"] = [dict(target=target, change="attach thumb base", timeout=10,
                                            command=cmd, render="new.mp4", ledger="new.json")]
        preflight.write_json(self.plan_file, self.plan)
        with patch.dict(preflight.HDR_POLICY, {"check": lambda *a, **kw: None}):
            self.call("approve", "--note", "test only")
            self.review_board()
            with self.assertRaisesRegex(ValueError, "Candidate ready for human review"):
                self.call("set", "--id", "S06", "--status", "done", "--evidence", "proof.json")
            self.assertEqual(self.call("repair", "--stage", "proof"), 0)
            self.assertEqual((self.root/"proof.mp4").read_bytes(), b"proof")
            with self.assertRaisesRegex(ValueError, "review open"):
                self.call("set", "--id", "S06", "--status", "done", "--evidence", "new.json")

    def test_omitted_profile_and_over_budget_plan(self):
        self.cfg["proof"]["repairs"] = [{}] * 3
        with self.assertRaisesRegex(ValueError, "two approved"):
            gate["scope"](self.root, self.plan)
        self.inv["detailed_reviews"][0]["representation"] = "physical3d"
        with self.assertRaisesRegex(ValueError, "six-view"):
            review.checklist(self.inv)

    def test_audio_and_teaching_are_conditional_and_independent(self):
        self.inv.update(audio="narration", teaching=True)
        report = review.evaluate(self.root/"proof.mp4", self.inv, ledger(
            self.inv, self.digest("proof"), "proof"), "proof")
        for message in ("missing narration rubric", "missing teaching rubric", "missing planned audio stream"):
            self.assertIn(message, report["open"])
