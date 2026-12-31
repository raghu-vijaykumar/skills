#!/usr/bin/env python3
"""Minimal durable DAG runner: resume, retries, stale-input invalidation, human gates."""
import argparse, hashlib, json, os, subprocess, sys, time
from pathlib import Path
from render_guard import dispatch
from preflight import ASSETS, AUTHORED, approved, check_storyboard, write_json

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(obj,indent=2),encoding="utf-8");os.replace(tmp,path)

def main():
    p=argparse.ArgumentParser();p.add_argument("--prompt",required=True);p.add_argument("--resume",action="store_true");p.add_argument("--status",action="store_true");p.add_argument("--reset-step")
    a=p.parse_args(); config=json.loads(Path(a.prompt).read_text(encoding="utf-8"))
    root=Path(config["workspace"]).expanduser().resolve();root.mkdir(parents=True,exist_ok=True)
    state_path=root/".content-studio/workflow/state.json"
    state=json.loads(state_path.read_text()) if state_path.exists() else {"steps":{}}
    steps=config.get("steps")
    if steps is None:
        video=Path(config["video"]).expanduser().resolve()
        if not video.is_file(): raise FileNotFoundError(video)
        script=Path(__file__).resolve().parents[2]/"content-studio-video/review/understand/scripts/understand.py"
        voiceover=config.get("voiceover",{})
        interval=float(voiceover.get("frame_interval_seconds",5))
        columns=int(voiceover.get("grid_columns",5))
        rows=int(voiceover.get("grid_rows",4))
        width=int(voiceover.get("frame_width",480))
        command=[sys.executable,str(script),"--video",str(video),"--out",str(root/".content-studio/understanding"),"--interval",str(interval),"--grid-cols",str(columns),"--grid-rows",str(rows),"--frame-width",str(width)]
        context_file=voiceover.get("context_file")
        if context_file:
            context_path=(root/context_file).resolve()
            if not context_path.is_relative_to(root):raise ValueError("context_file escapes workspace")
            if not context_path.is_file():raise FileNotFoundError(context_path)
            command += ["--context",str(context_path)]
        if not voiceover.get("contact_sheets",True):command.append("--no-grid")
        steps=[
            {"id":"extract_voiceover_evidence","plan_step":"S03","command":command,"outputs":[".content-studio/understanding/evidence.json"],"retries":1},
            {"id":"review_voiceover_script","depends_on":["extract_voiceover_evidence"],"approval_required":True},
            {"id":"review_final_video","depends_on":["review_voiceover_script"],"approval_required":True}
        ] if voiceover.get("enabled",False) else [{"id":"review_final_video","approval_required":True}]
    names=[s["id"] for s in steps]
    if len(names)!=len(set(names)):raise ValueError("duplicate step id")
    if a.status:
        for n in names:print(n,state["steps"].get(n,{}).get("status","pending"))
        return
    # No configured production command runs against an unreviewed or changed plan.
    plan, plan_approval, checklist = approved(root)
    planned_ids = {step["id"] for step in plan["steps"]}
    planned_steps = {step["id"]: step for step in plan["steps"]}
    plan_order = {step["id"]: index for index, step in enumerate(plan["steps"])}
    for step in steps:
        if step.get("command") and step.get("plan_step") not in planned_ids:
            raise ValueError(f"workflow step {step['id']} needs a plan_step from the approved checklist")
        if step.get("command") and step["command"] != planned_steps[step["plan_step"]].get("command"):
            raise ValueError(f"workflow step {step['id']} command differs from the approved plan; review the exact method and arguments")
    # Topologically order the approved work once. A waiting human decision
    # blocks dependants only, including when steps arrive out of order.
    from graphlib import TopologicalSorter
    by_id = {row["id"]: row for row in steps}
    graph = {s["id"]: tuple(s.get("depends_on", [])) for s in steps}
    if any(d not in by_id for deps in graph.values() for d in deps):
        raise ValueError("Unknown workflow dependency")
    order = list(TopologicalSorter(graph).static_order())
    if a.reset_step:
        invalid = {a.reset_step}
        for name in order:
            if invalid.intersection(graph[name]):
                invalid.add(name)
        for name in invalid:
            state["steps"].pop(name, None)
        save(state_path, state)

    def file_hash(file):
        with file.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    def record(status, **data):
        state["steps"][name] = dict(status=status, **data)
        save(state_path, state)

    def run_step(step):
        deps = graph[name]
        if any(state["steps"].get(d, {}).get("status") != "done" for d in deps):
            return "waiting for " + ", ".join(d for d in deps if state["steps"][d]["status"] != "done")
        cmd = step.get("command")
        board = None
        job = None
        if cmd:
            live, signed, current = approved(root)
            if signed["plan_sha256"] != plan_approval["plan_sha256"]:
                raise ValueError("Plan changed during execution")
            key = step["plan_step"]
            for i, prior in enumerate(current["items"][:plan_order[key]]):
                if not ((prior["status"] == "done" and prior.get("evidence")) or
                        (prior["status"] == "not_applicable" and prior.get("reason") and
                         not live["steps"][i]["required"])):
                    raise ValueError("Complete approved plan step " + prior["id"] + " before running " + name)
            AUTHORED["prerequisites"](root, live, current, write_json, key)
            board_id = live.get("storyboard_review", {}).get("step")
            if board_id and plan_order[board_id] < plan_order[key]:
                check_storyboard(root, live, current)
                board = current["items"][plan_order[board_id]]["storyboard"]
            if AUTHORED["applies"](live):
                for stage in ("master", "proof"):
                    review = live["authored_review"][stage]["step"]
                    if plan_order[review] < plan_order[key]:
                        AUTHORED["verify"](root, live, current, write_json, review)
                        break
                mapping = live.get("phase_steps", {})
                job = {mapping.get("S04", "S04"): "proof", mapping.get("S09", "S09"): "master"}.get(key)
            job = job or planned_steps[key].get("render_job")
            # Extracting existing evidence is never a render command.
            if job == "excerpt":
                raise ValueError("A read-only excerpt cannot authorize workflow commands")
        inputs = [(root/f).resolve() for f in step.get("inputs", [])]
        outputs = [(root/f).resolve() for f in step.get("outputs", [])]
        if any(not path.is_relative_to(root) for path in inputs + outputs):
            raise ValueError("Input or output escapes workspace")
        if config.get("video") and not inputs:
            inputs.append(Path(config["video"]).expanduser().resolve())
        # Only the node, its actual byte inputs, approvals and upstream receipts
        # count. A change in an independent branch cannot evict this result.
        fingerprint = digest([step, plan_approval["plan_sha256"], board,
                              [(str(path), file_hash(path)) for path in inputs],
                              [state["steps"][d]["result"] for d in deps]])
        old = state["steps"].get(name, {})
        if old.get("fingerprint") != fingerprint:
            old = {}
        def result_digest():
            return digest([fingerprint, [file_hash(p) for p in outputs]])
        if step.get("approval_required"):
            approval = root/".content-studio/workflow/approvals"/(name+".json")
            decision = json.loads(approval.read_text()) if approval.exists() else {}
            if decision.get("approved") is not True or decision.get("fingerprint") != fingerprint:
                record("awaiting_approval", fingerprint=fingerprint)
                return "review " + fingerprint
        if (old.get("status") == "done" and all(p.is_file() for p in outputs)
                and old.get("result") == result_digest()):
            print("SKIP", name)
            return
        if cmd:
            if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) for x in cmd):
                raise ValueError("Command must be argv array")
            # Never replay a possibly completed non-idempotent command on crash.
            if old.get("status") == "running" and not planned_steps[key].get("resumable"):
                return "inspect interrupted operation before resetting"
            budget = 1 + max(0, min(int(step.get("retries", 1)), 5))
            for attempt in range(old.get("attempt", 0), budget):
                # Revalidate prior to retries too. Never substitute a generator for a stale file.
                env = os.environ.copy()
                if signed.get("asset_policy") or "asset_library" in live:
                    assets = ASSETS["gate"](root, live)
                    env["CONTENT_STUDIO_ASSETS"] = json.dumps(assets, separators=(",", ":"))
                if job:
                    dispatch(root, job)
                record("running", fingerprint=fingerprint, attempt=attempt+1)
                result = subprocess.run(cmd, cwd=root, check=False, env=env,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if result.returncode == 0 and all(p.is_file() for p in outputs):
                    break
                record("failed", fingerprint=fingerprint, attempt=attempt+1, returncode=result.returncode)
                if attempt + 1 < budget:
                    time.sleep(min(2**attempt, 8))
            else:
                return "retry budget exhausted"
        record("done", fingerprint=fingerprint, result=result_digest())
        print("DONE", name)

    blocked = []
    for name in order:
        try:
            reason = run_step(by_id[name])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            reason = str(exc)
            prior = state["steps"].get(name, {})
            if prior.get("status") not in ("running", "failed"):
                record("blocked", reason=reason)
        if reason:
            if state["steps"].get(name, {}).get("status") not in ("awaiting_approval", "failed", "running"):
                record("blocked", reason=reason)
            blocked.append(name + ": " + reason)
    if blocked:
        raise SystemExit("REVIEW " + " | ".join(blocked))
    plan, _, checklist = approved(root)
    check_storyboard(root, plan, checklist)
    AUTHORED["prerequisites"](root, plan, checklist, write_json)
    AUTHORED["verify"](root, plan, checklist, write_json)
    print("Workflow complete. Publication requires separate human approval.")
if __name__=="__main__":main()
