#!/usr/bin/env python3
"""Pure narration planning helpers: validation, hashing, reuse, timeline fitting."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "narration" / "scripts"))
import audit_cadence


def sha256_text(text: str) -> str:
    """Stable short hash used to detect script edits between renders."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    """Write JSON atomically so an interrupted render cannot corrupt the manifest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def validate_script(spec: dict) -> list[dict]:
    """Return normalized sections or raise ValueError with a precise reason."""
    raw = spec.get("segments")
    if not isinstance(raw, list) or not raw:
        raise ValueError("script must contain a non-empty segments list")
    seen: set[str] = set()
    segments: list[dict] = []
    previous_start = -1.0
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"segment {index} must be an object")
        segment_id = str(item.get("id", "")).strip()
        text = str(item.get("text", "")).strip()
        if not segment_id:
            raise ValueError(f"segment {index} has no id")
        if segment_id in seen:
            raise ValueError(f"duplicate segment id: {segment_id}")
        if not text:
            raise ValueError(f"segment {segment_id} has no text")
        try:
            start = float(item["start"])
            end = float(item["end"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"segment {segment_id} needs numeric start and end") from error
        if start < 0:
            raise ValueError(f"segment {segment_id} starts before zero")
        if end <= start:
            raise ValueError(f"segment {segment_id} ends before it starts")
        if start < previous_start:
            raise ValueError("segments must be ordered by start time")
        seen.add(segment_id)
        previous_start = start
        segments.append(
            {"id": segment_id, "start": start, "end": end, "text": text}
        )
    for row, key in zip(segments, audit_cadence.paragraphs(raw)):
        row["paragraph"] = key
    return segments


def mixed_kannada_latin_ids(segments: list[dict]) -> list[str]:
    """Flag Kannada cues whose Latin tokens need a pronunciation review."""
    return [
        segment["id"]
        for segment in segments
        if any("\u0c80" <= char <= "\u0cff" for char in segment["text"])
        and any("A" <= char <= "Z" or "a" <= char <= "z" for char in segment["text"])
    ]


def is_reusable(
    entry: dict | None, text: str, params: dict, audio_path: Path
) -> bool:
    """A segment can be reused only when text, settings, and audio all match."""
    if not entry or not audio_path.is_file():
        return False
    return entry.get("text_hash") == sha256_text(text) and entry.get("params") == params


def paragraph_starts(segments, durations, edges, breath):
    """Place each thought as a unit at 1x within all reviewed visual windows."""
    keys = audit_cadence.paragraphs(segments)
    starts = {}
    i = 0
    last_voice = None
    last_file_end = 0.0
    while i < len(segments):
        j = i
        offsets = []
        offset = 0.0
        earliest, latest = last_file_end, float("inf")
        while j < len(segments) and keys[j] == keys[i]:
            row = segments[j]
            name = row["id"]
            length = durations[name]
            head = edges[name]["first"]
            if j == i and last_voice is not None:
                earliest = max(earliest, last_voice + 1.0 - head)
            if j > i:
                prev = segments[j - 1]["id"]
                # Count quiet already recorded on either side toward the breath.
                offset += max(durations[prev], edges[prev]["last"] + breath - head)
            earliest = max(earliest, row["start"] - offset)
            latest = min(latest, row["end"] - length - offset)
            offsets.append((name, offset))
            j += 1
        if earliest > latest + .001:
            raise ValueError(f"paragraph {keys[i]} cannot fit at 1.0x within visual windows; "
                             "regroup, rewrite or review new windows together")
        for name, offset in offsets:
            starts[name] = earliest + offset
        last_voice = starts[name] + edges[name]["last"]
        last_file_end = starts[name] + durations[name]
        i = j
    return starts


def fit_timeline(
    segments: list[dict],
    durations: dict[str, float],
    video_seconds: float,
    max_tempo: float = 1.12,
    gap: float = 0.3,
    fit_slot: bool = False,
    min_tempo: float = 0.88,
    strict_scene_slots: bool = False,
    edges: dict | None = None,
) -> list[dict]:
    """Place sections; strict mode preserves 1x pace and rejects visual spill."""
    if max_tempo < 1.0:
        raise ValueError("max_tempo must be at least 1.0")
    if not 0 < min_tempo <= 1.0:
        raise ValueError("min_tempo must be greater than 0 and at most 1.0")
    if gap < 0:
        raise ValueError("gap must not be negative")
    starts = {}
    if edges is not None or any("paragraph" in row for row in segments):
        if edges is None:
            edges = {k: {"first": 0, "last": length} for k, length in durations.items()}
        starts = paragraph_starts(segments, durations, edges, gap)
        strict_scene_slots = True
    placed: list[dict] = []
    cursor = 0.0
    for index, segment in enumerate(segments):
        natural = float(durations[segment["id"]])
        if not 0 < natural < float("inf"):
            raise ValueError(f"{segment['id']}: generated audio duration is invalid")
        if strict_scene_slots:
            # A scene boundary is a hard end for the spoken cue. Rewriting and
            # resynthesizing the text is preferable to speeding up a good take.
            start = starts.get(segment["id"], segment["start"])
            end = start + natural
            deadline = segment["end"]
            next_start = segments[index + 1]["start"] if index + 1 < len(segments) else video_seconds
            if end > deadline + 0.05:
                raise ValueError(
                    f"{segment['id']}: 1.0x audio ends at {end:.3f}s, after visual "
                    f"end {deadline:.3f}s; shorten the script and resynthesize"
                )
            if not starts and index + 1 < len(segments) and end + gap > next_start + 0.05:
                raise ValueError(f"{segment['id']}: 1.0x audio leaves less than {gap:.2f}s before the next cue")
            if end > video_seconds + 0.05:
                raise ValueError(f"{segment['id']}: 1.0x audio exceeds the video")
            word_count = len(segment.get("text", "").split())
            placed.append({
                "id": segment["id"], "paragraph": segment.get("paragraph"),
                "user_slot": [segment["start"], deadline],
                "natural_seconds": round(natural, 3), "tempo": 1.0,
                "start": round(start, 3), "end": round(end, 3),
                "slot_seconds": round(deadline - start, 3),
                "word_count": word_count,
                "delivered_wps": round(word_count / natural, 3) if word_count else None,
                "pace_delta_seconds": round(natural - (deadline - start), 3),
                "overrun_seconds": 0.0, "needs_review": False,
            })
            continue
        start = max(segment["start"], cursor)
        next_start = (
            segments[index + 1]["start"]
            if index + 1 < len(segments)
            else video_seconds
        )
        available = max(next_start - start - gap, 0.1)
        slot_seconds = segment["end"] - segment["start"]
        if fit_slot:
            # The authored slot represents the approved spoken pace. Stretch
            # only within the reviewed range and report any unfilled slot.
            tempo = max(min_tempo, min(natural / slot_seconds, max_tempo))
        else:
            tempo = min(natural / available, max_tempo) if natural > available else 1.0
        duration = natural / tempo
        end = start + duration
        overrun = max(0.0, end - (next_start - gap))
        pace_delta = duration - slot_seconds if fit_slot else 0.0
        word_count = len(segment.get("text", "").split())
        placed.append(
            {
                "id": segment["id"],
                "user_slot": [segment["start"], segment["end"]],
                "natural_seconds": round(natural, 3),
                "tempo": round(tempo, 4),
                "start": round(start, 3),
                "end": round(end, 3),
                "slot_seconds": round(slot_seconds, 3),
                "word_count": word_count,
                "delivered_wps": round(word_count / duration, 3) if word_count else None,
                "pace_delta_seconds": round(pace_delta, 3),
                "overrun_seconds": round(overrun, 3),
                "needs_review": bool(overrun > 0.05 or abs(pace_delta) > 0.05),
            }
        )
        cursor = end + gap
    return placed


def timeline_summary(placed: list[dict], video_seconds: float) -> dict:
    if not placed:
        raise ValueError("no placed segments")
    end = max(item["end"] for item in placed)
    return {
        "video_seconds": round(video_seconds, 3),
        "narration_seconds": round(end, 3),
        "mix_seconds": round(max(video_seconds, end + 0.4), 3),
        "overrun_total": round(sum(item["overrun_seconds"] for item in placed), 3),
        "max_narration_gap_seconds": round(max(
            placed[0]["start"],
            max(0.0, video_seconds - placed[-1]["end"]),
            *(max(0.0, right["start"] - left["end"])
              for left, right in zip(placed, placed[1:])),
        ), 3),
        "review": [
            {
                "id": item["id"],
                "natural_seconds": item["natural_seconds"],
                "tempo": item["tempo"],
                "pace_delta_seconds": item["pace_delta_seconds"],
                "overrun_seconds": item["overrun_seconds"],
            }
            for item in placed
            if item["needs_review"]
        ],
    }


def picture_mix_seconds(placed: list[dict], video_seconds: float) -> float:
    """End picture-backed audio with the picture without clipping spoken cues."""
    if not placed:
        raise ValueError("no placed segments")
    if max(float(item["end"]) for item in placed) > video_seconds + 0.001:
        raise ValueError("spoken voice extends past the picture")
    return round(video_seconds, 3)
