"""Mandatory replay of approved animation reviews, including direct specialist runs."""
import hashlib
import importlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys


def engine():
    # Only load the canonical critique implementation, never code from a draft.
    path = Path(__file__).resolve().parents[2] / "content-studio-video/review/critique/scripts"
    sys.path.insert(0, str(path))
    try:
        return importlib.import_module("authored_review")
    finally:
        sys.path.pop(0)


def applies(plan):
    return (plan["kind"] == "remotion" or "authored_review" in plan or
            any(step.get("method_id") in ("blender-shot", "blender-handoff")
                for step in plan["steps"]))


def local(root, name):
    if not isinstance(name, str) or not name.strip() or Path(name).is_absolute():
        raise ValueError("Use relative review paths")
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()) or path == root.resolve():
        raise ValueError("Review path escapes draft")
    return path


def scope(root, plan):
    if not applies(plan):
        return {}
    config = plan.get("authored_review")
    if not config:
        raise ValueError("Missing authored_review. Replan with an inventory, proof and master rubrics. Notes cannot pass.")
    try:
        required = [s["id"] for s in plan["steps"] if s.get("required")]
        if required.index(config["proof"]["step"]) >= required.index(config["master"]["step"]):
            raise ValueError("The proof review must precede master review")
        # Grandfather approved checklists. Newly approved plans use scoped evaluation.
        checklist = root / ".content-studio/preflight/checklist.json"
        signed = json.loads(checklist.read_text("utf-8-sig")) if checklist.exists() else {}
        current = checklist.with_name("plan.json")
        same = current.exists() and signed.get("plan_sha256") == hashlib.sha256(current.read_bytes()).hexdigest()
        policy = signed.get("evaluation_version", 1) if same else 2
        if same and policy == 1 and config["inventory"].get("evaluation_version") == 2:
            policy = 2
        inventory = config["inventory"] if policy == 1 else dict(config["inventory"], evaluation_version=policy)
        config = dict(config, inventory=inventory)
        engine().coverage(inventory)
        paths = set()
        for stage in ("proof", "master"):
            spec = config[stage]
            if spec["render"] not in plan["deliverables"]:
                raise ValueError("Declare both reviewed outputs in deliverables")
            attempts = spec.get("repairs", [])
            if type(spec.get("auto_repair", False)) is not bool or (spec.get("auto_repair") and not attempts):
                raise ValueError("Automatic repair requires a boolean flag and approved attempts")
            if not isinstance(attempts, list) or len(attempts) > 2:
                raise ValueError("At most two approved repair attempts per stage")
            for item in [spec, *attempts]:
                for field in ("render", "ledger"):
                    path = local(root, item[field])
                    if path in paths:
                        raise ValueError("Use distinct versioned review paths")
                    paths.add(path)
            for attempt in attempts:
                if not (isinstance(attempt["command"], list) and attempt["command"]
                        and all(isinstance(v, str) for v in attempt["command"])
                        and all(engine().TEXT(attempt[k]) for k in ("target", "change"))
                        and type(attempt["timeout"]) is int and 0 < attempt["timeout"] <= 3600):
                    raise ValueError("Each repair needs approved argv, target, change and timeout")
    except (TypeError, KeyError, AttributeError, ImportError) as error:
        raise ValueError(f"Invalid authored review or unavailable evaluator: {error}") from error
    return config


def scan_evidence(root, stage, render, write, suffix):
    """Reuse a full decode only via a digest pinned on successful submission."""
    module = engine()
    inc = module.incremental
    directory = root / ".content-studio/preflight"
    checklist = directory / "checklist.json"
    state = json.loads(checklist.read_text("utf8")) if checklist.is_file() else {}
    version = inc.digest([inc.fingerprint(Path(module.scan_temporal.__file__)),
                          [inc.fingerprint(Path(shutil.which(p))) for p in ("ffmpeg", "ffprobe")]])
    video = inc.fingerprint(render)
    file = directory / "reviews" / f"{stage}{suffix}-scan.json"
    if not suffix and file.exists():
        stamp = [video, version, inc.fingerprint(file)]
        for item in state.get("items", []):
            if item.get("status") == "done" and item.get("scans", {}).get(stage) == stamp:
                scan = json.loads(file.read_text("utf8"))
                if scan.get("render_sha256") == video:
                    return scan, stamp, True
    scan = module.scan_temporal.scan(render)
    if scan["render_sha256"] != video:
        raise ValueError("Render changed during temporal review")
    write(file, scan)
    return scan, [video, version, inc.fingerprint(file)], False


def step_review(root, step, write, prior=None, *, submission=False, plan_hash=None):
    """A plan can bind any specialist's frozen graph to its required checklist step."""
    config = step.get("evaluation")
    if config is None:
        return None
    module = engine().incremental
    name = step["id"]
    directory = local(root, ".content-studio/preflight/reviews")
    out = local(directory, f"{name}-evidence.json")
    path = local(root, config["observations"])
    if path == out:
        raise ValueError("Keep inputs and reports separate")
    previous = {}
    if config.get("previous"):
        previous = json.loads(local(root, config["previous"]).read_text("utf-8-sig"))
    supplied = module.parse(path.read_text("utf-8-sig")) if path.exists() else {}
    report = module.evaluate(root, config, supplied, previous)
    # Build the same outstanding job queue on direct and workflow submissions.
    batches, routes = engine().grouped.schedule(config, report, config.get("batch_limit", 8))
    report["work"] = dict(packets=[engine().grouped.packet(config, report, keys, 0) for keys in batches],
                          routes=routes, adapter_calls=0)
    write(out, report)
    if not report["ready"]:
        if submission and plan_hash and config.get("auto_repair"):
            attempt_step(root, config, name, report, write, plan_hash)
        raise ValueError(f"{name}: {report['open']} open, {report['failing']} failing. Inspect {out}")
    stamp = module.digest([config, report])
    if prior is not None and prior.get("evaluation") != stamp:
        raise ValueError(f"{name}: stale approval for changed evidence")
    return stamp


def attempt_step(root, config, name, baseline, write, plan_hash):
    """Run only an explicitly approved alternate graph, never mutate the baseline."""
    module = engine().incremental
    directory = local(root, ".content-studio/preflight/reviews/" + plan_hash)
    directory.mkdir(exist_ok=True, parents=True)
    for index, item in enumerate(config["repairs"], 1):
        target = item["target"]
        if baseline["results"].get(target, {}).get("status") != "failing":
            continue
        journal = local(directory, f"{name}-evidence-{index}.json")
        if journal.exists():
            if json.loads(journal.read_text())["action"] == "review_candidate":
                raise ValueError("Candidate awaits human approval")
            continue
        file = local(root, item["observations"])
        if file.exists() or any(local(root, path).exists() for path in item["paths"].values()):
            raise ValueError("Use fresh versioned paths for repairs")
        with journal.open("x") as stream:
            json.dump({"action": "attempt_claimed"}, stream)
        try:
            with journal.with_suffix(".log").open("xb") as log:
                subprocess.run(item["command"], cwd=root, check=True, timeout=item["timeout"],
                               stdout=log, stderr=subprocess.STDOUT,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            nodes = {k: dict(v, path=item["paths"].get(k, v["path"])) for k, v in config["inputs"].items()}
            candidate = module.evaluate(root, dict(config, inputs=nodes),
                                        module.parse(file.read_text("utf-8-sig")), baseline)
            write(journal.with_suffix(".report.json"), candidate)
            decision = module.compare(baseline, candidate, target)
        except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
            decision = {"action": "retain_baseline", "reason": str(error)}
        write(journal, dict(decision, change=item["change"], baseline=module.digest(baseline)))
        if decision["action"] == "review_candidate":
            raise ValueError("Candidate awaits human approval")
    raise ValueError("REVIEW: no further approved repairs. Baseline retained.")


def validate_steps(root, plan):
    for step in plan["steps"]:
        if "evaluation" not in step:
            continue
        spec = step["evaluation"]
        if not step.get("required") or type(spec.get("auto_repair", False)) is not bool:
            raise ValueError("Evaluation requires a mandatory step and boolean auto_repair")
        local(root, spec["observations"])
        if spec.get("previous"):
            local(root, spec["previous"])
        engine().incremental.evaluate(root, spec, {})
        repairs = spec.get("repairs", [])
        if len(repairs) > 2 or (spec.get("auto_repair") and not repairs):
            raise ValueError("Supply at most two approved repairs")
        for row in repairs:
            if not (row["target"] in spec["requirements"] and row["paths"]
                    and set(row["paths"]) <= set(spec["inputs"])
                    and type(row["timeout"]) is int and 0 < row["timeout"] <= 3600
                    and isinstance(row["command"], list) and row["command"]
                    and all(map(engine().TEXT, row["command"])) and engine().TEXT(row["change"])):
                raise ValueError("Invalid repair parameters")
            for path in [row["observations"], *row["paths"].values()]:
                local(root, path)


def run_review(root, config, stage, spec, write, suffix=""):
    render, ledger = (local(root, spec[k]) for k in ("render", "ledger"))
    try:
        payload = ledger.read_bytes()
        evidence = engine().incremental.parse(payload.decode("utf-8-sig"))
        scan, stamp, reused = scan_evidence(root, stage, render, write, suffix)
        result = engine().evaluate(render, config["inventory"], evidence, stage, temporal=scan)
        result["scan_receipt"] = stamp
        result["scan_reused"] = reused
    except (KeyError, TypeError, IndexError, AttributeError, OSError, RuntimeError,
            ValueError, subprocess.SubprocessError) as error:
        raise ValueError(f"{stage} review unavailable: {error}") from error
    folder = root / ".content-studio/preflight/reviews"
    result["ledger_sha256"] = hashlib.sha256(payload).hexdigest()
    write(folder / f"{stage}{suffix}.json", result)
    return result


def check(root, plan, write, step=None, approval=None, scans=None):
    config = scope(root, plan)
    stamps = {}
    if not config:
        return stamps
    for stage in ("proof", "master"):
        spec = config[stage]
        # Replay proof on master submission as well as on completion and resume.
        if step is not None and step not in (spec["step"], config["master"]["step"]):
            continue
        result = run_review(root, config, stage, spec, write)
        if scans is not None:
            scans[stage] = result["scan_receipt"]
        stamps[spec["step"]] = [result["render_sha256"], result["ledger_sha256"]]
        if not result["ready"]:
            # Execution is confined to explicit submissions of this approved stage.
            # A status check, resume or revalidation must never launch a repair.
            if approval and step == spec["step"] and spec.get("auto_repair"):
                outcome = repair(root, plan, approval, stage, write, result)
                raise ValueError(f"{stage} review open. {outcome}")
            raise ValueError(f"{stage} review open: " + ", ".join(result["open"]) +
                             f". Inspect .content-studio/preflight/reviews/{stage}.json")
    return stamps


def verify(root, plan, checklist, write, through=None):
    # Changing even a passing ledger or render requires that stage to be signed off again.
    stamps = check(root, plan, write, through)
    for item in checklist["items"]:
        step = item["id"]
        if step in stamps and (item.get("status") != "done" or item.get("reviewed", {}).get(step) != stamps[step]):
            raise ValueError(f"{step}: review decision missing or stale for these files")


def repair(root, plan, digest, stage, write, baseline=None):
    """Run only plan-approved, copy-on-write candidates. Never overwrite the incumbent."""
    config = scope(root, plan)
    if not config:
        raise ValueError("No authored review in this plan")
    spec = config[stage]
    baseline = baseline or run_review(root, config, stage, spec, write)
    if baseline["ready"]:
        return "Already passed"
    directory = root / ".content-studio/preflight/reviews" / digest
    directory.mkdir(parents=True, exist_ok=True)
    for index, candidate in enumerate(spec.get("repairs", []), 1):
        target = candidate["target"]
        defects = set(baseline["failed_keys"])
        if target not in defects:
            continue
        # An exclusive claim survives crashes, reruns and concurrent invocations.
        journal = directory / f"{stage}-{index}.json"
        if journal.exists():
            if json.loads(journal.read_text())["action"] == "review_candidate":
                return "Candidate already waiting for human review"
            continue
        if any(local(root, candidate[k]).exists() for k in ("render", "ledger")):
            raise ValueError("Repair requires fresh candidate paths")
        with journal.open("x", encoding="utf-8") as out:
            json.dump({"action": "attempt_claimed"}, out)
        try:
            with journal.with_suffix(".log").open("xb") as log:
                subprocess.run(candidate["command"], cwd=root, timeout=candidate["timeout"],
                               check=True, stdout=log, stderr=subprocess.STDOUT,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            new = run_review(root, config, stage, candidate, write, f"-candidate-{index}")
            if new["render_sha256"] == baseline["render_sha256"]:
                raise ValueError("Identical render cannot prove a correction")
            outcome = engine().compare(baseline, new, target)
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            outcome = {"action": "retain_baseline", "reason": str(error)}
        write(journal, {**outcome, "change": candidate["change"], "baseline": baseline["render_sha256"]})
        if outcome["action"] == "review_candidate":
            return "Candidate ready for human review. New approval required to change the pinned render."
    raise ValueError("REVIEW: no further approved repairs. Baseline retained.")
