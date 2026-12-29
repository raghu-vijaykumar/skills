"""Mandatory replay of approved animation reviews, including direct specialist runs."""
import hashlib
import importlib
import json
import os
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
        inventory = config["inventory"]
        engine().checklist(inventory)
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


def run_review(root, config, stage, spec, write, suffix=""):
    render, ledger = (local(root, spec[k]) for k in ("render", "ledger"))
    try:
        payload = ledger.read_bytes()
        evidence = json.loads(payload.decode("utf-8-sig"))
        result = engine().evaluate(render, config["inventory"], evidence, stage)
    except (KeyError, TypeError, IndexError, AttributeError, OSError, RuntimeError,
            ValueError, subprocess.SubprocessError) as error:
        raise ValueError(f"{stage} review unavailable: {error}") from error
    folder = root / ".content-studio/preflight/reviews"
    result["ledger_sha256"] = hashlib.sha256(payload).hexdigest()
    write(folder / f"{stage}{suffix}.json", result)
    return result


def check(root, plan, write, step=None, approval=None):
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
        stamps[spec["step"]] = [result["render_sha256"], result["ledger_sha256"]]
        if not result["ready"]:
            # Execution is confined to explicit submissions of this approved stage.
            # A status check, resume or revalidation must never launch a repair.
            if approval and step == spec["step"] and spec.get("auto_repair"):
                outcome = repair(root, plan, approval, stage, write)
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


def repair(root, plan, digest, stage, write):
    """Run only plan-approved, copy-on-write candidates. Never overwrite the incumbent."""
    config = scope(root, plan)
    if not config:
        raise ValueError("No authored review in this plan")
    spec = config[stage]
    baseline = run_review(root, config, stage, spec, write)
    if baseline["ready"]:
        return "Already passed"
    directory = root / ".content-studio/preflight/reviews" / digest
    directory.mkdir(parents=True, exist_ok=True)
    for index, candidate in enumerate(spec.get("repairs", []), 1):
        target = candidate["target"]
        defects = set(baseline["rubric"]["failed"]) | {r["key"] for r in baseline["structure"]["failed"]}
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
