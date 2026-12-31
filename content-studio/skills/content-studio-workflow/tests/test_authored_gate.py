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

    def plan_gates(self, cast=None):
        from test_identity import evidence, asset_fixture
        asset_fixture(self.root, self.plan)
        # Synthetic files exercise dependency replay without touching a production draft.
        self.plan["render_policy"] = dict(frames=3, sources=["check.dat"])
        source = self.root/"check.dat"
        source.write_bytes(b"isolated fixture")
        cells = gate["required_cells"](self.cfg["inventory"])
        for step in self.plan["steps"]:
            name = step["id"]
            _, stage, names = gate["PHASES"].get(name, ("", None, gate["LATE"].get(name, "")))
            if names:
                spec = dict(rubric="unit", evaluator="fixture", observations=name+"-answers.json",
                            inputs=dict(e=dict(path="check.dat")), output="e",
                            requirements={k: dict(family=k, criterion=k, scope="scene", subject="hero",
                                               role="actor", style="anime", representation="2d", context=name,
                                               human=True, inputs=["e"], applicable=True) for k in names.split()})
                if name in ("S04", "S05", "S10"):
                    spec["inputs"]["e"]["path"] = "master.mp4" if name == "S10" else "proof.mp4"
                for key, family in cells.get(name, {}).items():
                    spec["requirements"][key] = dict(next(iter(spec["requirements"].values())),
                                                      family=family, criterion=key)
                if stage == "asset" and cast:
                    for key, actor, sources in gate["component_cells"](cast):
                        spec["inputs"].update({s:dict(path=s) for s in sources})
                        spec["requirements"][key].update(subject=actor, scope="asset", inputs=["e", *sources])
                request = review.incremental.evaluate(self.root, spec, {})
                preflight.write_json(self.root/spec["observations"], {
                    k: dict(token=v["token"], reviewer="fixture", location="frame one",
                            observation=k+" fixture only", score=5, defect=False,
                            **(dict(visibility="clear", count=1, connected=True,
                                    frame=["start","reach","hold"].index(k.split("/")[2])+1,
                                    evidence="render#"+str(["start","reach","hold"].index(k.split("/")[2])+1))
                               if k.startswith("structure/") else {}))
                    for k, v in request["results"].items()})
                step["evaluation"] = spec
            if cast and stage and stage != "design":
                step["identity"] = dict(output="asset", evidence=name+"-character.json")
                record = evidence(self.root, cast, stage)
                preflight.write_json(self.root / step["identity"]["evidence"], record)

    def finish_through(self, target):
        for step in self.plan["steps"]:
            if step["id"] == target:
                break
            if step["id"] != "S02":
                self.call("set", "--id", step["id"], "--status", "done", "--evidence", "checked")


    def review_board(self):
        self.finish_through('S02')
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
        with self.assertRaises(ValueError):
            self.call("verify", "--phase", "before-render")

    def test_held_excerpts_bind_source_and_cannot_expand_or_write(self):
        from render_guard import dispatch
        def pin(name):
            return hashlib.sha256((self.root/name).read_bytes()).hexdigest()
        def save(name, data):
            preflight.write_json(self.root/name, data)
        digest = hashlib.sha256(self.plan_file.read_bytes()).hexdigest()
        for name in ("approval", "checklist"):
            preflight.write_json(self.plan_file.with_name(name+".json"),
                                 dict(plan_sha256=digest, review_note="fixture"))
        hold = self.plan_file.with_name("render-hold.json")
        window = dict(start=1, stop=2, target="face", reason="Check gaze")
        base = dict(plan_sha256=digest, frames=10, decision="blocked", blockers=["original"], previews=[window])
        save("prior.json", base)
        save("cast.json", {"version": 2})
        current = dict(base, blockers=["pending identity"], original_hold="prior.json",
                       review_inputs={p:pin(p) for p in ("prior.json", "proof.json", "cast.json")},
                       proof_sha256=pin("proof.mp4"))
        def run(inputs=("proof.mp4",), **kw):
            return dispatch(self.root, "excerpt", 1, 2, 10, inputs=inputs, **kw)
        preflight.write_json(hold, current)
        self.assertEqual(run(), "excerpt")
        for job in ("master", "proof", "worker", "preview"):
            with self.assertRaisesRegex(ValueError, "pending identity"):
                dispatch(self.root, job, 1, 2, 10)
        for args in (dict(inputs=()), dict(inputs=["master.mp4"]), dict(output="proof.mp4"),
                     dict(inputs=["proof.mp4","master.mp4"])):
            with self.assertRaises(ValueError):
                run(**args)
        preflight.write_json(hold, dict(current, previews=[dict(window, stop=3)]))
        with self.assertRaisesRegex(ValueError, "extend"):
            run()
        preflight.write_json(hold, current)
        for name in ("proof.mp4", "proof.json", "cast.json", "prior.json"):
            original = (self.root/name).read_bytes()
            (self.root/name).write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "Stale review input"):
                run()
            (self.root/name).write_bytes(original)
        hold.write_text('{"frames": 10, "frames": 12}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            run()

    def test_component_readiness(self):
        from test_identity import fixture
        cast = fixture(self.root, "cattle")
        row = cast["instances"][0]
        row.update(representation="3d", model_sources={"animal.blend":"fixture"})
        with self.assertRaisesRegex(ValueError, "inventory components"):
            list(gate["component_cells"](cast))
        parts = dict(body=["trunk"], face=["muzzle"], eyes=["left", "right"], mouth=["jaw"],
                     feet=["hooves"], hair=["coat"], horns=["horn-L","horn-R"])
        omitted = dict(hands="Hooves instead", garment="Unclothed cow", accessories="No collar")
        cast["construction"] = dict(x=dict(components=parts, omissions=omitted))
        cells = list(gate["component_cells"](cast))
        self.assertIn(("build/x/horns/horn-R/clearance","x",{"animal.blend"}), cells)
        with self.assertRaisesRegex(ValueError, "independent asset"):
            gate["validate_components"]({}, cast)
        omitted["hands"] = ""
        with self.assertRaisesRegex(ValueError, "inventory components"):
            list(gate["component_cells"](cast))

    def test_fk_candidate_replays_model_before_and_after_build(self):
        import os
        import subprocess
        from test_identity import fixture
        scripts = Path(__file__).resolve().parents[2]/"content-studio-video/animation/blender/scripts"
        sys.path.insert(0, str(scripts))
        self.addCleanup(sys.path.remove, str(scripts))
        import bind_humanoid as fk
        blender = os.environ.get("BLENDER_EXE")
        model = self.root/"actor.blend"
        if blender:
            # Exercise the installed builder on neutral geometry. All review
            # records below are test fixtures, never real cast approvals.
            code = f"""import bpy,json,sys
sys.path.insert(0,{str(scripts)!r})
from humanoid import Humanoid
bpy.ops.wm.read_factory_settings(use_empty=True)
body=Humanoid(bpy.data.materials.new('fixture')).build()
bpy.context.scene['anchor_map']=json.dumps(body.anchors)
bpy.ops.wm.save_as_mainfile(filepath={str(model)!r})"""
            p = subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec",
                                "--python-exit-code", "1", "--python-expr", code],
                               capture_output=True, cwd=self.root, timeout=90,
                               env=dict(os.environ, BLENDER_USER_RESOURCES=str(self.root)),
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(p.returncode, 0, (p.stdout+p.stderr)[-500:])
        else:
            model.write_bytes(b"stand-in for host gate checks")
        cast = self.inv["cast"] = fixture(self.root)
        for row in cast["instances"]:
            row["representation"] = "3d"
            if row["stage"] == "asset":
                row["model_sources"] = {model.name: fk.digest(model)}
        cast["construction"] = dict(x=dict(components={key:[key] for key in gate["COMPONENTS"]}))
        self.plan_gates(cast)
        rig = next(s for s in self.plan["steps"] if s["id"]=="S02R")
        output = self.root/"rig.blend"
        rig["fk_candidates"] = dict(x=dict(source=model.name, output=output.name))
        preflight.write_json(self.plan_file, self.plan)
        with patch.dict(preflight.HDR_POLICY, {"check": lambda *a, **kw: None}):
            self.call("approve", "--note", "fixture")
            self.review_board()
            self.finish_through("S02A")
            with patch.object(fk, "_build") as worker:
                with self.assertRaises(ValueError):
                    fk.build(self.root, "x", blender)
                worker.assert_not_called()
            self.call("set", "--id", "S02A", "--status", "done", "--evidence", "checked")
            self.assertTrue(fk.build(self.root,"x",blender,True)["eligible"])
            scores = self.root/"S02A-answers.json"
            original_scores = scores.read_bytes()
            changed = preflight.read_json(scores)
            changed["build/x/hair/hair/clearance"]["score"] = 4.49
            preflight.write_json(scores, changed)
            with self.assertRaises(ValueError):
                fk.build(self.root, "x", blender, True)
            scores.write_bytes(original_scores)
            answer = self.root/"S02A-character.json"
            valid = answer.read_bytes()
            wrong = preflight.read_json(answer)
            wrong["instances"]["asset"]["ratings"]["accessories"]["score"] = 4.49
            preflight.write_json(answer, wrong)
            with patch.object(fk, "_build") as worker:
                with self.assertRaisesRegex(ValueError,"Identity evidence"):
                    fk.build(self.root,"x",blender)
                worker.assert_not_called()
            answer.write_bytes(valid)
            original = model.read_bytes()
            def change_source(exe, source, target, pin):
                target.write_bytes(b"stale")
                source.write_bytes(b"changed")
            with patch.object(fk, "_build", side_effect=change_source) as worker:
                with self.assertRaises(ValueError):
                    fk.build(self.root,"x",blender)
                with self.assertRaises(ValueError):
                    fk.build(self.root,"x",blender)
                self.assertEqual(worker.call_count,1)
                self.assertFalse(output.exists())
            model.write_bytes(original)
            if blender:
                report = fk.build(self.root,"x",blender)
                self.assertEqual(report["model"], fk.digest(output))
                self.assertEqual(model.read_bytes(), original)
                with self.assertRaisesRegex(ValueError,"previous revision"):
                    fk.build(self.root,"x",blender)

    def test_early_identity_and_render_dispatch(self):
        from render_guard import dispatch, windows
        from test_identity import fixture
        import copy
        self.inv["cast"] = fixture(self.root)
        # Part of this exposure is offscreen. A changed projection must
        # invalidate the exclusion even after every checklist step passed.
        camera = self.root / "camera"
        camera.write_text("original")
        inc = gate["engine"]().incremental
        scan = self.root / "visibility.json"
        preflight.write_json(scan, dict(sources={"camera": inc.fingerprint(camera)},
            method="camera bounds v1", reasons=dict(outside="Entirely outside frame"),
            ranges=dict(close=dict(possible=[[1, 3]], outside=[[0, 1]], not_drawn=[]))))
        self.inv["cast"]["visibility"] = dict(frames=3, path=scan.name, sha256=inc.fingerprint(scan),
            occurrences=dict(close=dict(shot="close", character="x", interval=[0, 3])))
        for row in self.inv["cast"]["instances"]:
            if row["stage"] in ("blocking", "shot", "delivery"):
                row.update(visibility_id="close", frame_range=[1, 3], window="frames [1,3)")
        self.plan_gates(self.inv["cast"])
        self.plan["render_policy"]["previews"] = [
            dict(start=1, stop=2, target="eye", reason="blink")]
        reordered = copy.deepcopy(self.plan)
        reordered["steps"][4:6] = reversed(reordered["steps"][4:6])
        with self.assertRaisesRegex(ValueError, "reordered"):
            gate["phase_plan"](reordered)
        incomplete = copy.deepcopy(self.plan)
        cells = gate["required_cells"](self.inv)
        del incomplete["steps"][6]["evaluation"]["requirements"][next(iter(cells["S02B"]))]
        with self.assertRaisesRegex(ValueError, "independent observation"):
            gate["phase_plan"](incomplete)
        preflight.write_json(self.plan_file, self.plan)
        (self.root/"proof.mp4").unlink()
        with patch.dict(preflight.HDR_POLICY, {"check": lambda *a, **kw: None}):
            self.call("approve", "--note", "fixture")
            self.review_board()
            self.finish_through("S02A")
            answer = self.root/"S02A-character.json"
            valid = answer.read_bytes()
            row = preflight.read_json(answer)
            row["instances"]["asset"]["ratings"]["face_proportions"]["sample"][1][0] = 8
            preflight.write_json(answer, row)
            with self.assertRaisesRegex(ValueError, "Identity evidence"):
                self.call("set", "--id", "S02A", "--status", "done", "--evidence", "wrong face")
            with self.assertRaisesRegex(ValueError, "Complete S02A"):
                self.call("set", "--id", "S02R", "--status", "done", "--evidence", "skip")
            for job in ("proof", "master", "worker"):
                with self.assertRaises(ValueError):
                    dispatch(self.root, job)
            self.assertEqual(dispatch(self.root, "preview", 1, 2, 3), "preview")
            hold = self.plan_file.with_name("render-hold.json")
            preflight.write_json(hold, {"plan_sha256": "old"})
            for route in ("worker", "proof", "preview", "excerpt"):
                with self.assertRaisesRegex(ValueError, "Stale render hold"):
                    dispatch(self.root, route, 1, 2, 3)
            hold.unlink()
            for a, b, n in [(0,3,3), (0,1,3), (2,3,3), (1,2,4)]:
                with self.assertRaises(ValueError):
                    dispatch(self.root, "preview", a, b, n)
            with self.assertRaisesRegex(ValueError, "union"):
                windows(dict(frames=3, previews=[dict(start=i, stop=i+1, target="x", reason="eye")
                                                for i in range(3)]))
            answer.write_bytes(valid)
            self.call("set", "--id", "S02A", "--status", "done", "--evidence", "repaired")
            (self.root/"asset").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Identity evidence"):
                self.call("set", "--id", "S02R", "--status", "done", "--evidence", "stale")
            (self.root/"asset").write_bytes(b"asset")
            scores = self.root/"S03P-answers.json"
            data = preflight.read_json(scores)
            data["temporal"]["score"] = 4.5
            preflight.write_json(scores, data)
            self.finish_through("S04")
            self.assertEqual(dispatch(self.root, "proof"), "proof")
            self.assertEqual(self.call("verify", "--phase", "before-render"), 0)
            camera.write_text("new framing")
            for job in ("proof", "worker"):
                with self.assertRaisesRegex(ValueError, "stale visibility"):
                    dispatch(self.root, job)
            camera.write_text("original")
            self.assertEqual(dispatch(self.root, "proof"), "proof")
            data["temporal"]["score"] = 4.49
            preflight.write_json(scores, data)
            with self.assertRaisesRegex(ValueError, "failing"):
                dispatch(self.root, "worker")
            scores.unlink()
            with self.assertRaises(ValueError):
                dispatch(self.root, "proof")
            data["temporal"]["score"] = 4.5
            preflight.write_json(scores, data)
            (self.root/"check.dat").write_text("changed")
            with self.assertRaises(ValueError):
                dispatch(self.root, "proof")
            path = self.plan_file.with_name("checklist.json")
            data = preflight.read_json(path)
            del data["items"][4]["gates"]
            preflight.write_json(path, data)
            with self.assertRaisesRegex(ValueError, "altered"):
                dispatch(self.root, "proof")

    def test_notes_and_stale_evidence_never_complete(self):
        from test_identity import fixture, evidence
        self.inv["cast"] = fixture(self.root)
        self.plan_gates(self.inv["cast"])
        preflight.write_json(self.plan_file, self.plan)
        for stage in ("proof", "master"):
            path = self.root/(stage+".json")
            record = json.loads(path.read_text())
            record["identity"] = evidence(self.root, self.inv["cast"], stage)
            preflight.write_json(path, record)
        with patch.dict(preflight.HDR_POLICY, {"check": lambda *a, **kw: None}):
            self.call("rubric")
            matrix = json.loads((self.plan_file.parent/"required-observations.json").read_text())
            self.assertIn("hero/hold/camera/nose", matrix["structure"])
            self.call("approve", "--note", "fixture")
            with self.assertRaisesRegex(ValueError, "before continuing"):
                self.call("set", "--id", "S06", "--status", "done", "--evidence", "looks fine")
            self.review_board()
            self.finish_through("S06")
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
                timeout=10, command=cmd, render=name+".mp4", ledger=name+".json", preview=dict(start=1, stop=2)))
        from test_identity import fixture
        self.inv["cast"] = fixture(self.root)
        self.plan_gates(self.inv["cast"])
        self.plan["render_policy"]["previews"] = [dict(start=1, stop=2, target=target, reason="nose")]
        preflight.write_json(self.plan_file, self.plan)
        self.call("approve", "--note", "test only")
        digest = preflight.plan_hash(self.plan_file)
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "Baseline retained"):
                gate["repair"](self.root, self.plan, digest, "proof", preflight.write_json)
        folder = self.root/preflight.PLAN_DIR/"reviews"/digest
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
        inv["no_characters_reason"] = "Isolated mechanical test hand with no character"
        self.cfg["inventory"] = inv
        self.plan_gates()
        before = ledger(inv, self.digest("proof"), "proof")
        before["structure"][target]["score"] = 2
        preflight.write_json(self.root/"proof.json", before)
        preflight.write_json(self.root/"new.input", ledger(inv, self.digest("new"), "proof"))
        cmd = [sys.executable, "-c", "from pathlib import Path; "
               "Path('new.mp4').write_bytes(b'new'); Path('new.input').rename('new.json')"]
        self.plan["render_policy"]["previews"] = [dict(start=1, stop=2, target=target, reason="thumb")]
        self.cfg["proof"]["auto_repair"] = True
        self.cfg["proof"]["repairs"] = [dict(target=target, change="attach thumb base", timeout=10,
                                            command=cmd, preview=dict(start=1, stop=2), render="new.mp4", ledger="new.json")]
        preflight.write_json(self.plan_file, self.plan)
        with patch.dict(preflight.HDR_POLICY, {"check": lambda *a, **kw: None}):
            self.call("approve", "--note", "test only")
            self.review_board()
            self.finish_through("S06")
            with self.assertRaisesRegex(ValueError, "Candidate ready for human review"):
                self.call("set", "--id", "S06", "--status", "done", "--evidence", "proof.json")
            self.assertEqual(self.call("repair", "--stage", "proof"), 0)
            self.assertEqual((self.root/"proof.mp4").read_bytes(), b"proof")
            with self.assertRaisesRegex(ValueError, "review open"):
                self.call("set", "--id", "S06", "--status", "done", "--evidence", "new.json")
            # Even an equivalent ledger reserialization invalidates the exact handoff.
            with (self.root / "new.json").open("a") as stream:
                stream.write(" ")
            with self.assertRaisesRegex(ValueError, "stale repair evidence"):
                self.call("repair", "--stage", "proof")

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
