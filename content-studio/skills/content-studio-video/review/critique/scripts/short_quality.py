"""Validate evidence independently of the editor's overall impression."""
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

WEIGHTS = dict(stability=20, level=15, sharpness=15, pan=15, framing=10,
               exposure=10, visibility=5, relevance=5, continuity=5)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def weighted(scores):
    if set(scores) != set(WEIGHTS) or any(type(x) not in (int, float) or
            not 1 <= x <= 5 or x * 2 % 1 for x in scores.values()):
        raise ValueError("Rate all nine picture axes in half points from 1 to 5")
    return sum(scores[k] * w for k, w in WEIGHTS.items()) / 100


def require_text(row, *keys):
    for key in keys:
        if not isinstance(row.get(key), str) or not row[key].strip():
            raise ValueError(f"Missing review evidence: {key}")


def research(ledger, script=None):
    if ledger.get("genre") not in ("travel", "other"):
        raise ValueError("Declare genre travel or other")
    if ledger["genre"] != "travel":
        return
    places = ledger.get("stops")
    notes = ledger.get("research", {})
    if not isinstance(places, list) or not places or set(places) != set(notes):
        raise ValueError("Research each travel stop before recording")
    for place, note in notes.items():
        require_text(note, "fact", "source", "line", "cue", "viewer_gain")
        if script is not None and " ".join(note["line"].split()) not in " ".join(script.split()):
            raise ValueError(f"{place}: researched line missing from the reviewed script")
        url = urlparse(note["source"])
        if url.scheme not in ("https", "http") or not url.hostname:
            raise ValueError(f"{place}: cite a verified landmark reference")
        if note["gain_type"] not in ("history", "context", "tip", "experience"):
            raise ValueError(f"{place}: visual description alone adds no viewer value")


def evidence(ledger, root, target, artifact=None):
    """Verify all report fingerprints, time coverage and per-range review decisions."""
    script = None
    if ledger["stage"] == "script" and ledger.get("genre") == "travel":
        script = artifact.read_text(encoding="utf-8-sig")
        if artifact.suffix.lower() == ".json":
            script = json.dumps(json.loads(script), ensure_ascii=False)
    research(ledger, script)
    item = next(x for x in ledger["artifacts"] if x["kind"] == "video_quality")
    master = ledger["stage"] == "master"
    files = item.get("scans", [])
    if not files or master and len(files) != 1:
        raise ValueError("Supply every source scan or one exact master scan")
    blocks, seen, selected, ranked = [], set(), [], []
    for ref in files:
        path = root / ref["path"]
        if digest(path) != ref["sha256"]:
            raise ValueError("Scan changed since review")
        scan = json.loads(path.read_text(encoding="utf-8-sig"))
        source = Path(scan["source"]).resolve()
        if (scan["version"] != "shorts-motion-1" or scan["fps"] != 30 or
                scan["sha256"] != (target if master else digest(source)) or source in seen):
            raise ValueError("Stale, duplicate or mismatched footage scan")
        seen.add(source)
        if not scan["ranges"] or len(scan["ranges"]) != len(ref["reviews"]):
            raise ValueError("Review every range, including rejected footage")
        cursor = 0
        for span, row in zip(scan["ranges"], ref["reviews"]):
            if span["start"] != cursor or span["end"] <= cursor:
                raise ValueError("Review coverage has gaps or overlaps")
            cursor = span["end"]
            require_text(row, "observation")
            value = weighted(row["scores"])
            tier = ("excellent" if value >= 4.8 else "usable" if value >= 4.5 else
                    "repair" if value >= 4 else "poor" if value >= 3 else "reject")
            ranked.append(dict(source=str(source), start=span["start"], end=cursor, score=value,
                               decision=row["decision"], tier=tier))
            if row["decision"] == "reject" and not master:
                ranked[-1]["tier"] = "excluded"
                continue
            if row["decision"] not in ("use", "reject", "hero", "opening", "ending"):
                raise ValueError("Unknown shot decision")
            if not isinstance(row["defects"], list):
                raise ValueError("List remaining defects, including content exclusions")
            # A measurement can be a false positive, e.g. a moving train.
            if span["flags"]:
                require_text(row, "playback_finding")
                if row.get("resolution") != "false_positive":
                    ranked[-1]["tier"] = "review"
                    blocks.append(f"{source.name} frame {span['start']}: {span['flags']}")
            featured = row["decision"] in ("opening", "hero", "ending") or (
                master and (span["start"] == 0 or cursor == scan["frames"]))
            if (row["decision"] == "reject" or row["defects"] or min(row["scores"].values()) < 4.5
                    or value < (4.8 if featured else 4.5)):
                ranked[-1]["tier"] = "excluded"
                blocks.append(f"{source.name} frame {span['start']}: {value:g}, {row['defects']}")
            selected.append(row["decision"])
        if cursor != scan["frames"]:
            raise ValueError("Review must reach the end of the footage")
    if master and not scan["timeline_sha256"]:
        raise ValueError("Scan the master against its delivery timeline")
    if not master:
        # Enumerate the approved folders independently of the editorial shortlist.
        inventory = set()
        for entry in ledger["inputs"]:
            folder = (root / entry).resolve()
            if not folder.is_dir():
                raise ValueError("Supply a camera or storyboard preview folder")
            inventory.update(f.resolve() for f in folder.rglob("*") if f.is_file() and
                             f.suffix.lower() in {".mov", ".mp4", ".m4v", ".mkv", ".avi", ".webm", ".mts", ".mxf"})
        if seen != inventory or not {"opening", "ending"} <= set(selected):
            raise ValueError("Incomplete inventory or missing opening and ending selections")
    item["ranked_ranges"] = sorted(ranked, key=lambda r: (
        r["tier"] not in ("excellent", "usable"), -r["score"]))
    item["blockers"] = list(item.get("blockers", [])) + blocks
