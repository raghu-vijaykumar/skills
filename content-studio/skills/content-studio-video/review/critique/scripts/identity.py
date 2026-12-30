"""Character likeness. Measure each identity and appearance, including nonhuman cast."""
import argparse
import json
import math
from pathlib import Path

import grouped
import incremental as inc

BASE = "whole_likeness face_proportions eyes brows nose jaw_chin hair silhouette body_proportions color markings clothing accessories style expression".split()
ANIMAL = "whole_likeness face_proportions eyes muzzle jaw_chin fur ears silhouette body_proportions color coat_pattern markings accessories style expression tail gait".split()
OPTIONAL = {"clothing", "accessories", "hair", "brows", "markings", "fur", "horns", "tail", "coat_pattern", "ears"}
KINDS = {"human", "humanoid", "deity", "animal", "cattle", "creature"}


def criteria(character, moving):
    kind = character["kind"]
    if kind not in KINDS:
        raise ValueError("Declare the species or design type")
    names = list(ANIMAL if kind in ("animal", "cattle", "creature") else BASE)
    if kind == "cattle":
        names.extend(("horns", "snout"))
    if moving:
        names.append("temporal_identity")
    elif "gait" in names:
        names.remove("gait")
    names.extend(character.get("features", []))
    omissions = character.get("omissions", {})
    if (len(names) != len(set(names)) or not set(omissions) <= OPTIONAL.intersection(names)
            or not all(map(inc.text, omissions.values()))):
        raise ValueError("Only reasoned species or design exclusions are permitted")
    return [name for name in names if name not in omissions]


def sheet(character):
    # Scope approval to the design, views, expressions and tolerances. Approval
    # is an explicit human record, never inferred from a generated picture.
    return inc.digest({k: v for k, v in character.items() if k != "approval"})


def measure(method, ref, sample):
    """Comparable annotated points use [distance, normalizer] landmark pairs."""
    if method == "ratio":
        def ratio(points):
            a, b, c, d = points
            if any(len(p) != 2 for p in points) or math.dist(c, d) <= 0:
                raise ValueError("Invalid anchors")
            return math.dist(a, b) / math.dist(c, d)
        a, b = ratio(ref), ratio(sample)
        return a, b, abs(a-b)
    if method == "contour":
        if len(ref) != len(sample) or len(ref) < 4 or any(len(p) != 2 for p in ref+sample):
            raise ValueError("Use matching ordered normalized contour points")
        return ref, sample, max(math.dist(a, b) for a, b in zip(ref, sample))
    if method == "rgb":
        if len(ref) != 3 or len(sample) != 3 or any(not 0 <= v <= 255 for v in ref+sample):
            raise ValueError("Use matched patches in the same RGB space")
        return ref, sample, math.dist(ref, sample)
    raise ValueError("Unsupported measurement")


def grade(delta, tolerance):
    if (not math.isfinite(delta) or type(tolerance) not in (int, float)
            or not math.isfinite(tolerance) or tolerance <= 0 or delta < 0):
        raise ValueError("Require a finite error and a positive calibrated tolerance")
    # Half the permitted deviation earns full marks. The tolerance is the 4.5 boundary.
    return next((value for step, value in ((.5, 5), (1, 4.5), (1.5, 4), (2, 3), (3, 2))
                 if delta <= step * tolerance), 1)


def inventory(spec, required_parts=()):
    cast = spec["characters"]
    if not cast or spec.get("complete") is not True:
        raise ValueError("Inventory every identity including unnamed and background characters")
    seen, parts = set(), set()
    for name, char in cast.items():
        if not all(inc.text(char.get(k)) for k in ("version", "role", "design")):
            raise ValueError(f"{name}: name the role, version and design")
        if not char.get("views") or not char.get("expressions"):
            raise ValueError(f"{name}: require reference views and expressions")
        criteria(char, True)
        members = set(char.get("parts", []))
        if members & parts:
            raise ValueError("A part cannot belong to two identities")
        parts.update(members)
    if not set(required_parts) <= parts:
        raise ValueError("Missing cast association for inventoried characters")
    for row in spec["instances"]:
        if (not inc.text(row.get("id")) or "/" in row["id"] or row["id"] in seen
                or row["character"] not in cast):
            raise ValueError("Duplicate or unassigned identity instance")
        seen.add(row["id"])
        if not all(inc.text(row.get(k)) for k in ("id", "shot", "pose", "view", "expression",
                                                   "lighting", "location", "representation")):
            raise ValueError("Declare the shot, pose, matched conditions and location")
        # Only unfinished surface details can wait for a refined view. Never
        # defer the face, body geometry, silhouette or whole-design comparison.
        deferred = row.get("defer", {})
        if deferred and (row["stage"] != "asset" or not set(deferred) <=
                         {"color", "clothing", "accessories", "markings", "coat_pattern"}
                         or not all(map(inc.text, deferred.values()))):
            raise ValueError("Only reasoned blockout detail deferrals are permitted")
        if row["stage"] not in ("asset", "rig", "blocking", "shot", "image", "delivery"):
            raise ValueError("Unknown identity stage")
    if not seen:
        raise ValueError("Missing character instances")


def references(spec, root):
    root = Path(root).resolve()
    identities = {}

    def local(path):
        f = (root / path).resolve()
        if Path(path).is_absolute() or not f.is_relative_to(root):
            raise ValueError("Reference path escapes draft")
        return inc.fingerprint(f) if f.is_file() else None

    for name, char in spec["characters"].items():
        refs = char["references"]
        approval = char.get("approval", {})
        ok = (approval.get("decision") == "approved" and approval.get("sheet") == sheet(char)
              and inc.text(approval.get("reviewer")) and inc.text(approval.get("record"))
              and inc.text(approval.get("sha256")) and local(approval["record"]) == approval["sha256"])
        if not ok:
            ok = False
        for ref in refs.values():
            if not ref.get("sha256") or local(ref["path"]) != ref["sha256"]:
                ok = False
        if (not set(char["views"]) <= {x["view"] for x in refs.values()}
                or not set(char["expressions"]) <= {x["expression"] for x in refs.values()}):
            ok = False
        identities[name] = dict(approved=ok, sheet=sheet(char), omissions=char.get("omissions", {}))

    return identities


def check(root, spec, evidence, stage, output=None, previous=None):
    inventory(spec)
    root = Path(root).resolve()
    graph = dict(rubric="identity-v1", evaluator=spec["evaluator"], inputs={}, requirements={})
    issues, raw, observations, identities, covered = [], {}, {}, {}, set()
    levels = {"asset": ["asset"], "proof": ["asset", "shot"],
              "master": ["asset", "shot", "delivery"], "image": ["asset", "image"]}
    levels.update(rig=["rig"], blocking=["blocking"], shot=["shot"])
    stages = levels[stage]
    cache = {}

    def local(path):
        entry = (root / path).resolve()
        if Path(path).is_absolute() or not entry.is_relative_to(root):
            raise ValueError("Use local identity evidence")
        if entry not in cache:
            cache[entry] = inc.fingerprint(entry) if entry.is_file() else None
        return cache[entry]

    def issue(key, why):
        issues.append(dict(key=key, reason=why))

    identities = references(spec, root)
    for key, value in identities.items():
        if not value["approved"]:
            issue(key, "Required sheet, reference view or explicit approval missing or stale")

    candidates = evidence.get("instances", {})
    expected = {row["id"] for row in spec["instances"] if row["stage"] in stages}
    if set(candidates)-expected:
        raise ValueError("Unexpected identity evidence")
    for row in spec["instances"]:
        if row["stage"] not in stages:
            continue
        name, ident = row["character"], row["id"]
        char = spec["characters"][name]
        covered.add((name, row["stage"]))
        cand = candidates.get(ident, {})
        ref = char["references"].get(row.get("reference"))
        match = ref and all(ref.get(k) == row[k] for k in ("view", "expression", "lighting"))
        path = cand.get("path")
        actual = local(path) if path else None
        valid = (identities[name]["approved"] and match and actual and actual == cand.get("sha256")
                 and cand.get("character") == name and cand.get("sheet") == sheet(char))
        if row["stage"] == stages[-1]:
            valid = valid and output and actual == output
        if not valid:
            issue(ident, "Unapproved sheet, missing evidence, mismatched view, light, identity or exact output")
        deps = []
        if path and ref:
            for label, file in (("ref", ref["path"]), ("candidate", path)):
                key = ident + "/" + label
                deps.append(key)
                graph["inputs"][key] = dict(path=file)
        moving = row["stage"] in ("blocking", "shot", "delivery")
        for axis in criteria(char, moving):
            if stage == "asset" and axis in row.get("defer", {}):
                continue
            key = ident + "/" + axis
            calibration = char.get("calibration", {}).get(axis, {})
            method = calibration.get("method")
            if method == "rgb" and axis != "color":
                method = None
            if axis in ("whole_likeness", "style", "expression", "temporal_identity") and method != "visual":
                method = None
            applicable = bool(valid and inc.text(calibration.get("basis"))
                              and method in ("visual", "ratio", "contour", "rgb"))
            if moving and axis in ("gait", "temporal_identity"):
                applicable = applicable and inc.text(row.get("window")) and method == "visual"
            data = graph["requirements"][key] = dict(
                applicable=True if applicable else None, subject=name, criterion=axis, scope="pose",
                method="ai" if method == "visual" else "deterministic", role=char["role"],
                style=char["design"], representation=row["representation"], context=inc.digest(row),
                view=row["view"], location=row["location"], inputs=deps, reference_revision=sheet(char),
                modality="video" if moving else "image", question=calibration.get("basis"))
            if not applicable:
                continue
            observed = cand.get("ratings", {}).get(axis, {})
            if method == "visual":
                # AI responses must pass the packet validator. Located human
                # observations are a separate route with the same input binding.
                if calibration.get("route") == "human":
                    data.update(method="human")
                if observed.get("location") == row["location"]:
                    observations[key] = observed
            elif observed:
                try:
                    metrics = measure(method, ref["landmarks"][axis], observed["sample"])
                    score = grade(metrics[2], calibration["tolerance"])
                    raw[key] = dict(method=method, metrics=metrics, tolerance=calibration["tolerance"],
                                    sample=observed["sample"], reference=ref["landmarks"][axis])
                    observations[key] = dict(observed, score=score, defect=score < inc.FLOOR,
                                             location=row["location"])
                except (KeyError, TypeError, ValueError, ArithmeticError):
                    issue(key, "Unsupported or insufficient measurement")
    for name in identities:
        # Every required reference angle and expression needs a matching isolated asset.
        assets = [row for row in spec["instances"] if row["character"] == name and row["stage"] == "asset"]
        for field in ("view", "expression"):
            if "asset" in stages and not set(spec["characters"][name][field+"s"]) <= {row[field] for row in assets}:
                issue(name, "Incomplete isolated asset " + field + " coverage")
        for level in stages:
            if (name, level) not in covered:
                issue(name, "Missing "+level+" instance")
    if not graph["requirements"]:
        raise ValueError("No identity evidence planned for this stage")
    # Bind the generated measurements to the same request as visual observations.
    base = inc.evaluate(root, graph, {})
    # Measurements must be located on this exact revision. Never mint a fresh
    # request token for a stale sample supplied by the caller.
    for key in raw:
        if observations[key].get("token") != base["results"][key].get("token"):
            issue(key, "Measurement belongs to a different identity revision")
    report = inc.evaluate(root, graph, observations, previous)
    packets, routes = grouped.schedule(graph, report)
    deferred = {row["id"]: row["defer"] for row in spec["instances"] if stage == "asset" and row.get("defer")}
    report.update(issues=issues, identities=identities, measurements=raw, routes=routes, deferred=deferred,
                  packets=[grouped.packet(graph, report, keys, 0) for keys in packets],
                  ready=bool(report["ready"] and not issues), stage=stage)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--spec", type=Path, required=True)
    cli.add_argument("--evidence", type=Path)
    cli.add_argument("--stage", choices=("asset", "rig", "blocking", "shot", "proof", "master", "image"), required=True)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()

    def load(path):
        return inc.parse(path.read_bytes()) if path else {}

    report = check(args.root, load(args.spec), load(args.evidence), args.stage,
                   inc.fingerprint(args.output) if args.output else None, load(args.previous))
    with args.out.open("x", encoding="utf8") as fp:
        json.dump(report, fp, indent=2)
    if not report["ready"]:
        cli.exit(2, "REVIEW: missing or weak identity evidence\n")


if __name__ == "__main__":
    main()
