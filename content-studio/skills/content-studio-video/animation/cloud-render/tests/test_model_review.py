"""Independent readiness and model-stage gates for a shape-only pilot."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import colab_render as app
import model_review as review


class ModelReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.identity = app.AUTHORED["engine"]().identity
        self.design = dict(kind="deity",role="principal",framing="full-body")
        self.axes = self.identity.criteria(self.design,False)+app.EXTRA
        self.cfg = dict(character="actor")
        self.pin("model",b"editable shape")
        self.pin("sheet",b"approved generation guide")
        self.cast = dict(characters={"actor":self.design},instances=[
            dict(stage="asset", character="actor", model_sources={"model":self.cfg["model_sha256"]})])
        def row(key):
            return dict(observation=key,location="panel",score=4.5,status="verified")
        self.source = dict(sheet=self.cfg["sheet_sha256"],repair={"thumb":"separate"},
                           views={v:{a:row(a) for a in self.axes} for v in app.LAYOUT},
                           readiness={v:{a:row(a) for a in review.READY} for v in app.LAYOUT})
        self.source["views"]["front"]["thumb"].update(score=3.5,status="failing")
        self.pin("review",json.dumps(self.source).encode())
        self.pin("evidence",b"isolated neutral views")
        self.output = dict(model=self.cfg["model_sha256"],review=self.cfg["review_sha256"],
            reviewer="test",checks={v+"/"+a:dict(row(a),comparison="separated at base",
            evidence="evidence",sha256=self.cfg["evidence_sha256"]) for v in app.LAYOUT for a in self.axes})

    def pin(self,key,raw):
        path = self.root/key
        path.write_bytes(raw)
        self.cfg[key] = key
        self.cfg[key+"_sha256"] = app.sha(path)

    def check(self):
        self.pin("findings",json.dumps(self.output).encode())
        return review.require_model(self.root,self.cfg,self.cast,self.identity)

    def test_open_thumb_resumes_only_after_evidence(self):
        self.assertEqual(set(review.review(self.source,app.LAYOUT,self.axes)),{"front/thumb"})
        row = self.output["checks"]["front/thumb"]
        for score in [4.49, None, True, float("inf")]:
            row["score"] = score
            with self.assertRaises(ValueError):
                self.check()
        row["score"] = 4.5
        self.assertTrue(self.check())
        row["comparison"] = ""
        with self.assertRaises(ValueError):
            self.check()

    def test_no_missing_or_stale_credit(self):
        self.assertTrue(self.check())
        (self.root/"evidence").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.check()
        del self.output["checks"]["front/thumb"]
        with self.assertRaisesRegex(ValueError,"Unreviewed"):
            self.check()

    def test_incomplete_readiness(self):
        self.source["readiness"]["right"]["coverage"]["score"] = 4.49
        with self.assertRaises(ValueError):
            review.review(self.source,app.LAYOUT,self.axes)

    def test_invalid_defer_and_untracked_repair(self):
        del self.source["repair"]["thumb"]
        with self.assertRaises(ValueError):
            review.review(self.source,app.LAYOUT,self.axes)
        self.source["views"]["front"]["pose"]["score"] = 3
        self.source["repair"].update(pose="ignore",thumb="fix")
        with self.assertRaisesRegex(ValueError,"front/pose"):
            review.review(self.source,app.LAYOUT,self.axes)

    def test_workflow_replays_required_study(self):
        from unittest.mock import patch
        # Keep the standard character decision independent. This test exercises
        # only the additional model-evidence check and its persisted stamp.
        self.check()
        self.design["shape_study"] = True
        gate = app.AUTHORED["stage_identity"]
        step = dict(id="S02A")
        plan = dict(authored_review=dict(inventory=dict(cast=self.cast)))
        item = dict(id="S02A",gates=dict(identity="asset"))
        with patch.dict(gate.__globals__,{"character_step":lambda *a,**k:"fixture"}):
            with self.assertRaisesRegex(ValueError,"Missing model"):
                gate(self.root,plan,step,item,None,True)
            step["shape_reviews"] = {"actor":self.cfg}
            gate(self.root,plan,step,item,None,True)
            gate(self.root,plan,step,item,None)
            (self.root/"model").write_bytes(b"new mesh")
            with self.assertRaisesRegex(ValueError,"Stale model"):
                gate(self.root,plan,step,item,None)

    def test_six_views_are_not_interchangeable(self):
        self.source["views"]["back"]["eyes"] = dict(status="hidden",observation="rear",location="back",score=None)
        self.assertIn("front/thumb",review.review(self.source,app.LAYOUT,self.axes))
        self.source["views"]["front"]["eyes"] = self.source["views"]["back"]["eyes"]
        with self.assertRaises(ValueError):
            review.review(self.source,app.LAYOUT,self.axes)
