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
    return (plan.get("kind") == "remotion" or "authored_review" in plan or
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
        if policy == 2 and inventory.get("cast"):
            engine().identity.inventory(inventory["cast"])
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


def collect_ratings(root, settings, packets, path, supplied, write, *, cast=False):
    """Run only explicit plan-pinned adapters, preserving partial valid responses."""
    import time
    provider = settings.get("adapter")
    if not provider or not packets:
        return
    module = engine()
    inc = module.incremental
    start = time.monotonic()
    log = path.with_name(path.name + ".calls.json")
    history = inc.parse(log.read_bytes()) if log.exists() else []
    seen = {row["request"] for row in history}
    queue = list(packets)
    before = len(history)
    while queue and len(history) - before < provider["max_calls"]:
        packet = queue.pop(0)
        if packet["request"] in seen:
            continue
        # Journal before dispatch so an interrupted provider cannot silently
        # spend the same request again. A missing response stays open.
        record = dict(request=packet["request"], attempt=packet["attempt"], status="claimed",
                      keys=[c["key"] for c in packet["checks"]])
        seen.add(packet["request"])
        history.append(record)
        write(log, history)
        try:
            result = subprocess.run(provider["command"], input=json.dumps(packet), text=True, cwd=root,
                                    encoding="utf8", timeout=provider["timeout"], capture_output=True,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True)
            valid, errors = module.grouped.validate(packet, inc.parse(result.stdout))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            valid, errors = {}, dict.fromkeys(record["keys"], str(error))
        record.update(status="review" if errors else "received", accepted=list(valid),
                      errors=errors, elapsed_seconds=round(time.monotonic()-start, 4))
        for key, row in valid.items():
            if cast:
                actor, criterion = key.split("/", 1)
                supplied["instances"][actor].setdefault("ratings", {})[criterion] = row
            else:
                supplied[key] = row
        write(path, supplied)
        write(log, history)
        attempt = packet["attempt"] + 1
        remaining = [item for item in packet["checks"] if item["key"] not in valid]
        if attempt <= provider.get("retries", 2):
            width = max(1, len(remaining)//2)
            for index in range(0, len(remaining), width):
                checks = remaining[index:index+width]
                queue.append(dict(packet, attempt=attempt, checks=checks, request=inc.digest([attempt, checks])))
    return len(history) - before


def validate_adapter(settings):
    adapter = settings.get("adapter")
    if adapter is None:
        return
    if (not isinstance(adapter, dict) or not isinstance(adapter.get("command"), list)
            or not adapter["command"] or not all(map(engine().TEXT, adapter["command"]))
            or type(adapter.get("timeout")) is not int or not 0 < adapter["timeout"] <= 3600
            or type(adapter.get("max_calls")) is not int or adapter["max_calls"] < 1
            or type(adapter.get("retries", 2)) is not int or not 0 <= adapter.get("retries", 2) <= 2):
        raise ValueError("Pin the adapter argv, timeout, call budget and at most two retries")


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
    if submission and plan_hash and config.get("adapter") and batches:
        queue = [engine().grouped.packet(config, report, keys, 0) for keys in batches]
        collect_ratings(root, config, queue, path, supplied, write)
        report = module.evaluate(root, config, supplied, previous)
        batches, routes = engine().grouped.schedule(config, report, config.get("batch_limit", 8))
    log = path.with_name(path.name + ".calls.json")
    calls = module.parse(log.read_bytes()) if config.get("adapter") and log.exists() else []
    report["work"] = dict(packets=[engine().grouped.packet(config, report, keys, 0) for keys in batches],
                          routes=routes, adapter_calls=len(calls),
                          retries=sum(bool(r["attempt"]) for r in calls))
    if submission and not report["ready"] and (root/".content-studio/preflight/plan.json").exists():
        import runpy
        policy = json.loads((root/".content-studio/preflight/plan.json").read_text("utf8")).get("render_policy")
        if policy:
            select = runpy.run_path(str(Path(__file__).with_name("render_guard.py")))["affected"]
            write(out.with_name(name+"-ranges.json"), select(policy, config, previous, report))
    write(out, report)
    if report["ready"] and any(k.startswith("structure/") for k in config["requirements"]):
        # Replay the physical constraints at blocking. A high scalar score
        # cannot certify a duplicate nose, detached joint or stale held pose.
        inv = json.loads((root/".content-studio/preflight/plan.json").read_text("utf8"))
        records = {key.removeprefix("structure/"): row["observation"]
                   for key, row in report["results"].items() if key.startswith("structure/")}
        physical = engine().structure(inv["authored_review"]["inventory"], records, inv["render_policy"]["frames"])
        if not physical["ready"]:
            write(out.with_name(name+"-structure.json"), physical)
            raise ValueError(f"{name}: physical evidence missing or defective")
    if not report["ready"]:
        if submission and plan_hash and config.get("auto_repair"):
            attempt_step(root, config, name, report, write, plan_hash)
        problem = "stale or incomplete evidence, " if prior is not None else ""
        raise ValueError(f"{name}: {problem}{report['open']} open, {report['failing']} failing. Inspect {out}")
    stamp = module.digest([config, report])
    if prior is not None and prior.get("evaluation") != stamp:
        raise ValueError(f"{name}: stale approval for changed evidence")
    return stamp


def identity_outputs(root, settings, *, verify=True):
    """A stage may inspect separate sprites, turnarounds or bounded shot files."""
    module = engine().incremental
    output = settings["output"]
    if not isinstance(output, dict):
        file = local(root, output)
        return module.fingerprint(file) if verify else None
    stage = settings["stage"]
    required = {r["id"] for r in settings["cast"]["instances"] if r["stage"] == stage}
    if stage not in ("asset", "rig", "blocking", "shot") or not output or set(output) != required:
        raise ValueError("Map every stage instance to an approved output")
    files = {}
    result = {}
    for ident, path in output.items():
        file = local(root, path)
        if verify:
            if file not in files:
                files[file] = module.fingerprint(file)
            result[ident] = dict(path=file.relative_to(root).as_posix(), sha256=files[file])
    return result


def evaluate_repair(root, config, item, baseline, module):
    """Replay evidence without executing the repair or trusting the journal verdict."""
    evidence = module.parse(local(root, item["observations"]).read_text("utf-8-sig"))
    if "cast" in config:
        evidence = bind_models(root, config, evidence, module)
        revised = module.fingerprint(local(root, item["paths"]["output"]))
        original = identity_outputs(root, config)
        if isinstance(original, dict):
            # A changed file affects every instance using it. Keep other
            # outputs pinned so an unrelated edit cannot repair the target.
            for path, expected in baseline["files"].items():
                if expected and module.fingerprint(local(root, path)) != expected:
                    raise ValueError("Baseline changed during identity repair")
            target = original[item["target"].split("/", 1)[0]]
            if target["sha256"] == revised:
                raise ValueError("Identical asset cannot correct an identity defect")
            replacement = dict(path=local(root, item["paths"]["output"]).relative_to(root).as_posix(),
                               sha256=revised)
            revised = {key: replacement if row == target else row for key, row in original.items()}
        elif revised == original:
            raise ValueError("Identical asset cannot correct an identity defect")
        return engine().identity.check(root, config["cast"], evidence, config["stage"], revised, baseline)

    # A different pathname changes a cache token even if the defect is untouched.
    # Require a real byte change in the target's dependency chain, not a sibling.
    nodes = config["inputs"]
    pending = list(config["requirements"][item["target"]]["inputs"])
    relevant = set()
    while pending:
        key = pending.pop()
        if key not in relevant:
            relevant.add(key)
            pending.extend(nodes[key].get("depends", []))
    for path, expected in baseline["files"].items():
        if expected and module.fingerprint(local(root, path)) != expected:
            raise ValueError("Baseline changed during repair")
    if not any(module.fingerprint(local(root, path)) != baseline["files"][nodes[key]["path"]]
               for key, path in item["paths"].items() if key in relevant):
        raise ValueError("Identical target evidence cannot prove a repair")
    revised = {k: dict(v, path=item["paths"].get(k, v["path"])) for k, v in nodes.items()}
    return module.evaluate(root, dict(config, inputs=revised), evidence, baseline)


def repair_window(plan, item):
    """A repair may use a subset of its own approved diagnostic window only."""
    if not (applies(plan) or plan.get("kind") == "edited" or "render_policy" in plan):
        return None
    policy = plan.get("render_policy", {})
    window = item.get("preview")
    if not isinstance(window, dict) or not isinstance(policy, dict):
        raise ValueError("Film repair requires a bounded preview")
    start, stop = window.get("start"), window.get("stop")
    if (type(start) is not int or type(stop) is not int or start >= stop
            or not any(p.get("target") == item["target"] and p["start"] <= start and stop <= p["stop"]
                       for p in policy.get("previews", []))):
        raise ValueError("Repair outside the preview for this target")
    return start, stop, policy["frames"]


def authorize_repair(root, digest, name, index, item, route):
    """Re-read the approved plan immediately before claiming or resuming a repair."""
    import runpy
    pf = root / ".content-studio/preflight"
    path = pf / "plan.json"
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Missing or changed repair plan")
    guard = runpy.run_path(str(Path(__file__).with_name("render_guard.py")))
    plan = guard["read"](path)
    # A legacy hold always wins, including plans without preview fields.
    if (pf / "render-hold.json").exists():
        raise ValueError("Render blocked: active hold forbids new repair jobs")
    if route in ("proof", "master"):
        settings = plan.get("authored_review", {}).get(route, {})
    else:
        step_id = name.removesuffix("-identity") if route == "identity" else name
        settings = next((s.get(route, {}) for s in plan["steps"] if s["id"] == step_id), {})
    repairs = settings.get("repairs", [])
    if not (1 <= index <= len(repairs) <= 2 and engine().incremental.digest(repairs[index-1]) == engine().incremental.digest(item)):
        raise ValueError("Repair command or target differs from approved plan")
    window = repair_window(plan, item)
    if window:
        guard["dispatch"](root, "preview", *window)
    else:
        api = runpy.run_path(str(Path(__file__).with_name("preflight.py")))
        api["approved"](root)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Repair plan changed during dispatch")


def attempt_step(root, config, name, baseline, write, plan_hash):
    """Run only an explicitly approved alternate graph, never mutate the baseline."""
    module = engine().incremental
    directory = local(root, ".content-studio/preflight/reviews/" + plan_hash)
    directory.mkdir(exist_ok=True, parents=True)
    for index, item in enumerate(config["repairs"], 1):
        target = item["target"]
        if baseline["results"].get(target, {}).get("status") != "failing":
            continue
        route = "identity" if "cast" in config else "evaluation"
        # Never claim, spend a retry on or resume detail work on a rejected design.
        if route == "identity":
            if (root / ".content-studio/preflight/render-hold.json").exists():
                raise ValueError("Render blocked: active hold forbids new repair jobs")
            order = baseline.get("refinement")
            if not isinstance(order, dict) or not isinstance(order.get("held"), dict):
                raise ValueError("Recheck identity before scheduling a repair")
            if target in order["held"]:
                continue
        authorize_repair(root, plan_hash, name, index, item, route)
        journal = local(directory, f"{name}-evidence-{index}.json")
        if journal.exists():
            record = module.parse(journal.read_text("utf-8-sig"))
            if record["action"] == "review_candidate":
                current = evaluate_repair(root, config, item, baseline, module)
                if (record.get("baseline") != module.digest(baseline)
                        or record.get("candidate") != module.digest(current)
                        or module.compare(baseline, current, target)["action"] != "review_candidate"):
                    raise ValueError("REVIEW: stale candidate. Baseline retained.")
                raise ValueError("Candidate awaits human approval")
            continue
        candidate = None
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
            candidate = evaluate_repair(root, config, item, baseline, module)
            write(journal.with_suffix(".report.json"), candidate)
            decision = module.compare(baseline, candidate, target)
        except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
            decision = {"action": "retain_baseline", "reason": str(error)}
        write(journal, dict(decision, change=item["change"], baseline=module.digest(baseline),
                            candidate=module.digest(candidate) if candidate else None,
                            target=target, finding=baseline["results"][target].get("observation"),
                            evidence=str(journal.with_suffix(".report.json").relative_to(root))))
        if decision["action"] == "review_candidate":
            raise ValueError("Candidate awaits human approval")
    raise ValueError("REVIEW: no further approved repairs. Baseline retained.")


def bind_models(root, settings, evidence, module):
    """Replay isolated evidence. Pose ledgers cannot silently replace the model."""
    if "model_evidence" not in settings:
        return evidence
    payload = module.parse(local(root, settings["model_evidence"]).read_bytes())["instances"]
    expected = {r["id"] for r in settings["cast"]["instances"] if r["stage"] == "asset"}
    supplied = evidence.setdefault("instances", {})
    if not expected or set(payload) != expected or any(
            key in supplied and supplied[key] != row for key, row in payload.items()):
        raise ValueError("Missing or substituted approved model evidence")
    return dict(evidence, instances={**payload, **supplied})


def character_step(root, step, write, prior=None, plan_hash=None):
    """Direct still-image jobs and isolated asset approvals use the same gate."""
    settings = step["identity"]
    stage = settings["stage"]
    if stage == "asset":
        validate_components(step, settings["cast"])
    module = engine().identity
    file = local(root, settings["evidence"])
    observations = module.inc.parse(file.read_bytes()) if file.is_file() else {}
    observations = bind_models(root, settings, observations, module.inc)
    output = identity_outputs(root, settings)
    previous = module.inc.parse(local(root, settings["previous"]).read_bytes()) if settings.get("previous") else {}
    result = module.check(root, settings["cast"], observations, stage, output, previous)
    if plan_hash and settings.get("adapter") and result["packets"]:
        # A successful foundation pass can unlock a second packet wave. Both
        # waves and any smaller retries share the original per-run call cap.
        remaining = settings["adapter"]["max_calls"]
        for _ in range(2):
            if not remaining or not result["packets"]:
                break
            before = result["refinement"]["held"]
            bounded = dict(settings, adapter=dict(settings["adapter"], max_calls=remaining))
            remaining -= collect_ratings(root, bounded, result["packets"], file, observations, write, cast=True)
            result = module.check(root, settings["cast"], observations, stage, output, previous)
            if not before.keys() - result["refinement"]["held"].keys():
                break
    out = local(root, ".content-studio/preflight/reviews") / (step["id"] + "-identity.json")
    write(local(root, str(out.relative_to(root))), result)
    if not result["ready"]:
        if settings.get("auto_repair") and plan_hash:
            attempt_step(root, settings, step["id"] + "-identity", result, write, plan_hash)
        raise ValueError(f"Identity evidence incomplete or below 4.5. Inspect {out}")
    receipt = module.inc.digest([output, result, module.inc.fingerprint(file)])
    if prior is not None and prior.get("identity") != receipt:
        raise ValueError("Stale character evidence")
    return receipt


# Earliest observable gates. New approvals freeze this order. Never migrate a
# signed checklist in place or demand final-render observations at blockout.
PHASES = {
    "S01I": ("Approve design references", "design", ""),
    "S02V": ("Lock the voice and cue clock", None, "performance"),
    "S02A": ("Verify likeness and editable components before rigging", "asset", "geometry materials"),
    "S02R": ("Prove deformation and expression", "rig", "rigging"),
    "S02B": ("Review blocking before animation", "blocking", "motion acting contact"),
    "S03P": ("Inspect animated shots before assembly", "shot",
             "lighting environment physics procedural vfx atmosphere camera anime render temporal"),
}
LATE = {"S01": "provenance", "S03": "timeline", "S04": "technical", "S05": "playback", "S07": "picture", "S08": "audio", "S10": "delivery"}
CONDITIONAL = set("materials rigging acting contact physics procedural vfx atmosphere anime".split())


def ordered_steps(steps):
    result = []
    for step in steps:
        result.append(step)
        ids = {"S01": ["S01I"], "S02": ["S02V", "S02A", "S02R", "S02B"], "S03": ["S03P"]}
        for key in ids.get(step["id"], []):
            title, stage, domains = PHASES[key]
            result.append(dict(id=key, title=title, required=True,
                               route="Submit matched evidence before continuing. " + domains,
                               estimated_time="Benchmark representative evidence during precheck",
                               output=f"reviews/{key}.json",
                               acceptance="Every applicable check at least 4.5/5. Missing evidence blocks."))
    return result


# Bind the editable assembly once per character revision. Poses and individual
# appearance checks remain in the existing identity and movement ledgers.
COMPONENTS = ("body", "face", "eyes", "mouth", "hands", "feet", "hair", "garment", "accessories")


def component_cells(cast):
    for name, actor in cast.get("characters", {}).items():
        assets = [r for r in cast["instances"] if r["character"] == name and r["stage"] == "asset"]
        sources = {path for r in assets for path in r.get("model_sources", {})}
        volume = any("3d" in r["representation"].lower() for r in assets) or any(
            Path(path).suffix.lower() in {".blend", ".glb", ".gltf", ".fbx", ".obj", ".usd"} for path in sources)
        # Drawings still need an assembly review. The construction requirements
        # below apply to editable models, including creatures and background cast.
        base = f"build/{name}/"
        if not volume and not sources and not cast.get("construction", {}).get(name):
            continue
        yield base+"assembly", name, sources
        if not volume and not cast.get("construction", {}).get(name):
            continue
        if not sources or any(not r.get("model_sources") for r in assets):
            raise ValueError(f"{name}: pin the editable model for each asset view")
        construction = cast.get("construction", {}).get(name, {})
        parts = construction.get("components", {})
        omissions = construction.get("omissions", {})
        if (not isinstance(parts, dict) or not parts or not isinstance(omissions, dict)
                or parts.keys() & omissions.keys() or not set(COMPONENTS) <= parts.keys() | omissions.keys()
                or not all(engine().TEXT(reason) for reason in omissions.values())):
            raise ValueError(f"{name}: inventory components or explain each omission")
        yield base+"topology", name, sources
        yield base+"materials", name, sources
        seen = set()
        for group, members in parts.items():
            if not isinstance(members, list) or not members or not engine().TEXT(group) or "/" in group:
                raise ValueError(f"{name}: empty component group")
            for part in members:
                if not engine().TEXT(part) or "/" in part or part in seen:
                    raise ValueError(f"{name}: duplicate or invalid component")
                seen.add(part)
                for check in ("integrity", "attachment", "editability", "clearance"):
                    yield base+group+"/"+part+"/"+check, name, sources


def validate_components(step, cast):
    graph = step.get("evaluation", {})
    for key, name, sources in component_cells(cast):
        row = graph.get("requirements", {}).get(key, {})
        paths = {graph["inputs"][i]["path"] for i in row.get("inputs", [])}
        if (row.get("subject") != name or row.get("scope") != "asset"
                or row.get("criterion") != key or row.get("applicable") is not True
                or row.get("family") != ("materials" if key.endswith("/materials") else "geometry")
                or not sources <= paths or not paths - sources):
            raise ValueError(f"{key}: bind independent asset evidence and the model sources")


def required_cells(inv):
    """Map every planned observation to the first usable evidence, never a family sample."""
    ar = engine()
    result = {}
    for key, _, _ in component_cells(inv.get("cast") or {}):
        result.setdefault("S02A", {})[key] = "materials" if key.endswith("/materials") else "geometry"
    matrix = ar.coverage(dict(inv, evaluation_version=2))
    for key in matrix["properties"]["requirements"]:
        family = key.split("/")[2].split(".")[0]
        result.setdefault("S02R" if family == "rigging" else "S02A", {})[key] = family
    for key in matrix["axes"]:
        _, _, axis, state = key.split("/")
        family, name = axis.split(".", 1)
        if family == "playback" or axis == "render.encoding":
            continue  # first viewing and encoded output genuinely need a cut
        if family == "story":
            if name in ("screenplay", "dialogue", "pacing", "narrative_continuity", "emotional_impact"):
                continue  # independently gated in the illustrated reading
            phase = "S02V" if name == "voice_acting" else "S03P"
        elif family in ("geometry", "materials"):
            phase = "S02A" if state in ("whole", "asset") else "S02B"
        elif family == "rigging":
            phase = "S02R"
        elif family in ("motion", "acting"):
            phase = "S03P" if name in ("lip_sync", "visemes", "microexpressions") else "S02B"
        else:
            phase = "S03P"
        result.setdefault(phase, {})[key] = family
    for key in ar.structure(inv, {}, 1)["missing"]:
        # State/view-specific observations cannot be inherited from a neutral model.
        result.setdefault("S02B", {})["structure/"+key] = "structure"
    return result


def design_plan(plan):
    """A short, separately approved intake can establish the first reference.
    It cannot dispatch animation, approve an asset or deliver a film.
    """
    cast = plan.get("designs", {})
    steps = plan["steps"]
    if (not cast or [step["id"] for step in steps] != ["I01", "I02"]
            or not all(step["required"] for step in steps)
            or steps[1].get("method_id") != "character-prompt"):
        raise ValueError("Design intake requires a named roster, source review and sheet approval")
    ar = engine()
    for name, design in cast.items():
        ar.identity.criteria(design, False)
        if (not all(ar.TEXT(design.get(k)) for k in ("role", "design", "version", "brief", "guide"))
                or any(not isinstance(design.get(field), list) or not design[field]
                       or not all(map(ar.TEXT, design[field])) or len(set(design[field])) != len(design[field])
                       for field in ("views", "expressions"))):
            raise ValueError(f"{name}: name guide, brief, role, version, views and expressions")
    return {"I01": dict(identity="guides"), "I02": dict(identity="sheets")}


def sheet_review(root, roster, write, step):
    """Always derive current work from the pinned roster, never from a saved verdict."""
    identity = engine().identity
    refs = identity.references(dict(characters=roster), root)
    if write:
        queue = identity.inspection_queue(roster, refs)
        folder = ".content-studio/preflight/reviews/"
        path = local(root, folder + step + "-drafts.json")
        drafts = identity.inc.parse(path.read_bytes()) if path.is_file() else {}
        report = dict(stage="design", identities=refs, inspection=queue,
                      resume=identity.resume_inspections(queue, drafts),
                      ready=all(row["approved"] for row in refs.values()))
        write(local(root, folder + step + "-design.json"), report)
    return refs


def design_evidence(root, plan, phase, write=None):
    ar = engine()
    identity = ar.identity
    if phase == "guides":
        data = {}
        for name, design in plan["designs"].items():
            for key in ("guide", "brief"):
                path = local(root, design[key])
                digest = identity.inc.fingerprint(path)
                if digest != design.get(key+"_sha256"):
                    raise ValueError(f"{name}: {key} changed. Review the new plan")
                data[name+"/"+key] = digest
        return identity.inc.digest(data)
    # Allow new evidence paths, never a silently substituted identity or a
    # discarded angle. Require separately recorded human decisions per design.
    roster = identity.inc.parse(local(root, plan["reference_record"]).read_bytes())
    if set(roster) != set(plan["designs"]):
        raise ValueError("Incomplete reference roster")
    for name, row in roster.items():
        intent = plan["designs"][name]
        if any(row.get("design_sources", {}).get(path) != digest
               for path, digest in intent.get("design_sources", {}).items()):
            raise ValueError(f"{name}: changed design source")
        # Never drop a commissioned screen while swapping the review roster.
        if "design_screen" in intent and intent["design_screen"] != row.get("design_screen"):
            raise ValueError(f"{name}: changed design screen")
        if "framing" in intent and row.get("framing") != intent["framing"]:
            raise ValueError(f"{name}: changed reference framing")
        # A submitted sheet cannot drop its original guide, change an insert
        # into another occurrence, or silently change a planned exclusion.
        for field in ("kind", "design", "role", "version", "views", "expressions",
                      "guide", "guide_sha256", "brief", "brief_sha256", "insert_shot",
                      "insert_frames", "silhouette_only", "locomotion", "features", "omissions"):
            if (field in intent or field in ("insert_shot", "insert_frames", "silhouette_only")) and (
                    row.get(field) != intent.get(field)):
                raise ValueError(f"{name}: changed reference scope")
    refs = sheet_review(root, roster, write, "I02")
    for result in refs.values():
        if not result["approved"]:
            raise ValueError(result["reason"])
    return identity.inc.digest(roster)


def phase_plan(plan):
    """Require all applicable families, with reasoned omissions fixed before production."""
    if plan.get("kind") == "design":
        return design_plan(plan)
    if not applies(plan):
        return {}
    if not plan.get("authored_review"):
        raise ValueError("Missing authored_review")
    cfg = plan["authored_review"]
    inv = cfg["inventory"]
    expected = required_cells(inv)
    invariants = engine().property_graph(dict(inv, evaluation_version=2))["requirements"]
    if not plan.get("render_policy", {}).get("sources"):
        raise ValueError("Declare reviewed render sources and diagnostic windows")
    import runpy
    runpy.run_path(str(Path(__file__).with_name("render_guard.py")))["windows"](plan["render_policy"])
    cast = inv.get("cast")
    if cast:
        if ("visibility" in cast and cast["visibility"]["frames"] != plan["render_policy"]["frames"]):
            raise ValueError("Visibility scan must match the render frame count")
        engine().identity.inventory(cast, [p["id"] for p in inv["detailed_reviews"] if
                                    p["structure"] in ("face", "body") or p.get("character")])
    elif not engine().TEXT(inv.get("no_characters_reason")) or any(
            p["structure"] in ("face", "body") or p.get("character") for p in inv["detailed_reviews"]):
        raise ValueError("Supply the cast or the reason this production has no characters")
    # Map custom IDs explicitly. Do not let a project move the first likeness
    # check behind animation or substitute a final approval for a rig test.
    mapping = plan.get("phase_steps", {})
    ids = [s["id"] for s in plan["steps"] if s.get("required")]
    order = "S01 S01I S02 S02V S02A S02R S02B S03 S03P S04 S05 S06 S07 S08 S09 S10".split()
    names = [mapping.get(k, k) for k in order]
    if not set(names) <= set(ids) or len(set(names)) != len(order) or sorted(names, key=ids.index) != names:
        raise ValueError("Missing or reordered early review gates")
    if (plan["storyboard_review"]["step"] != names[2] or cfg["proof"]["step"] != mapping.get("S06", "S06")
            or cfg["master"]["step"] != mapping.get("S09", "S09")):
        raise ValueError("Review steps do not match the approved production order")
    results = {}
    steps = {step["id"]: step for step in plan["steps"]}
    for key in order:
        name = mapping.get(key, key)
        step = steps[name]
        _, stage, domains = PHASES.get(key, ("", None, LATE.get(key, "")))
        if not cast or (stage == "rig" and engine().TEXT(inv.get("no_rig_reason"))):
            stage = None
        families = set(domains.split())
        if inv["audio"] not in ("dialogue", "narration"):
            families.discard("performance")
        if inv["audio"] == "silent":
            families.discard("audio")
        omitted = step.get("family_omissions", {})
        if (not set(omitted) <= CONDITIONAL & families or not all(map(engine().TEXT, omitted.values()))
                or ("rigging" in omitted and stage == "rig") or ("anime" in omitted and inv["style"] == "anime")):
            raise ValueError(f"{name}: invalid family exclusion")
        rows = step.get("evaluation", {}).get("requirements", {})
        for cell, family in expected.get(key, {}).items():
            row = rows.get(cell, {})
            if cell in invariants:
                if not all(row.get(k) == value for k, value in invariants[cell].items()):
                    raise ValueError(f"{name}: source evidence must match the pinned property {cell}")
            elif row.get("criterion") != cell:
                raise ValueError(f"{name}: missing independent observation {cell}")
            if row.get("family") != family or row.get("applicable") is not True or family in omitted:
                raise ValueError(f"{name}: missing independent observation {cell}")
        for family in families - set(omitted):
            checks = [r for r in rows.values() if r.get("family") == family and r.get("applicable") is not False]
            if not checks:
                raise ValueError(f"{name}: plan independent {family} evidence before approval")
            if family in ("technical", "playback", "delivery"):
                # The exact output exists only at and after its render stage.
                media_stage = "master" if family == "delivery" else "proof"
                graph = step["evaluation"]
                output = graph.get("output")
                if (graph["inputs"].get(output, {}).get("path") != cfg[media_stage]["render"]
                        or any(output not in c["inputs"] for c in checks)):
                    raise ValueError(f"{name}: bind {family} to the exact {media_stage} bytes")
            if family in ("playback", "performance") and not any(c.get("human") is True for c in checks):
                raise ValueError(f"{name}: include a human listening or viewing decision")
        results[name] = dict(identity=stage, families=sorted(families-set(omitted)), excluded=omitted)
    return results


def stage_identity(root, plan, step, item, write, submit=False, plan_hash=None):
    phase = item.get("gates", {}).get("identity")
    if not phase:
        return
    if plan.get("kind") == "design":
        stamp = design_evidence(root, plan, phase, write if submit else None)
        if submit:
            item["identity"] = stamp
        elif item.get("identity") != stamp:
            raise ValueError("Stale design evidence")
        return
    module = engine().identity
    spec = plan["authored_review"]["inventory"]["cast"]
    if phase == "design":
        # Check only reference sheets at intake. No future assets are required.
        data = sheet_review(root, spec["characters"], write if submit else None, item["id"])
        stamp = module.inc.digest(data)
        if not all(d["approved"] for d in data.values()):
            raise ValueError("Approve the named identity sheets before building assets")
    else:
        config = dict(step.get("identity", {}), stage=phase, cast=spec)
        if phase in ("rig", "blocking", "shot"):
            asset_id = plan.get("phase_steps", {}).get("S02A", "S02A")
            asset = next(row for row in plan["steps"] if row["id"] == asset_id)
            config["model_evidence"] = asset["identity"]["evidence"]
        stamp = character_step(root, dict(step, identity=config), write, plan_hash=plan_hash)
        # Standalone shape candidates have no rig authority. Reconstruct the
        # model debt on every asset submission and predecessor replay.
        if phase == "asset":
            studies = step.get("shape_reviews", {})
            for name,actor in spec["characters"].items():
                # Direct imports retain the managed path. Require explicit
                # lineage for any edited copy promoted from such a study.
                from_cloud = any(
                    "cloud-render" in Path(path).parts
                    for row in spec["instances"] if row["character"]==name
                    for path in row.get("model_sources",{}))
                if (from_cloud or actor.get("shape_study")) and name not in studies:
                    raise ValueError("Missing model correction evidence for "+name)
            if studies:
                import runpy
                path = Path(__file__).resolve().parents[2]/"content-studio-video/animation/cloud-render/scripts/model_review.py"
                verify = runpy.run_path(str(path))["require_model"]
                results = {}
                for name,cfg in studies.items():
                    if cfg["character"] != name:
                        raise ValueError("Character model swapped")
                    results[name] = verify(root,cfg,spec,module)
                stamp = module.inc.digest([stamp,results])
    if submit:
        item["identity"] = stamp
    elif item.get("identity") != stamp:
        raise ValueError(f"{item['id']}: identity inputs changed, submit fresh evidence")


def validate_order(plan, checklist):
    expected = phase_plan(plan)
    for item in checklist["items"]:
        if item.get("gates") != expected.get(item["id"]):
            raise ValueError("Missing or altered checklist gates")


def prerequisites(root, plan, checklist, write, target=None):
    """Replay scored predecessors before either direct submission or a resumed command."""
    if applies(plan) and checklist.get("gate_version") != 1:
        raise ValueError("Reconcile legacy review gates before production")
    if checklist.get("gate_version") == 1:
        validate_order(plan, checklist)
    for step, item in zip(plan["steps"], checklist["items"], strict=True):
        if step["id"] == target:
            return
        if "gates" in item and step["required"] and (item["status"] != "done" or not item["evidence"]):
            raise ValueError(f"Complete {step['id']} before continuing")
        if item["status"] != "done":
            continue
        if item.get("gates", {}).get("identity"):
            stage_identity(root, plan, step, item, write)
        elif "identity" in step:
            character_step(root, step, write, item)
        if "evaluation" in step:
            step_review(root, step, write, item)


def validate_steps(root, plan):
    phases = phase_plan(plan)
    # Fail before approval instead of discovering an unscoped command on a defect.
    sections = [plan.get("authored_review", {}).get(k, {}) for k in ("proof", "master")]
    sections.extend(step.get(k, {}) for step in plan["steps"] for k in ("evaluation", "identity"))
    bounded = False
    for section in sections:
        for item in section.get("repairs", []):
            if repair_window(plan, item):
                bounded = True
    if bounded:
        import runpy
        runpy.run_path(str(Path(__file__).with_name("render_guard.py")))["windows"](plan["render_policy"])
    if plan.get("kind") == "design":
        local(root, plan["reference_record"])
        design_evidence(root, plan, "guides")
        return
    for step in plan["steps"]:
        if (step.get("method_id") == "character-prompt" or step.get("characters")) and "identity" not in step:
            raise ValueError("Character assets and images require an identity review")
        phase = phases.get(step["id"], {}).get("identity")
        if phase and phase != "design" and "identity" not in step:
            raise ValueError(f"{step['id']}: declare identity evidence and output paths")
        if "identity" in step:
            settings = step["identity"]
            if phase:
                settings = dict(settings, stage=phase, cast=plan["authored_review"]["inventory"]["cast"])
            if settings["stage"] not in ("asset", "image", "rig", "blocking", "shot") or not step.get("required"):
                raise ValueError("Require a character review step")
            engine().identity.inventory(settings["cast"])
            if settings["stage"] == "asset":
                validate_components(step, settings["cast"])
            elif not phase and settings["stage"] in ("rig", "blocking", "shot") and any(component_cells(settings["cast"])):
                # A standalone downstream command must have a replayable predecessor.
                earlier = plan["steps"][:plan["steps"].index(step)]
                if not any(s.get("required") and s.get("identity", {}).get("stage") == "asset"
                           and s["identity"]["cast"] == settings["cast"]
                           and s["identity"]["evidence"] == settings.get("model_evidence") for s in earlier):
                    raise ValueError("Require the matching asset gate before direct character work")
            validate_adapter(settings)
            repairs = settings.get("repairs", [])
            if (type(settings.get("auto_repair", False)) is not bool or len(repairs) > 2
                    or (settings.get("auto_repair") and not repairs)):
                raise ValueError("Use at most two approved identity repairs")
            for row in repairs:
                if not (set(row["paths"]) == {"output"} and engine().TEXT(row["target"])
                        and type(row["timeout"]) is int and 0 < row["timeout"] <= 3600
                        and isinstance(row["command"], list) and row["command"]
                        and all(map(engine().TEXT, row["command"])) and engine().TEXT(row["change"])):
                    raise ValueError("Invalid identity repair")
                local(root, row["observations"])
                local(root, row["paths"]["output"])
            local(root, settings["evidence"])
            identity_outputs(root, settings, verify=False)
        if "evaluation" not in step:
            continue
        spec = step["evaluation"]
        if not step.get("required") or type(spec.get("auto_repair", False)) is not bool:
            raise ValueError("Evaluation requires a mandatory step and boolean auto_repair")
        local(root, spec["observations"])
        if spec.get("previous"):
            local(root, spec["previous"])
        validate_adapter(spec)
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
        authorize_repair(root, digest, stage, index, candidate, stage)
        # An exclusive claim survives crashes, reruns and concurrent invocations.
        journal = directory / f"{stage}-{index}.json"
        if journal.exists():
            record = engine().incremental.parse(journal.read_bytes())
            if record["action"] == "review_candidate":
                # A cached verdict cannot vouch for a replaced render, ledger or baseline.
                current = run_review(root, config, stage, candidate, write, f"-candidate-{index}")
                if (record.get("baseline") != baseline["render_sha256"]
                        or record.get("baseline_ledger") != baseline["ledger_sha256"]
                        or record.get("candidate") != current["render_sha256"]
                        or record.get("candidate_ledger") != current["ledger_sha256"]
                        or engine().compare(baseline, current, target)["action"] != "review_candidate"):
                    raise ValueError("REVIEW: stale repair evidence. Baseline retained.")
                return "Candidate already waiting for human review"
            continue
        if any(local(root, candidate[k]).exists() for k in ("render", "ledger")):
            raise ValueError("Repair requires fresh candidate paths")
        with journal.open("x", encoding="utf-8") as out:
            json.dump({"action": "attempt_claimed"}, out)
        new = {}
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
        write(journal, dict(outcome, change=candidate["change"], baseline=baseline["render_sha256"],
                            baseline_ledger=baseline["ledger_sha256"], candidate=new.get("render_sha256"),
                            candidate_ledger=new.get("ledger_sha256")))
        if outcome["action"] == "review_candidate":
            return "Candidate ready for human review. New approval required to change the pinned render."
    raise ValueError("REVIEW: no further approved repairs. Baseline retained.")
