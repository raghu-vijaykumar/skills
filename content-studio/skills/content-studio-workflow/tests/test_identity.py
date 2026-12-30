"""Reference approval, species scope and independent identity regressions."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import preflight

ar = preflight.AUTHORED["engine"]()
identity = ar.identity
inc = ar.incremental


def fixture(root, species="human"):
    for filename in ["approval", "sheet", "asset", "proof.mp4", "master.mp4"]:
        if not (root / filename).exists():
            (root / filename).write_text(filename)
    view = dict(view="side", lighting="neutral", expression="calm")
    ref = dict(view, path="sheet", sha256=inc.fingerprint(root/"sheet"),
               landmarks={"face_proportions": [[0,0],[5,0],[0,0],[0,10]]})
    char = dict(kind=species, role="background", design="paint", parts=["hero"],
                views=["side"], expressions=["calm"], version="test", references={"side": ref})
    char["calibration"] = {k: dict(method="visual", route="human", basis=f"Compare {k} to fixture")
                           for k in identity.criteria(char, True)}
    char["calibration"]["face_proportions"] = dict(method="ratio", basis="eye ratio", tolerance=.05)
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
        paths = {stage: "asset"}
    result = dict(instances={})
    for k, path in paths.items():
        result["instances"][k] = dict(character="x", sheet=identity.sheet(spec["characters"]["x"]),
            path=path, sha256=inc.fingerprint(root/path), ratings={})
    out = inc.fingerprint(root / (stage+".mp4" if stage in ("proof", "master") else "asset"))
    pending = identity.check(root, spec, result, stage, out)
    for key, rec in pending["results"].items():
        k, axis = key.split("/")
        result["instances"][k]["ratings"][axis] = dict(
            sample=[[0,0],[5,0],[0,0],[0,10]], score=5, observation=f"{axis} fixture check",
            defect=False, location="frame 1", reviewer="test", token=rec["token"])
    return result


class IdentityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.spec = fixture(self.root)
        self.data = evidence(self.root, self.spec, "proof")

    def check(self):
        return identity.check(self.root, self.spec, self.data, "proof", inc.fingerprint(self.root/"proof.mp4"))

    def test_wrong_face_despite_matching_costume(self):
        self.assertTrue(self.check()["ready"])
        scores = self.data["instances"]["shot"]["ratings"]
        scores["face_proportions"]["sample"][1][0] = 7
        result = self.check()
        self.assertEqual(result["failing"], 1)
        self.assertFalse(result["ready"])
        self.assertEqual(result["results"]["shot/accessories"]["status"], "verified")
        self.assertEqual(result["measurements"]["shot/face_proportions"]["tolerance"], .05)

    def test_cattle_and_temporal_checks(self):
        self.spec = fixture(self.root, "cattle")
        self.data = evidence(self.root, self.spec, "proof")
        for key in ("horns", "coat_pattern", "ears", "tail", "snout", "gait", "temporal_identity"):
            self.assertIn("shot/"+key, self.check()["results"])
        del self.data["instances"]["shot"]["ratings"]["coat_pattern"]
        self.assertFalse(self.check()["ready"])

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

    def test_master_needs_fresh_evidence(self):
        out = inc.fingerprint(self.root/"master.mp4")
        self.assertFalse(identity.check(self.root, self.spec, self.data, "master", out)["ready"])
        full = evidence(self.root, self.spec, "master")
        self.assertTrue(identity.check(self.root, self.spec, full, "master", out)["ready"])
        full["instances"]["delivery"]["ratings"]["nose"]["score"] = 4
        self.assertFalse(identity.check(self.root, self.spec, full, "master", out)["ready"])
