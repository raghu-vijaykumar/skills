import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import colab_render as app


class Sim:
    def __init__(self, failure=None):
        self.active = {}
        self.calls = []
        self.failure = failure
        self.rate = 2

    def __call__(self, action,*args,timeout=30):
        self.calls.append((action,args))
        if action=="version":
            return "Version: 0.8.1"
        if action=="usage":
            return ("Current balance: 10.00 compute units\nUsage rate: "
                    f"{self.rate if self.active else 0:.2f}/hr\nActive assignments: {len(self.active)}")
        if action=="sessions":
            return "\n".join(f"[{k}] {v} | Hardware: T4 | Shape: Default | Variant: GPU"
                             for k,v in self.active.items()) or "[colab] No active sessions found on server."
        if action=="new":
            self.active[args[1]]="owned"
            if self.failure=="new":
                raise TimeoutError("after allocation")
        elif action=="stop":
            assert args==("-s","owned")
            self.active={k:v for k,v in self.active.items() if v!="owned"}
        elif action=="upload":
            if args[3]=="views.png":
                self.source=app.sha(args[2])
            if self.failure=="upload":
                raise OSError("upload")
        elif action=="exec":
            if self.failure=="cancel":
                self.active["stranger"]="other"
                raise KeyboardInterrupt()
            if self.failure=="timeout":
                raise TimeoutError("timeout")
            if self.failure=="replace":
                self.active[args[1]]="different"
                raise TimeoutError("lost ownership")
            obj=b'{"asset":{"version":"2.0"},"buffers":[{"byteLength":4}],"meshes":[{"primitives":[{}]}]}'
            self.blob=(struct.pack("<4sIII4s",b"glTF",2,32+len(obj),len(obj),b"JSON")+obj+
                       struct.pack("<I4sI",4,b"BIN\x00",0))
            # Construct a tiny valid monochrome PNG stream for transport checks.
            import zlib
            def chunk(tag,data):
                return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
            self.png=(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",3072,2048,1,0,0,0,0))+
                      chunk(b"IDAT",zlib.compress(bytes(385*2048)))+chunk(b"IEND",b""))
            import io,zipfile
            buffer=io.BytesIO()
            with zipfile.ZipFile(buffer,"w") as z:
                z.writestr("model.glb",self.blob if self.failure!="glb" else self.blob+b"bad")
                for key in ("body.png","faces.png"):
                    z.writestr(key,self.png if self.failure!="image" else b"bad")
            self.archive=buffer.getvalue()
            return "STUDIO_RESULT "+json.dumps(dict(drive_id="id1" if self.failure=="drive" else None,bundle=hashlib.sha256(self.archive).hexdigest(),source=self.source,
                views=["front","left","back","right"],weights="d36f5881bcdc56726b73e517cd444c13c60732431622da7268145355c8d38e9c",
                previews={k:hashlib.sha256(self.png).hexdigest() for k in ("body.png","faces.png")},vertices=3,faces=1,peak=20,vram=50,seconds=1,total_seconds=4,
                sha256=hashlib.sha256(self.blob).hexdigest()))
        elif action=="download":
            if self.failure=="retry" and [c for c,_ in self.calls].count("download")==1:
                raise OSError("transfer")
            Path(args[3]).write_bytes(self.archive)
        else:
            raise AssertionError(action)


class Cloud(unittest.TestCase):
    def test_asset_gate_precedes_allocation(self):
        (self.root/"shape-study.json").write_text("{}")
        with patch.object(app, "study_clearance", return_value=self.cfg), patch.object(app, "inspect") as inspect:
            with self.assertRaisesRegex(ValueError, "Missing asset search pin"):
                app.run(self.root)
            for kind, action in (("model", "reuse"), ("image", "generate")):
                with patch.dict(app.ASSETS, resolve=lambda *_: dict(kind=kind, action=action)):
                    with self.assertRaises(ValueError):
                        app.run(self.root)
            inspect.assert_not_called()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/"sheet").write_bytes(b"sample")
        self.proof=dict(gpu="T4",max_hourly=2,balance=10,included=6,
                        reviewer="fixture",no_paid_overage=True,included_only=True,
                        expires=time.time()+3000)
        self.cfg=dict(gpu="T4",seconds=600,allowance=self.proof,plan="a"*64,
                      sheet="sheet",sha256=app.sha(self.root/"sheet"),job_sha256=app.sha(app.JOB))

    def dispatch(self, sim):
        with patch.object(app,"clearance",return_value=self.cfg):
            return app.run(self.root,sim)

    def test_omni_requires_both_inputs_and_refuses_wrong_backend(self):
        self.cfg["method"] = "hunyuan-omni-point"
        payload = app.job_bytes(self.cfg)
        compile(payload, "pilot.py", "exec")
        self.cfg["job_sha256"] = hashlib.sha256(payload).hexdigest()
        sim = Sim()
        with self.assertRaisesRegex(ValueError, "point controls"):
            app.guides(self.root, self.cfg)
        self.cfg["guides"] = {}
        for name in ("source.glb", "control.npy"):
            (self.root/name).write_bytes(name.encode())
            self.cfg["guides"][name] = app.sha(self.root/name)
        with self.assertRaisesRegex(ValueError, "Omni model"):
            self.dispatch(sim)
        self.assertFalse(sim.active)
        self.assertEqual([args[3] for verb,args in sim.calls if verb=="upload"],
                         ["source.glb","control.npy","views.png"])
        (self.root/"control.npy").write_bytes(b"stale")
        with self.assertRaisesRegex(ValueError, "point controls"):
            app.guides(self.root, self.cfg)

    def test_point_preflight_rejects_nonfinite_control(self):
        import numpy as np
        self.cfg["method"] = "hunyuan-omni-point"
        (self.root/"source.glb").write_bytes(b"fixture")
        np.save(self.root/"control.npy", np.full((4096, 3), np.nan))
        self.cfg["guides"] = {n:app.sha(self.root/n) for n in ("source.glb", "control.npy")}
        with self.assertRaisesRegex(ValueError, "finite"):
            app.check_controls(self.root, self.cfg)
        with self.assertRaisesRegex(ValueError, "Unknown"):
            app.job_bytes(dict(method="other"))

    def test_point_success_and_resume(self):
        self.cfg["method"] = "hunyuan-omni-point"
        self.cfg["job_sha256"] = hashlib.sha256(app.job_bytes(self.cfg)).hexdigest()
        self.cfg["guides"] = {}
        for filename in ("source.glb", "control.npy"):
            (self.root/filename).write_bytes(filename.encode())
            self.cfg["guides"][filename] = app.sha(self.root/filename)
        sim = Sim()

        def point_cli(action, *args, **kwargs):
            output = sim(action, *args, **kwargs)
            if action != "exec":
                return output
            record = json.loads(output.removeprefix("STUDIO_RESULT "))
            record.update(guides=self.cfg["guides"], views=["front"], code=app.omni_point.OMNI_CODE,
                          weights=app.omni_point.OMNI_WEIGHTS, model_revision=app.omni_point.OMNI_REV)
            return "STUDIO_RESULT " + json.dumps(record)

        result = self.dispatch(point_cli)
        self.assertTrue(result["released"])
        self.assertEqual(self.dispatch(point_cli), result)
        self.assertEqual(sum(action=="exec" for action, _ in sim.calls), 1)

    def test_included_credit_window(self):
        sim = Sim()
        self.cfg["seconds"] = "included"
        self.assertTrue(self.dispatch(sim)["released"])
        self.assertEqual(len([a for a, _ in sim.calls if a == "exec"]), 1)
        state = dict(started=time.time()-3700, before=dict(balance=10))
        sample = dict(rate=1.32, count=1, balance=8)
        self.assertGreater(app.credit_window(state, 2, 6, sample), 3600)
        for change in (dict(rate=3), dict(count=2), dict(balance=.05)):
            with self.assertRaises(ValueError):
                app.credit_window(state, 2, 6, dict(sample, **change))
        with self.assertRaises(ValueError):
            app.credit_window(dict(state, started=time.time()-11000), 2, 6, sample)

    def test_success(self):
        sim=Sim()
        result=self.dispatch(sim)
        self.assertTrue(result["released"])
        self.assertEqual(Path(result["candidate"]).read_bytes(),sim.blob)
        self.assertEqual(sim.calls[-1][0],"usage")
        self.assertEqual(self.dispatch(sim),result)
        self.assertEqual([a for a,b in sim.calls].count("new"),1)

    def test_discard_on_failure(self):
        for err in ("new","upload","timeout","glb","image","cancel"):
            with self.subTest(err=err):
                self.cfg["plan"]=hashlib.sha256(err.encode()).hexdigest()
                sim=Sim(err)
                with self.assertRaises((KeyboardInterrupt,OSError,ValueError)):
                    self.dispatch(sim)
                self.assertNotIn("owned",sim.active.values())
                if err=="cancel":
                    self.assertEqual(sim.active,{"stranger":"other"})
                self.assertEqual(sim.calls[-1][0],"usage")
                self.assertFalse(list(self.root.rglob("*.glb")))

    def test_name_rebound(self):
        sim=Sim("replace")
        with self.assertRaises(TimeoutError):
            self.dispatch(sim)
        self.assertNotIn("stop",[a for a,b in sim.calls])

    def test_no_account_guessing(self):
        for change in [dict(included_only=False),dict(no_paid_overage=False),dict(gpu="L4"),
                       dict(included=0),dict(included=.1),dict(balance=11),dict(expires=0),
                       dict(max_hourly=40),dict(included=float("nan")),dict(max_hourly=0)]:
            sim=Sim()
            self.cfg["allowance"]=dict(self.proof,**change)
            with self.assertRaises(ValueError):
                self.dispatch(sim)
            self.assertNotIn("new",[a for a,b in sim.calls])

    def test_existing_assignment(self):
        sim=Sim()
        sim.active["user"]="other"
        with self.assertRaises(ValueError):
            self.dispatch(sim)
        self.assertEqual(sim.active,{"user":"other"})

    def test_no_plan(self):
        sim=Sim()
        with self.assertRaises((ValueError,FileNotFoundError)):
            app.run(self.root,sim)
        self.assertEqual(sim.calls,[])

    def test_rate_change(self):
        sim=Sim()
        sim.rate=20
        with self.assertRaises(ValueError):
            self.dispatch(sim)
        self.assertFalse(sim.active)
        self.assertNotIn("upload",[a for a,b in sim.calls])

    def test_orphan_recovery(self):
        sim=Sim()
        name="cs"+"f"*32
        sim.active={name:"owned","otheruser":"unrelated"}
        folder=self.root/".content-studio/cloud-render"/self.cfg["plan"]
        folder.mkdir(parents=True)
        app.persist(folder/"lease.json",dict(plan=self.cfg["plan"],before=dict(balance=10),
                    name=name,endpoint="owned",released=False))
        for attempt in range(2):
            self.assertTrue(app.recover(self.root,self.cfg["plan"],sim)["released"])
        self.assertEqual(sim.active,{"otheruser":"unrelated"})
        self.assertEqual([a for a,b in sim.calls].count("stop"),1)

    def test_unknown_formats(self):
        for method in (app.sessions,app.usage):
            with self.assertRaises(ValueError):
                method(lambda *args:"unexpected")

    def test_stale_inputs_on_download(self):
        sim=Sim()
        with patch.object(app,"clearance",side_effect=[self.cfg,ValueError("stale inputs")]):
            with self.assertRaisesRegex(ValueError,"stale"):
                app.run(self.root,sim)
        self.assertFalse(sim.active)
        self.assertFalse(list(self.root.rglob("*.glb")))

    def test_beyond_five_no_second_job(self):
        sim=Sim("retry")
        self.proof.update(max_hourly=12,included=10,expires=time.time()+5000)
        self.cfg["seconds"]=1800
        self.dispatch(sim)
        calls=[a for a,b in sim.calls]
        self.assertEqual(calls.count("exec"),1)
        self.assertEqual(calls.count("download"),2)
        self.assertEqual(calls.count("stop"),1)

    def test_independent_sheet(self):
        sheet=self.root/"sheet"
        record=dict(sheet=app.sha(sheet),views={
            view:{axis:dict(score=4.5,location=view,observation=axis,status="verified")
                  for axis in ["eyes"]+app.EXTRA} for view in app.LAYOUT})
        app.check_views(record,sheet,["eyes"])
        record["views"]["back"]["thumb"]["score"]=4.49
        with self.assertRaisesRegex(ValueError,"back/thumb"):
            app.check_views(record,sheet,["eyes"])
        del record["views"]["back"]
        with self.assertRaisesRegex(ValueError,"Missing"):
            app.check_views(record,sheet,["eyes"])

    def test_disconnect_then_download_with_resume(self):
        sim=Sim("drive")
        self.cfg["transfer"]="drive"
        attempts=[]
        def fetch(session,state,dest):
            self.assertTrue(state["released"])
            self.assertFalse(sim.active)
            attempts.append(state["drive_id"])
            if len(attempts)==1:
                raise IOError("network")
            (dest/"result.zip").write_bytes(sim.archive)
        with patch.object(app.drive,"client"),patch.object(app.drive,"begin",return_value="ticket"), \
             patch.object(app.drive,"fetch",side_effect=fetch):
            with self.assertRaises(IOError):
                self.dispatch(sim)
            self.assertTrue(self.dispatch(sim)["released"])
        self.assertEqual(attempts,["id1","id1"])
        calls=[a for a,b in sim.calls]
        self.assertEqual(calls.count("new"),1)
        self.assertEqual(calls.count("exec"),1)
        self.assertNotIn("download",calls)

    def test_drive_auth_before_compute(self):
        self.cfg["transfer"]="drive"
        sim=Sim()
        with patch.object(app.drive,"client",side_effect=ValueError("auth")):
            with self.assertRaises(ValueError):
                self.dispatch(sim)
        self.assertNotIn("new",[a for a,b in sim.calls])

    def test_real_drive_transport_contract(self):
        from unittest.mock import MagicMock
        session=MagicMock()
        session.post.return_value.status_code=200
        session.post.return_value.headers={"Location":"https://example.org/upload_id=bad"}
        with self.assertRaises(ValueError):
            app.drive.begin(session,"test")
        payload=b"verified"
        digest=hashlib.sha256(payload).hexdigest()
        state=dict(name="cs1",drive_id="private",measurements=dict(bundle=digest))
        session.get.return_value.json.return_value=dict(id="private",sha256Checksum=digest,
            appProperties=dict(studioLease="cs1"),size=str(len(payload)))
        stream=session.get.return_value.__enter__.return_value
        stream.iter_content.return_value=[b"corrupt"]
        with self.assertRaises(ValueError):
            app.drive.fetch(session,state,self.root)
        self.assertFalse((self.root/"result.zip").exists())
        stream.iter_content.return_value=[payload]
        app.drive.fetch(session,state,self.root)
        self.assertEqual((self.root/"result.zip").read_bytes(),payload)
