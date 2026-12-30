"""Replay the applicable rubrics from primary evidence at each authored-video gate."""
from pathlib import Path
import hashlib
import json

import grouped
import identity
import incremental
import scan_temporal
import score_artifacts
import score_objects
import score_teaching

MINIMUM = score_objects.PRODUCTION_MINIMUM
# These are perceptual features, not counts of mesh objects or brush strokes.
FACE = "silhouette nose nose-bridge nose-tip nostrils mouth jaw left-eye right-eye left-brow right-brow".split()
HAND = ["palm", "wrist", "thumb", "thumb-base", "thumb-mcp", "thumb-ip", "thumb-tip"] + [
    f"{digit}-{joint}" for digit in ("index", "middle", "ring", "little")
    for joint in ("base", "mcp", "pip", "dip", "tip")]
BODY = ["head", "neck", "torso", "pelvis"] + [
    f"{side}-{joint}" for side in ("left", "right")
    for joint in ("shoulder", "elbow", "wrist", "hip", "knee", "ankle", "foot")]
PROFILES = {"face": FACE, "hand": HAND, "body": BODY,
            "arm": ["shoulder", "elbow", "forearm", "wrist"],
            "speech": ["jaw", "lip-closure", "viseme", "sync", "expression"],
            "joint": ["parent-anchor", "child-anchor", "pivot", "limits", "deformation"],
            "object": ["silhouette", "attachment", "clearance", "contact"]}
TEXT = score_objects.has_text


def validate_inventory(inventory):
    """Freeze scope before seeing results. No silent fallback to a parent score."""
    if inventory.get("evaluation_version", 1) not in (1, 2):
        raise ValueError("Unsupported evaluation version")
    ids = inventory["ids"]
    specs = inventory["detailed_reviews"]
    if (not ids or len(set(ids)) != len(ids) or not all(map(TEXT, ids))
            or len(specs) != len(ids) or {row["id"] for row in specs} != set(ids)):
        raise ValueError("Declare a unique detailed review for each part or action")
    for flag in ("inventory_complete", "require_detailed_reviews", "temporal_review_required"):
        if inventory.get(flag) is not True:
            raise ValueError(f"Authored review requires {flag}")
    if inventory["audio"] not in ("silent", "effects", "narration", "dialogue"):
        raise ValueError("Declare the planned audio")
    if type(inventory["teaching"]) is not bool:
        raise ValueError("Declare teaching applicability")
    for row in specs:
        profile = row["structure"]
        if (profile not in PROFILES or any(not isinstance(row[k], list) or not row[k]
                or not all(map(TEXT, row[k])) or len(row[k]) != len(set(row[k])) for k in ("states", "views"))):
            raise ValueError(f"{row['id']}: declare structure, states and views")
        if type(row.get("static", False)) is not bool:
            raise ValueError("Static must be a boolean")
        if not row.get("static") and len(row["states"]) < 3:
            raise ValueError(f"{row['id']}: inspect onset, action and end state")
        if row["representation"] != "physical3d" and not {"camera", "detail"}.issubset(row["views"]):
            raise ValueError("Rendered camera and detail views are required")
        if row.get("quality_profile") == "person" and profile == "object":
            raise ValueError("A person needs an anatomy profile")
        if row.get("representation") not in ("2d", "2.5d", "physical3d"):
            raise ValueError("Declare the representation of each part")
        if row["representation"] == "physical3d" and (
                not score_objects.PHYSICAL_VIEWS.issubset(row["views"]) or len(set(row["states"])) < 5):
            raise ValueError("Physical parts need the complete six-view five-state grid")
    profiles = {r["structure"] for r in specs}
    if inventory["audio"] == "dialogue" and "speech" not in profiles:
        raise ValueError("Visible dialogue requires speech articulation checks")
    if "speech" in profiles and inventory["audio"] not in ("dialogue", "narration"):
        raise ValueError("Speech requires a voice track")
    # Every assembly link receives its own test even when both endpoints look good.
    parents = set()
    for assembly in inventory.get("assemblies", []):
        parent, parts = assembly["id"], assembly["parts"]
        if (parent in parents or parent not in ids or not isinstance(parts, list) or len(set(parts)) < 2
                or len(set(parts)) != len(parts) or parent in parts or not set(parts).issubset(ids)):
            raise ValueError("Invalid or incomplete assembly")
        parents.add(parent)


def structure(inventory, records, frames):
    """Report missing observations separately from observed failures on the exact shot."""
    children = {a["id"]: a["parts"] for a in inventory.get("assemblies", [])}
    missing, failed, seen, scores = [], [], set(), {}
    state_frames = {}
    for spec in inventory["detailed_reviews"]:
        name = spec["id"]
        checks = PROFILES[spec["structure"]] + ["link-" + child for child in children.get(name, [])]
        for state in spec["states"]:
            for view in spec["views"]:
                for check in checks:
                    key = "/".join([name, state, view, check])
                    if key in seen:
                        raise ValueError(f"Ambiguous inspection key {key}")
                    seen.add(key)
                    row = records.get(key, {})
                    frame, score = row.get("frame"), row.get("score")
                    if (type(frame) is not int or not 1 <= frame <= frames or row.get("evidence") != f"render#{frame}"
                            or not all(TEXT(row.get(k)) for k in ("evidence", "observation"))
                            or row.get("visibility") != "clear"):
                        missing.append(key)
                        continue
                    if type(score) in (int, float) and 1 <= score <= 5 and score * 2 % 1 == 0:
                        scores[key] = score
                    # A single still relabelled as several actions cannot establish motion.
                    prior = state_frames.setdefault((name, view, check, frame), state)
                    reasons = [] if prior == state else [f"same frame as state {prior}"]
                    if type(score) not in (float, int) or score not in (MINIMUM, 5):
                        reasons.append("axis below 4.5 or invalid")
                    if row.get("defect") is not False:
                        reasons.append("defect open or unverified")
                    if spec["structure"] in ("face", "hand", "arm", "body") and not check.startswith("link-"):
                        if type(row.get("count")) is not int or row.get("count") != 1:
                            reasons.append("expected one readable feature")
                    if check.startswith("link-") or spec["structure"] in ("hand", "body", "arm", "joint"):
                        if row.get("connected") is not True:
                            reasons.append("connection unverified or broken")
                    if check == "sync" and (type(row.get("offset_frames")) not in (int, float)
                                            or not abs(row["offset_frames"]) <= 2):
                        reasons.append("unverified or outside two frames")
                    if reasons:
                        failed.append({"key": key, "frame": frame, "issues": reasons,
                                       "observation": row["observation"], "correction": row.get("correction")})
    if set(records) - seen:
        raise ValueError("Unexpected structural observation outside the approved inventory")
    return {"scores": scores, "required": len(seen), "failed": failed, "missing": missing,
            "ready": not missing and not failed}


def evaluate(render, inventory, ledger, stage, *, temporal=None):
    """A summary JSON, a reviewer note or an old passing scan is never an input verdict."""
    validate_inventory(inventory)
    with Path(render).open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if ledger.get("render_sha256") != digest or ledger.get("stage") != stage:
        raise ValueError("Missing or stale review for this render and stage")
    scan = scan_temporal.scan(Path(render)) if temporal is None else temporal
    if scan["render_sha256"] != digest or scan["frames_decoded"] < 1:
        raise ValueError("Render changed or decoded no frames")
    report = {"stage": stage, "render_sha256": digest, "temporal": scan, "open": []}
    gaps = report["open"]
    report["structure"] = structure(inventory, ledger.get("structure", {}), scan["frames_decoded"])
    if not report["structure"]["ready"]:
        gaps.append("part or joint checks missing or failed")
    # Keep reporting independent failures even if a whole rubric was omitted.
    try:
        if not ledger.get("objects"):
            raise ValueError("missing detailed part, assembly and motion ledger")
        targets = physical(inventory)
        objects = score_objects.score_checkpoint(ledger, targets, stage, digest, temporal_audit=scan)
        report["objects"] = objects["checkpoint"]
        if not report["objects"]["ready"]:
            gaps.append("object scores or temporal review open")
    except (KeyError, TypeError, ValueError) as error:
        gaps.append(f"object rubric: {error}")
    required = {"video_quality"}
    if inventory["audio"] in ("narration", "dialogue"):
        required.add("narration")
    if inventory["audio"] == "effects":
        required.add("sfx")
    if any(r["representation"] == "physical3d" for r in inventory["detailed_reviews"]):
        required.update(score_artifacts.SCENE_3D_AXES)
    for item in ledger.get("artifacts", []):
        try:
            rated = score_artifacts.assess_item(item, short=True)
            required.discard(item["kind"])
            if (rated["status"] != "ready_for_review" or not rated.get("ratings")
                    or any(r["score"] < MINIMUM for r in rated["ratings"].values())):
                gaps.append(f"artifact {item['id']} below standard or incomplete")
        except (KeyError, TypeError, ValueError) as error:
            gaps.append(f"artifact rubric: {error}")
    gaps.extend(f"missing {kind} rubric" for kind in sorted(required))
    if inventory["teaching"]:
        if not ledger.get("beats"):
            gaps.append("missing teaching rubric")
        for beat in ledger.get("beats", []):
            checked = score_teaching.assess_beat(beat)
            if checked["editorial"] != "ready_for_review" or any(
                    rating["score"] < MINIMUM for rating in checked["axes"].values()):
                gaps.append(f"teaching beat {beat['id']} open")
    # Only the exact media can establish whether an active voice track is possible.
    if inventory["audio"] != "silent" and not scan["audio_present"]:
        gaps.append("missing planned audio stream")
    if inventory["audio"] == "silent" and scan["audio_present"]:
        gaps.append("audio present in a silent plan, resolve audio scope")
    if stage == "proof":
        # The legacy object scorer checks temporal candidates on the master only.
        observations = {row["frame"]: row for row in ledger.get("temporal_reviews", [])}
        for event in scan["candidates"]:
            row = observations.get(event["frame"], {})
            if row.get("status") not in ("intentional", "false_positive") or not all(
                    TEXT(row.get(k)) for k in ("evidence", "observation")):
                gaps.append(f"unreviewed temporal candidate {event['frame']}")
    if ledger.get("native_playback_reviewed") is not True or not TEXT(ledger.get("playback_observation")):
        gaps.append("missing native-speed playback review")
    # Include detailed subaxes, orbit cells, artifact and teaching scores in regression detection.
    other = {}
    def collect(value, key):
        if isinstance(value, dict):
            for k, v in value.items():
                collect(v, key + "/" + k)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                collect(v, key + "/" + str(v.get("id", i) if isinstance(v, dict) else i))
        elif type(value) in (float, int) and 1 <= value <= 5:
            # Do not interpret frame numbers, times or other measurement metadata as grades.
            if (key.endswith("/score") or "/scores/" in key
                    or key.split("/")[2] in ("appearance", "motion", "detail")):
                other[key] = value
    for row in ledger.get("objects", []):
        collect(row.get("candidate"), "object/" + row["id"])
    for group, field in (("artifacts", "ratings"), ("beats", "axes")):
        ids = [row["id"] for row in ledger.get(group, [])]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate rubric item")
        for row in ledger.get(group, []):
            collect(row.get(field), group + "/" + row["id"])
    # Compare every named appearance to its own approved reference. A perfect
    # accessory, artifact or animation score cannot substitute for likeness.
    if inventory.get("evaluation_version") == 2:
        spec = inventory.get("cast")
        parts = [p["id"] for p in inventory["detailed_reviews"]
                 if p["structure"] in ("face", "body") or p.get("character")
                 or p.get("quality_profile") in ("person", "animal", "creature")]
        if spec:
            identity.inventory(spec, parts)
            cast = identity.check(Path(render).resolve().parent, spec, ledger.get("identity", {}), stage, digest)
            report["identity"] = cast
            if not cast["ready"]:
                gaps.append("character identity incomplete or below standard")
            for key, result in cast["results"].items():
                if "observation" in result:
                    other["identity/" + key] = result["observation"]["score"]
        elif parts or not TEXT(inventory.get("no_characters_reason")):
            gaps.append("missing character inventory or reason for character-free work")
    report["other_scores"] = other
    evaluate_axes(report, inventory, ledger)
    props = report["coverage"].pop("properties")
    if props["requirements"]:
        previous = {}
        if stage == "master" and inventory.get("property_proof"):
            folder = Path(render).resolve().parent
            prior = (folder / inventory["property_proof"]).resolve()
            if not prior.is_relative_to(folder):
                raise ValueError("Proof must be local")
            previous = json.loads(prior.read_text("utf8")).get("properties", {})
        report["properties"] = incremental.evaluate(Path(render).resolve().parent, props,
                                                      ledger.get("properties", {}), previous)
        if not report["properties"]["ready"]:
            gaps.append("source properties open")
        for key, result in report["properties"]["results"].items():
            if "observation" in result:
                other[key] = result["observation"]["score"]
    elif ledger.get("properties"):
        raise ValueError("Unexpected property observations")
    ratings = [*other.values(), *report["rubric"]["scores"].values(), *report["structure"]["scores"].values()]
    report["weakest_observed"] = min(ratings, default=None)
    if ratings and report["weakest_observed"] < MINIMUM:
        gaps.append("lowest individual score below 4.5")
    report["failed_keys"] = (list(report["rubric"]["failed"]) +
                             [r["key"] for r in report["structure"]["failed"]] +
                             [k for k, score in other.items() if score < MINIMUM])
    for key, row in report.get("properties", {}).get("results", {}).items():
        if row["status"] == "failing" and key not in report["failed_keys"]:
            report["failed_keys"].append(key)
    for key, item in report.get("identity", {}).get("results", {}).items():
        if item["status"] == "failing" and "identity/" + key not in report["failed_keys"]:
            report["failed_keys"].append("identity/" + key)
    report["ready"] = not gaps
    return report


AXES = json.loads((Path(__file__).resolve().parents[1] / "references/authored-axes.json").read_text())


def property_graph(inventory):
    """Bind only inspectable source properties to immutable input revisions."""
    graph = dict(inputs=inventory.get("property_inputs", {}), requirements={},
                 rubric="authored-source-2", evaluator=inventory.get("property_evaluator"))
    if inventory.get("evaluation_version") != 2:
        return graph
    for part in inventory["detailed_reviews"]:
        for criterion, deps in part.get("invariants", {}).items():
            if (criterion not in incremental.INVARIANT or not isinstance(deps, list) or not deps
                    or not set(deps).issubset(graph["inputs"]) or part["structure"] == "speech"
                    or not TEXT(graph["evaluator"])):
                raise ValueError("Declare the evaluator and inputs of a source-only property")
            prefix = f"part/{part['id']}/{criterion}"
            if prefix in inventory["omissions"]:
                raise ValueError(f"{prefix}: an invariant may not be omitted")
            for state in part["states"]:
                graph["requirements"][prefix + "/" + state] = dict(
                    scope="rig" if criterion.startswith("rigging.") else "asset",
                    subject=part["id"], role=part["structure"], representation=part["representation"],
                    style=inventory["style"], state=state, criterion=criterion, inputs=deps, applicable=True)
    return graph


def coverage(inventory):
    """Map every legacy state to a current requirement or an explicit reason."""
    exclusions = {}
    legacy = checklist(inventory, exclusions)
    props = property_graph(inventory)
    sources = props["requirements"]
    if not set(sources).issubset(legacy):
        raise ValueError("Only applicable source properties may be grouped")
    axes = [k for k in legacy if k not in sources]
    unique = len(axes) + len({k.rsplit("/", 1)[0] for k in sources})
    return {"axes": axes, "properties": props, "excluded": exclusions, "unique_required": unique,
            "policy": inventory.get("evaluation_version", 1)}


def physical(inventory):
    # A speech row is already evaluated as jaw/closure/viseme/sync/expression
    # for every camera and state. Retain assembly link checks in structure().
    if inventory.get("evaluation_version", 1) == 1:
        return inventory
    parts = [p for p in inventory["detailed_reviews"] if p["structure"] != "speech"]
    ids = {p["id"] for p in parts}
    assemblies = []
    for a in inventory.get("assemblies", []):
        children = [name for name in a["parts"] if name in ids]
        if a["id"] in ids and len(children) > 1:
            assemblies.append(dict(a, parts=children))
    return dict(inventory, ids=[p["id"] for p in parts], detailed_reviews=parts, assemblies=assemblies)


def checklist(inventory, excluded=None):
    """Expand all applicable axes before scoring, with exclusions fixed at plan approval."""
    validate_inventory(inventory)
    parts = {row["id"]: row for row in inventory["detailed_reviews"]}
    children = {item["id"]: item["parts"] for item in inventory.get("assemblies", [])}

    def descend(name, stack):
        if name in stack:
            raise ValueError(f"Cyclic assembly at {name}")
        for child in children.get(name, []):
            descend(child, stack | {name})

    for name in children:
        descend(name, set())
    # A visible limb, hand or face cannot self-certify in isolation from its assembly.
    linked = {member for members in children.values() for member in members}
    for name, part in parts.items():
        if len(parts) > 1 and part["structure"] in ("face", "arm", "hand", "joint") and name not in linked:
            raise ValueError(f"{name}: missing connection to the parent assembly")
    scope = {"film": ["film"], "scene": inventory["scenes"], "shot": inventory["shots"],
             "part": list(parts)}
    for names in scope.values():
        if not isinstance(names, list) or not names or len(set(names)) != len(names) or not all(map(TEXT, names)):
            raise ValueError("Supply unique scene, shot and part IDs")
    exclusions = inventory["omissions"]
    if inventory.get("evaluation_version") == 2 and "speech" in {r["structure"] for r in parts.values()}:
        if not any(r["structure"] == "face" for r in parts.values()):
            raise ValueError("Speech needs an independently inventoried face")
    eligible, required = set(), []
    for category, rules in AXES.items():
        for name in scope[rules["scope"]]:
            spec = parts.get(name, {}) if rules["scope"] == "part" else {}
            profile = spec.get("structure")
            states = spec.get("states", ["whole"])
            for axis in rules["mandatory"] + rules.get("scene_dependent", rules.get("style_dependent", [])):
                key = f"{rules['scope']}/{name}/{category}.{axis}"
                mandatory = axis in rules["mandatory"]
                if category == "motion" and spec.get("static") is True:
                    mandatory = False
                if category == "anime" and inventory["style"] != "anime":
                    mandatory = False
                if profile in ("face", "body", "arm", "hand") and axis == "anatomy":
                    mandatory = True
                if profile == "joint" and axis in ("joints", "joint_limits"):
                    mandatory = True
                if profile == "speech" and axis in ("lip_sync", "visemes"):
                    mandatory = True
                if category == "story" and inventory["audio"] in ("dialogue", "narration"):
                    mandatory |= axis in ("voice_acting", "synchronization", "mixing")
                if not mandatory:
                    eligible.add(key)
                reason = incremental.classify(spec, category, axis) if inventory.get("evaluation_version") == 2 else None
                if inventory.get("evaluation_version") == 2 and inventory["audio"] == "silent" and (
                        category == "story" and axis in ("voice_acting", "foley", "ambience", "sfx", "score", "mixing", "synchronization")):
                    reason = "Planned silence. Stream presence is independently verified on the render."
                if reason and key not in exclusions:
                    if excluded is not None:
                        excluded[key] = {"states": states, "reason": reason, "source": "role"}
                    continue
                if key in exclusions:
                    if mandatory or not TEXT(exclusions[key]):
                        raise ValueError(f"{key}: required or missing omission reason")
                    if excluded is not None:
                        excluded[key] = {"states": states, "reason": exclusions[key], "source": "plan"}
                    continue
                required.extend(f"{key}/{state}" for state in states)
    # A page can suggest delivery but cannot prove what a newcomer heard.
    voiced = inventory["audio"] in ("dialogue", "narration")
    speech = inventory.get("spoken_scenes", inventory["scenes"] if voiced else [])
    if (not isinstance(speech, list) or bool(speech) != voiced or len(set(speech)) != len(speech)
            or not set(speech).issubset(inventory["scenes"])):
        raise ValueError("Declare spoken_scenes from the reviewed board")
    for scene in inventory["scenes"]:
        tests = ["first_viewer_retell", "emotional_continuity", "attention", "visual_readability"]
        if inventory["audio"] != "silent":
            tests.append("sound_effectiveness")
        if scene in speech:
            tests.extend(["intelligibility", "pronunciation", "pacing", "emphasis", "voice_sync"])
        required.extend(f"scene/{scene}/playback.{test}/whole" for test in tests)
    if set(exclusions) - eligible or not TEXT(inventory["style"]) or len(required) != len(set(required)):
        raise ValueError("Unknown omission, ambiguous ID or missing style")
    return required


def evaluate_axes(report, inventory, ledger):
    matrix = coverage(inventory)
    keys = matrix.pop("axes")
    report["coverage"] = matrix
    rows = ledger.get("axes", {})
    if set(rows) - set(keys):
        raise ValueError("Unexpected or excluded rubric rating")
    scores, missing, failed = {}, [], {}
    for key in keys:
        row = rows.get(key, {})
        score = row.get("score")
        frame = row.get("frame")
        if key.endswith("/playback.first_viewer_retell/whole") and (
                row.get("first_viewing") is not True or not TEXT(row.get("viewer"))
                or not TEXT(row.get("retell"))):
            missing.append(key)
            continue
        if (type(score) not in (int, float) or not 1 <= score <= 5 or score * 2 % 1
                or type(frame) is not int or row.get("evidence") != f"render#{frame}" or not 1 <= frame <= report["temporal"]["frames_decoded"]
                or not all(TEXT(row.get(k)) for k in ("evidence", "observation"))):
            missing.append(key)
            continue
        scores[key] = score
        if score < MINIMUM or row.get("defect") is not False:
            failed[key] = {"frame": frame, "observation": row["observation"],
                           "correction": row.get("correction") or "Request a specific repair before retry"}
    matrix.update(open=len(missing), failing=len(failed), evaluated=len(scores),
                  excluded_states=sum(len(row["states"]) for row in matrix["excluded"].values()))
    if failed or missing:
        report["open"].append(f"rubric axes: {len(failed)} failed, {len(missing)} missing")
    report["rubric"] = {"scores": scores, "minimum": min(scores.values(), default=None),
                        "missing": missing, "failed": failed, "omissions": inventory["omissions"]}


def compare(baseline, candidate, target):
    """Compare all recorded dimensions. A changed angle cannot erase an old defect."""
    def ratings(report):
        values = dict(report["rubric"]["scores"])
        values.update(report["structure"]["scores"])
        values.update(report["other_scores"])
        return values
    before, after = ratings(baseline), ratings(candidate)
    regressions = sorted(key for key, score in before.items() if key not in after or after[key] < score)
    improved = target in after and target in before and after[target] > before[target]
    keep = candidate["ready"] and improved and not regressions
    return {"action": "review_candidate" if keep else "retain_baseline", "regressions": regressions,
            "target_improved": improved, "target": target}
