"""Reference approval, species scope and independent identity regressions."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import preflight

ar = preflight.AUTHORED["engine"]()
identity = ar.identity
inc = ar.incremental


def asset_fixture(root, plan):
    # No network or production credit. Exercise real immutable pins against an empty test provider.
    api = preflight.ASSETS
    plan["asset_library"] = {}
    with patch.dict(api["search"].__globals__, external=lambda _: dict(providers=["Poly Haven"], matches={})):
        for subject in api["subjects"](plan):
            kind = "character" if any(s.get("cloud", {}).get("character") == subject for s in plan["steps"]) else "image"
            request = dict(subject=subject, query="synthetic-asset-abc", use="fixture", style="test", kind=kind)
            decision = dict(select="generate", reviewer="fixture", reason="test only",
                            reject={}, why_not_adapt="No matching fixture")
            plan["asset_library"][subject] = api["lock"](root, request, decision)["pin"]


def fixture(root, species="human"):
    for filename in ["approval", "sheet", "asset", "proof.mp4", "master.mp4"]:
        if not (root / filename).exists():
            (root / filename).write_text(filename)
    from PIL import Image
    Image.new("RGB", (64, 64), "navy").save(root/"sheet", format="PNG")
    view = dict(view="side", lighting="neutral", expression="calm")
    ref = dict(view, path="sheet", sha256=inc.fingerprint(root/"sheet"),
               landmarks={"face_proportions": [[0,0],[5,0],[0,0],[0,10]]})
    char = dict(kind=species, framing="full-body", role="background", design="paint", parts=["hero"],
                views=["side"], expressions=["calm"], version="test", references={"side": ref})
    char["calibration"] = {k: dict(method="visual", route="human", basis=f"Compare {k} to fixture")
                           for k in identity.criteria(char, True)}
    char["calibration"]["face_proportions"] = dict(method="ratio", basis="eye ratio", tolerance=.05)
    ratings = {axis: dict(score=4.5, location="side panel", observation="reviewed "+axis, defect=False)
               for axis in identity.criteria(char, False)}
    preflight.write_json(root/"approval", dict(actor="human", decision="approved", note="fixture",
        identity="x", implementation=inc.version(), reviewer="fixture",
        sheet=identity.sheet(char), ratings=dict(side=ratings)))
    char["approval"] = dict(decision="approved", reviewer="fixture", sheet=identity.sheet(char),
                            record="approval", sha256=inc.fingerprint(root/"approval"))
    rows = [dict(view, id=stage, stage=stage, shot="close", character="x", representation="2d",
                 reference="side", location="frame 1", pose="rest", window="frames 1-3")
            for stage in ("asset", "rig", "blocking", "shot", "delivery")]
    return dict(evaluator="test", complete=True, characters={"x": char}, instances=rows)


def evidence(root, spec, stage):
    paths = dict(asset="asset", shot="proof.mp4", delivery="master.mp4")
    if stage == "proof":
        del paths["delivery"]
    if stage in ("asset", "rig", "blocking", "shot"):
        paths = {"asset": "asset", stage: "asset"}
    result = dict(instances={})
    for k, path in paths.items():
        result["instances"][k] = dict(character="x", sheet=identity.sheet(spec["characters"]["x"]),
            path=path, sha256=inc.fingerprint(root/path), ratings={})
    out = inc.fingerprint(root / (stage+".mp4" if stage in ("proof", "master") else "asset"))
    for phase in (["asset"] if stage=="asset" else ["asset", stage]):
        inputs = dict(instances={"asset": result["instances"]["asset"]}) if phase=="asset" else result
        pending = identity.check(root, spec, inputs, phase, inc.fingerprint(root/"asset") if phase=="asset" else out)
        for key, rec in pending["results"].items():
            k, axis = key.split("/")
            if k=="asset" and phase!="asset":
                continue
            anchor = spec["characters"]["x"]["references"]["side"].get("landmarks", {}).get(axis)
            result["instances"][k]["ratings"][axis] = dict(
                sample=anchor if anchor and axis=="stud_side" else [[0,0],[5,0],[0,0],[0,10]],
                score=5, observation=f"{axis} fixture check",
                defect=False, location="frame 1", reviewer="test", token=rec.get("token"))
    return result


class IdentityTests(unittest.TestCase):
    def test_identity_repair_retains_a_same_grade_regression(self):
        # Two real, separately evaluated assets. The intended visual fix must
        # not hide a worse normalized landmark ratio in the same grade band.
        def run(name, width, eye):
            path = self.root / "asset"
            path.write_text(name)
            data = evidence(self.root, self.spec, "asset")
            ratings = data["instances"]["asset"]["ratings"]
            ratings["eyes"].update(score=eye, defect=eye < 4.5)
            ratings["face_proportions"]["sample"][1][0] = width
            return identity.check(self.root, self.spec, data, "asset", inc.fingerprint(path))
        target = "asset/eyes"
        axis = "asset/face_proportions"
        base = run("baseline", 5.3, 4)
        revised = run("candidate", 5.4, 5)
        self.assertTrue(revised["ready"])
        for report in (base, revised):
            self.assertEqual(report["results"][axis]["observation"]["score"], 4.5)
        result = inc.compare(base, revised, target)
        self.assertEqual(result["action"], "retain_baseline")
        self.assertEqual(result["regressions"], [axis])
        self.assertAlmostEqual(result["measurements"][axis]["change"], .01)
        improved = run("restored", 5.2, 5)
        self.assertEqual(inc.compare(base, improved, target)["action"], "review_candidate")
        for change in (dict(tolerance=.25), dict(reference=[]), dict(metrics=[.5,.5,float("nan")])):
            altered = dict(improved, measurements={axis:dict(improved["measurements"][axis], **change)})
            self.assertEqual(inc.compare(base, altered, target)["unresolved"], [axis])
        self.assertEqual(inc.compare(base, dict(improved, measurements={}), target)["action"], "retain_baseline")
        self.assertEqual(inc.compare(base, dict(improved, evaluator="other"), target)["action"], "retain_baseline")

    def test_design_failure_holds_sibling_views_only(self):
        instances = {key: dict(stage=stage, character=actor) for key, stage, actor in (
            ("front","asset","a"), ("side","asset","a"), ("neighbor","asset","b"),
            ("walk","shot","a"), ("run","shot","a"))}
        graph = dict(requirements={ident+"/"+axis: {} for ident in instances
                                   for axis in ("whole_likeness", "silhouette", "brows")})
        results = {key: dict(status="reused") for key in graph["requirements"]}
        results["front/silhouette"]["status"] = "open"
        results["walk/whole_likeness"]["status"] = "failing"
        order = identity.refinement_order(instances, graph, results, dict(missing=[], collisions=[]))
        self.assertEqual(set(order["held"]), {"front/brows", "side/brows", "walk/brows"})
        self.assertEqual(order["blockers"]["asset/a"], ["front/silhouette"])

    def test_wrong_design_holds_detail_work_and_does_not_spend_repair(self):
        from unittest.mock import patch
        ratings = self.data["instances"]["asset"]["ratings"]
        ratings["brows"].update(score=3, defect=True, correction="raise brow")
        for change in (dict(score=4.49), dict(defect=True), dict(token="stale")):
            with patch.dict(ratings["whole_likeness"], change):
                report = self.check()
                group = report["refinement"]["held"]["asset/brows"]
                self.assertIn("asset/whole_likeness", report["refinement"]["blockers"][group])
                self.assertNotIn("asset/whole_likeness", report["refinement"]["held"])
                self.assertEqual(report["results"]["asset/brows"]["status"], "failing")
                gate = preflight.AUTHORED["attempt_step"]
                with patch.dict(gate.__globals__, authorize_repair=lambda *_: self.fail("dispatched")):
                    with self.assertRaisesRegex(ValueError, "Baseline retained"):
                        gate(self.root, dict(cast=self.spec, repairs=[dict(target="asset/brows")]),
                             "S02A-identity", report, preflight.write_json, "fixture")
                self.assertFalse(list(self.root.rglob("*-evidence-*.json")))
        report.pop("refinement")
        with self.assertRaisesRegex(ValueError, "Recheck identity"):
            gate(self.root, dict(cast=self.spec, repairs=[dict(target="asset/brows")]),
                 "S02A-identity", report, preflight.write_json, "fixture")
        ratings["whole_likeness"]["score"] = 4.5
        self.assertNotIn("asset/brows", self.check()["refinement"]["held"])
        del ratings["silhouette"]
        self.assertIn("asset/brows", self.check()["refinement"]["held"])

    def test_foundation_then_details_share_adapter_budget_and_resume(self):
        actor = self.spec["characters"]["x"]
        for axis in ("whole_likeness", "eyes", "brows"):
            actor["calibration"][axis].pop("route")
        record = inc.parse((self.root/"approval").read_bytes())
        record["sheet"] = identity.sheet(actor)
        preflight.write_json(self.root/"approval", record)
        actor["approval"].update(sheet=record["sheet"], sha256=inc.fingerprint(self.root/"approval"))
        data = evidence(self.root, self.spec, "asset")
        for axis in ("whole_likeness", "eyes", "brows"):
            del data["instances"]["asset"]["ratings"][axis]
        command = [sys.executable, "-c", """import json,sys
p=json.load(sys.stdin)
print(json.dumps([dict(key=c['key'],token=c['token'],location=p['context']['location'],
 observation='Fixture compares the '+c['criterion'],score=4.5,defect=False,status='rated')
 for c in p['checks']]))"""]
        for limit in (1, 2):
            path = self.root/f"ratings{limit}.json"
            preflight.write_json(path, data)
            step = dict(id="S02A", identity=dict(evidence=path.name, output="asset", stage="asset",
                cast=self.spec, adapter=dict(command=command, timeout=10, retries=0, max_calls=limit)))
            def run():
                return preflight.AUTHORED["character_step"](self.root, step, preflight.write_json, plan_hash="fixture")
            if limit == 1:
                with self.assertRaisesRegex(ValueError, "Identity evidence incomplete"):
                    run()
            self.assertTrue(run())
            log = inc.parse(path.with_name(path.name+".calls.json").read_bytes())
            self.assertEqual(len(log), 2)
            self.assertEqual(log[0]["keys"], ["asset/whole_likeness"])
            self.assertEqual(set(log[1]["keys"]), {"asset/eyes", "asset/brows"})

    def test_shared_geometry_needs_independent_current_reviews(self):
        import copy
        import math
        from unittest.mock import patch
        spec = self.spec
        char = spec["characters"]["x"]
        other = spec["characters"]["y"] = dict(char, parts=["second"], design="second")
        record = inc.parse((self.root/"approval").read_bytes())
        record.update(identity="y", sheet=identity.sheet(other))
        preflight.write_json(self.root/"approval2", record)
        other["approval"] = dict(char["approval"], record="approval2", sheet=identity.sheet(other),
                                 sha256=inc.fingerprint(self.root/"approval2"))
        spec["instances"].extend(dict(row, character="y", id=row["id"]+"2") for row in list(spec["instances"]))
        contours = {k:[[r*math.cos(i*math.pi/16), r*math.sin(i*math.pi/16)] for i in range(32)]
                    for k,r in [("outline",10),("eye",2),("profile",1)]}
        digest = inc.fingerprint(self.root/"asset")
        data = {"instances": {}}
        for ident, name in [("asset","x"),("asset2","y")]:
            sheet = identity.sheet(spec["characters"][name])
            paths = copy.deepcopy(contours)
            if name == "y":
                paths = {k:[[4*x+21, 3*y-13] for x,y in reversed(v[7:]+v[:7])] for k,v in paths.items()}
            trace = dict(sha256=digest, sheet=sheet, instance=ident, extractor="test1", location=ident,
                         contours=paths)
            data["instances"][ident] = dict(character=name, sheet=sheet, path="asset", sha256=digest,
                                             face_trace=trace, ratings={})
        def run():
            return identity.check(self.root, spec, data, "asset", digest)
        pending = run()
        for key, rec in pending["results"].items():
            ident, axis = key.split("/")
            data["instances"][ident]["ratings"][axis] = dict(
                sample=[[0,0],[5,0],[0,0],[0,10]], score=5, observation=axis+" test",
                defect=False, location="frame 1", reviewer="fixture", token=rec["token"])
        failed = run()
        self.assertFalse(failed["ready"])
        self.assertEqual(len(failed["face_comparison"]["collisions"]), 1)
        self.assertIn("asset/shared_face", failed["refinement"]["blockers"]["asset/x"])
        token = failed["face_comparison"]["collisions"][0]["token"]
        for ident, row in data["instances"].items():
            row["shared_face_review"] = dict(instance=ident, actor="human", reviewer="fixture",
                observation="checked "+ident, token=token, location="face "+ident,
                reason="twins in fixture", score=4.5, defect=False)
        self.assertTrue(run()["ready"])
        self.assertEqual(run()["weakest"],4.5)
        candidate = data["instances"]["asset2"]
        decision = candidate["shared_face_review"]
        for key, value in [("actor","ai"),("score",4.49),("token","stale"),("defect",True),
                           ("observation","checked asset"),("instance","asset")]:
            with patch.dict(decision, {key:value}):
                self.assertFalse(run()["ready"])
        trace = candidate["face_trace"]
        for key,value in [("sha256","wrong"),("sheet","other"),("contours",{}),("extractor","test2")]:
            with patch.dict(trace, {key:value}):
                self.assertFalse(run()["ready"])
        # Species-specific profile tracing catches the same copied muzzle.
        for character in spec["characters"].values():
            character["kind"] = "cattle"
        for row in data["instances"].values():
            row["face_trace"]["sheet"] = identity.sheet(spec["characters"][row["character"]])
        def compare():
            instances = {row["id"]:row for row in spec["instances"]}
            return identity.compare_faces(spec["characters"], instances, data["instances"],
                lambda _: digest, lambda *_: None)
        self.assertEqual(len(compare()["collisions"]), 1)
        with patch.dict(trace["contours"], {"outline":[[i,i] for i in range(32)]}):
            self.assertIn("asset2", compare()["missing"])
        del candidate["shared_face_review"]
        trace["contours"]["eye"][0][0] += 1
        self.assertFalse(compare()["collisions"])
        del candidate["face_trace"]
        self.assertEqual(compare()["missing"], ["asset2"])
        self.assertFalse(run()["ready"])

    def test_design_drafts_resume_without_approval(self):
        roster = self.spec["characters"]
        def queue():
            return identity.inspection_queue(roster, identity.references(self.spec, self.root))
        approved = queue()
        self.assertEqual(identity.resume_inspections(approved, {})["counts"]["approved"], approved["distinct"])
        original = inc.parse((self.root / "approval").read_bytes())
        del roster["x"]["approval"]
        q = queue()
        rev = q["decisions"]["x"]["revision"]
        rows = original["ratings"]["side"]
        draft = {rev: dict(actor="human", reviewer="fixture", revision=rev, ratings={"side": rows})}
        done = identity.resume_inspections(q, draft)
        self.assertEqual(done["pending"], {})
        self.assertEqual(done["decisions_required"], ["x"])
        self.assertFalse(identity.references(self.spec, self.root)["x"]["approved"])
        del rows["eyes"]
        rows["nose"]["score"] = 4.49
        rows["hair"]["observation"] = rows["brows"]["observation"].upper()
        rows["style"]["score"] = True
        progress = identity.resume_inspections(q, draft)
        self.assertEqual(progress["counts"]["verified"], q["distinct"] - 5)
        work = progress["work"]
        self.assertEqual((work["eligible"], work["waiting"]), (1, 4))
        self.assertEqual(work["packets"][0]["checks"], {"style": "open"})
        rows["style"]["score"] = 4.5
        follow = identity.resume_inspections(q, draft)["work"]
        self.assertEqual((follow["eligible"], follow["waiting"]), (4, 0))
        self.assertEqual([p["checks"] for p in follow["packets"] if p["route"] == "correct"],
                         [{"nose": "failed"}])
        rows["style"]["score"] = True
        self.assertEqual(progress["pending"][rev]["side"], dict(
            eyes="open", nose="failed", hair="duplicate", brows="duplicate", style="open"))
        draft[rev]["actor"] = "machine"
        self.assertEqual(identity.resume_inspections(q, draft)["counts"]["verified"], 0)
        draft[rev]["actor"] = "human"
        roster["x"]["version"] = "changed"
        stale = identity.resume_inspections(queue(), draft)
        self.assertEqual(stale["ignored"], [rev])
        self.assertEqual(stale["counts"]["verified"], 0)
        rows["extra"] = rows["nose"]
        self.assertEqual(identity.resume_inspections(q, draft)["ignored"], [rev])

    def test_screen_veto_survives_signed_decision_and_complete_draft(self):
        char = self.spec["characters"]["x"]
        report = dict(identity="x", basis=identity.screen_basis(char), implementation=inc.version(),
                      evaluator="paired visual study v1", inputs={"sheet": inc.fingerprint(self.root/"sheet")},
                      results=[dict(panel=p, axis=a, score=4.5, defect=False, location=p,
                                    observation=f"Matched {a} in side panel", correction="Compare the jaw")
                               for p, a in identity.design_checks(char) if a in identity.FOUNDATION])
        decision = inc.parse((self.root/"approval").read_bytes())
        def bind():
            preflight.write_json(self.root/"pass.json", report)
            char["design_screen"] = dict(path="pass.json", sha256=inc.fingerprint(self.root/"pass.json"))
            decision["sheet"] = identity.sheet(char)
            preflight.write_json(self.root/"approval", decision)
            char["approval"].update(sheet=decision["sheet"], sha256=inc.fingerprint(self.root/"approval"))
            return identity.references(self.spec, self.root)
        self.assertTrue(bind()["x"]["approved"])
        import authored_gate
        plan = dict(reference_record="subset", designs={"x": dict(char)})
        preflight.write_json(self.root/"subset", {"x": dict(char)})
        authored_gate.design_evidence(self.root, plan, "sheets")
        preflight.write_json(self.root/"subset", {"x": {k:v for k,v in char.items() if k!="design_screen"}})
        with self.assertRaisesRegex(ValueError, "changed design screen"):
            authored_gate.design_evidence(self.root, plan, "sheets")
        a, b = report["results"][:2]
        a.update(score=4.49)
        b.update(score=None, defect=None)
        refs = bind()
        self.assertFalse(refs["x"]["approved"])
        q = identity.inspection_queue(self.spec["characters"], refs)
        rev = q["decisions"]["x"]["revision"]
        draft = {rev: dict(actor="human", reviewer="test", revision=rev, ratings=decision["ratings"])}
        work = identity.resume_inspections(q, draft)["work"]
        self.assertEqual({p["route"] for p in work["packets"]}, {"collect", "correct"})
        self.assertEqual(work["eligible"], 2)
        self.assertTrue(all(p["findings"] for p in work["packets"]))
        with self.assertRaisesRegex(ValueError, "resolve"):
            identity.validate_receipt(self.root, "x", char)
        (self.root/"pass.json").write_text("{}")
        self.assertFalse(identity.references(self.spec, self.root)["x"]["design_verified"])
        for field, bad in [("identity","y"), ("implementation","old"), ("basis","other"),
                           ("inputs",{"sheet":"wrong"}), ("results",report["results"][:-1]),
                           ("results",report["results"]+[a])]:
            with self.subTest(field=field):
                previous = report[field]
                report[field] = bad
                self.assertFalse(bind()["x"]["design_verified"])
                report[field] = previous
        a.update(score=True)
        self.assertFalse(bind()["x"]["design_verified"])

    def test_inline_decision_is_actor_and_version_bound(self):
        import copy
        data = self.spec["characters"]["x"]
        file = self.root / "approval"
        original = inc.parse(file.read_bytes())
        identity.validate_receipt(self.root, "x", data)
        with self.assertRaisesRegex(ValueError, "identity"):
            identity.validate_receipt(self.root, "other", data)
        with self.assertRaisesRegex(ValueError, "stale"):
            identity.validate_receipt(self.root, "x", data, implementation="changed")
        for key in ("identity", "implementation", "extra"):
            receipt = copy.deepcopy(original)
            if key == "extra":
                receipt["ratings"]["side"]["old-eye"] = dict(score=1)
            else:
                del receipt[key]
            preflight.write_json(file, receipt)
            data["approval"]["sha256"] = inc.fingerprint(file)
            state = identity.references(self.spec, self.root)["x"]
            self.assertTrue(state["design_verified"])
            self.assertFalse(state["approved"])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.spec = fixture(self.root)
        self.data = evidence(self.root, self.spec, "proof")

    def check(self):
        return identity.check(self.root, self.spec, self.data, "proof", inc.fingerprint(self.root/"proof.mp4"))

    def test_portrait_requires_separate_matched_body(self):
        from PIL import Image
        char = self.spec["characters"]["x"]
        del char["framing"]
        self.assertIn("framing", identity.references(self.spec, self.root)["x"]["reason"])
        char.update(framing="portrait")
        refs = lambda: identity.references(self.spec, self.root)["x"]
        self.assertEqual(refs()["body_gaps"], {"side": "missing full-body panel"})
        path = self.root/"body.png"
        Image.new("RGB", (80, 96), "green").save(path)
        body = dict(path=path.name, sha256=inc.fingerprint(path), panel="left",
                    framing="full-body", view="side", lighting="sun", pose="rest")
        char["body_references"] = {"seat": body}
        char["references"]["side"]["body_reference"] = "seat"
        self.assertIn("mismatch", refs()["body_gaps"]["side"])
        body["lighting"] = "neutral"
        self.assertTrue(refs()["design_verified"])
        file = self.root/"approval"
        receipt = inc.parse(file.read_bytes())
        receipt["sheet"] = identity.sheet(char)
        def sign():
            preflight.write_json(file, receipt)
            char["approval"].update(sheet=receipt["sheet"], sha256=inc.fingerprint(file))
        sign()
        self.assertFalse(refs()["approved"])
        receipt["ratings"]["seat"] = {axis: receipt["ratings"]["side"].pop(axis)
                                       for axis in identity.BODY}
        receipt["ratings"]["seat"]["clothing"]["score"] = 4.49
        sign()
        self.assertFalse(refs()["approved"])
        receipt["ratings"]["seat"]["clothing"]["score"] = 4.5
        sign()
        self.assertTrue(refs()["approved"])
        self.data = evidence(self.root, self.spec, "proof")
        self.assertTrue(self.check()["ready"])
        self.spec["instances"][0]["body_reference"] = "unknown"
        self.assertFalse(self.check()["ready"])
        self.spec["instances"][0].pop("body_reference")
        self.spec["instances"][0]["pose"] = "walking"
        self.data["instances"]["asset"]["ratings"] = {}
        self.assertEqual(self.check()["results"]["asset/silhouette"]["status"], "open")
        self.spec["instances"][0]["pose"] = "rest"
        path.write_bytes(b"changed")
        self.assertIn("reference bytes changed", refs()["reason"])

    def test_shared_body_distinct_expression_panels_and_packets(self):
        from PIL import Image
        char = self.spec["characters"]["x"]
        path = self.root/"body.png"
        Image.new("RGB", (80, 96), "brown").save(path)
        char.update(framing="portrait", body_references={"seat": dict(path=path.name,
            sha256=inc.fingerprint(path), panel="left", framing="full-body", view="side",
            lighting="neutral", pose="rest")})
        char["references"]["side"].update(body_reference="seat", panel="top")
        for axis in ("whole_likeness", "eyes", "clothing", "silhouette"):
            char["calibration"][axis].pop("route")
        file = self.root/"approval"
        receipt = inc.parse(file.read_bytes())
        receipt["sheet"] = identity.sheet(char)
        receipt["ratings"]["seat"] = {axis: receipt["ratings"]["side"].pop(axis)
                                       for axis in identity.BODY}
        preflight.write_json(file, receipt)
        char["approval"].update(sheet=receipt["sheet"], sha256=inc.fingerprint(file))
        self.data = evidence(self.root, self.spec, "proof")
        previous = self.check()
        # Sheet scheduling pairs the correct body panel with the face, and
        # leaves body-only silhouette work on its own evidence.
        import copy
        roster = copy.deepcopy(self.spec["characters"])
        del roster["x"]["approval"]
        queue = identity.inspection_queue(roster, identity.references(dict(characters=roster), self.root))
        work = identity.resume_inspections(queue, {})["work"]
        evidence_by_axis = {axis: p["evidence"] for p in work["packets"] for axis in p["checks"]}
        self.assertEqual(evidence_by_axis["whole_likeness"], ["side", "seat"])
        self.assertEqual(evidence_by_axis["face_proportions"], ["side"])
        self.assertEqual(evidence_by_axis["silhouette"], ["seat"])
        self.assertNotIn("eyes", evidence_by_axis)
        self.assertEqual(work["eligible"] + work["waiting"], queue["distinct"])
        ratings = self.data["instances"]["asset"]["ratings"]
        self.data["instances"]["asset"]["ratings"] = {}
        initial = self.check()
        self.assertIn("asset/eyes", initial["routes"]["waiting_for_likeness"])
        self.assertIn("asset/clothing", initial["routes"]["waiting_for_likeness"])
        self.data["instances"]["asset"]["ratings"] = {
            axis: rating for axis, rating in ratings.items() if axis in identity.FOUNDATION}
        for packet in initial["packets"]:
            if not packet["checks"][0]["key"].startswith("asset/"):
                continue
            answers, errors = ar.grouped.validate(packet, [
                dict(ratings[row["criterion"]], status="rated", key=row["key"]) for row in packet["checks"]])
            self.assertFalse(errors)
            for key, rating in answers.items():
                self.data["instances"]["asset"]["ratings"][key.split("/")[1]] = rating
        packets = initial["packets"] + self.check()["packets"]
        paths = {check["key"]: {e["path"] for e in packet["evidence"]}
                 for packet in packets for check in packet["checks"]}
        self.assertEqual(paths["asset/eyes"], {"sheet", "asset"})
        self.assertEqual(paths["asset/whole_likeness"], {"sheet", "body.png", "asset"})
        self.assertEqual(paths["asset/clothing"], {"body.png", "asset"})
        self.assertEqual(paths["asset/silhouette"], paths["asset/clothing"])
        # A changed body must be signed again. Previously observed facial
        # proportions can survive, while the changed silhouette cannot.
        Image.new("RGB", (80, 96), "red").save(path)
        self.assertFalse(self.check()["ready"])
        char["body_references"]["seat"]["sha256"] = inc.fingerprint(path)
        receipt["sheet"] = identity.sheet(char)
        preflight.write_json(file, receipt)
        char["approval"].update(sheet=receipt["sheet"], sha256=inc.fingerprint(file))
        for row in self.data["instances"].values():
            row.update(sheet=receipt["sheet"], ratings={})
        replay = identity.check(self.root, self.spec, self.data, "proof",
                                inc.fingerprint(self.root/"proof.mp4"), previous)
        self.assertEqual(replay["results"]["asset/face_proportions"]["status"], "reused")
        self.assertEqual(replay["results"]["asset/silhouette"]["status"], "open")
        char["expressions"].append("upset")
        char["references"]["sad"] = dict(char["references"]["side"], expression="upset", panel="bottom")
        identity.validate_design(self.root, "x", char)
        keys = list(identity.design_checks(char))
        self.assertEqual([k for k, axis in keys if axis == "clothing"], ["seat"])
        self.assertEqual([k for k, axis in keys if axis == "eyes"], ["side", "sad"])

    def test_separate_turnarounds_and_local_repair(self):
        from copy import deepcopy
        gate = preflight.AUTHORED
        spec = self.spec
        second = dict(spec["instances"][0], id="second", pose="second pose")
        spec["instances"].append(second)
        other = self.root/"second.png"
        other.write_bytes(b"distinct comparison fixture")
        cfg = dict(cast=spec, output={"asset":"asset", "second":other.name},
                   stage="asset", evidence="study.json")
        step = dict(id="S02A", identity=cfg)
        outputs = gate["identity_outputs"](self.root, cfg)
        with self.assertRaises(ValueError):
            gate["identity_outputs"](self.root, dict(cfg, output=dict(asset="asset")))
        with self.assertRaises(ValueError):
            identity.check(self.root, spec, {}, "master", outputs)
        a = self.data["instances"]["asset"]
        b = dict(deepcopy(a), **outputs["second"])
        evidence_file = self.root/cfg["evidence"]
        items = dict(instances=dict(asset=a, second=b))
        def bind(output):
            pending = identity.check(self.root, spec, dict(instances={
                k:dict(v,ratings={}) for k,v in items["instances"].items()}), "asset", output)
            for key, row in pending["results"].items():
                name, axis = key.split("/")
                items["instances"][name]["ratings"][axis]["token"] = row["token"]
        bind(outputs)
        preflight.write_json(evidence_file, items)
        receipt = gate["character_step"](self.root, step, preflight.write_json)
        self.assertTrue(receipt)
        alias = self.root/"alias"
        alias.write_bytes(other.read_bytes())
        b["path"] = alias.name
        self.assertFalse(identity.check(self.root, spec, items, "asset", outputs)["ready"])
        b["path"] = other.name
        b["ratings"]["face_proportions"]["sample"][1][0] = 8
        baseline = identity.check(self.root, spec, items, "asset", outputs)
        self.assertEqual(baseline["failing"], 1)
        candidate = self.root/"candidate"
        candidate.write_bytes(b"fixed second")
        b.update(path=candidate.name, sha256=inc.fingerprint(candidate))
        b["ratings"]["face_proportions"]["sample"][1][0] = 5
        bind(dict(outputs, second=dict(path=b["path"], sha256=b["sha256"])))
        repair = dict(target="second/face_proportions", paths=dict(output=candidate.name),
                      observations="fix.json")
        preflight.write_json(self.root/"fix.json", items)
        fixed = gate["evaluate_repair"](self.root, cfg, repair, baseline, inc)
        self.assertTrue(fixed["ready"])
        self.assertEqual(baseline["results"]["asset/eyes"]["token"], fixed["results"]["asset/eyes"]["token"])
        other.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Baseline changed"):
            gate["evaluate_repair"](self.root, cfg, repair, baseline, inc)
        with self.assertRaises(ValueError):
            gate["character_step"](self.root, step, preflight.write_json, dict(identity=receipt))

    def test_faceless_background_attachment_is_measured_before_animation(self):
        from PIL import Image, ImageDraw
        reg = dict(size=[64,64], box=[12,6,52,60], anchors=[[32,16],[32,45]])
        def shape(file, width):
            mask = Image.new("RGBA", (64,64))
            draw = ImageDraw.Draw(mask)
            draw.ellipse((21,6,43,26), fill="black")
            draw.rectangle((15,32,48,56), fill="black")
            if width:
                draw.line((32,22,32,38), fill="black", width=width)
            mask.save(self.root/file, "PNG")
        char = self.spec["characters"]["x"]
        char.update(silhouette_only=True, design_basis="Cut paper spectator",
                    locomotion="walking", design_sources={"approval-art":inc.fingerprint(self.root/"asset")},
                    omissions={"eyes":"No interior ink", "nose":"Single solid disc"})
        (self.root/"approval-art").write_text("asset")
        for role in ("principal","supporting"):
            with self.assertRaises(ValueError):
                identity.criteria(dict(char, role=role), False)
        axes = identity.criteria(char, True)
        self.assertTrue({"head_contour","head_attachment","gait","silhouette","body_proportions"} <= set(axes))
        self.assertNotIn("eyes", axes)
        self.assertIn("body_motion", identity.criteria(dict(char, locomotion="undifferentiated"), True))
        for axis in axes:
            char["calibration"][axis] = dict(method="visual", route="human", basis=axis+" comparison")
        ref = char["references"]["side"]
        for width in (0,1,8):
            shape("sheet", width)
            ref.update(sha256=inc.fingerprint(self.root/"sheet"), attachment=reg)
            self.assertEqual(identity.references(self.spec, self.root)["x"]["design_verified"],width==8)
        rating = dict(score=5, location="side panel", observation="Observed fixture", defect=False)
        file = self.root/"approval"
        receipt = inc.parse(file.read_bytes())
        receipt.update(sheet=identity.sheet(char), ratings={"side":{a:dict(rating, observation="Compare "+a) for a in identity.criteria(char,False)}})
        preflight.write_json(file, receipt)
        char["approval"].update(sheet=receipt["sheet"],sha256=inc.fingerprint(file))
        def run(width):
            shape("asset",width)
            output=inc.fingerprint(self.root/"asset")
            row = dict(character="x", path="asset", sha256=output, sheet=identity.sheet(char), ratings={})
            data = dict(instances=dict(asset=row))
            pending = identity.check(self.root,self.spec,data,"asset",output)
            for key, result in pending["results"].items():
                if key != "asset/head_connection":
                    row["ratings"][key.split("/")[1]] = dict(rating, token=result["token"],
                                                             reviewer="fixture", location="frame 1")
            return identity.check(self.root,self.spec,data,"asset",output)
        broken, thin, ok = [run(width) for width in (0,1,8)]
        target = "asset/head_connection"
        self.assertEqual([r["weakest"] for r in (broken,thin,ok)],[1,4,5])
        self.assertEqual(broken["results"][target]["status"],"failing")
        self.assertTrue(ok["ready"])
        self.assertEqual(inc.compare(broken,thin,target)["action"],"retain_baseline")
        self.assertEqual(inc.compare(broken,ok,target)["action"],"review_candidate")
        with self.assertRaises(ValueError):
            identity.attachment(self.root/"asset",dict(reg,anchors=[[32,16],[32,16]]))
        Image.new("RGBA",(64,64),"black").save(self.root/"asset","PNG")
        with self.assertRaises(ValueError):
            identity.attachment(self.root/"asset",reg)

    def test_panel_bounds_and_motion_guides_in_actual_packets(self):
        char = self.spec["characters"]["x"]
        side = char["references"]["side"]
        side.update(panel="first", panel_box=[0,0,32,64])
        char["references"]["next"] = dict(side, panel="second", panel_box=[32,0,64,64],
                                           expression="curious")
        char["calibration"]["eyes"].pop("route")
        file = self.root/"approval"
        receipt = inc.parse(file.read_bytes())
        receipt["ratings"]["next"] = receipt["ratings"]["side"]
        receipt["sheet"] = identity.sheet(char)
        preflight.write_json(file, receipt)
        char["approval"].update(sheet=receipt["sheet"], sha256=inc.fingerprint(file))
        row = next(r for r in self.spec["instances"] if r["stage"] == "shot")
        row["motion_panels"] = ["side","next"]
        self.data = evidence(self.root, self.spec, "proof")
        self.data["instances"]["asset"]["ratings"]["eyes"].update(
            key="asset/eyes", status="rated", request="verified model eyes")
        del self.data["instances"]["shot"]["ratings"]["eyes"]
        result = self.check()
        packet = next(p for p in result["packets"] if p["checks"][0]["key"] == "shot/eyes")
        self.assertEqual(packet["context"]["model"], "asset")
        self.assertNotIn("reference_box", packet["context"])
        self.assertNotIn("motion_panels", packet["context"])
        self.assertEqual({p["path"] for p in packet["evidence"]}, {"asset", "proof.mp4"})
        self.assertEqual(packet["context"]["window"], row["window"])
        self.assertEqual(len(packet["evidence"]), 2)
        row["motion_panels"].reverse()
        self.assertNotEqual(result["results"]["shot/eyes"]["token"],
                            self.check()["results"]["shot/eyes"]["token"])
        row["motion_panels"] = ["side","unknown"]
        self.assertFalse(self.check()["ready"])
        self.assertEqual(self.check()["results"]["shot/eyes"]["status"],"open")
        for value in [["side"],["side","side"],[], "side"]:
            row["motion_panels"] = value
            with self.assertRaisesRegex(ValueError, "ordered motion"):
                self.check()
        for bad in [[0,0,32,64], [32,0,65,64], [42,0,41,64], [True,0,40,64], None]:
            char["references"]["next"]["panel_box"] = bad
            with self.assertRaisesRegex(ValueError,"panel bounds"):
                identity.validate_design(self.root, "x", char)

    def test_pose_reuses_model_and_separates_staging_structure_and_drift(self):
        for rep in ("2d", "2.5d", "3d"):
            spec = fixture(self.root)
            for item in spec["instances"]:
                item["representation"] = rep
            shot = next(i for i in spec["instances"] if i["stage"]=="shot")
            proof = inc.fingerprint(self.root/"proof.mp4")
            baseline = evidence(self.root, spec, "proof")
            prior = identity.check(self.root, spec, baseline, "proof", proof)
            self.assertTrue(prior["ready"])
            shot.update(pose="raised hand", expression="smile", lighting="dusk",
                        joints=["wrist", "elbow"], contacts=["palm.bell"], staging="Touch the bell")
            revised = evidence(self.root, spec, "proof")
            revised["instances"]["asset"] = baseline["instances"]["asset"]
            def run():
                return identity.check(self.root, spec, revised, "proof", proof, prior)
            after = run()
            self.assertTrue(after["ready"], after["issues"])
            self.assertEqual(after["model_bindings"], {"shot":"asset"})
            self.assertNotIn("shot/silhouette", after["results"])
            self.assertNotIn("shot/expression", after["results"])
            self.assertEqual(after["results"]["asset/whole_likeness"], prior["results"]["asset/whole_likeness"])
            self.assertNotEqual(after["results"]["shot/acting"]["token"], prior["results"]["shot/acting"]["token"])
            scores = revised["instances"]["shot"]["ratings"]
            for axis in ("acting", "physics", "anatomy", "deformation", "joint.wrist", "contact.palm.bell",
                         "staging", "temporal_identity", "whole_likeness"):
                with self.subTest(axis=axis, rep=rep):
                    if after["layers"]["shot/"+axis] != "drift":
                        self.assertEqual(after["results"]["shot/"+axis]["dependencies"], ["shot/candidate"])
                    scores[axis]["score"] = 4.49
                    self.assertFalse(run()["ready"])
                    scores[axis]["score"] = 4.5
            self.assertTrue(run()["ready"])
            shot["identity_changes"] = ["nose"]
            delta = run()
            self.assertFalse(delta["ready"])
            self.assertEqual(delta["results"]["shot/nose"]["status"], "open")
            self.assertEqual(delta["results"]["shot/acting"]["status"], "verified")
            self.assertNotIn("shot/hair", delta["results"])
            shot["redraw"] = True
            self.assertIn("shot/hair", run()["results"])

    def test_rig_replays_bound_model_and_refuses_asset_substitution(self):
        import authored_gate
        source = self.root / "character.blend"
        source.write_bytes(b"isolated asset version one")
        self.spec["instances"][0]["model_sources"] = {source.name: inc.fingerprint(source)}
        data = evidence(self.root, self.spec, "rig")
        model = data["instances"].pop("asset")
        preflight.write_json(self.root/"model.json", dict(instances=dict(asset=model)))
        cfg = dict(model_evidence="model.json", cast=self.spec, stage="rig")
        def check():
            bound = authored_gate.bind_models(self.root, cfg, data, inc)
            return identity.check(self.root, self.spec, bound, "rig", inc.fingerprint(self.root/"asset"))
        self.assertTrue(check()["ready"])
        self.assertNotIn("rig/acting", check()["results"])
        data["instances"]["asset"] = dict(model, path="replacement")
        with self.assertRaisesRegex(ValueError, "substituted"):
            check()
        del data["instances"]["asset"]
        source.write_bytes(b"unreviewed replacement")
        result = check()
        self.assertFalse(result["ready"])
        self.assertIn("rig/deformation", result["refinement"]["held"])

    def test_wrong_face_despite_matching_costume(self):
        self.assertTrue(self.check()["ready"])
        scores = self.data["instances"]["shot"]["ratings"]
        scores["face_proportions"]["sample"][1][0] = 7
        result = self.check()
        self.assertEqual(result["failing"], 1)
        self.assertFalse(result["ready"])
        self.assertEqual(result["results"]["asset/accessories"]["status"], "verified")
        self.assertNotIn("shot/accessories", result["results"])
        self.assertEqual(result["measurements"]["shot/face_proportions"]["tolerance"], .05)

    def test_shared_reference_preserves_each_decision_and_rejects_stale_ratings(self):
        from PIL import Image, ImageDraw
        from unittest.mock import patch
        img = Image.new("RGBA", (64,64))
        ImageDraw.Draw(img).rectangle((24,0,40,63), fill="white")
        img.save(self.root/"sheet","PNG")
        char = self.spec["characters"]["x"]
        char.update(silhouette_only=True, design_basis="Anonymous paper figure",
                    locomotion="walking", design_sources={"asset":inc.fingerprint(self.root/"asset")})
        char["references"]["side"].update(sha256=inc.fingerprint(self.root/"sheet"),
            attachment=dict(size=[64,64], box=[0,0,64,64], anchors=[[32,16],[32,48]]))
        for axis in ("head_attachment", "head_contour"):
            char["calibration"][axis] = dict(method="visual", basis=axis)
        other = self.spec["characters"]["y"] = dict(char, parts=["other"])
        roster = self.spec["characters"]
        q = identity.inspection_queue(roster, identity.references(self.spec, self.root))
        self.assertEqual(q["mapped"], 2*q["distinct"])
        self.assertEqual((q["deterministic"], q["reused"], q["ai_calls"]), (1, 1, 0))
        self.assertEqual(len(q["drawings"]), 1)
        revision = q["decisions"]["x"]["revision"]
        self.assertEqual(q["decisions"]["y"]["revision"], revision)
        self.assertNotEqual(q["decisions"]["x"]["sheet"], q["decisions"]["y"]["sheet"])
        grades = {a:dict(score=4.5, defect=False, location="side", observation="Compare "+a)
                  for a in identity.criteria(char,False)}
        def submit():
            preflight.write_json(self.root/"review", dict(actor="human", reviewer="test",
                revision=revision, ratings=dict(side=grades)))
            for name, row in roster.items():
                path = self.root/name
                preflight.write_json(path, dict(identity=name, actor="human", reviewer="test",
                    sheet=identity.sheet(row), decision="approved", note="fixture",
                    inspection=dict(path="review", sha256=inc.fingerprint(self.root/"review"))))
                row["approval"] = dict(record=name, reviewer="test", decision="approved",
                    sheet=identity.sheet(row), sha256=inc.fingerprint(path))
        def refs():
            return identity.references(self.spec, self.root)
        submit()
        with patch.object(identity, "validate_ratings", wraps=identity.validate_ratings) as replay:
            self.assertTrue(all(v["approved"] for v in refs().values()))
            self.assertEqual(replay.call_count, 1)
        # The same inspection remains usable, but the second person still
        # needs their own approval. A new failed draft overrides cached work.
        other.pop("approval")
        partial = identity.inspection_queue(roster, refs())
        todo = identity.resume_inspections(partial, {})
        self.assertEqual(todo["decisions_required"], ["y"])
        self.assertEqual(todo["work"]["eligible"], 0)
        self.assertEqual(todo["reused_inspections"][revision]["count"], q["distinct"])
        retry = {revision:dict(actor="human", reviewer="test", revision=revision,
                 ratings=dict(side={"eyes":dict(grades["eyes"], score=4.49)}))}
        reopened = identity.resume_inspections(partial, retry)
        self.assertEqual(reopened["counts"]["failed"], 1)
        self.assertFalse(reopened["reused_inspections"])
        other["approval"] = char["approval"]
        self.assertFalse(refs()["y"]["approved"])
        self.assertTrue(refs()["x"]["approved"])
        grades["eyes"]["score"] = 4.49
        submit()
        self.assertFalse(any(v["approved"] for v in refs().values()))
        grades["eyes"]["score"] = 4.5
        other["version"] = "redrawn"
        submit()
        self.assertFalse(refs()["y"]["approved"])
        self.assertEqual(len(identity.inspection_queue(roster, refs())["drawings"]), 2)
        (self.root/"review").write_text("{}")
        self.assertFalse(refs()["x"]["approved"])

    def test_principal_drawings_and_blanket_decisions_stay_separate(self):
        roster = self.spec["characters"]
        roster["y"] = dict(roster["x"], parts=["other"])
        for char in roster.values():
            char["role"] = "principal"
        queue = identity.inspection_queue(roster, identity.references(self.spec,self.root))
        self.assertEqual(len(queue["drawings"]), 2)
        data = preflight.read_json(self.root/"approval")
        panel = data["ratings"]["side"]
        panel["eyes"]["observation"] = panel["nose"]["observation"].upper()
        with self.assertRaisesRegex(ValueError, "blanket"):
            identity.validate_ratings("x", roster["x"], data["ratings"])

    def eye_insert(self):
        char = self.spec["characters"]["x"]
        char.update(framing="eye-insert", role="anonymous-insert", insert_shot="close", insert_frames=[0, 4],
                    design_basis="Anonymous reflected eye", design_sources={"sheet": inc.fingerprint(self.root/"sheet")},
                    omissions={axis: f"No {axis} in isolated eye design"
                               for axis in ("face_proportions", "nose", "jaw_chin", "hair", "body_proportions",
                                            "clothing", "accessories")})
        char["references"]["side"].update(panel="close", panel_box=[0, 0, 60, 60])
        char["calibration"] = {k: dict(method="visual", route="human", basis="Compare "+k)
                               for k in identity.criteria(char, True)}
        scan = dict(sources=char["design_sources"], method="Single eye",
                    ranges={"eye": dict(possible=[[0,4]], outside=[], not_drawn=[])})
        preflight.write_json(self.root/"scan", scan)
        self.spec["visibility"] = dict(frames=4, path="scan", sha256=inc.fingerprint(self.root/"scan"),
            occurrences={"eye": dict(interval=[0,4], character="x", shot="close")})
        for row in self.spec["instances"]:
            row.update(framing="eye-insert")
            if row["stage"] in ("asset", "rig"):
                row.update(shot="isolated")
            else:
                row.update(visibility_id="eye", frame_range=[0,4], window="frames [0,4)")
        receipt = preflight.read_json(self.root/"approval")
        receipt.update(sheet=identity.sheet(char), ratings=dict(side={
            axis: dict(score=4.5, observation="Compare "+axis, defect=False, location="panel")
            for axis in identity.criteria(char, False)}))
        preflight.write_json(self.root/"approval", receipt)
        char["approval"].update(sheet=receipt["sheet"], sha256=inc.fingerprint(self.root/"approval"))
        return char

    def test_eye_only_checks_every_visible_feature_and_motion(self):
        char = self.eye_insert()
        self.data = evidence(self.root, self.spec, "proof")
        result = self.check()
        self.assertTrue(result["ready"], result["issues"])
        for axis in ("iris", "upper_lid", "lower_lid", "inner_corner", "lashes", "reflection"):
            self.assertIn("asset/"+axis, result["results"])
        for axis in ("gaze", "reflection_motion", "brow_motion", "lid_motion", "temporal_identity"):
            self.assertIn("shot/"+axis, result["results"])
            self.assertNotIn("asset/"+axis, result["results"])
        row = self.data["instances"]["shot"]["ratings"]
        row["reflection_motion"].update(score=4.49, defect=True, correction="Move the flame")
        self.assertFalse(self.check()["ready"])
        del row["reflection_motion"]
        self.assertFalse(self.check()["ready"])
        del char["approval"]
        self.assertFalse(identity.references(self.spec, self.root)["x"]["approved"])

    def test_eye_insert_cannot_cover_actor_or_different_shot(self):
        char = self.eye_insert()
        for change in (dict(role="hero"), dict(kind="deity"), dict(insert_frames=[0, True]),
                       dict(omissions=dict(char["omissions"], brows="Hidden")), dict(design_sources={})):
            with self.assertRaises(ValueError):
                identity.criteria(dict(char, **change), False)
        row = self.spec["instances"][-1]
        for change in (dict(shot="wide"), dict(frame_range=[0,3]), dict(framing="full-body"),
                       dict(frame_range=[0,5]), dict(reference="wrong")):
            with self.assertRaises(ValueError):
                identity.inventory(dict(self.spec, instances=[*self.spec["instances"][:-1], dict(row, **change)]))
        scope = self.spec["visibility"]["occurrences"]
        scope["second"] = dict(scope["eye"], shot="wide")
        with self.assertRaisesRegex(ValueError, "one matching eye occurrence"):
            identity.inventory(self.spec)
        del scope["second"]
        char["references"]["side"]["panel"] = "wide"
        self.assertFalse(identity.references(self.spec, self.root)["x"]["design_verified"])

    def test_standalone_face_needs_explicit_source_and_retains_features(self):
        char = self.spec["characters"]["x"]
        char.update(kind="humanoid", framing="standalone-face", design_basis="Golden line motif",
                    omissions=dict(clothing="No costume in design", body_proportions="Face is entire subject"))
        with self.assertRaises(ValueError):
            identity.criteria(char, False)
        char["role"] = "abstract"
        with self.assertRaises(ValueError):
            identity.criteria(char, False)
        char["design_sources"] = dict(asset=inc.fingerprint(self.root/"asset"))
        axes = identity.criteria(char, True)
        for axis in ("silhouette", "eyes", "brows", "nose", "jaw_chin", "temporal_identity"):
            self.assertIn(axis, axes)
        self.assertNotIn("body_proportions", axes)
        identity.validate_design(self.root, "x", char)
        (self.root/"asset").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "stale design source"):
            identity.validate_design(self.root, "x", char)
        char["omissions"]["eyes"] = "closed"
        with self.assertRaises(ValueError):
            identity.criteria(char, True)
        char["framing"] = "portrait"
        with self.assertRaises(ValueError):
            identity.criteria(char, False)

    def test_cattle_and_temporal_checks(self):
        self.spec = fixture(self.root, "cattle")
        self.data = evidence(self.root, self.spec, "proof")
        for key in ("horns", "coat_pattern", "ears", "tail", "snout", "gait", "temporal_identity"):
            self.assertIn("shot/"+key, self.check()["results"])
        del self.data["instances"]["shot"]["ratings"]["coat_pattern"]
        self.assertFalse(self.check()["ready"])

    def test_bird_keeps_individual_wings_and_motion(self):
        spec = fixture(self.root, "bird")
        result = identity.check(self.root, spec, evidence(self.root, spec, "proof"), "proof",
                                inc.fingerprint(self.root / "proof.mp4"))
        self.assertTrue(result["ready"])
        for axis in ("beak", "left_wing", "right_wing", "plumage", "flight"):
            self.assertIn("shot/" + axis, result["results"])
        for key in ("asset/flight", "shot/muzzle", "shot/fur"):
            self.assertNotIn(key, result["results"])
        char = spec["characters"]["x"]
        char.update(omissions={"eyes": "No eye drawn", "gait": "Airborne only"})
        with self.assertRaises(ValueError):
            identity.criteria(char, True)
        char.update(silhouette_only=True, design_basis="Solid two-wing ink profile")
        self.assertNotIn("eyes", identity.criteria(char, False))
        self.assertIn("flight", identity.criteria(char, True))
        for key in ("flight", "right_wing"):
            with self.assertRaises(ValueError):
                identity.criteria(dict(char, omissions=dict(char["omissions"], **{key: "missing"})), True)

    def test_visibility_is_bound_to_sources_and_complete_motion_windows(self):
        camera = self.root / "camera"
        camera.write_text("camera A")
        scan = dict(sources={"camera": inc.fingerprint(camera)}, method="project bounds v1",
                    reasons={"outside": "Bounding box clears the left edge"},
                    ranges={"hero": dict(possible=[[1, 4]], outside=[[0, 1]], not_drawn=[])})
        scope = self.spec["visibility"] = dict(frames=4, path="scan", occurrences={
            "hero": dict(interval=[0, 4], character="x", shot="close")})
        def pin():
            preflight.write_json(self.root / "scan", scan)
            scope["sha256"] = inc.fingerprint(self.root / "scan")
        pin()
        for row in self.spec["instances"]:
            if row["stage"] in ("shot", "blocking", "delivery"):
                row.update(visibility_id="hero", frame_range=[1, 4], window="frames [1,4)")
        self.data = evidence(self.root, self.spec, "proof")
        self.assertTrue(self.check()["ready"])
        self.assertEqual(self.check()["visibility"]["exclusions"]["hero"][0]["interval"], [0, 1])
        # A second background occurrence is offscreen throughout. A single
        # possible frame must immediately restore all per-stage requirements.
        scope["occurrences"]["off"] = dict(interval=[0,4], character="off", shot="close")
        self.spec["characters"]["off"] = dict(self.spec["characters"]["x"], parts=["off"])
        scan["ranges"]["off"] = dict(possible=[], outside=[[0,4]], not_drawn=[])
        pin()
        self.assertEqual(self.check()["visibility"]["fully_outside"], ["off"])
        self.assertFalse(any(i["key"]=="off" and i["reason"]=="Missing shot instance"
                             for i in self.check()["issues"]))
        self.assertTrue(any(i["key"]=="off" and i["reason"]=="Missing asset instance"
                            for i in self.check()["issues"]))
        scan["ranges"]["off"].update(possible=[[3,4]],outside=[[0,3]])
        pin()
        with self.assertRaisesRegex(ValueError, "Missing visible"):
            self.check()
        del scope["occurrences"]["off"], self.spec["characters"]["off"], scan["ranges"]["off"]
        pin()
        camera.write_text("camera B")
        with self.assertRaisesRegex(ValueError, "stale visibility"):
            self.check()
        # Future camera work is not required to evaluate an isolated asset.
        self.assertFalse(identity.visibility(self.root, self.spec, ["asset"]))
        camera.write_text("camera A")
        (self.root / "scan").write_text("tampered")
        with self.assertRaisesRegex(ValueError, "stale visibility"):
            self.check()
        for bad in ([], [[0, 2]], [[0, 1], [0, 1]], [[0, True]]):
            scan["ranges"]["hero"]["outside"] = bad
            pin()
            with self.assertRaises(ValueError):
                self.check()
        scan["ranges"]["hero"]["outside"] = [[0, 1]]
        scan["reasons"].clear()
        pin()
        with self.assertRaisesRegex(ValueError, "exclusion reason"):
            self.check()
        scan["reasons"]["outside"] = "Left of frame"
        pin()
        self.spec["instances"] = [r for r in self.spec["instances"] if r["stage"] != "shot"]
        with self.assertRaisesRegex(ValueError, "Missing visible"):
            self.check()

    def test_signed_feature_cannot_switch_sides_or_replace_likeness(self):
        char = self.spec["characters"]["x"]
        axis = "stud_side"
        char["features"] = [axis]
        points = [[20, 10], [20, 60], [8, 50]]
        char["references"]["side"]["landmarks"][axis] = points
        calibration = dict(method="side", tolerance=.5, basis="Screen left of bridge to tip",
                           sides={"side": -1}, uncertainty=2)
        char["calibration"][axis] = calibration
        def sign():
            file = self.root / "approval"
            receipt = inc.parse(file.read_bytes())
            receipt["ratings"]["side"][axis] = dict(score=5, observation="Stud on near side",
                                                    defect=False, location="nose")
            receipt["sheet"] = identity.sheet(char)
            preflight.write_json(file, receipt)
            char["approval"].update(sheet=identity.sheet(char), sha256=inc.fingerprint(file))
        sign()
        self.data = evidence(self.root, self.spec, "proof")
        for item in self.data["instances"].values():
            item["ratings"][axis]["sample"] = points
        self.assertTrue(self.check()["ready"])
        rating = self.data["instances"]["shot"]["ratings"][axis]
        rating["sample"] = [[20, 10], [20, 60], [32, 50]]
        result = self.check()
        self.assertEqual(result["results"]["shot/stud_side"]["status"], "failing")
        self.assertEqual(result["measurements"]["shot/stud_side"]["metrics"], (-1, 1, 1))
        self.assertEqual(result["results"]["asset/nose"]["status"], "verified")
        rating["sample"] = [[20, 10], [20, 60], [19, 50]]
        self.assertEqual(self.check()["results"]["shot/stud_side"]["status"], "open")
        calibration["sides"]["side"] = 1
        sign()
        self.assertIn("wrong reference side", self.check()["identities"]["x"]["reason"])
        calibration["sides"]["side"] = -1
        char["calibration"]["nose"] = calibration
        sign()
        self.assertIn("separate calibrated", self.check()["identities"]["x"]["reason"])

    def test_uncertain_and_malformed_side_anchors(self):
        for points in ([[10, 30], [10, 10], [20, 15]], [[0, 1], [2, 10], [1, 6]],
                       [[1, 1], [1, 10], [True, 7]], [[1, 1], [1, 10], [float("nan"), 7]]):
            with self.assertRaises(ValueError):
                identity.side(points, 1)
        self.assertEqual(identity.side([[10, 1], [30, 41], [8, 35]], 2), -1)

    def test_nested_sheet_handoff_pins_editable_sources_and_does_not_reapprove(self):
        folder = self.root / "studies" / "one"
        folder.mkdir(parents=True)
        spec = fixture(folder)
        char = spec["characters"]["x"]
        svg = folder / "ink.svg"
        svg.write_text("ink revision")
        char["design_sources"] = {"ink.svg": inc.fingerprint(svg)}
        self.assertTrue(identity.references(spec, folder)["x"]["design_verified"])
        self.assertFalse(identity.references(spec, folder)["x"]["approved"])
        receipt = preflight.read_json(folder / "approval")
        receipt["sheet"] = identity.sheet(char)
        preflight.write_json(folder / "approval", receipt)
        char["approval"].update(sheet=receipt["sheet"], sha256=inc.fingerprint(folder / "approval"))
        self.assertTrue(identity.references(spec, folder)["x"]["approved"])
        char["reference_root"] = "studies/one"
        self.assertEqual(identity.sheet(char), receipt["sheet"])
        data = evidence(self.root, spec, "proof")
        def check():
            return identity.check(self.root, spec, data, "proof", inc.fingerprint(self.root/"proof.mp4"))
        result = check()
        self.assertTrue(result["ready"])
        self.assertIn("studies/one/sheet", result["files"])
        self.assertNotIn("sheet", result["files"])
        svg.write_text("changed ink")
        blocked = check()
        self.assertFalse(blocked["ready"])
        self.assertFalse(blocked["identities"]["x"]["design_verified"])
        self.assertIn("stale design source", blocked["identities"]["x"]["reason"])
        self.assertFalse(any(row["status"] == "verified" for row in blocked["results"].values()))
        svg.write_text("ink revision")
        self.assertTrue(check()["ready"])
        char["design"] = "new face"
        self.assertFalse(check()["ready"])

    def test_design_sources_cannot_escape_nested_folder(self):
        char = self.spec["characters"]["x"]
        for mount, source in (("..", "outside"), ("studies", "../sheet"),
                              ("studies", str(self.root / "sheet"))):
            with self.assertRaisesRegex(ValueError, "escapes"):
                identity.reference_file(self.root, dict(char, reference_root=mount), source)

    def test_swap_and_missing_sheet(self):
        self.data["instances"]["shot"]["character"] = "other"
        self.assertFalse(self.check()["ready"])
        self.data["instances"]["shot"]["character"] = "x"
        (self.root/"sheet").unlink()
        self.assertFalse(self.check()["ready"])

    def test_no_approval_or_unsupported_metric(self):
        char = self.spec["characters"]["x"]
        del char["approval"]
        self.assertFalse(self.check()["ready"])
        with self.assertRaises(ValueError):
            identity.measure("embedding", 1, 1)
        self.assertEqual(identity.grade(.05, .05), 4.5)
        self.assertLess(identity.grade(.051, .05), 4.5)

    def test_design_intake_requires_view_grades_and_human_receipt(self):
        from PIL import Image
        from render_guard import dispatch
        root = self.root
        data = self.spec["characters"]["x"]
        Image.new("RGB", (64,64), "navy").save(root/"sheet", "PNG")
        data["references"]["side"]["sha256"] = inc.fingerprint(root/"sheet")
        plan = dict(schema_version=1, kind="design", goal="study", inputs=["asset"],
                    deliverables=["sheet"], system_profile={"profile":"test"},
                    steps=preflight.default_steps("design"), reference_record="references.json",
                    designs=dict(x=dict(data, guide="asset", brief="asset",
                        guide_sha256=inc.fingerprint(root/"asset"), brief_sha256=inc.fingerprint(root/"asset"))))
        data.update(plan["designs"]["x"])
        asset_fixture(root, plan)
        preflight.write_json(root/preflight.PLAN_DIR/"plan.json",plan)
        def run(*args):
            return preflight.main(["--folder",str(root),*args])
        def finish(key):
            run("set","--id",key,"--status","done","--evidence","fixture")
        preflight.write_json(root/preflight.PLAN_DIR/"plan.json", dict(plan, asset_library={}))
        for action in (["review"], ["approve","--note","fixture"]):
            with self.assertRaisesRegex(ValueError, "Missing asset-library search"):
                run(*action)
        preflight.write_json(root/preflight.PLAN_DIR/"plan.json", plan)
        run("approve","--note","fixture")
        receipt = root/".content-studio/assets"/(plan["asset_library"]["x"]+".json")
        saved = receipt.read_bytes()
        receipt.write_text("{}")
        with self.assertRaisesRegex(ValueError,"Changed asset search"):
            preflight.approved(root)
        receipt.write_bytes(saved)
        with self.assertRaises(ValueError):
            dispatch(root,"proof")
        with self.assertRaisesRegex(ValueError,"Complete I01"):
            finish("I02")
        finish("I01")
        def submit(actor, score):
            ratings = {k: dict(score=5, location="side view", observation="reviewed "+k, defect=False)
                       for k in identity.criteria(data,False)}
            ratings["eyes"]["score"]=score
            preflight.write_json(root/"approval",dict(actor=actor,decision="approved",note="fixture",
                identity="x", implementation=inc.version(), sheet=identity.sheet(data),
                reviewer="fixture",ratings=dict(side=ratings)))
            data["approval"].update(sheet=identity.sheet(data),sha256=inc.fingerprint(root/"approval"))
            preflight.write_json(root/"references.json",dict(x=data))
            finish("I02")
        with self.assertRaisesRegex(ValueError,"human"):
            submit("machine",5)
        path = root/preflight.PLAN_DIR/"reviews"/"I02-design.json"
        report = preflight.read_json(path)
        self.assertFalse(report["ready"])
        work = report["resume"]["work"]
        self.assertGreater(work["waiting"], 0)
        self.assertTrue(all(p["phase"]=="foundation" for p in work["packets"]))
        self.assertTrue(all(len(p["checks"]) <= 8 for p in work["packets"]))
        with self.assertRaisesRegex(ValueError,"eyes"):
            submit("human",4.49)
        guide = data.pop("guide")
        with self.assertRaisesRegex(ValueError,"changed reference scope"):
            submit("human",4.5)
        data["guide"] = guide
        submit("human",4.5)
        run("verify","--phase","complete")
        (root/"asset").write_bytes(b"new")
        with self.assertRaisesRegex(ValueError,"changed"):
            run("verify","--phase","complete")

    def test_direct_receipt_requires_actual_panel_judgments(self):
        char = self.spec["characters"]["x"]
        file = self.root / "approval"
        receipt = inc.parse(file.read_bytes())
        for actor, score in (("machine", 5), ("human", 4.49), ("human", True), ("human", 4.5)):
            receipt["actor"] = actor
            receipt["ratings"]["side"]["eyes"]["score"] = score
            preflight.write_json(file, receipt)
            char["approval"]["sha256"] = inc.fingerprint(file)
            self.assertEqual(self.check()["ready"], actor == "human" and score == 4.5)
        file.write_text("approved")
        char["approval"]["sha256"] = inc.fingerprint(file)
        self.assertFalse(self.check()["ready"])

    def test_diagonal_coverage_cannot_replace_each_required_pair(self):
        char = self.spec["characters"]["x"]
        char.update(views=["side", "front"], expressions=["calm", "question"])
        char["references"]["side"]["panel"] = "side"
        char["references"]["other"] = dict(char["references"]["side"], panel="other",
                                            view="front", expression="question")
        self.spec["instances"].append(dict(self.spec["instances"][0], id="other",
            view="front", expression="question", reference="other"))
        result = self.check()
        self.assertIn("missing matched expression view", result["identities"]["x"]["reason"])
        self.assertIn("Missing isolated asset for side / question", [i["reason"] for i in result["issues"]])

    def test_reuse_keeps_anchors_but_never_delivery_or_invalid_replacements(self):
        out = inc.fingerprint(self.root / "master.mp4")
        full = evidence(self.root, self.spec, "master")
        baseline = identity.check(self.root, self.spec, full, "master", out)
        for name in ("asset", "delivery"):
            del full["instances"][name]["ratings"]["face_proportions"]
        result = identity.check(self.root, self.spec, full, "master", out, baseline)
        self.assertEqual(result["results"]["delivery/face_proportions"]["status"], "open")
        key = "asset/face_proportions"
        self.assertEqual(result["results"][key]["status"], "reused")
        self.assertEqual(result["measurements"][key], baseline["measurements"][key])
        full["instances"]["asset"]["ratings"]["face_proportions"] = {}
        self.assertEqual(identity.check(self.root, self.spec, full, "master", out, baseline)
                         ["results"][key]["status"], "open")
        del full["instances"]["asset"]["ratings"]["face_proportions"]
        baseline["measurements"][key]["sample"] = []
        self.assertEqual(identity.check(self.root, self.spec, full, "master", out, baseline)
                         ["results"][key]["status"], "open")

    def test_master_needs_fresh_evidence(self):
        out = inc.fingerprint(self.root/"master.mp4")
        self.assertFalse(identity.check(self.root, self.spec, self.data, "master", out)["ready"])
        full = evidence(self.root, self.spec, "master")
        self.assertTrue(identity.check(self.root, self.spec, full, "master", out)["ready"])
        full["instances"]["delivery"]["ratings"]["temporal_identity"]["score"] = 4
        self.assertFalse(identity.check(self.root, self.spec, full, "master", out)["ready"])
