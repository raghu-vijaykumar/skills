#!/usr/bin/env python3
"""Bind a scored narration story review to the exact script and picture review.

The scores are editorial judgments. This gate checks that every cue was placed
in a chapter, the judgments have evidence, and weak or stale reviews stop before
voice synthesis. It cannot judge whether the words are true or interesting.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

# Direct CLI calls and importlib-based tests both resolve the sibling checker.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene_review


AXES = ("creator_truth", "story_progress", "added_value", "variety",
        "scene_fit", "natural_language", "opening_hook")
CHAPTER_FIELDS = ("viewer_question", "new_information",
                  "experience_or_mechanism", "payoff", "evidence")
VALUE_KINDS = {"fact", "folklore", "experience", "story", "humour", "explanation", "advice"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chapter_groups(segments: list[dict]) -> list[dict]:
    """Keep each contiguous chapter together without inventing story claims."""
    groups = []
    seen_labels = {}
    current_label = None
    for segment in segments:
        label = str(segment.get("chapter") or "story").strip() or "story"
        if label != current_label:
            current_label = label
            seen_labels[label] = seen_labels.get(label, 0) + 1
            identifier = label if seen_labels[label] == 1 else f"{label}-{seen_labels[label]}"
            groups.append({"id": identifier, "cue_ids": []})
        groups[-1]["cue_ids"].append(str(segment["id"]))
    return groups


def prepare(script: dict, script_hash: str, scene_hash: str,
            screen_hash: str, context_hash: str, picture_hash: str) -> dict:
    """Create an unscored review with exact input bindings and all cue IDs."""
    chapters = []
    for group in chapter_groups(script["segments"]):
        chapters.append({**group, **{field: "" for field in CHAPTER_FIELDS},
                         "comparison_to_strongest": "",
                         "research_attempt": "",
                         "research_outcome": "pending",
                         "research_sources": [],
                         "research_note": ""})
    return {
        "script_sha256": script_hash,
        "scene_review_sha256": scene_hash,
        "narrative_screen_sha256": screen_hash,
        "creator_context_sha256": context_hash,
        "picture_sha256": picture_hash,
        "creator_context": "",
        "language_plan": "",
        "strongest_chapter": "",
        "cue_value": [{"id": str(cue["id"]), "kind": "", "adds": ""}
                      for cue in script["segments"]],
        "chapters": chapters,
        "ratings": {axis: {"score": None, "evidence": "", "cue_ids": []}
                    for axis in AXES},
        "unresolved": [],
    }


def audit(script: dict, scene: dict, screen: dict, review: dict, *,
          script_hash: str, scene_hash: str, screen_hash: str,
          context_hash: str, review_root: Path | None = None,
          min_average: float = 4.5) -> dict:
    """Fail incomplete, stale, low-scoring or unresolved script reviews."""
    errors = []
    if not isinstance(review, dict):
        return {"status": "fail", "average": None,
                "errors": ["scorecard must be a JSON object"], "scores": {}}
    segments = script.get("segments")
    if not isinstance(segments, list) or not segments:
        return {"status": "fail", "average": None,
                "errors": ["script needs nonempty segments"], "scores": {}}
    cue_ids = [str(item.get("id") or "") for item in segments]
    if not all(cue_ids) or len(set(cue_ids)) != len(cue_ids):
        errors.append("script cue IDs must be nonempty and unique")
    # A paragraph follows one thought across cuts. Reopening it strands the answer.
    seen_paragraphs = set()
    previous = None
    for cue in segments:
        paragraph = cue.get("paragraph")
        if not isinstance(paragraph, str) or not paragraph.strip():
            errors.append(f"cue {cue.get('id')} needs a nonempty paragraph ID")
            continue
        paragraph = paragraph.strip()
        if paragraph != previous and paragraph in seen_paragraphs:
            errors.append(f"paragraph {paragraph} must be contiguous")
        seen_paragraphs.add(paragraph)
        previous = paragraph
    picture_hash = str(script.get("source_sha256") or scene.get("picture_sha256") or "")
    if review.get("script_sha256") != script_hash:
        errors.append("scorecard does not match the exact script")
    if review.get("scene_review_sha256") != scene_hash:
        errors.append("scorecard does not match the exact scene review")
    if review.get("narrative_screen_sha256") != screen_hash:
        errors.append("scorecard does not match the exact narrative screen")
    if review.get("creator_context_sha256") != context_hash:
        errors.append("scorecard does not match the latest creator context")
    if review.get("picture_sha256") != picture_hash:
        errors.append("scorecard does not match the reviewed picture")
    if (screen.get("status") != "pass" or screen.get("findings") != []
            or screen.get("cue_count") != len(cue_ids)
            or screen.get("script_sha256") != script_hash
            or screen.get("creator_context_sha256") != context_hash):
        errors.append("narrative screen is failed, incomplete or stale")
    errors.extend(scene_review.validate(scene, script, script_hash,
                                        picture_hash, review_root))
    for field in ("creator_context", "language_plan"):
        if not str(review.get(field) or "").strip():
            errors.append(f"scorecard needs {field}")

    chapters = review.get("chapters")
    if not isinstance(chapters, list) or not chapters:
        errors.append("scorecard needs chapter reviews")
        chapters = []
    flattened = []
    sourced_ids = set()
    names = []
    for index, chapter in enumerate(chapters):
        if not isinstance(chapter, dict):
            errors.append(f"chapter {index + 1} must be an object")
            names.append("")
            continue
        name = str(chapter.get("id") or "").strip()
        names.append(name)
        ids = chapter.get("cue_ids")
        if not name or not isinstance(ids, list) or not ids:
            errors.append(f"chapter {index + 1} needs an ID and cue IDs")
            continue
        flattened.extend(ids)
        for field in CHAPTER_FIELDS:
            if not str(chapter.get(field) or "").strip():
                errors.append(f"{name}: missing {field}")
        # Require inspectable research even when the best editorial choice is
        # no narration. URL syntax cannot prove that a source supports a claim.
        if not str(chapter.get("research_attempt") or "").strip():
            errors.append(f"{name}: record the internet research attempt")
        outcome = chapter.get("research_outcome")
        if outcome not in ("sourced", "no_relevant_source", "not_applicable"):
            errors.append(f"{name}: research outcome is pending or invalid")
        sources = chapter.get("research_sources")
        if not isinstance(sources, list):
            errors.append(f"{name}: research sources must be an array")
            sources = []
        if outcome == "sourced" and not sources:
            errors.append(f"{name}: sourced research needs a supporting URL")
        if outcome in ("no_relevant_source", "not_applicable") and not str(
                chapter.get("research_note") or "").strip():
            errors.append(f"{name}: explain why no source claim is used")
        for source in sources:
            if not isinstance(source, dict):
                errors.append(f"{name}: each research source must be an object")
                continue
            url = str(source.get("url") or "").strip()
            parsed = urlsplit(url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                errors.append(f"{name}: research source needs a direct URL")
            for field in ("supports", "version_or_date"):
                if not str(source.get(field) or "").strip():
                    errors.append(f"{name}: research source needs {field}")
            linked_cues = source.get("cue_ids")
            if not isinstance(linked_cues, list) or not linked_cues or any(
                    cue_id not in ids for cue_id in linked_cues):
                errors.append(f"{name}: research source must cite chapter cue IDs")
            elif outcome == "sourced":
                sourced_ids.update(str(cue_id) for cue_id in linked_cues)
    # Chapter averages hide single throwaway lines. Require an explicit
    # contribution per cue, including in languages the phrase screen misses.
    rows = review.get("cue_value")
    if (not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows)
            or [row.get("id") for row in rows] != cue_ids):
        errors.append("cue_value must cover every cue once in script order")
    else:
        seen = set()
        visible = {str(item.get("id")): str(item.get("visual_description", ""))
                   for item in scene.get("cues", []) if isinstance(item, dict)}
        for row, cue in zip(rows, segments):
            key, kind, adds = row["id"], row.get("kind"), row.get("adds")
            if not isinstance(kind, str) or kind not in VALUE_KINDS:
                errors.append(f"{key}: rewrite or omit a cue without a viewer benefit")
            elif kind in ("fact", "folklore") and key not in sourced_ids:
                errors.append(f"{key}: link the fact or folklore to a chapter source")
            note = " ".join(adds.casefold().split()) if isinstance(adds, str) else ""
            copies = (" ".join(value.casefold().split())
                      for value in (str(cue.get("text", "")), visible.get(key, "")))
            if not note or note in seen or note in copies:
                errors.append(f"{key}: explain what this line adds beyond the picture")
            seen.add(note)
    if flattened != cue_ids:
        errors.append("chapters must cover every cue once in script order")
    if len(names) != len(set(names)):
        errors.append("chapter IDs must be unique")
    if len(chapters) > 1:
        strongest = str(review.get("strongest_chapter") or "").strip()
        if strongest not in names:
            errors.append("name the strongest chapter for comparison")
        for chapter in chapters:
            if not isinstance(chapter, dict):
                continue
            if chapter.get("id") != strongest and not str(
                    chapter.get("comparison_to_strongest") or "").strip():
                errors.append(f"{chapter.get('id')}: compare with the strongest chapter")

    ratings = review.get("ratings")
    if not isinstance(ratings, dict):
        ratings = {}
    scores = {}
    for axis in AXES:
        item = ratings.get(axis)
        if not isinstance(item, dict):
            errors.append(f"missing {axis} rating")
            continue
        score = item.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 1 <= score <= 5:
            errors.append(f"{axis}: score must be 1–5")
            continue
        scores[axis] = float(score)
        floor = 4.5  # Each chapter criterion must clear the floor independently.
        if score < floor:
            errors.append(f"{axis}: score below the {floor} axis floor")
        if not str(item.get("evidence") or "").strip():
            errors.append(f"{axis}: evidence is missing")
        examples = item.get("cue_ids")
        if not isinstance(examples, list) or not examples or any(
                cue_id not in cue_ids for cue_id in examples):
            errors.append(f"{axis}: cite reviewed cue IDs")
        elif axis == "opening_hook" and not {cue_ids[0], cue_ids[-1]}.issubset(examples):
            errors.append("opening_hook: cite the first and last cues to assess the promise and payoff")
    # Display rounding must never promote a near miss to a pass.
    min_average = max(4.5, min_average)
    average = math.fsum(scores.values()) / len(AXES) if len(scores) == len(AXES) else None
    if average is not None and average < min_average:
        errors.append(f"overall {average:g}/5 is below {min_average:.2f}/5")
    unresolved = review.get("unresolved")
    if not isinstance(unresolved, list):
        errors.append("unresolved must be an array")
    elif unresolved:
        errors.append("resolve all factual, scene and editorial findings before synthesis")
    return {
        "status": "fail" if errors else "pass",
        "average": average,
        "scores": scores,
        "cue_count": len(cue_ids),
        "chapter_count": len(chapters),
        "errors": errors,
        "limitation": "A complete scorecard cannot prove creative quality or spoken delivery; listen to pilot, full voice and encoded video.",
    }


def input_binding(path: Path, folder: Path) -> dict:
    # Keep a moved review package usable, including across Windows volumes.
    try:
        name = os.path.relpath(path.resolve(), folder.resolve())
    except ValueError:
        name = str(path.resolve())
    return {"path": name, "sha256": sha256(path)}


def verify_for_voice(script_path: Path, report_path: Path) -> None:
    """Recheck live evidence before generating or reusing production speech."""
    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))

    report = read(report_path)
    if report.get("status") != "pass" or report.get("script_sha256") != sha256(script_path):
        raise ValueError("missing, failed or stale script review")
    paths = {}
    for key in ("review", "scene_review", "narrative_screen", "creator_context"):
        binding = report["inputs"][key]
        path = (report_path.parent / binding["path"]).resolve()
        if sha256(path) != binding["sha256"]:
            raise ValueError(f"stale {key}")
        paths[key] = path
    result = audit(read(script_path), read(paths["scene_review"]),
                   read(paths["narrative_screen"]), read(paths["review"]),
                   script_hash=sha256(script_path), scene_hash=sha256(paths["scene_review"]),
                   screen_hash=sha256(paths["narrative_screen"]),
                   context_hash=sha256(paths["creator_context"]),
                   review_root=paths["scene_review"].parent)
    if result["status"] != "pass":
        raise ValueError(", ".join(result["errors"]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "check"):
        command = sub.add_parser(name)
        command.add_argument("--script", required=True, type=Path)
        command.add_argument("--scene-review", required=True, type=Path)
        command.add_argument("--narrative-screen", required=True, type=Path)
        command.add_argument("--creator-context", required=True, type=Path)
        command.add_argument("--out", required=True, type=Path)
        if name == "check":
            command.add_argument("--review", required=True, type=Path)
            command.add_argument("--min-average", type=float, default=4.5)
    args = parser.parse_args()
    script = json.loads(args.script.read_text(encoding="utf-8-sig"))
    scene = json.loads(args.scene_review.read_text(encoding="utf-8"))
    screen = json.loads(args.narrative_screen.read_text(encoding="utf-8"))
    script_hash, scene_hash = sha256(args.script), sha256(args.scene_review)
    screen_hash = sha256(args.narrative_screen)
    context_hash = sha256(args.creator_context)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.action == "prepare":
        if args.out.exists():
            parser.error("refusing to overwrite an existing editorial review")
        report = prepare(script, script_hash, scene_hash, screen_hash, context_hash,
                         str(scene.get("picture_sha256") or ""))
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
        print(f"pending editorial review: {args.out}")
        return 0
    review = json.loads(args.review.read_text(encoding="utf-8"))
    report = audit(script, scene, screen, review, script_hash=script_hash,
                   scene_hash=scene_hash, screen_hash=screen_hash,
                   context_hash=context_hash,
                   review_root=args.scene_review.parent,
                   min_average=args.min_average)
    report["script_sha256"] = script_hash
    report["inputs"] = {key: input_binding(getattr(args, key), args.out.parent)
                        for key in ("review", "scene_review", "narrative_screen", "creator_context")}
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    print(f"narration script {report['status']}: {report['average']}/5; "
          f"{len(report['errors'])} findings; {args.out}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
