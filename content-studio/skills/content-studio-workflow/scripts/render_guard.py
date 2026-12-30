"""Fail closed before dispatch and on resume. Frame ranges are half open."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy


def read(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate render policy field: {key}")
            result[key] = value
        return result
    return json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique)


def windows(policy):
    # Freeze the union, not just a per-call duration. Repeated previews or a pool
    # of workers cannot turn the authorised excerpts into an entire movie.
    total = policy.get("frames")
    if type(total) is not int or total <= 0:
        raise ValueError("Declare the exact timeline frame count")
    ranges = []
    for row in policy.get("previews", []):
        a, b = row["start"], row["stop"]
        if (type(a) is not int or type(b) is not int or not 0 <= a < b <= total
                or not all(isinstance(row.get(k), str) and row[k].strip() for k in ("target", "reason"))):
            raise ValueError("Bind each excerpt to a defect and a valid range")
        ranges.append((a, b))
    # Count disjoint windows too. Leaving a token gap must not turn an
    # almost complete movie into an excerpt. Overlapping handles cost once.
    budget = policy.get("preview_frame_budget", total // 2)
    if type(budget) is not int or not 0 <= budget <= total // 2:
        raise ValueError("Preview union budget cannot exceed half the timeline")
    end = covered = 0
    for a, b in sorted(ranges):
        covered += max(0, b - max(a, end))
        end = max(end, b)
    if covered > budget:
        raise ValueError("Preview union exceeds the diagnostic frame budget")
    return ranges


def affected(policy, graph, before, current):
    """Select only changed dependencies or observed defects. Never fill gaps."""
    windows(policy)
    inputs = {key for key, stamp in current["inputs"].items()
              if stamp != before.get("inputs", {}).get(key)}
    old = before.get("results", {})
    affected = {}
    for key, row in current["results"].items():
        if row["status"] in ("verified", "reused"):
            continue
        deps = graph["requirements"][key]["inputs"]
        if row["status"] == "failing" or inputs.intersection(deps) or (
                key in old and old[key].get("token") != row.get("token")):
            affected[key] = sorted(inputs.intersection(deps))
    selected = {}
    for item in policy.get("previews", []):
        if item["target"] in affected:
            key = (item["start"], item["stop"])
            selected.setdefault(key, []).append(item["target"])
    return dict(changed_inputs=sorted(inputs), affected=affected,
                windows=[dict(start=a, stop=b, targets=targets) for (a,b), targets in selected.items()],
                needs_review=sorted(set(affected)-{k for group in selected.values() for k in group}))


def pinned_file(root, relative, expected):
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"Missing or nonlocal review input: {relative}")
    with path.open("rb") as fp:
        if hashlib.file_digest(fp, "sha256").hexdigest() != expected:
            raise ValueError(f"Stale review input: {relative}")
    return path


def verify_hold(root, record):
    """A reconciled hold can diagnose newer evidence but cannot widen legacy access."""
    if record.get("decision") != "blocked" or not record.get("blockers"):
        raise ValueError("Invalid render hold. Reconcile prerequisites before dispatch")
    pins = record.get("review_inputs")
    if not isinstance(pins, dict) or not pins:
        raise ValueError("Render blocked: reconcile legacy hold evidence before reading excerpts")
    for relative, digest in pins.items():
        pinned_file(root, relative, digest)
    # Keep the original policy independent from the current diagnostic report.
    prior = record["original_hold"]
    if prior not in pins:
        raise ValueError("Pin the original hold")
    original = read(root / prior)
    if (original.get("plan_sha256") != record["plan_sha256"]
            or original.get("frames") != record["frames"]
            or original.get("decision") != "blocked"
            or any(not any(x <= a and b <= y for x, y in windows(original))
                   for a, b in windows(record))):
        raise ValueError("Reconciliation cannot extend the original preview scope")


def excerpt_source(root, plan, record, output, inputs):
    """Bind a read-only excerpt to the exact retained proof, never a new encoder job."""
    if output is not None:
        raise ValueError("An excerpt cannot authorize an output")
    proof = plan.get("authored_review", {}).get("proof", {})
    ledger = proof.get("ledger")
    render = proof.get("render")
    if not ledger or not render or ledger not in record["review_inputs"]:
        raise ValueError("Pin the approved proof ledger before reading excerpts")
    data = read(root / ledger)
    digest = record.get("proof_sha256")
    if not digest or data.get("stage") != "proof" or data.get("render_sha256") != digest:
        raise ValueError("Retained proof does not match the proof ledger")
    source = pinned_file(root, render, digest)
    if len(inputs) != 1 or (root / inputs[0]).resolve() != source:
        raise ValueError("An excerpt requires the retained proof as its only input")
    return source


def dispatch(root, job, start=None, stop=None, frames=None, output=None, inputs=()):
    root = Path(root).resolve()
    pf = root / ".content-studio/preflight"
    plan_file = pf / "plan.json"
    digest = hashlib.sha256(plan_file.read_bytes()).hexdigest()
    plan, approval, checklist = [read(pf / (k+".json")) for k in ("plan", "approval", "checklist")]
    if any(x.get("plan_sha256") != digest for x in (approval, checklist)) or not approval.get("review_note"):
        raise ValueError("Missing or stale render plan approval")
    if plan.get("kind") == "design":
        raise ValueError("Design studies cannot produce film renders")
    hold = pf / "render-hold.json"
    policy = plan.get("render_policy", {})
    if hold.exists():
        record = read(hold)
        if record["plan_sha256"] != digest:
            raise ValueError("Stale render hold. Reconcile the outstanding blockers with the new plan")
        if job != "excerpt":
            # Never dispatch, including when the diagnostic snapshot itself is stale.
            if "review_inputs" in record:
                try:
                    verify_hold(root, record)
                except (ValueError, OSError, KeyError, TypeError) as exc:
                    raise ValueError(f"Render blocked: refresh the hold evidence. {exc}") from exc
            raise ValueError("Render blocked: " + " | ".join(record["blockers"]))
        verify_hold(root, record)
        policy = record
    elif job == "excerpt":
        # For a current plan the completed proof review already pins both files.
        proof = plan.get("authored_review", {}).get("proof", {})
        step = proof.get("step")
        receipt = next((item for item in checklist.get("items", []) if item.get("id") == step), {})
        stamps = receipt.get("reviewed", {}).get(step)
        if (receipt.get("status") != "done" or not isinstance(stamps, list) or len(stamps) != 2
                or not proof.get("ledger")):
            raise ValueError("Require a retained proof hold or a reviewed proof")
        pinned_file(root, proof["ledger"], stamps[1])
        record = dict(review_inputs={proof["ledger"]: stamps[1]}, proof_sha256=stamps[0])
    if job == "preview":
        # A held proof can still be read, but new pixels require a current plan.
        if approval.get("gate_version") != 1 or checklist.get("gate_version") != 1:
            raise ValueError("Legacy approval cannot dispatch a new preview")
        api = runpy.run_path(str(Path(__file__).with_name("preflight.py")))
        api["approved"](root)
    if job in ("preview", "excerpt"):
        if (type(start) is not int or type(stop) is not int or type(frames) is not int
                or frames != policy.get("frames") or not 0 <= start < stop <= frames
                or not any(a <= start and stop <= b for a, b in windows(policy))):
            raise ValueError("Outside approved diagnostic windows")
        if job == "excerpt":
            excerpt_source(root, plan, record, output, inputs)
        return job
    if job not in ("proof", "master", "worker"):
        raise ValueError("Unknown render route")
    api = runpy.run_path(str(Path(__file__).with_name("preflight.py")))
    gate = api["AUTHORED"]
    authored = gate["applies"](plan)
    if authored and (approval.get("gate_version") != 1 or checklist.get("gate_version") != 1):
        raise ValueError("Legacy approval does not cover early review gates. Reconcile before rendering")
    plan, _, checklist = api["approved"](root)
    if authored:
        gate["validate_steps"](root, plan)
        api["check_storyboard"](root, plan, checklist)
        windows(policy)
        if frames is not None and frames != policy["frames"]:
            raise ValueError("Timeline duration changed")
        # A proof can never be substituted for a master, or exported to another path.
        stage = policy.get("worker_stage", "proof") if job == "worker" else job
        if stage not in ("proof", "master"):
            raise ValueError("Unknown worker stage")
        dest = gate["local"](root, plan["authored_review"][stage]["render"])
        if job != "worker" and output is not None and Path(output).resolve() != dest:
            raise ValueError("Unplanned full output")
        if dest.exists():
            raise ValueError("Existing cut retained. Use excerpts for fixes or approve a new assembly")
        target = "S04" if stage == "proof" else "S09"
        target = plan.get("phase_steps", {}).get(target, target)
        if stage == "master":
            gate["verify"](root, plan, checklist, api["write_json"], plan["authored_review"]["proof"]["step"])
    else:
        target = policy.get("step", "S05" if plan.get("kind") == "edited" else None)
        if not target or target not in {step["id"] for step in plan["steps"]}:
            raise ValueError("Declare the approved render step")
        if api["shorts_plan"](plan):
            checked = api["verify_shorts"](root, plan, checklist, "before-render")
            if checklist.get("before_render") != checked:
                raise ValueError("Stale Shorts decision")
    gate["prerequisites"](root, plan, checklist, api["write_json"], target)
    reviewed = set()
    for step, item in zip(plan["steps"], checklist["items"], strict=True):
        if step["id"] == target:
            break
        if step["required"] and (item["status"] != "done" or not item["evidence"]):
            raise ValueError("Missing prerequisite " + step["id"])
        spec = step.get("evaluation", {})
        for row in spec.get("requirements", {}).values():
            if row.get("applicable") is True:
                for name in row["inputs"]:
                    node = spec["inputs"][name]
                    if node.get("path"):
                        reviewed.add(gate["local"](root, node["path"]))
    if not authored and not api["shorts_plan"](plan) and not reviewed:
        raise ValueError("A checklist note cannot replace scored source and edit evidence")
    if authored:
        manifest = {gate["local"](root, p) for p in policy.get("sources", [])}
        if not manifest or not manifest <= reviewed or not {Path(p).resolve() for p in inputs} <= manifest:
            raise ValueError("Bind every render source to reviewed input evidence")
    return job


def locate(*paths):
    # A worker must not choose its authorizing plan by argument order.
    roots = set()
    for path in paths:
        if not path:
            continue
        path = Path(path).resolve()
        for parent in (path, *path.parents):
            if (parent/".content-studio/preflight/plan.json").is_file():
                roots.add(parent)
                break
    if len(roots) > 1:
        raise ValueError("Render paths cross managed drafts")
    if roots:
        return roots.pop()
    raise ValueError("A managed draft and approved plan are required for rendering")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    parser.add_argument("job", choices=["proof", "master", "worker", "preview", "excerpt"])
    for key in ("start", "stop", "frames"):
        parser.add_argument("--"+key, type=int)
    parser.add_argument("--output")
    parser.add_argument("--source", action="append", default=[])
    args = parser.parse_args()
    try:
        print(dispatch(args.draft, args.job, args.start, args.stop, args.frames, args.output, args.source))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
