"""Offline contract tests. No project inputs, external requests or paid jobs."""
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import assets as a


class Library(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.channel = Path(temp.name).resolve()
        self.root = self.channel / "drafts/film/shot"
        self.root.mkdir(parents=True)
        self.request = dict(subject="vessel", query="testvessel", kind="prop", style="ink", use="film")
        self.choose = dict(reviewer="artist", reason="Matches the board", select="library/cup/1.0")
        self.new = dict(reviewer="artist", reason="Needs shallow rim", select="generate", reject={},
                        why_not_adapt="No source has the required profile")
        for name in ("cup.glb", "rights", "view", "ceramic.png"):
            (self.root/name).write_bytes(name.encode())
        self.report = self.root / "review.json"
        self.row = dict(policy=a.POLICY, id="cup", title="TestVessel", version="1.0", kind="prop",
                        creator="maker", source="studio", style="ink", use="film", tags=["clay"],
                        reviewer="artist", rights="owned", cleared=True, rights_evidence="rights",
                        rights_evidence_sha256=a.sha(self.root/"rights"), file="cup.glb",
                        file_sha256=a.sha(self.root/"cup.glb"), dependencies={"ceramic.png": a.sha(self.root/"ceramic.png")},
                        ratings={key:dict(evidence="view", sha256=a.sha(self.root/"view"),
                                          score=4.5 if key=="scale" else 5, defect=False,
                                          location="side", observation="checked "+key)
                                 for key in (*a.criteria("prop"), "handle/joint")})
        provider = patch.object(a, "external", return_value=dict(providers=["Poly Haven"], matches={}))
        self.mock = provider.start()
        self.addCleanup(provider.stop)

    def register(self):
        a.create(self.report, self.row)
        return Path(a.register(self.root, self.report)["version"])

    def test_shared_across_drafts_and_local_first(self):
        folder = self.register()
        self.assertEqual(folder, self.channel/"assets/reuse/cup/1.0")
        other = self.channel/"drafts/other"
        other.mkdir()
        result = a.lock(other, self.request, self.choose)
        self.mock.assert_not_called()
        self.assertEqual(result["minimum"], 4.5)
        self.assertEqual(a.resolve(other, result["pin"])["path"], str(folder/"cup.glb"))
        with self.assertRaises(FileExistsError):
            a.register(self.root, self.report)

    def test_each_rating_independent(self):
        axis = self.row["ratings"]["handle/joint"]
        for field, bad in (("score", 4.499), ("score", True), ("score", float("nan")),
                           ("score", 5.1), ("defect", True), ("observation", "pending"), ("location", "")):
            with self.subTest(field=field, value=bad), patch.dict(axis, {field:bad}), self.assertRaises(ValueError):
                a.validate(self.root, self.row)
        del self.row["ratings"]["appearance"]
        with self.assertRaisesRegex(ValueError, "Missing applicable"):
            a.validate(self.root, self.row)

    def test_rights_and_paths(self):
        for change in [dict(rights="unknown"), dict(cleared=False), dict(rights="CC-BY", credit=""),
                       dict(file="../cup.glb"), dict(policy="old")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                a.validate(self.root, dict(self.row, **change))
        self.report.write_text('{"a":5,"a":4.5}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            a.read(self.report)

    def test_replay_on_each_change(self):
        folder = self.register()
        pin = a.lock(self.root, self.request, self.choose)["pin"]
        plan = dict(asset_library={"vessel":pin}, steps=[dict(reuse_assets=["vessel"])])
        for name in ("view", "ceramic.png", "rights", "cup.glb", "record.json"):
            file = folder/name
            saved = file.read_bytes()
            file.write_bytes(saved+b" ")
            with self.subTest(name=name), self.assertRaises(ValueError):
                a.gate(self.root, plan)
            file.write_bytes(saved)
        self.assertEqual(a.gate(self.root, plan)["vessel"]["action"], "reuse")
        with self.assertRaises(ValueError):
            a.resolve(self.root, pin, "different")
        with self.assertRaisesRegex(ValueError, "instead of generating"):
            a.gate(self.root, dict(plan, steps=[dict(generate_assets=["vessel"])]))

    def test_review_source_and_style_mismatch_never_pass(self):
        self.register()
        a.create(self.channel/"assets/3d/library/index.json", dict(assets=[
            dict(id="testvessel", version="0", status="experimental")]))
        request = dict(self.request, style="realistic")
        hits = a.search(self.root, request)["local"]
        self.assertEqual(hits["channel/testvessel/0"]["state"], "review-source")
        self.assertEqual(hits[self.choose["select"]]["state"], "review-use")
        for key in hits:
            with self.assertRaisesRegex(ValueError, "Register"):
                a.lock(self.root, request, dict(self.choose, select=key))

    def test_reject_each_hit_and_revisit_miss(self):
        self.mock.return_value["matches"]["polyhaven/one"] = dict(state="review-source")
        with self.assertRaisesRegex(ValueError, "every candidate"):
            a.lock(self.root, self.request, self.new)
        self.new["reject"]["polyhaven/one"] = "Square base"
        result = a.lock(self.root, self.request, self.new)
        self.assertEqual(result["status"], "source-only")
        with self.assertRaisesRegex(ValueError, "reviewed reusable"):
            a.gate(self.root, dict(asset_library={"vessel":result["pin"]}, steps=[dict(reuse_assets=["vessel"])]))
        self.register()
        with self.assertRaisesRegex(ValueError, "Search again"):
            a.resolve(self.root, result["pin"])

    def test_provider_down_is_not_zero_results(self):
        self.mock.side_effect = OSError("offline")
        self.assertNotIn("external", a.search(self.root, self.request, local_only=True))
        with self.assertRaises(OSError):
            a.lock(self.root, self.request, self.new)
        self.assertFalse((self.root/".content-studio").exists())

    def test_inventory(self):
        inventory = dict(ids=["vessel","rim","line"], assemblies=[dict(parts=["rim"])],
                         detailed_reviews=[dict(id="line", structure="speech")])
        plan = dict(authored_review=dict(inventory=inventory))
        self.assertEqual(a.subjects(plan), {"vessel"})
        with self.assertRaisesRegex(ValueError, "vessel"):
            a.gate(self.root, plan)
        self.assertEqual(a.subjects(dict(plan, steps=[dict(generate_assets=["rim"])])), {"vessel","rim"})

    def test_providers_and_material_pagination(self):
        with patch.object(a, "external", new=self.provider), patch.object(a, "remote_json", side_effect=[
                {"snow": {"name":"snow"}}, {"foundAssets":[dict(assetId="Snow1")], "numberOfResults":2},
                {"foundAssets":[dict(assetId="Snow2")], "numberOfResults":2}]) as remote:
            search = a.search(self.root, dict(self.request, kind="material", query="snow"))
            self.assertEqual(len(search["external"]["matches"]), 3)
            self.assertIn("offset=1", remote.call_args.args[0])
            self.assertNotIn("vessel", remote.call_args.args[0])

    provider = staticmethod(a.external)

    def test_download_checks_and_partial_cleanup(self):
        dest = self.root/"stage"
        node = dict(size=3, url="https://dl.polyhaven.org/file/ph-assets/cup.glb",
                    md5=hashlib.md5(b"abc", usedforsecurity=False).hexdigest())
        with patch.object(a, "remote_json", return_value={"glb":{"1k":{"glb":node}}}), \
                patch.object(a.urllib.request, "build_opener") as opener:
            for change in (dict(size=8), dict(url="https://example.org/x"), dict(md5="bad")):
                opener.return_value.open.return_value = io.BytesIO(b"abc")
                with patch.dict(node, change), self.assertRaises(ValueError):
                    a.fetch("cup", "glb/1k/glb", dest, 5)
                self.assertFalse(dest.exists())
            opener.return_value.open.return_value = io.BytesIO(b"abc")
            self.assertEqual(a.fetch("cup", "glb/1k/glb", dest, 5)["status"], "unreviewed")
            self.assertFalse(a.local(self.root, self.request))
