"""An isolated generation plan is never a model or rig approval."""
import hashlib
import math
from pathlib import Path

READY = ("identity_anchor","orientation","coverage","scale","stance","readability")
DEFER = set(("whole_likeness face_proportions eyes brows nose jaw_chin color markings "
             "expression tilak wrist thumb digits foot").split())
REAR = set("face_proportions eyes brows nose jaw_chin markings expression tilak".split())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def score(value):
    return type(value) in (float,int) and math.isfinite(value) and 0<=value<=5


def review(data, layout, axes):
    # Recompute the debt from the pinned input. A checklist cannot remove it.
    if set(data["views"])!=set(layout) or set(data["readiness"])!=set(layout):
        raise ValueError("Missing readiness views")
    debt = {}
    for view in layout:
        ready = data["readiness"][view]
        if set(ready)!=set(READY):
            raise ValueError("Missing readiness criterion")
        for axis,item in ready.items():
            if (not score(item["score"]) or item["score"]<4.5 or
                    not item["observation"].strip() or not item["location"].strip()):
                raise ValueError("Reference not ready: "+view+"/"+axis)
        rows = data["views"][view]
        if set(rows)!=set(axes):
            raise ValueError("Missing model requirements")
        for axis,item in rows.items():
            key = view+"/"+axis
            if not item["location"].strip() or not item["observation"].strip():
                raise ValueError("Missing reference observation "+key)
            if view=="back" and axis in REAR and item["status"]=="hidden":
                continue
            value = item["score"]
            if item["status"]=="open" and value is None:
                if not (axis=="face_proportions" and view in ("left","right") or
                        axis=="whole_likeness" and view=="back"):
                    raise ValueError("Unexplained missing evidence "+key)
            elif not score(value) or item["status"] not in ("verified","provisional","failing"):
                raise ValueError("Invalid evidence "+key)
            if value is None or value<4.5 or item["status"]=="failing":
                action = data["repair"].get(axis,"")
                if axis not in DEFER or not action.strip():
                    raise ValueError("Cannot defer "+key)
                debt[key] = dict(before=value,issue=item["observation"],repair=action,
                                 status="open",required="S02A",minimum=4.5)
    return debt


def require_model(root, cfg, cast, identity):
    """Replay the strict model gate on submission, direct rigging and resume."""
    def pinned(name):
        path = (root/cfg[name]).resolve()
        if not path.is_relative_to(root) or digest(path)!=cfg[name+"_sha256"]:
            raise ValueError("Stale model review input "+name)
        return path

    source = pinned("sheet")
    report = identity.inc.parse(pinned("review").read_bytes())
    actor = cfg["character"]
    axes = identity.criteria(cast["characters"][actor],False)+["wrist","thumb","digits","foot","pose","framing"]
    layout = ["front","left","back","right","three-left","three-right"]
    if report["sheet"]!=digest(source):
        raise ValueError("Unmatched reference")
    debt = review(report,layout,axes)
    current = pinned("model")
    verdict = identity.inc.parse(pinned("findings").read_bytes())
    if (verdict["model"]!=digest(current) or verdict["review"]!=cfg["review_sha256"] or
            not verdict["reviewer"].strip()):
        raise ValueError("Unmatched model revision")
    views = [row for row in cast["instances"] if row["stage"]=="asset" and row["character"]==actor]
    if not views or any(row.get("model_sources",{}).get(cfg["model"])!=verdict["model"] for row in views):
        raise ValueError("Diagnosis must match every production model source")
    required = {v+"/"+k for v in layout for k in axes if not (v=="back" and k in REAR)}
    if not required.issubset(verdict["checks"]):
        raise ValueError("Unreviewed model requirements")
    evidence_hashes = {}
    for key,row in verdict["checks"].items():
        if (not score(row["score"]) or row["score"]<4.5 or row["status"]!="verified" or
                not row["observation"].strip() or not row["location"].strip() or
                key in debt and not row["comparison"].strip()):
            raise ValueError("Model correction unresolved: "+key)
        evidence = (root/row["evidence"]).resolve()
        if not evidence.is_relative_to(root) or not evidence.is_file():
            raise ValueError("Missing local evidence: "+key)
        if evidence not in evidence_hashes:
            evidence_hashes[evidence] = digest(evidence)
        if evidence_hashes[evidence]!=row["sha256"]:
            raise ValueError("Changed model evidence: "+key)
    return cfg["findings_sha256"]
