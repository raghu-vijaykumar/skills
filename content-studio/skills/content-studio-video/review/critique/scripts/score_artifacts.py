"""Report editorial scores and review coverage for a video package."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path

import short_quality
from score_objects import PRODUCTION_MINIMUM, has_text


# Package validation reads the same axes so the two checks stay aligned.
SCENE_3D_AXES = json.loads((Path(__file__).resolve().parents[1] /
                          "references" / "3d-scene-axes.json").read_text(encoding="utf-8"))

# Integer percentages keep half-point scores exact until the final division.
VIRALITY_WEIGHTS = {
    "scroll_stop": 20, "first_three_seconds": 15, "retention": 25, "share_save": 15,
    "emotion": 5, "replay": 10, "distinctiveness": 5, "ending": 5,
}
SHORT_CHECKS = ("hook_comparison", "information_density", "discovery_gaps",
                "repetition", "loop", "practical_details", "channel_history")

ARTIFACT_AXES = {
    "video_quality": tuple(short_quality.WEIGHTS),
    "virality": tuple(VIRALITY_WEIGHTS),
    "script": ("factual_accuracy", "hook", "rehooks", "clarity", "variety", "payoff"),
    # Even a clear, well-paced beat must teach or advance a human story.
    "script_beat": ("clarity", "story_progress", "added_value", "cadence"),
    "storyboard": ("cue_design", "visible_causality", "framing", "visual_variety"),
    "hero": ("form", "material", "staging"),
    "animation": ("mechanics", "timing", "continuity", "motion_readability"),
    "narration": ("intelligibility", "pacing", "emphasis", "variety", "sync"),
    "audio": ("voice_balance", "noise", "dynamics", "continuity"),
    "captions": ("text_accuracy", "timing", "legibility"),
    "music": ("fit", "edit_timing", "balance"),
    "sfx": ("fit", "sync", "balance"),
    "thumbnail": ("legibility", "focal_subject", "promise"),
    "source_project": ("rebuildability", "traceability"),
    "master": ("hook", "rehooks", "variety", "payoff", "continuity"),
    **SCENE_3D_AXES,
}


SHORT_MINIMUM = 4.5


def assess_item(item, short=False):
    item_id = item["id"]
    if not has_text(item_id) or item["kind"] not in ARTIFACT_AXES:
        raise ValueError("Each artifact needs a stable ID and a recognized kind")
    state = item["state"]
    scene_review = item["kind"] in SCENE_3D_AXES
    if scene_review and state not in ("pending", "scored"):
        raise ValueError(f"{item_id}: keep a scene review pending until it has rendered evidence")
    if state in ("pending", "not_generated", "not_applicable"):
        if "ratings" in item or not has_text(item.get("reason")):
            raise ValueError(f"{item_id}: an unscored artifact needs a reason and no ratings")
        return {**item, "status": state}
    if state != "scored" or not has_text(item.get("evidence")):
        raise ValueError(f"{item_id}: score against a specific artifact or record why it is unscored")
    ratings = item["ratings"]
    excluded = item.get("not_applicable_axes", {}) if scene_review else {}
    if (not isinstance(excluded, dict) or any(not has_text(reason) for reason in excluded.values())
            or set(ratings) & set(excluded)):
        raise ValueError(f"{item_id}: give each excluded axis a reason and no rating")
    if not ratings or set(ratings) | set(excluded) != set(ARTIFACT_AXES[item["kind"]]):
        raise ValueError(f"{item_id}: supply each axis for {item['kind']}")
    # Rate the written narration before recording and the heard take on the master.
    gated = short and item["kind"] in ("script", "virality", "narration", "video_quality")
    for axis, rating in ratings.items():
        score = rating.get("score")
        valid = (type(score) in (int, float) and 1 <= score <= 5 and score * 2 % 1 == 0
                 if scene_review or gated else type(score) is int and 1 <= score <= 5)
        if not valid or not has_text(rating.get("observation")):
            scale = "in half-point increments" if scene_review or gated else "as a whole number"
            raise ValueError(f"{item_id}/{axis}: supply a score from 1 to 5 {scale} and a located observation")
    blockers = item.get("blockers", [])
    if not isinstance(blockers, list) or not all(map(has_text, blockers)):
        raise ValueError(f"{item_id}: blockers must list concrete issues")
    # A strong hook or attractive shot cannot compensate for wrong facts or captions.
    below = [
        axis for axis, rating in ratings.items()
        if rating["score"] < (PRODUCTION_MINIMUM if scene_review else
                              4 if axis in ("factual_accuracy", "text_accuracy", "added_value") else 3)
    ]
    average = sum(rating["score"] for rating in ratings.values()) / len(ratings)
    if item["kind"] == "video_quality":
        average = short_quality.weighted({k: x["score"] for k, x in ratings.items()})
        item = {**item, "weights_percent": short_quality.WEIGHTS, "weighted_score": average}
    if gated and item["kind"] == "virality":
        # Keep external evidence gaps visible without scoring the same signal twice.
        checks = item.get("checks")
        if not isinstance(checks, dict) or set(checks) != set(SHORT_CHECKS):
            raise ValueError(f"{item_id}: supply all Shorts checks: {', '.join(SHORT_CHECKS)}")
        for key, check in checks.items():
            allowed = ("reviewed", "revise")
            if key in ("hook_comparison", "channel_history"):
                allowed += ("unavailable",)
            if key == "practical_details":
                allowed += ("not_applicable",)
            if (not isinstance(check, dict) or check.get("status") not in allowed
                    or not has_text(check.get("evidence"))):
                raise ValueError(f"{item_id}/{key}: supply status {allowed} and evidence or reason")
            if check["status"] == "revise":
                blockers = [*blockers, f"{key}: {check['evidence']}"]
        points = {k: ratings[k]["score"] * w for k, w in VIRALITY_WEIGHTS.items()}
        average = sum(points.values()) / 100
        item = {**item, "weights_percent": VIRALITY_WEIGHTS, "weighted_score": average,
                "contributions": {k: v / 100 for k, v in points.items()}, "blockers": blockers}
    if gated:
        below = [axis for axis, rating in ratings.items()
                 if rating["score"] < (SHORT_MINIMUM if axis in ("hook", "first_three_seconds") else 4)]
        if average < SHORT_MINIMUM:
            blockers = [*blockers, f"{item['kind']} average {average:g} below {SHORT_MINIMUM}"]
            item = {**item, "blockers": blockers}
    status = "revise" if below or blockers else "ready_for_review"
    if status == "revise" and not has_text(item.get("retest")):
        raise ValueError(f"{item_id}: specify a correction and a retest")
    return {**item, "status": status, "below_floor": below,
            # All weighted results are multiples of .025. Preserve the third decimal.
            "average": average if gated and item["kind"] in ("virality", "video_quality") else round(average, 2)}


def summarize(ledger, previous=None, render_sha256=None):
    if not all(has_text(ledger.get(key)) for key in ("audience", "scope")):
        raise ValueError("State the audience and selected review scope")
    short = str(ledger.get("format", "")).strip().lower() in ("short", "shorts", "youtube shorts")
    if not short and any(item["kind"] == "virality" for item in ledger["artifacts"]):
        raise ValueError("Use format short for the three Shorts scores")
    rows = [assess_item(item, short) for item in ledger["artifacts"]]
    if short:
        stage = ledger.get("stage")
        if stage not in ("script", "master"):
            raise ValueError("Shorts require stage script or master")
        # One ledger per Short prevents a strong episode masking a weak one.
        voice = "script" if stage == "script" or ledger.get("voiceless") is True else "narration"
        for kind in (voice, "virality", "video_quality"):
            matches = [row for row in rows if row["kind"] == kind]
            if len(matches) != 1 or matches[0]["state"] != "scored":
                raise ValueError(f"Supply one scored {kind} per Short")
        if not render_sha256 or ledger.get("render_sha256") != render_sha256:
            raise ValueError("Shorts require the SHA-256 of the exact script or master via --render")
    if not rows or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Supply a nonempty inventory of unique artifact IDs")
    scene_ids = [row["id"] for row in rows if row["kind"] in SCENE_3D_AXES]
    if scene_ids and (render_sha256 is None or ledger.get("render_sha256") != render_sha256):
        raise ValueError("Scene reviews require the SHA-256 of the reviewed render supplied with --render")
    previous_required = previous.get("required_ids", []) if previous else []
    if "required_ids" in ledger or previous_required or scene_ids:
        required = ledger.get("required_ids", previous_required or scene_ids)
        if not isinstance(required, list) or not required or not all(map(has_text, required)):
            raise ValueError("required_ids must list the expected review IDs")
        if len(set(required)) != len(required):
            raise ValueError("required_ids must be unique")
        # Keep planned review windows visible on every rerender of this scope.
        required = list(dict.fromkeys([*previous_required, *required, *scene_ids]))
        missing = sorted(set(required) - {row["id"] for row in rows})
        if missing:
            raise ValueError(f"Missing required reviews: {', '.join(missing)}")
        ledger = {**ledger, "required_ids": required}
    if previous:
        if any(ledger[key] != previous[key] for key in ("scope", "audience")):
            raise ValueError("Keep the audience and scope stable when comparing scores")
        earlier = {row["id"]: row for row in previous["artifacts"]}
        for row in rows:
            old = earlier.get(row["id"])
            if old is None:
                continue
            if old["kind"] != row["kind"]:
                raise ValueError(f"{row['id']}: keep the artifact kind stable")
            if row["state"] == old["state"] == "scored":
                if row["kind"] in SCENE_3D_AXES and set(row["ratings"]) != set(old["ratings"]):
                    raise ValueError(f"{row['id']}: keep the applicable axes stable for the retest")
                row["axis_change"] = {
                    axis: rating["score"] - old["ratings"][axis]["score"] for axis, rating in row["ratings"].items()
                }
            if row["kind"] in SCENE_3D_AXES:
                # A repeat render must resolve a regression even if the previous pass had the same defect.
                targets = dict(old.get("regression_targets", {}))
                for axis, change in row.get("axis_change", {}).items():
                    if change < 0:
                        targets[axis] = max(targets.get(axis, 0), old["ratings"][axis]["score"])
                targets = {axis: score for axis, score in targets.items()
                           if row.get("ratings", {}).get(axis, {}).get("score", 0) < score}
                if targets:
                    row["regression_targets"] = targets
                    if row["state"] == "scored":
                        if targets.keys() - row["ratings"].keys():
                            raise ValueError(f"{row['id']}: keep unresolved regression axes in the retest")
                        row["status"] = "revise"
    counts = {state: sum(row["status"] == state for row in rows)
              for state in ("ready_for_review", "revise", "pending", "not_generated", "not_applicable")}
    if short:
        passed = all(row["status"] == "ready_for_review" for row in rows)
        ledger = {**ledger, "short_gate": "pass" if passed else "revise", "minimum": SHORT_MINIMUM}
    return {**ledger, "artifacts": rows, "counts": counts}


def retest_checklist(report):
    lines = ["# Artifact retests", ""]
    for row in report["artifacts"]:
        regressed = row.get("regression_targets", [
            axis for axis, change in row.get("axis_change", {}).items() if change < 0
        ])
        if row["status"] == "pending":
            lines.append(f"- [ ] {row['id']} — pending. {row['reason']}")
        elif row["status"] == "revise" or (row["status"] == "ready_for_review" and regressed):
            # A chapter can regress and still be above the package scoring floor.
            axes = list(dict.fromkeys([*row["below_floor"], *regressed]))
            reasons = [f"{axis} ({row['ratings'][axis]['score']}/5)" for axis in axes]
            reasons.extend(row.get("blockers", []))
            lines.append(f"- [ ] {row['id']} — {', '.join(reasons)}. Evidence: {row['evidence']}")
            for axis in axes:
                lines.append(f"  - {axis}: {row['ratings'][axis]['observation']}")
            for axis, target in row.get("regression_targets", {}).items():
                lines.append(f"  - Restore {axis} to {target}/5.")
            retest = row.get("retest") or "Compare this range with the retained version before replacing it."
            lines.append(f"  - Retest: {retest}")
    if len(lines) == 2:
        lines.append("No open retests.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--render", type=Path, help="Verify the exact Short script, proof or master.")
    parser.add_argument("--short", action="store_true", help="Require all three Shorts scores for this exact file.")
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--retests", type=Path, help="Write a Markdown checklist of deficits, pending reviews, and regressions.")
    args = parser.parse_args()
    try:
        ledger = json.loads(args.ledger.read_text(encoding="utf-8-sig"))
        if args.short:
            ledger["format"] = "short"
        previous = json.loads(args.previous.read_text(encoding="utf-8-sig")) if args.previous else None
        render_sha256 = None
        if args.render:
            with args.render.open("rb") as stream:
                render_sha256 = file_digest(stream, "sha256").hexdigest()
        if str(ledger.get("format", "")).strip().lower() in ("short", "shorts", "youtube shorts"):
            if not args.render:
                raise ValueError("Shorts require --render")
            if not any(row.get("kind") == "video_quality" for row in ledger["artifacts"]):
                raise ValueError("Supply one scored video_quality per Short")
            short_quality.evidence(ledger, args.ledger.parent, render_sha256, args.render)
        report = summarize(ledger, previous, render_sha256)
        if args.retests and (args.retests.exists() or args.retests.resolve() == args.out.resolve()):
            raise ValueError("Use a separate new file for the retest checklist")
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        if args.retests:
            with args.retests.open("x", encoding="utf-8") as stream:
                stream.write(retest_checklist(report))
    except (KeyError, TypeError, ValueError, AttributeError, OSError) as error:
        parser.exit(1, f"Artifact review failed: {error}\n")
    print(", ".join(f"{count} {state}" for state, count in report["counts"].items()))
    if report.get("short_gate") == "revise":
        parser.exit(2, "Short requires revision and rescoring before proceeding.\n")


if __name__ == "__main__":
    main()
