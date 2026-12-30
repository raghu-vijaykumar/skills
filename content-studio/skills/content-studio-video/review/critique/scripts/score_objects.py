"""Report paired, evidence-backed art and animation ratings for authored objects."""

import argparse
import hashlib
import json
from pathlib import Path


APPEARANCE = ("form", "material", "staging")
MOTION = ("mechanics", "timing", "continuity")
DOCUMENTED_MOTION = ("photo-sequence", "documented-mechanism", "measured-capture")
PRODUCTION_MINIMUM = 4.5
DETAIL_AXES = {
    "construction": ("silhouette", "proportions", "assembly", "clearance"),
    "surface": ("material", "lighting", "depth"),
    "animation": ("kinematics", "rotation", "contact", "timing", "stability"),
    "shot": ("framing", "continuity", "context"),
    "reaction": ("environment", "atmosphere", "coupling"),
}
PHYSICAL_VIEWS = frozenset(("front", "right", "back", "left", "above", "below"))
# A profile adds mechanism-specific checks to the common 18-axis orbit rubric.
# Each facet is independently rated against rendered evidence; no average can pass it.
QUALITY_PROFILES = json.loads((Path(__file__).resolve().parents[1] /
                               "references" / "quality-profiles.json").read_text(encoding="utf-8"))


def frame_categories(requirement):
    """Keep each orbit frame accountable to the categories it can actually show."""
    return ("construction", "surface", "shot", *(
        [] if requirement.get("static") else ["animation"]), *(
        ["reaction"] if requirement.get("reactive") else []))


def group(values, axes):
    if not isinstance(values, dict) or set(values) != set(axes):
        raise ValueError(f"Expected scores for {', '.join(axes)}")
    if any(type(value) not in (int, float) or not 1 <= value <= 5 or value * 2 % 1
           for value in values.values()):
        raise ValueError("Score each axis from 1 to 5 in half-point increments")
    return values


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def category_floor(scores):
    """Expose the limiting attribute rather than an average that hides defects."""
    lowest = min(scores.values())
    return {"minimum": lowest, "weakest": sorted(axis for axis, score in scores.items() if score == lowest)}


def photo_basis(reference):
    if "photos" not in reference and "motion_basis" not in reference:
        return None
    photos = reference.get("photos")
    if not isinstance(photos, list) or not photos or any(
        not isinstance(photo, dict) or not all(has_text(photo.get(key)) for key in ("evidence", "shows"))
        for photo in photos
    ):
        raise ValueError("Supply real-world photo evidence and say what each view shows")
    basis = reference.get("motion_basis")
    kind = basis.get("kind") if isinstance(basis, dict) else None
    if kind in ("static", "unverified"):
        if reference["motion"] is not None:
            raise ValueError(f"A {kind} motion basis cannot supply reference motion scores")
    elif kind in DOCUMENTED_MOTION:
        states = basis.get("states")
        if not has_text(basis.get("evidence")) or not isinstance(states, list) or len(states) < 2 or any(
            not has_text(state) for state in states
        ):
            raise ValueError("Supply motion evidence and at least two ordered, inspectable states")
        if kind == "photo-sequence" and len({photo["evidence"] for photo in photos}) < 2:
            raise ValueError("A photo sequence must identify at least two distinct views of the operation")
        group(reference["motion"], MOTION)
    else:
        raise ValueError("Declare a static, unverified, photo-sequence, documented-mechanism or measured-capture motion basis")
    return kind


def assess(entry, minimum_axis_score=None):
    name = entry["id"]
    a = entry["reference"]
    b = entry["candidate"]
    for side in (a, b):
        if side is not None and not all(has_text(side.get(key)) for key in ("evidence", "observation")):
            raise ValueError(f"{name}: supply evidence and an observation for each side")
    basis = photo_basis(a)
    if basis == "static" and b is not None and b["motion"] is not None:
        raise ValueError(f"{name}: use an animation basis for an actor whose motion is scored")
    fix = entry.get("revision")
    review_note = entry.get("review_note")
    if review_note is not None and not has_text(review_note):
        raise ValueError(f"{name}: describe the unresolved review issue")
    change = {}
    category_scores = {}
    for category, axes in (("appearance", APPEARANCE), ("motion", MOTION)):
        reference = a[category]
        candidate = b[category] if b is not None else None
        if category == "motion" and basis == "unverified":
            # A candidate can be rated on its own craft while the motion benchmark is open.
            category_scores["motion"] = {"reference": None, "candidate": (
                round(sum(group(candidate, axes).values()) / len(axes), 2) if candidate is not None else None
            )}
            continue
        if category == "motion" and reference is None and candidate is None:
            continue
        if reference is None:
            raise ValueError(f"{name}: rate motion on both sides when testing motion")
        reference = group(reference, axes)
        candidate = group(candidate, axes) if candidate is not None else {}
        category_scores[category] = {
            "reference": round(sum(reference.values()) / len(axes), 2),
            "candidate": round(sum(candidate.values()) / len(axes), 2),
        }
        change.update({axis: candidate.get(axis, 0) - reference[axis] for axis in axes})
    deficits = sorted((axis for axis, delta in change.items() if delta < 0), key=change.get)
    # Reference-relative improvement and the absolute production bar are separate checks.
    # Every direct scored candidate uses the same production floor.
    minimum_axis_score = max(PRODUCTION_MINIMUM, minimum_axis_score or 0)
    quality_gaps = {}
    if b is not None and minimum_axis_score is not None:
        quality_gaps = {axis: score for category in ("appearance", "motion")
                        for axis, score in (b[category] or {}).items() if score < minimum_axis_score}
    if b is None and review_note is not None:
        # An occluded or unreviewed part has no candidate scores to compare.
        change.clear()
        deficits.clear()
        status = "review"
    elif b is None:
        status = "missing"
    elif deficits or quality_gaps:
        status = "improve"
    elif basis == "unverified" or review_note is not None:
        status = "review"
    else:
        status = "better" if any(value > 0 for value in change.values()) else "matched"
    if status in ("missing", "improve", "review") and not has_text(fix):
        raise ValueError(f"{name}: give each open object a concrete revision and retest")
    result = {**entry, "status": status, "deficits": deficits, "axis_deltas": change,
              "category_scores": category_scores}
    if minimum_axis_score is not None:
        result["quality_gaps"] = quality_gaps
    if basis is not None:
        result["motion_review"] = basis
    return result


def summarize(ledger, prior=None, minimum_axis_score=None):
    rows = ledger["objects"]
    if not rows:
        raise ValueError("Supply a nonempty objects list")
    ids = [entry["id"] for entry in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Object IDs must be unique")
    assessed = [assess(entry, minimum_axis_score) for entry in rows]
    if prior is not None:
        old = {entry["id"]: entry for entry in prior["objects"]}
        for row in assessed:
            previous = old.get(row["id"])
            if previous is not None:
                added_motion_basis = previous.get("motion_review") == "unverified" and row.get("motion_review") in DOCUMENTED_MOTION
                if row["reference"]["appearance"] != previous["reference"]["appearance"] or (
                    not added_motion_basis and row["reference"]["motion"] != previous["reference"]["motion"]
                ):
                    raise ValueError(f"{row['id']}: keep the same reference ratings for a retest")
                row["change_since_review"] = {
                    axis: delta - previous["axis_deltas"][axis]
                    for axis, delta in row["axis_deltas"].items()
                    if axis in previous["axis_deltas"]
                }
    statuses = ("missing", "improve", "matched", "better")
    if any("motion_review" in row or row["status"] == "review" for row in assessed):
        statuses += ("review",)
    return {"objects": assessed, "counts": {status: sum(row["status"] == status for row in assessed)
                                           for status in statuses}}


def score_checkpoint(ledger, inventory, stage, render_sha256, prior=None, temporal_audit=None):
    ids = inventory["ids"]
    if not isinstance(ids, list) or not ids or not all(has_text(name) for name in ids):
        raise ValueError("Supply a nonempty inventory of part or action IDs")
    if len(ids) != len(set(ids)):
        raise ValueError("Inventory IDs must be unique")
    # The author must attest that the scene survey found all independently
    # reviewable parts; a partial expansion stays open even if listed parts pass.
    open_inventory = bool(inventory.get("require_detailed_reviews") and inventory.get("inventory_complete") is False)
    missing = sorted(set(ids) - {row["id"] for row in ledger["objects"]})
    if missing:
        raise ValueError(f"Missing inventory reviews: {', '.join(missing)}")
    for assembly in inventory.get("assemblies", []):
        parent = assembly.get("id")
        parts = assembly.get("parts")
        if parent not in ids or not isinstance(parts, list) or len(parts) < 2 or any(
            not has_text(part) or part == parent for part in parts
        ):
            raise ValueError("Each assembly needs a scored parent and at least two distinct part IDs")
        if len(parts) != len(set(parts)) or any(part not in ids for part in parts):
            raise ValueError(f"{parent}: score every declared part in the inventory")
    if ledger.get("render_sha256") != render_sha256:
        raise ValueError("Ledger SHA-256 must match the reviewed render")

    # Detailed 3D reviews are independently gated so a good overall rating cannot hide a weak part.
    detailed_open = {}
    quality_matrix = {}
    requirements = inventory.get("detailed_reviews", [])
    if inventory.get("require_detailed_reviews") and {row.get("id") for row in requirements} != set(ids):
        raise ValueError("Supply detailed review requirements for every inventory ID")
    by_id = {row["id"]: row for row in ledger["objects"]}
    for requirement in requirements:
        name = requirement.get("id")
        if name not in ids:
            raise ValueError(f"Detailed review ID is not in the inventory: {name}")
        views = requirement.get("views")
        states = requirement.get("states")
        if not isinstance(views, list) or not views or not isinstance(states, list) or not states:
            raise ValueError(f"{name}: declare review views and action states")
        if len(views) != len(set(views)) or len(states) != len(set(states)):
            raise ValueError(f"{name}: review views and states must be distinct")
        if requirement.get("representation") == "physical3d" and (
            not PHYSICAL_VIEWS.issubset(views) or len(states) < 5
        ):
            raise ValueError(f"{name}: physical 3D parts need six directions and five action states")
        candidate = by_id[name].get("candidate") or {}
        detail = candidate.get("detail") or {}
        proof = candidate.get("proof") or {}
        issues = []
        matrix = {"categories": {}}
        for category in frame_categories(requirement):
            axes = DETAIL_AXES[category]
            try:
                scores = group(detail.get(category), axes)
            except ValueError:
                issues.append(f"{category}: missing or invalid independent axis scores")
                continue
            matrix["categories"][category] = category_floor(scores)
            issues.extend(f"{category}.{axis} {score}/5 below {PRODUCTION_MINIMUM}/5"
                          for axis, score in scores.items() if score < PRODUCTION_MINIMUM)
        if requirement.get("representation") == "physical3d":
            profile = requirement.get("quality_profile")
            axes = QUALITY_PROFILES.get(profile)
            matrix["quality_profile"] = profile
            if axes is None:
                issues.append("quality_profile: select a supported object-specific profile")
            else:
                facets = candidate.get("quality_facets") or {}
                scored = {}
                for axis in axes:
                    record = facets.get(axis) or {}
                    score = record.get("score")
                    if not has_text(record.get("evidence")) or not has_text(record.get("observation")):
                        issues.append(f"quality_facets.{axis}: missing rendered evidence and observation")
                    try:
                        group({axis: score}, (axis,))
                    except ValueError:
                        issues.append(f"quality_facets.{axis}: missing or invalid score")
                    else:
                        scored[axis] = score
                        if score < PRODUCTION_MINIMUM:
                            issues.append(f"quality_facets.{axis} {score}/5 below {PRODUCTION_MINIMUM}/5")
                if set(facets) - set(axes):
                    issues.append("quality_facets: unexpected facets for selected profile")
                matrix["facets"] = scored
                if scored:
                    matrix["profile_floor"] = category_floor(scored)
        for kind, expected in (("views", views), ("states", states)):
            records = proof.get(kind) or {}
            for label in expected:
                record = records.get(label) or {}
                if not all(has_text(record.get(key)) for key in ("evidence", "observation")):
                    issues.append(f"{kind}.{label}: missing rendered observation")
                if requirement.get("representation") == "physical3d" and record.get("visibility") != "clear":
                    issues.append(f"{kind}.{label}: physical part is obscured or visibility unverified")
        if requirement.get("representation") == "physical3d":
            # Six separate view notes and five state notes do not prove that
            # every part survives every camera/action combination. Gate the
            # actual orbit grid cell by cell, then retain the 18 subaxis audit.
            frames = proof.get("frames") or {}
            for state in states:
                for view in views:
                    frame = (frames.get(state) or {}).get(view) or {}
                    label = f"frames.{state}.{view}"
                    if not all(has_text(frame.get(key)) for key in ("evidence", "observation")):
                        issues.append(f"{label}: missing rendered observation")
                    if frame.get("visibility") != "clear":
                        issues.append(f"{label}: physical part is obscured or visibility unverified")
                    try:
                        scores = group(frame.get("scores"), frame_categories(requirement))
                    except ValueError:
                        issues.append(f"{label}: missing or invalid category scores")
                    else:
                        issues.extend(f"{label}.{category} {score}/5 below {PRODUCTION_MINIMUM}/5"
                                      for category, score in scores.items() if score < PRODUCTION_MINIMUM)
            diagnostics = proof.get("diagnostics") or {}
            checks = ("intersection", "attachments", "camera_crop", *(
                [] if requirement.get("static") else ["pivot_rotation", "contact_path"]), *(
                ["environment_coupling"] if requirement.get("reactive") else []))
            for check in checks:
                record = diagnostics.get(check) or {}
                if record.get("result") != "pass" or not all(
                    has_text(record.get(key)) for key in ("evidence", "observation")
                ):
                    issues.append(f"diagnostics.{check}: unresolved rendered check")
        if issues:
            detailed_open[name] = issues
        quality_matrix[name] = matrix

    open_temporal = []
    if stage == "master" and inventory.get("temporal_review_required"):
        if temporal_audit is None or temporal_audit.get("render_sha256") != render_sha256:
            raise ValueError("Supply a temporal scan of this exact master")
        reviews = {row["frame"]: row for row in ledger.get("temporal_reviews", [])}
        for candidate in temporal_audit.get("candidates", []):
            frame = candidate["frame"]
            review = reviews.get(frame, {})
            if review.get("status") not in ("intentional", "false_positive") or not all(
                has_text(review.get(key)) for key in ("observation", "evidence")
            ):
                open_temporal.append(frame)

    report = summarize(ledger, prior, PRODUCTION_MINIMUM)
    previous_rows = {row["id"]: row for row in prior["objects"]} if prior is not None else {}
    for row in report["objects"]:
        previous = previous_rows.get(row["id"], {})
        targets = dict(previous.get("regression_targets", {}))
        previous_candidate = previous.get("candidate") or {}
        candidate = row["candidate"] or {}
        for key, axes in (("appearance", APPEARANCE), ("motion", MOTION)):
            for axis in axes:
                if row.get("change_since_review", {}).get(axis, 0) < 0 and previous_candidate:
                    targets[axis] = max(targets.get(axis, 0), previous_candidate[key][axis])
                if axis in targets and (candidate.get(key) or {}).get(axis, 0) >= targets[axis]:
                    del targets[axis]
        if targets:
            # A failed retry must not become a lower target on the next attempt.
            row["regression_targets"] = targets
    open_ids = [row["id"] for row in report["objects"]
                if row["status"] in ("missing", "improve", "review") or "regression_targets" in row]
    report["checkpoint"] = {"stage": stage, "render_sha256": render_sha256,
                            "open_ids": open_ids, "open_detailed": detailed_open,
                            "quality_matrix": quality_matrix,
                            "open_inventory": open_inventory,
                            "open_temporal_frames": open_temporal,
                            "detailed_required": bool(inventory.get("require_detailed_reviews")),
                            "temporal_required": bool(inventory.get("temporal_review_required")),
                            "ready": not open_ids and not open_temporal and not detailed_open and not open_inventory,
                            "minimum_axis_score": PRODUCTION_MINIMUM}
    return report


def retest_checklist(report):
    minimum = report.get("checkpoint", {}).get("minimum_axis_score", 0)

    def priority(row):
        # An absent object is a structural gap. Among existing objects,
        # an above-reference axis cannot erase a deficit on another axis.
        quality_gaps = row.get("quality_gaps", {})
        gap_axes = set(row["deficits"]) | quality_gaps.keys()
        shortfall = sum(max(-row["axis_deltas"].get(axis, 0),
                            minimum - quality_gaps.get(axis, minimum)) for axis in gap_axes)
        return row["status"] != "missing", -shortfall, row["id"]

    open_ids = set(report["checkpoint"]["open_ids"]) if "checkpoint" in report else {
        row["id"] for row in report["objects"] if row["status"] in ("missing", "improve", "review")
    }
    open_rows = sorted((row for row in report["objects"] if row["id"] in open_ids), key=priority)
    detailed_ids = set(report.get("checkpoint", {}).get("open_detailed", {}))
    total = len(open_ids | detailed_ids)
    temporal_count = len(report.get("checkpoint", {}).get("open_temporal_frames", []))
    status_line = (f"{total} object{'s' if total != 1 else ''} need a retest; "
                   f"{temporal_count} temporal range{'s' if temporal_count != 1 else ''} need review.")
    lines = ["# Object retests", "", status_line, ""]
    if report.get("checkpoint", {}).get("open_inventory"):
        lines.append("- [ ] Complete the physical part and action inventory from the full scene survey.")
    for name, issues in report.get("checkpoint", {}).get("open_detailed", {}).items():
        lines.append(f"- [ ] {name}: " + "; ".join(issues))
    for frame in report.get("checkpoint", {}).get("open_temporal_frames", []):
        lines.append(f"- [ ] Inspect temporal candidate at frame {frame} on the exact master; repair or document the visible result.")
    for row in open_rows:
        title = " / ".join(str(row[key]) for key in ("film", "shot", "actor") if row.get(key))
        issues = [f"{axis} {row['axis_deltas'][axis]:+g}" for axis in row["deficits"]]
        issues.extend(f"{axis} {score}/5 below {minimum}/5 minimum"
                      for axis, score in row.get("quality_gaps", {}).items())
        if row.get("motion_review") == "unverified":
            issues.append("motion evidence pending")
        regressed = [axis for axis, change in row.get("change_since_review", {}).items() if change < 0]
        if row.get("review_note"):
            issues.append(" ".join(row["review_note"].split()))
        if row.get("regression_targets"):
            issues.append("restore " + ", ".join(f"{axis} to {score}/5" for axis, score in row["regression_targets"].items()))
        status = ", ".join([row["status"], *issues])
        revision = " ".join(row.get("revision", "").split())
        lines.append(f"- [ ] {title or row['id']} ({status}). {revision}".rstrip())
        if regressed:
            lines.append(f"  Lower than the preceding review on {', '.join(regressed)}.")
    return "\n".join(lines).rstrip() + "\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ledger", required=True, type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--retests", type=Path, help="Also write a ranked Markdown checklist for open objects.")
    cli.add_argument("--checkpoint", choices=("proof", "master"))
    cli.add_argument("--inventory", type=Path, help="Expected part and action IDs from the storyboard.")
    cli.add_argument("--render", type=Path, help="Exact video reviewed in the ledger.")
    cli.add_argument("--temporal-audit", type=Path, help="Encoded-frame pop scan for the exact master.")
    args = cli.parse_args()
    try:
        ledger = json.loads(args.ledger.read_text(encoding="utf-8-sig"))
        prior = json.loads(args.previous.read_text(encoding="utf-8-sig")) if args.previous else None
        if args.checkpoint:
            if not args.inventory or not args.render:
                raise ValueError("A checkpoint requires --inventory and --render")
            inventory = json.loads(args.inventory.read_text(encoding="utf-8-sig"))
            with args.render.open("rb") as stream:
                render_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
            temporal_audit = json.loads(args.temporal_audit.read_text(encoding="utf-8-sig")) if args.temporal_audit else None
            report = score_checkpoint(ledger, inventory, args.checkpoint, render_sha256, prior, temporal_audit)
        else:
            if args.inventory or args.render or args.temporal_audit:
                raise ValueError("--inventory, --render and --temporal-audit require --checkpoint")
            report = summarize(ledger, prior)
        if args.retests and (args.retests.exists() or args.retests.resolve() == args.out.resolve()):
            raise ValueError("Use a separate new file for the retest checklist")
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        if args.retests:
            with args.retests.open("x", encoding="utf-8") as stream:
                stream.write(retest_checklist(report))
    except (KeyError, TypeError, ValueError, OSError) as error:
        cli.exit(1, f"Object score failed: {error}\n")
    print(", ".join(f"{count} {status}" for status, count in report["counts"].items()))
    if args.checkpoint and not report["checkpoint"]["ready"]:
        cli.exit(2, f"{args.checkpoint} review open for: {', '.join(report['checkpoint']['open_ids'])}"
                 f"; detailed: {list(report['checkpoint']['open_detailed'])}"
                 f"; temporal frames: {report['checkpoint']['open_temporal_frames']}\n")
    if not args.checkpoint and any(row["status"] in ("review", "missing", "improve")
                                   for row in report["objects"]):
        cli.exit(2, "Object review requires a correction or missing evidence.\n")


if __name__ == "__main__":
    main()
