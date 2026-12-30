"""Plan evidence by property. Reuse observations, never approval flags or a parent grade."""
import argparse
import hashlib
import json
import math
from pathlib import Path

FLOOR = 4.5
SCOPES = set("asset rig pose movement contact dialogue narration audio shot scene story temporal technical delivery master".split())
INVARIANT = {"geometry.topology", "rigging.skeleton", "rigging.skin_weights",
             "rigging.joint_limits", "rigging.inverse_kinematics", "rigging.secondary_rigs",
             "rigging.facial_rig", "rigging.corrective_shapes"}


def parse(payload):
    # JSON normally keeps the last of duplicate judgments, hiding conflicts.
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate field or judgment: {key}")
            result[key] = value
        return result
    return json.loads(payload, object_pairs_hook=unique)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def fingerprint(path):
    with Path(path).open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def text(value):
    return isinstance(value, str) and bool(value.strip())


def classify(spec, category, axis):
    """Only exclude tests entailed by the declared role. Unknown features stay in scope."""
    if (spec.get("static") is True and spec.get("reactive") is False and
            category == "motion" and axis in ("anticipation", "follow_through", "overlap", "arcs", "spacing")):
        return "The inventoried asset is static and nonreactive. Retain timing, attachment, contact and shot appearance."
    if spec.get("structure") != "speech":
        return None
    # A speech event controls a mouth. It has no independent mesh or dynamics.
    # Its facial geometry and rig still belong to the actor, including every pose.
    if category in ("geometry", "materials", "physics", "rigging", "procedural"):
        return "Speech is a timed performance. Test this physical property on the visible actor or part."
    if category == "motion" and axis in ("weight", "balance", "contact"):
        return "No independent mass or support on a speech event. Check jaw and lip contact in structure."
    return None


def version():
    # Any change of validator, rubric or catalog invalidates reuse.
    base = Path(__file__).resolve().parent
    files = [*base.glob("*.py"), *(base.parent / "references").glob("*.json")]
    return digest({p.name: fingerprint(p) for p in files})


def evaluate(root, spec, submitted, previous=None):
    """Resolve a frozen requirement graph from current files and located observations."""
    root = Path(root).resolve()
    paths, nodes, active = {}, {}, set()
    definitions = spec["inputs"]
    rows = spec["requirements"]
    if not rows or not all(text(spec.get(k)) for k in ("evaluator", "rubric")):
        raise ValueError("Name a rubric, evaluator version and required checks")
    if not isinstance(submitted, dict) or set(submitted) - set(rows):
        raise ValueError("Unexpected observation")
    impl = version()

    def resolve(name):
        if name in nodes:
            return nodes[name]
        if name not in definitions or name in active:
            raise ValueError(f"Missing or cyclic dependency {name}")
        active.add(name)
        node = definitions[name]
        file = node["path"]
        path = (root / file).resolve()
        if Path(file).is_absolute() or not path.is_relative_to(root) or path == root:
            raise ValueError("Use draft-local evidence")
        if file not in paths:
            paths[file] = fingerprint(path) if path.is_file() else None
        sources = node.get("depends", [])
        parents = {key: resolve(key) for key in sources}
        active.remove(name)
        nodes[name] = (digest([file, paths[file], parents])
                       if paths[file] and all(parents.values()) else None)
        return nodes[name]

    results, groups, exclusions = {}, {}, {}
    for key, row in rows.items():
        scope = row["scope"]
        if scope not in SCOPES or not all(text(row.get(k)) for k in ("criterion", "subject", "role", "style", "representation")):
            raise ValueError(f"{key}: incomplete scope")
        applicable = row.get("applicable")
        if applicable is False:
            if (row.get("conditional") is not True or not text(row.get("reason"))
                    or key in submitted or scope in ("master", "delivery")):
                raise ValueError(f"{key}: mandatory, rated or unexplained exclusion")
            exclusions[key] = row["reason"]
            continue
        if not isinstance(row["inputs"], list) or not all(map(text, row["inputs"])):
            raise ValueError(f"{key}: declare dependency names")
        invariant = scope in ("asset", "rig") and row["criterion"] in INVARIANT
        deps = {name: resolve(name) for name in row["inputs"]}
        if (applicable is not True or not deps or not all(deps.values())
                or (not invariant and not text(row.get("context")))):
            results[key] = {"status": "open", "reason": "Unknown applicability, context or missing dependency"}
            continue
        if scope in ("master", "delivery", "temporal", "technical") and spec.get("output") not in deps:
            raise ValueError(f"{key}: bind the exact output")
        # Only state labels on a declared invariant may differ. All other states,
        # contacts, times, cameras and roles retain their own evaluation identity.
        identity = {k: v for k, v in row.items() if not (invariant and k == "state")}
        token = digest([impl, spec["evaluator"], spec["rubric"], identity, deps,
                        None if invariant else key])
        groups.setdefault(token, []).append(key)

    previous = previous or {}
    old = previous.get("results", {})
    unique, reused, scores = 0, 0, []
    for token, keys in groups.items():
        source = next((k for k in keys if k in submitted), keys[0])
        new = [submitted[k] for k in keys if k in submitted]
        if len(new) > 1 and any(r != new[0] for r in new):
            raise ValueError("Conflicting evidence for equivalent requirements")
        record = new[0] if new else None
        row = rows[source]
        locked = (row["scope"] in ("master", "delivery") or row.get("human") is True
                  or row.get("method") == "human" or row["criterion"].endswith("first_viewer_retell"))
        prior = old.get(source, {})
        # Replay the original evidence against this graph. Ignore cached verdicts.
        if not new and not locked and prior.get("token") == token and prior.get("status") in ("verified", "reused"):
            record = prior.get("observation")
            if prior.get("origin") != digest([token, record]):
                record = None
        valid = (isinstance(record, dict) and record.get("token") == token
                 and type(record.get("score")) in (int, float) and 1 <= record["score"] <= 5
                 and text(record.get("observation")) and text(record.get("location"))
                 and text(record.get("reviewer")) and type(record.get("defect")) is bool)
        if valid and row.get("method") == "ai":
            valid = (record.get("status") == "rated" and record.get("location") == row.get("location")
                     and record.get("key") in keys and text(record.get("request")) and not locked)
        status = "open"
        if valid and record.get("status", "rated") == "rated":
            if record["score"] < FLOOR or record["defect"]:
                if new:
                    status = "failing"
            else:
                status = "verified" if new else "reused"
        if new and valid:
            unique += 1
        for key in keys:
            outcome = "reused" if status == "verified" and key != source else status
            result = dict(status=outcome, token=token, source=source, dependencies=row["inputs"])
            if outcome != "open":
                scores.append(record["score"])
                result["observation"] = record
                result["origin"] = digest([token, record])
                if outcome == "reused":
                    reused += 1
                if outcome == "failing":
                    result["retest"] = record.get("correction") or "Escalate for a targeted correction"
            else:
                result["reason"] = "Missing, stale or incomplete evidence, or fresh review required"
            results[key] = result
    counts = {label: sum(r["status"] == label for r in results.values())
              for label in ("open", "failing", "verified")}
    return dict(graph=digest(spec), evaluator=spec["evaluator"], rubric=spec["rubric"], implementation=impl,
                inputs=nodes, files=paths, results=results, exclusions=exclusions,
                unique=unique, unique_required=len(groups), reused=reused, excluded=len(exclusions),
                weakest=min(scores, default=None), **counts,
                ready=bool(scores) and not counts["open"] and not counts["failing"])


def measurement_changes(before, after):
    """Keep sub-grade losses visible, including ones hidden by a perfect score."""
    changes = {}
    for key, old in before.items():
        new = after.get(key)
        try:
            # Never compare different measuring sticks or silently drop an anchor.
            if (not new or any(old[field] != new[field] for field in
                               ("reference", "method", "tolerance"))
                    or old["metrics"][0] != new["metrics"][0]):
                raise ValueError("Missing measurement or changed calibration")
            a, b = old["metrics"][2], new["metrics"][2]
            if not all(type(x) in (float, int) and math.isfinite(x) and x >= 0 for x in (a, b)):
                raise ValueError("Invalid error magnitude")
            state = "unchanged" if a == b else "regressed" if b > a else "improved"
            changes[key] = dict(state=state, before=a, after=b, change=b-a)
        except (ValueError, KeyError, IndexError, TypeError, OverflowError):
            changes[key] = dict(state="unresolved")
    return changes


def compare(before, after, target):
    """Return a reversible decision. Never replace the baseline or transfer approval."""
    prior, current = before["results"], after["results"]
    if target not in prior or prior[target]["status"] != "failing":
        raise ValueError("Target an observed failure")
    worse = [key for key, item in prior.items() if "observation" in item and
             current.get(key, {}).get("observation", {}).get("score", 0) < item["observation"]["score"]]
    fixed = (target in current and current[target]["token"] != prior[target]["token"]
             and current[target]["status"] == "verified"
             and current[target]["observation"]["score"] > prior[target]["observation"]["score"])
    changes = measurement_changes(before.get("measurements", {}), after.get("measurements", {}))
    worse = sorted(set(worse).union(k for k, row in changes.items() if row["state"] == "regressed"))
    unresolved = sorted(k for k, row in changes.items() if row["state"] == "unresolved")
    same = (set(prior) == set(current) and before["exclusions"] == after["exclusions"]
            and all(before[k] == after[k] for k in ("implementation", "evaluator", "rubric")))
    retain = not same or not fixed or not after["ready"] or worse or unresolved
    return dict(action="retain_baseline" if retain else "review_candidate", regressions=worse,
                measurements=changes, unresolved=unresolved, comparable=same, target=target)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--spec", type=Path, required=True)
    cli.add_argument("--observations", type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--target")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()

    def load(path):
        return parse(path.read_text("utf-8-sig")) if path else {}

    prev = load(args.previous)
    result = evaluate(args.root, load(args.spec), load(args.observations), prev)
    if args.target:
        result["comparison"] = compare(prev, result, args.target)
    with args.out.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
    if not result["ready"] or result.get("comparison", {}).get("action") == "retain_baseline":
        cli.exit(2, "REVIEW: inspect the evidence report\n")


if __name__ == "__main__":
    main()
