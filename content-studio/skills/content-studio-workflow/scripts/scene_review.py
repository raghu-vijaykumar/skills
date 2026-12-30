"""Evidence requirements for authored storyboards. Never infer quality from file presence."""
import hashlib
import json


FLOOR = 4.5
AXES = {
    "story": "source_fidelity progression added_value variety clarity cognitive_load depth example rehook emotion retention",
    "dialogue": "natural_language scene_fit question_answer speakability",
    "picture": "composition continuity anatomy visual_storytelling camera_transition light_colour metaphor image_only acting",
    "timing": "pacing sound_design",
    "arc": "opening_hook central_answer payoff ending_question",
}


def blank(group):
    return {"scores": dict.fromkeys(AXES[group].split()), "evidence": ""}


def template(plan, stamp, lines):
    rows = []
    for page, scene in enumerate(plan["scenes"], 1):
        spoken = [line for who, line in lines(scene) if who]
        row = {"page": page, "id": scene["id"], "retell": "",
               "story": blank("story"), "picture": blank("picture"), "timing": blank("timing")}
        if spoken:
            row["dialogue"] = dict(blank("dialogue"), quote="")
        else:
            row["silent_reason"] = scene["silent_reason"]
        rows.append(row)
    return dict(version=1, storyboard=stamp, reviewer="", method="", arc=blank("arc"), scenes=rows)


def detail(value):
    return (isinstance(value, str) and len(value.strip()) >= 10
            and value.strip().lower() not in {"not applicable", "to be reviewed"})


def evaluate(card, plan, stamp, lines):
    expected = template(plan, stamp, lines)
    if not isinstance(card, dict) or card.get("version") != 1 or card.get("storyboard") != stamp:
        raise ValueError("Stale scene scores. Review this revision of the storyboard.")
    rows = card.get("scenes")
    if not isinstance(rows, list) or len(rows) != len(expected["scenes"]):
        raise ValueError("Score every storyboard scene in order")
    issues, values = [], []
    if (not isinstance(card.get("reviewer"), str) or not card["reviewer"].strip()
            or card.get("method") not in ("separate-passes", "blind")):
        issues.append("identify reviewer and review method")

    def check(key, group, record):
        if not isinstance(record, dict) or not detail(record.get("evidence")):
            issues.append(f"{key}/{group}: missing evidence")
        scores = record.get("scores") if isinstance(record, dict) else None
        if not isinstance(scores, dict) or set(scores) != set(AXES[group].split()):
            issues.append(f"{key}/{group}: incomplete rubric")
            return
        for axis, value in scores.items():
            # Only conditionally applicable tests may be omitted, with an explicit reason.
            if (axis in {"anatomy", "acting", "metaphor", "ending_question", "question_answer", "example"}
                    and isinstance(value, dict) and set(value) == {"omission"} and detail(value["omission"])):
                continue
            if type(value) not in (int, float) or not 0 <= value <= 5:
                issues.append(f"{key}/{axis}: invalid or missing")
            else:
                values.append(value)
                if value < FLOOR:
                    issues.append(f"{key}/{axis}: {value} below {FLOOR}")

    check("film", "arc", card.get("arc"))
    for row, spec, scene in zip(rows, expected["scenes"], plan["scenes"]):
        if not isinstance(row, dict) or set(row) != set(spec):
            raise ValueError(f"Missing or unexpected fields on scene {spec['id']}")
        for field in ("page", "id", "silent_reason"):
            if row.get(field) != spec.get(field):
                raise ValueError(f"Scene order, id or silence changed at {spec['id']}")
        key = spec["id"]
        if not detail(row["retell"]):
            issues.append(f"{key}: missing one-sentence retell")
        for group in ("story", "picture", "timing", "dialogue"):
            if group in spec:
                check(key, group, row[group])
        if "dialogue" in spec:
            quote = row["dialogue"].get("quote") if isinstance(row["dialogue"], dict) else None
            if quote not in [line for who, line in lines(scene) if who]:
                issues.append(f"{key}: supply an exact line from this scene")
    return {"scenes": len(rows), "ratings": len(values), "weakest": min(values, default=None),
            "issues": issues, "ready": not issues}


def review(source, pdf, stamp, lines, prepare=False):
    path = pdf.with_suffix(".scores.json")
    if path.is_symlink() or path == source:
        raise ValueError("Use a distinct local scorecard")
    plan = json.loads(source.read_text("utf-8-sig"))
    if prepare:
        # A refresh must never overwrite the baseline or backfill unreviewed scores.
        with path.open("x", encoding="utf-8") as out:
            json.dump(template(plan, stamp, lines), out, ensure_ascii=False, indent=2)
        return {"template": str(path)}
    if not path.is_file():
        raise ValueError(f"Missing scene scores. Run storyboard-review --prepare and review {path}")
    payload = path.read_bytes()
    result = evaluate(json.loads(payload.decode("utf-8-sig")), plan, stamp, lines)
    if result["issues"]:
        raise ValueError("Storyboard review open: " + " | ".join(result["issues"]))
    return dict(result, scores_sha256=hashlib.sha256(payload).hexdigest())
