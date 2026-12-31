"""Windows-native Colab CLI 0.8.1. No browser, shell, payment or global stop."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time
import uuid

import omni_point

HERE = Path(__file__).resolve().parent
JOB = HERE/"hunyuan_job.py"
OMNI = HERE/"omni_point.py"


def job_bytes(cfg):
    # Preserve the original signed multiview payload byte-for-byte on replay.
    if cfg.get("method", "colab-t4-multiview") == "colab-t4-multiview":
        return JOB.read_bytes()
    if cfg.get("method") != "hunyuan-omni-point":
        raise ValueError("Unknown cloud method")
    # Keep the reviewed Windows wire format reproducible across Git EOL modes.
    def windows_bytes(path):
        return path.read_text(encoding="utf8").replace("\n", "\r\n").encode()
    return windows_bytes(OMNI) + b"\r\n\n" + windows_bytes(HERE/"omni_job.py")


def guides(root, cfg):
    if cfg.get("method") != "hunyuan-omni-point":
        return {}
    pins = cfg.get("guides", {})
    if set(pins) != {"source.glb", "control.npy"} or any(
            sha(local(root, name)) != digest for name, digest in pins.items()):
        raise ValueError("Missing or changed point controls")
    return pins


def check_controls(root, cfg):
    if not guides(root, cfg):
        return
    import numpy as np
    # Validate before requesting compute, including self-contained GLB buffers.
    if (root/"control.npy").stat().st_size > 128 * 1024:
        raise ValueError("Oversize control data")
    points = np.load(root/"control.npy", allow_pickle=False)
    if (not isinstance(points, np.ndarray) or points.shape != (4096, 3)
            or points.dtype.kind != "f" or not np.isfinite(points).all()):
        raise ValueError("Require 4096 finite XYZ controls")
    verify_glb(root/"source.glb", {"sha256":cfg["guides"]["source.glb"]}, geometry_only=True)


sys.path[:0] = [str(HERE.parents[3]/"content-studio-workflow/scripts"),
                str(HERE.parents[2]/"shared")]
import drive_handoff as drive
import model_review
from task_temp import scratch
from preflight import approved, check_storyboard, ASSETS, AUTHORED, write_json


def sha(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def local(root, path):
    p = (root/path).resolve()
    if not p.is_relative_to(root) or not p.is_file():
        raise ValueError("Missing local evidence")
    return p


def native(*args, timeout=30):
    if os.name != "nt":
        raise ValueError("Native Windows only")
    p = subprocess.run(["colab.exe", *map(str,args)], stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW,
                       env=dict(os.environ, NO_COLOR="1", PYTHONUTF8="1"))
    # Suppress OAuth codes, endpoint tokens and arbitrary remote tracebacks.
    if p.returncode:
        auth = b"authorize colab-cli" in (p.stderr+p.stdout).lower()
        if args[0]=="exec" and not auth:
            # Restrict diagnostics to the type and last sanitized line.
            reason = p.stderr.decode("utf8",errors="replace").strip().splitlines()
            detail = re.sub(r"https?://\S+|\S{35,}", "...", reason[-1]) if reason else "no stderr"
            raise ValueError("Colab execution failed: "+detail[:190])
        raise ValueError("Sign in separately with colab usage" if auth else "Colab failed: "+args[0])
    return p.stdout.decode("utf8").strip()


def usage(cli):
    data = cli("usage")
    m = re.fullmatch(r"Current balance: (\d+\.\d+) compute units\s+Usage rate: (\d+\.\d+)/hr\s+Active assignments: (\d+)",data)
    if not m or not all(math.isfinite(float(x)) for x in m.groups()):
        raise ValueError("Unknown usage format")
    return dict(balance=float(m[1]), rate=float(m[2]), count=int(m[3]))


def sessions(cli):
    data = cli("sessions")
    if data == "[colab] No active sessions found on server.":
        return []
    found = []
    for line in data.splitlines():
        m = re.fullmatch(r"\[([^\]]+)\] ([^\s|]+) \| Hardware: (\S+) \| Shape: .+ \| Variant: \S+",line)
        if not m:
            raise ValueError("Unknown session format")
        found.append(m.groups())
    if not found:
        raise ValueError("No session receipt")
    return found


def inspect(cli=native):
    if cli("version") != "Version: 0.8.1":
        raise ValueError("Require google-colab-cli 0.8.1")
    before = usage(cli)
    if before["count"] != len(sessions(cli)):
        raise ValueError("Inconsistent session inventory")
    return before


def number(x, minimum=0):
    if type(x) not in (int,float) or not math.isfinite(x) or x < minimum:
        raise ValueError("Unverified budget or measurement")
    return x


def budget(proof, before, gpu, seconds):
    # Budget the entire approved job, including transfer and release, before
    # allocation. The account balance is not a flat per-render allowance.
    rate = number(proof["max_hourly"])
    included = number(proof["included"])
    available = min(number(proof["balance"]),included,before["balance"])
    if seconds == "included":
        # For a metered run, the receipt must be fresh at dispatch. Recheck
        # remaining balance and rate throughout the command instead of using
        # the estimate as a cutoff.
        if not rate or available < rate * 360 / 3600:
            raise ValueError("Insufficient included allowance for monitoring and release")
        seconds = 60
    if (gpu!="T4" or proof["gpu"]!=gpu or proof["included_only"] is not True or
            proof["no_paid_overage"] is not True or not proof["reviewer"].strip() or
            before["count"] or before["rate"] or type(seconds)!=int or seconds<60 or
            proof["balance"]!=before["balance"] or
            not time.time()+seconds+180 < number(proof["expires"]) <= time.time()+86400 or
            rate*(seconds+180)/3600 > available or
            (rate==0 and proof.get("free") is not True)):
        raise ValueError("Unverified T4 allowance or insufficient units for the complete job")
    return rate


LAYOUT = ["front","left","back","right","three-left","three-right"]
EXTRA = ["wrist","thumb","digits","foot","pose","framing"]


def check_views(report, sheet, axes):
    if report["sheet"]!=sha(sheet) or set(report["views"])!=set(LAYOUT):
        raise ValueError("Missing or stale six-view evidence")
    for name in LAYOUT:
        rows = report["views"][name]
        if set(rows)!=set(axes+EXTRA):
            raise ValueError("Incomplete rubric for "+name)
        for key, row in rows.items():
            if not row["observation"].strip() or not row["location"].strip():
                raise ValueError("Missing observation")
            # Back-facing occlusion never waives an actor-level identity gate.
            if name=="back" and key in ("face_proportions","eyes","brows","nose","jaw_chin",
                    "expression","tilak","markings") and row.get("status")=="hidden":
                continue
            if not (row["status"]=="verified" and 4.5<=number(row["score"])<=5):
                raise ValueError(f"Unresolved or below 4.5: {name}/{key}")


def study_clearance(root):
    # This directory has no film stages, timeline, arbitrary script or rig route.
    if (root/".content-studio/preflight/plan.json").exists():
        raise ValueError("Cannot replace a production workflow with a study")
    identity = AUTHORED["engine"]().identity
    read = lambda key: identity.inc.parse(local(root,key).read_bytes())
    cfg = read("shape-study.json")
    approval = read("generation-decision.json")
    plan = sha(local(root,"shape-study.json"))
    if (approval["plan"]!=plan or approval["scope"]!="isolated-shape-only" or
            not approval["instruction"].strip() or approval["actor"]!="user" or
            cfg["upload_authorized"] is not True or cfg["layout"]!=LAYOUT or
            cfg["gpu"]!="T4" or cfg["job_sha256"]!=hashlib.sha256(job_bytes(cfg)).hexdigest()):
        raise ValueError("Require current isolated study authorization")
    check_controls(root, cfg)
    sheet = local(root,cfg["sheet"])
    data = read(cfg["review"])
    if (sha(sheet)!=cfg["sha256"] or data["sheet"]!=sha(sheet) or
            sha(local(root,cfg["review"]))!=cfg["review_sha256"] or
            data["reference"]!=sha(local(root,cfg["reference"]))):
        raise ValueError("Changed generation reference")
    axes = identity.criteria(cfg["design"],False)+EXTRA
    debt = model_review.review(data,LAYOUT,axes)
    if debt!=read("corrections.json"):
        raise ValueError("Untracked corrections")
    check_sheet(root,sheet,cfg)
    return dict(cfg,plan=plan)


def clearance(root):
    if (root/"shape-study.json").exists():
        cfg = study_clearance(root)
        # A completed isolated job may still be recovered without allocating a new GPU.
        if cfg.get("asset_search") or not (root/".content-studio"/"cloud-render"/cfg["plan"]/"lease.json").exists():
            choice = ASSETS["resolve"](root, cfg.get("asset_search"), cfg.get("character", "character"))
            if choice["kind"] not in ("character", "model"):
                raise ValueError("Search character geometry before a new cloud study")
            if choice["action"] != "generate":
                raise ValueError("Reuse the reviewed asset instead of starting a new cloud job")
        return cfg
    plan, signature, checklist = approved(root)
    target = plan.get("phase_steps",{}).get("S02A","S02A")
    stages = {row["id"]:row.get("gates",{}).get("identity") for row in checklist["items"]}
    if (checklist.get("gate_version") != 1 or stages.get(target)!="asset" or
            stages.get(plan.get("phase_steps",{}).get("S01I","S01I"))!="design"):
        raise ValueError("Require reviewed S01I and S02A plan")
    check_storyboard(root,plan,checklist)
    AUTHORED["prerequisites"](root,plan,checklist,write_json,target)
    cfg = next(x for x in plan["steps"] if x["id"]==target)["cloud"]
    ASSETS["gate"](root, plan)
    cast = plan["authored_review"]["inventory"]["cast"]["characters"]
    actor = cast[cfg["character"]]
    sheet = local(root,cfg["sheet"])
    pins = {local(root/actor.get("reference_root","."),row["path"]):row["sha256"]
            for row in actor["body_references"].values()}
    if (pins.get(sheet)!=sha(sheet) or sha(sheet)!=cfg["sha256"] or
            cfg["upload_authorized"] is not True or cfg["job_sha256"]!=sha(JOB) or
            cfg["gpu"]!="T4" or
            cfg["layout"]!=LAYOUT):
        raise ValueError("Require approved full-body views and exact job")
    review = local(root,cfg["review"])
    if sha(review)!=cfg["review_sha256"]:
        raise ValueError("Review file changed")
    identity = AUTHORED["engine"]().identity
    check_views(identity.inc.parse(review.read_bytes()),sheet,identity.criteria(actor,False))
    check_sheet(root,sheet,cfg)
    return dict(cfg,plan=signature["plan_sha256"])


def check_sheet(root,sheet,cfg):
    from PIL import Image
    with Image.open(sheet) as im:
        n = im.width//3
        if im.format!="PNG" or im.mode!="RGBA" or im.size!=(3*n,2*n) or not 384<=n<=2048:
            raise ValueError("Expected a six-view RGBA sheet")
        alpha = im.getchannel("A").point(lambda x: 255 if x>127 else 0)
        heights = []
        for i in range(6):
            y,x = divmod(i,3)
            box = alpha.crop((x*n,y*n,(x+1)*n,(y+1)*n)).getbbox()
            if not box or min(box[:2])<2 or max(box[2:])>n-2 or box[3]-box[1]<.7*n:
                raise ValueError("Clipped or missing view")
            heights.append(box[3]-box[1])
        if max(heights)>1.04*min(heights):
            raise ValueError("View heights differ")
    if cfg.get("transfer") not in ("drive","direct"):
        raise ValueError("Review the transfer route")
    entitlement = cfg["allowance"]
    if sha(local(root,entitlement["evidence"]))!=entitlement["sha256"]:
        raise ValueError("Stale entitlement proof")


def persist(path,state):
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(state,indent=2),"utf8")
    os.replace(tmp,path)


def owned(cli, state, rows=None):
    if rows is None:
        rows = sessions(cli)
    exact = [row for row in rows if row[0]==state["name"]]
    if len(exact)!=1 or (state.get("endpoint") and exact[0][1]!=state["endpoint"]):
        raise ValueError("Owned session cannot be confirmed")
    return exact[0]


def release(cli, path, state):
    # Recover a name persisted before allocation, never infer ownership
    # from a newly appeared unnamed runtime or stop unrelated sessions.
    try:
        for _ in range(3):
            try:
                rows = sessions(cli)
                endpoint = state.get("endpoint")
                if endpoint and all(r[1]!=endpoint for r in rows):
                    state["released"] = True
                    break
                if not rows and not endpoint:
                    state["no_active_assignments"] = True
                    break
                _, current, _ = owned(cli,state,rows)
                if any(row[0]==current for row in rows):
                    raise ValueError("Ambiguous endpoint")
                state["endpoint"] = current
                # A local disk error must not strand live compute.
                try:
                    persist(path,state)
                except OSError:
                    pass
                cli("stop","-s",current,timeout=15)
            except (ValueError, OSError, subprocess.TimeoutExpired):
                pass
        if state.get("endpoint") and not any(r[1]==state["endpoint"] for r in sessions(cli)):
            state["released"] = True
    finally:
        try:
            state["after"] = usage(cli)
            state["balance_delta"] = round(state["before"]["balance"]-state["after"]["balance"],2)
        finally:
            persist(path,state)
    if not state.get("released") and not state.get("no_active_assignments"):
        raise RuntimeError("Release unconfirmed. Inspect owned lease before retry")


def verify_glb(path, report, *, geometry_only=False):
    with path.open("rb") as stream:
        magic,version,length = struct.unpack("<4sII",stream.read(12))
        size,kind = struct.unpack("<I4s",stream.read(8))
        if (magic!=b"glTF" or version!=2 or length!=path.stat().st_size or
                kind!=b"JSON" or size>16000000 or sha(path)!=report["sha256"]):
            raise ValueError("Invalid GLB or digest")
        obj = json.loads(stream.read(size))
        if obj.get("asset",{}).get("version")!="2.0" or not obj.get("buffers"):
            raise ValueError("Missing GLB payload")
        binary,tag = struct.unpack("<I4s",stream.read(8))
        if tag!=b"BIN\x00" or binary<=0 or binary+stream.tell()!=length:
            raise ValueError("Missing GLB binary geometry")
        if (not obj.get("meshes") or any("uri" in row for key in ("buffers","images")
                                       for row in obj.get(key,[]))):
            raise ValueError("Expected self-contained geometry")
    if geometry_only:
        return
    for key in ("vertices","faces","peak","vram","seconds","total_seconds"):
        number(report[key],.000001)

def credit_window(state, ceiling, included, current):
    # Account totals can lag. Bound consumption independently by elapsed
    # allocation time at the approved maximum rate and keep release reserve.
    elapsed = max(0, time.time() - state["started"])
    original = min(included, state["before"]["balance"])
    remaining = min(original - elapsed * ceiling / 3600, current["balance"])
    if (not 0 < current["rate"] <= ceiling or current["count"] != 1
            or remaining * 3600 / ceiling <= 300):
        raise ValueError("Credit reserve, rate or assignment changed")
    return remaining * 3600 / ceiling - 180


def metered_exec(cli, args, state, ceiling, included, lease):
    # The native CLI streams via pipes. Drain both continuously via communicate
    # and retain only usage summaries, never remote stdout or credentials.
    if cli is not native:
        return cli(*args, timeout=credit_window(state, ceiling, included, state["assigned"]))
    with subprocess.Popen(["colab.exe", *map(str, args)], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW,
                          env=dict(os.environ, NO_COLOR="1", PYTHONUTF8="1")) as proc:
        try:
            while True:
                try:
                    output, _ = proc.communicate(timeout=60)
                    if proc.returncode:
                        raise ValueError("Metered Colab execution failed")
                    return output.decode("utf8").strip()
                except subprocess.TimeoutExpired:
                    owned(cli, state)
                    current = usage(cli)
                    credit_window(state, ceiling, included, current)
                    state["latest_usage"] = dict(current, measured=time.time())
                    persist(lease, state)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()


def run(root, cli=native):
    cfg = clearance(root)
    previous = root/".content-studio"/"cloud-render"/cfg["plan"]
    if (previous/"lease.json").exists():
        # Resume local verification only. Never allocate twice for this plan.
        state = json.loads((previous/"lease.json").read_bytes())
        if (state["source"]!=cfg["sha256"] or state["job"]!=cfg["job_sha256"]
                or state["plan"]!=cfg["plan"]):
            raise ValueError("Saved result belongs to different inputs")
        if not state.get("released") or not (state.get("drive_id") or (previous/"result.zip").exists()):
            raise ValueError("Unfinished lease. Check release before replanning.")
        with scratch("cloud-verify") as temp:
            return finish(root,cfg,state,previous,Path(temp))
    before = inspect(cli)
    gpu, seconds = cfg["gpu"],cfg["seconds"]
    ceiling = budget(cfg["allowance"],before,gpu,seconds)
    # One allocation per signed plan, including failures. No silent retries.
    dest = root/".content-studio"/"cloud-render"/cfg["plan"]
    via_drive = cfg.get("transfer")=="drive"
    session = drive.client() if via_drive else None
    dest.mkdir(parents=True,exist_ok=False)
    lease = dest/"lease.json"
    name = "cs"+uuid.uuid4().hex
    state = dict(name=name,plan=cfg["plan"],before=before,released=False,
                 source=cfg["sha256"],job=cfg["job_sha256"],started=time.time())
    persist(lease,state)
    with scratch("cloud-render") as folder:
        folder = Path(folder)
        source = folder/"views.png"
        shutil.copyfile(local(root,cfg["sheet"]),source)
        payload = job_bytes(cfg)
        pins = guides(root, cfg)
        for filename, pin in pins.items():
            shutil.copyfile(local(root, filename), folder/filename)
            if sha(folder/filename) != pin:
                raise ValueError("Changed control before allocation")
        if sha(source)!=state["source"] or hashlib.sha256(payload).hexdigest()!=state["job"]:
            raise ValueError("Source changed before allocation")
        job = folder/"pilot.py"
        if via_drive:
            ticket = folder/"upload.txt"
            ticket.write_text(drive.begin(session,name),"utf8")
        # Interactive kernels do not guarantee inspect.getsource on cells.
        preview_code = payload.decode().split("def main():")[0]
        job.write_bytes(("EXPECTED_GUIDES = "+repr(pins)+"\nPREVIEW_CODE = "+repr(preview_code)+"\nUSE_DRIVE = "+repr(via_drive)+"\nEXPECTED_SHEET = "+repr(state["source"])+"\n").encode()+payload)
        result = folder/"model.glb"
        metered = seconds == "included"
        deadline = None if metered else time.monotonic() + seconds
        def bounded(*args):
            if metered:
                if args[0] == "new":
                    return cli(*args, timeout=120)
                included = cfg["allowance"]["included"]
                left = credit_window(state, ceiling, included, usage(cli))
                if args[0] == "exec":
                    return metered_exec(cli, args, state, ceiling, included, lease)
            else:
                left = deadline-time.monotonic()
            if left<=0:
                raise TimeoutError("Pilot deadline")
            return cli(*args,timeout=left)
        try:
            bounded("new","-s",name,"--gpu",gpu.lower())
            _,endpoint,hardware = owned(cli,state)
            state["endpoint"] = endpoint
            state["assigned"] = usage(cli)
            persist(lease,state)
            if (hardware.upper()!=gpu or state["assigned"]["count"]!=1 or
                    state["assigned"]["rate"]>ceiling or (ceiling>0 and not state["assigned"]["rate"])):
                raise ValueError("Unexpected allocation or rate")
            for filename in pins:
                owned(cli, state)
                bounded("upload", "-s", name, folder/filename, filename)
            bounded("upload","-s",name,source,"views.png")
            owned(cli,state)
            if via_drive:
                bounded("upload","-s",name,ticket,"upload.txt")
            # The CLI defaults to 30 seconds without stdout. Model downloads
            # routinely exceed this. The host enforces the approved budget or deadline.
            log = bounded("exec","-s",name,"--timeout","0","-f",job)
            for line in log.splitlines():
                if line.startswith("STUDIO_ERROR "):
                    state["failure"] = json.loads(line[13:])
                    raise ValueError(str(state["failure"]))
            lines = [line.removeprefix("STUDIO_RESULT ") for line in log.splitlines()
                     if line.startswith("STUDIO_RESULT ")]
            if len(lines)!=1:
                raise ValueError("Missing or ambiguous job report")
            report = json.loads(lines[0])
            if pins:
                if (report["source"] != state["source"] or report.get("guides") != pins
                        or report["views"] != ["front"] or report["weights"] != omni_point.OMNI_WEIGHTS
                        or report.get("model_revision") != omni_point.OMNI_REV or report.get("code") != omni_point.OMNI_CODE):
                    raise ValueError("Omni model or input mismatch")
            elif (report["source"]!=state["source"] or report["views"]!=["front","left","back","right"]
                    or report["weights"]!="d36f5881bcdc56726b73e517cd444c13c60732431622da7268145355c8d38e9c"):
                raise ValueError("Model or input mismatch")
            bundle = dest/"result.zip"
            state["measurements"] = report
            if via_drive and report.get("drive_id"):
                state["drive_id"] = report["drive_id"]
            persist(lease,state)
            # Fetch once and release immediately. A transient transfer failure
            # retries the same archive on the same VM, never the model.
            for attempt in range(0 if state.get("drive_id") else 2):
                try:
                    owned(cli,state)
                    bounded("download","-s",name,"result.zip",bundle)
                    if sha(bundle)!=report["bundle"]:
                        raise ValueError("Archive digest mismatch")
                    break
                except (ValueError, OSError):
                    if attempt:
                        raise
                    bundle.unlink(missing_ok=True)
        except Exception as exc:
            state.setdefault("failure",str(exc)[:300])
            raise
        finally:
            state["elapsed"] = time.time()-state["started"]
            release(cli,lease,state)
        return finish(root,cfg,state,dest,folder)


def finish(root,cfg,state,dest,folder):
    import zipfile
    from PIL import Image
    lease = dest/"lease.json"
    report = state["measurements"]
    result = folder/"model.glb"
    bundle = dest/"result.zip"
    if not state["released"]:
        raise ValueError("Release unverified")
    if state.get("drive_id") and (not bundle.exists() or sha(bundle)!=report["bundle"]):
        drive.fetch(drive.client(),state,dest)
    if sha(bundle)!=report["bundle"]:
        raise ValueError("Unverified release or archive")
    with zipfile.ZipFile(bundle) as archive:
        if not report.get("previews") and archive.namelist()==["model.glb"]:
            # Preserve the recovered mesh and explicitly withhold review.
            with archive.open("model.glb") as src, result.open("xb") as out:
                shutil.copyfileobj(src,out)
            verify_glb(result,report)
            if not (dest/"model.glb").exists():
                shutil.copyfile(result,dest/"model.glb")
            raise ValueError("Mesh saved. Offscreen review missing. Do not rerun inference.")
        if sorted(archive.namelist())!=["body.png","faces.png","model.glb"]:
            raise ValueError("Unexpected archive members")
        for key in archive.namelist():
            entry = archive.getinfo(key)
            if entry.file_size>512*1024*1024:
                raise ValueError("Oversize output")
            with archive.open(key) as src, (folder/key).open("xb") as out:
                shutil.copyfileobj(src,out)
    verify_glb(result,report)
    for key in ("body.png","faces.png"):
        preview = folder/key
        if sha(preview)!=report["previews"][key]:
            raise ValueError("Preview digest mismatch")
        with Image.open(preview) as im:
            if im.format!="PNG" or im.size!=(3072,2048):
                raise ValueError("Unexpected preview format")
            im.verify()
    if clearance(root)!=cfg:
        raise ValueError("Plan or evidence changed during the job")
    if state["balance_delta"]>min(cfg["allowance"]["included"],state["before"]["balance"]) or state["after"]["count"]:
        raise ValueError("Usage requires reconciliation")
    target = dest/"model.glb"
    if not target.exists():
        with target.open("xb") as out, result.open("rb") as data:
            shutil.copyfileobj(data,out)
    verify_glb(target,report)
    for key in ("body.png","faces.png"):
        if not (dest/key).exists():
            shutil.copyfile(folder/key,dest/key)
        if sha(dest/key)!=report["previews"][key]:
            raise ValueError("Local preview digest mismatch")
    state["status"] = "S02A comparison required"
    persist(lease,state)
    return dict(candidate=str(target),released=True,balance_delta=state["balance_delta"])


def recover(root,plan_id,cli=native):
    if not re.fullmatch("[a-f0-9]{64}",plan_id):
        raise ValueError("Require the original plan digest")
    path = local(root,".content-studio/cloud-render/"+plan_id+"/lease.json")
    state = json.loads(path.read_bytes())
    if state["plan"]!=plan_id or not re.fullmatch("cs[a-f0-9]{32}",state["name"]):
        raise ValueError("Invalid lease")
    if not state["released"] or "after" not in state:
        release(cli,path,state)
    return dict(released=state["released"],after=state["after"])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=["inspect","check","run","release","drive-check"])
    parser.add_argument("--folder",type=Path)
    parser.add_argument("--plan")
    args = parser.parse_args()
    try:
        if args.action=="drive-check":
            drive.client()
            data = {"drive":"available"}
        elif args.action=="inspect":
            data = inspect()
        else:
            if not args.folder:
                parser.error("Require draft folder")
            root = args.folder.resolve(strict=True)
            if args.action=="check":
                cfg = clearance(root)
                if cfg["transfer"]=="drive":
                    drive.client()
                data = inspect()
                budget(cfg["allowance"],data,cfg["gpu"],cfg["seconds"])
            elif args.action=="release":
                data = recover(root,args.plan or "")
            else:
                data = run(root)
        print(json.dumps(data))
    except (ValueError,KeyError,OSError,RuntimeError,subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
