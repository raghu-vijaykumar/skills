"""Bounded evidence packets for independent rubric judgments. No implicit provider."""
import argparse
from collections import defaultdict, Counter
import json
from pathlib import Path
import subprocess

import incremental as inc

PROMPT = """Inspect the supplied evidence at the specified location and view.
Use only the indicated subject and panel in each reference sheet. Boxes use
native image pixels [left, top, right, bottom] with exclusive right and bottom.
Never require an actor to copy the posture or expression of an illustration.
Use a model only to check intrinsic identity drift. Judge action, contact, deformation
and performance from the candidate alone. Only staging may impose a specified pose.
Inspect the actual time window for
motion and continuity. Return a JSON array with one record per requested key. Include key, token, status,
location and a concrete observation unique to the criterion. Use status unresolved
when ambiguous, too small, missing, unsupported or occluded. Otherwise use status
rated, score from 1 to 5, and boolean defect. Describe a correction for a problem.
Judge each criterion separately. Do not average, fill gaps from other ratings,
copy a blanket observation, infer motion from a still or give an overall grade."""


def schedule(spec, report, limit=8, *, held=()):
    """Group only after resolving scope, exclusions and valid evidence."""
    if type(limit) is not int or not 1 <= limit <= 16:
        raise ValueError("Use groups of 1 to 16")
    if report["graph"] != inc.digest(spec):
        raise ValueError("Mismatched evidence graph")
    groups, routes = defaultdict(list), defaultdict(list)
    seen = set()
    for key, result in report["results"].items():
        if result["status"] != "open":
            continue
        if key in held:
            routes["waiting_for_likeness"].append(key)
            continue
        token = result.get("token")
        if not token:
            routes["missing"].append(key)
            continue
        if token in seen:
            continue
        seen.add(token)
        row = spec["requirements"][key]
        route = row.get("method", "human")
        if route not in ("ai", "human", "specialist", "deterministic"):
            raise ValueError("Unknown evaluation method")
        if row.get("human") or row["scope"] in ("delivery", "master") or row["criterion"].endswith("first_viewer_retell"):
            route = "human"
        if route != "ai":
            routes[route].append(key)
            continue
        if (not all(inc.text(row.get(k)) for k in ("modality", "context", "location", "view"))
                or row["modality"] not in ("image", "video", "audio", "audiovisual", "text", "geometry")
                or row["scope"] in ("temporal", "movement") and row["modality"] not in ("video", "audiovisual")):
            routes["missing"].append(key)
            continue
        # Require identical evidence, evaluator, camera, time, pose, and context.
        # A different criterion is the only permitted difference in a packet.
        identity = {k: v for k, v in row.items() if k not in ("criterion", "question", "family")}
        groups[inc.digest(identity)].append(key)
    packets = []
    for keys in groups.values():
        for offset in range(0, len(keys), limit):
            packets.append(keys[offset:offset + limit])
    return packets, dict(routes)


def packet(spec, report, keys, attempt):
    first = spec["requirements"][keys[0]]
    shared = {k: v for k, v in first.items() if k not in ("criterion", "question", "family")}
    checks = [{"key": key, "token": report["results"][key]["token"],
               "criterion": spec["requirements"][key]["criterion"],
               "family": spec["requirements"][key].get("family"),
               "question": spec["requirements"][key].get("question")} for key in keys]
    evidence = [{"path": spec["inputs"][i]["path"], "sha256": report["files"][spec["inputs"][i]["path"]]}
                for i in first["inputs"]]
    return dict(prompt=PROMPT, evaluator=shared.get("evaluator", spec["evaluator"]), rubric=spec["rubric"], attempt=attempt,
                context=shared, evidence=evidence, checks=checks, request=inc.digest([attempt, checks]))


def validate(request, responses):
    """A malformed sibling never erases an independent, well-supported result."""
    answers, errors = {}, {}
    expected = {r["key"]: r["token"] for r in request["checks"]}
    if not isinstance(responses, list):
        return {}, dict.fromkeys(expected, "invalid response envelope")
    rows = defaultdict(list)
    for row in responses:
        if not isinstance(row, dict) or not inc.text(row.get("key")) or row["key"] not in expected:
            errors["<unexpected>"] = "unknown or unkeyed result"
            continue
        rows[row["key"]].append(row)
    notes = Counter(" ".join(r["observation"].lower().split()) for items in rows.values()
                    for r in items if inc.text(r.get("observation")))
    for key, token in expected.items():
        if len(rows[key]) != 1:
            errors[key] = "missing or duplicate result"
            continue
        row = rows[key][0]
        note, score = row.get("observation"), row.get("score")
        if row.get("status") == "unresolved":
            errors[key] = note if inc.text(note) else "unresolved"
        elif (row.get("status") != "rated" or row.get("token") != token
              or type(score) not in (int, float) or not 1 <= score <= 5
              or type(row.get("defect")) is not bool
              or row.get("location") != request["context"]["location"]
              or not inc.text(note) or len(note.strip()) < 12
              or notes[" ".join(note.lower().split())] != 1):
            errors[key] = "unsupported, stale, ambiguous or blanket judgment"
        else:
            answers[key] = dict(row, reviewer=request["evaluator"], request=request["request"])
    return answers, errors


def run(root, spec, supplied, previous=None, adapter=None, limit=8, retries=2, max_calls=100):
    if type(retries) is not int or not 0 <= retries <= 2 or type(max_calls) is not int or max_calls < 0:
        raise ValueError("Bound retries and calls")
    base = inc.evaluate(root, spec, supplied, previous)
    batches, routes = schedule(spec, base, limit)
    pending = [(keys, 0) for keys in batches]
    original = sum(map(len, batches))
    history, unresolved, retained = [], {}, dict(supplied)
    while pending and adapter and len(history) < max_calls:
        keys, attempt = pending.pop(0)
        req = packet(spec, base, keys, attempt)
        try:
            answers, errors = validate(req, adapter(req))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            answers, errors = {}, dict.fromkeys(keys, str(error))
        history.append(dict(request=req["request"], keys=keys, attempt=attempt,
                            accepted=list(answers), errors=errors))
        retained.update(answers)
        # Never retry an observed failure until its underlying evidence is repaired.
        remaining = [k for k in keys if k not in answers]
        if attempt < retries:
            width = max(1, len(remaining) // 2)
            pending.extend((remaining[i:i+width], attempt+1) for i in range(0, len(remaining), width))
        else:
            unresolved.update({k: errors[k] for k in remaining})
    final = inc.evaluate(root, spec, retained, previous)
    if base["inputs"] != final["inputs"] or base["implementation"] != final["implementation"]:
        raise ValueError("Inputs changed during review. Discard affected judgments")
    # Only calls dispatched through this adapter count. Plans and non-AI routes are separate.
    final["grouped"] = dict(independent_ai_checks=original, initial_packets=len(batches),
                            adapter_calls=len(history), retry_calls=sum(bool(h["attempt"]) for h in history),
                            routed={k: len(v) for k, v in routes.items()}, routes=routes,
                            unresolved=unresolved, history=history,
                            pending=[packet(spec, base, keys, attempt) for keys, attempt in pending])
    return final, retained


def bind_authored(matrix, binding, report=None):
    """Turn located portions of an approved matrix into ordinary evidence jobs."""
    allowed = set(matrix["axes"]) | set(matrix["structure"])
    structural = set(matrix["structure"])
    active = allowed
    if report is not None:
        if report["render_sha256"] != binding["render_sha256"] or report["stage"] != binding["stage"]:
            raise ValueError("Stale review scope")
        # Existing failures go to repair. Never resample until a weak grade disappears.
        active = set(report["rubric"]["missing"]) | set(report["structure"]["missing"])
    specs = {row["id"]: row for row in matrix["inventory"]["detailed_reviews"]}
    tasks = {}
    for bundle in binding["evidence"]:
        for key in bundle["keys"]:
            if key not in allowed or key in tasks:
                raise ValueError(f"Unknown or duplicate requirement {key}")
            if key not in active:
                continue
            if key in structural:
                subject, state, view, axis = key.split("/")
                if bundle["view"] != view:
                    raise ValueError("Camera and detail evidence cannot be interchanged")
                scope = "pose"
            else:
                scope, subject, axis, state = key.split("/")
                scope = {"film": "story", "part": "pose"}.get(scope, scope)
            role = specs.get(subject, {})
            route = bundle.get("method", "ai")
            family = axis.split(".")[0]
            if family in ("motion", "physics") or axis in ("anime.in_betweens", "procedural.temporal_coherence"):
                scope = "movement"
            if family == "playback" or axis.endswith("first_viewer_retell"):
                route = "human"
            if axis in ("render.temporal_stability", "render.encoding", "sync", "acting.lip_sync"):
                route = "specialist"
            if axis.startswith("story.") and axis.split(".")[1] in (
                    "voice_acting", "dialogue", "sfx", "foley", "ambience", "mixing", "score", "synchronization"):
                if bundle["modality"] not in ("audio", "audiovisual"):
                    raise ValueError("The sound must be heard")
            if binding["output"] not in bundle["inputs"]:
                raise ValueError("Bind the exact output as well as the detail")
            tasks[key] = dict(criterion=axis, scope=scope, subject=subject, state=state, method=route,
                              style=matrix["inventory"]["style"], role=role.get("structure", scope),
                              representation=role.get("representation", "render"),
                              applicable=True, stage=binding["stage"], render_sha256=binding["render_sha256"],
                              **{k: bundle[k] for k in ("modality", "context", "location", "view", "inputs")})
    return dict(rubric=matrix["plan_sha256"], evaluator=binding["evaluator"], inputs=binding["inputs"],
                output=binding["output"], requirements=tasks)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", required=True, type=Path)
    cli.add_argument("--spec", required=True, type=Path)
    cli.add_argument("--matrix", type=Path)
    cli.add_argument("--review", type=Path)
    cli.add_argument("--observations", type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--results", type=Path, required=True)
    cli.add_argument("--limit", type=int, default=8)
    cli.add_argument("--retries", type=int, default=2)
    cli.add_argument("--max-calls", type=int, default=100)
    cli.add_argument("--adapter", nargs=argparse.REMAINDER)
    args = cli.parse_args()

    def invoke(request):
        # Explicit approved argv only. Never execute commands embedded in a scorecard.
        payload = json.dumps(request).encode("utf8")
        return inc.parse(subprocess.run(args.adapter, cwd=args.root, input=payload, check=True,
                                         timeout=180, stdout=subprocess.PIPE).stdout)

    def load(path):
        return inc.parse(path.read_text("utf-8-sig")) if path else {}

    if args.results.exists() or args.out.exists() or args.out.resolve() == args.results.resolve():
        cli.error("Use two fresh paths")
    spec = load(args.spec)
    if args.matrix:
        spec = bind_authored(load(args.matrix), spec, load(args.review) if args.review else None)
        actual = (args.root / spec["inputs"][spec["output"]]["path"]).resolve()
        if not actual.is_relative_to(args.root.resolve()) or inc.fingerprint(actual) != load(args.spec)["render_sha256"]:
            cli.error("Stale or nonlocal output")
    report, rows = run(args.root, spec, load(args.observations), load(args.previous),
                       invoke if args.adapter else None, args.limit, args.retries, args.max_calls)
    for file, data in [(args.results, rows), (args.out, report)]:
        with file.open("x", encoding="utf8") as stream:
            json.dump(data, stream, indent=2)
    if not report["ready"]:
        cli.exit(2, "REVIEW: missing evidence, unresolved judgments or failures\n")


if __name__ == "__main__":
    main()
