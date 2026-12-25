#!/usr/bin/env python3
"""Review and assemble mixed HDR/VFR camera sources.

This specialist picture-review route selects a truthful source-aware color
space before encoding. It does not claim native timeline HDR picture support.
Every source decision and cut remains pending until a human reviews it.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Resolve shared helpers from the actual skill, including installed junctions.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared"))
import task_temp


import numpy as np

VIDEO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(VIDEO / "edit" / "clip-edit" / "scripts"))
sys.path.insert(0, str(VIDEO / "edit" / "fastpan-cuts" / "scripts"))
sys.path.insert(0, str(VIDEO / "edit" / "tilt-cuts" / "scripts"))
import editing  # noqa: E402
import fastpan  # noqa: E402
import tilt  # noqa: E402

SCHEMA = "content-studio.day6-compatible-long-cut.v1"
SCAN_VERSION = 1
MIN_FREE_BYTES = 5 * 1024**3


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return value


def write_new(path: Path, value: dict) -> None:
    # Versioned evidence is immutable; reruns choose a new path or resume it.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def write_atomic(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    os.replace(temporary, path)


def probe(source: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
         str(source)], capture_output=True, text=True, encoding="utf-8",
        errors="replace")
    if result.returncode:
        raise ValueError(f"ffprobe failed for {source.name}: {result.stderr[-300:]}")
    info = json.loads(result.stdout)
    video = next((item for item in info["streams"]
                  if item.get("codec_type") == "video"), None)
    if not video:
        raise ValueError(f"No video stream in {source.name}")
    duration = float(info["format"].get("duration", 0))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"Invalid duration: {source.name}")
    rotation = int(video.get("tags", {}).get("rotate", 0))
    for side in video.get("side_data_list", []):
        if "rotation" in side:
            rotation = int(float(side["rotation"]))
            break
    width, height = int(video["width"]), int(video["height"])
    if abs(rotation) % 180 == 90:
        width, height = height, width
    tags = info["format"].get("tags", {})
    transfer = video.get("color_transfer", "unknown")
    dolby = any("dovi" in json.dumps(side).lower()
                for side in video.get("side_data_list", []))
    if dolby and transfer not in {"arib-std-b67", "smpte2084"}:
        raise ValueError(f"Dolby Vision lacks a supported HDR base layer: {source.name}")
    if transfer not in {"arib-std-b67", "smpte2084", "bt709", "smpte170m",
                        "bt470bg", "iec61966-2-1", "unknown"}:
        raise ValueError(f"Unreviewed color transfer: {source.name}: {transfer}")
    return {"duration_s": round(duration, 6), "display_width": width,
            "display_height": height, "rotation": rotation, "transfer": transfer,
            "dolby_vision": dolby,
            "live_photo_tag": any("live-photo" in key for key in tags),
            "audio": any(item.get("codec_type") == "audio" for item in info["streams"])}


def ordered(draft: Path) -> tuple[Path, list[dict]]:
    order_file = draft / ".content-studio" / "_timeline.csv"
    with order_file.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if not {"order", "new_name", "original_name"}.issubset(reader.fieldnames or []):
            raise ValueError("Capture-order CSV lacks required columns")
        rows = list(reader)
    if [int(row["order"]) for row in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("Capture-order CSV must be consecutive and ordered")
    if len({row["new_name"].casefold() for row in rows}) != len(rows):
        raise ValueError("Duplicate capture-order source name")
    for row in rows:
        for key in ("new_name", "original_name"):
            if not row[key] or Path(row[key]).name != row[key]:
                raise ValueError(f"Unsafe capture-order name: {row[key]}")
    return order_file, rows


def isolation(draft: Path, extension: str, max_seconds: float, out: Path) -> dict:
    draft = draft.resolve(strict=True)
    order_file, rows = ordered(draft)
    review_root = draft / ".content-studio" / "live-captures-review"
    entries = []
    for row in rows:
        name = row["new_name"]
        if extension != "*" and Path(name).suffix.casefold() != extension.casefold():
            continue
        source = draft / "original" / name
        target = review_root / name
        current = source if source.is_file() else target
        if not current.is_file():
            raise ValueError(f"Missing short capture: {name}")
        info = probe(current)
        if info["duration_s"] > max_seconds:
            # Mixed-camera days can contain long videos with the same extension
            # as Live Captures. Leave those in the ordered long cut.
            if extension == "*":
                continue
            raise ValueError(f"Capture exceeds isolation bound: {name}")
        entries.append({"order": int(row["order"]), "name": name,
                        "source": str(source), "review_path": str(target),
                        "sha256": digest(current), "bytes": current.stat().st_size,
                        **info})
    if not entries:
        raise ValueError("No short captures matched isolation criteria")
    manifest = {"schema": SCHEMA, "kind": "excluded-short-captures",
                "draft": str(draft), "order_file": str(order_file),
                "order_sha256": digest(order_file), "entries": entries}
    if out.exists():
        if read_json(out) != manifest:
            raise ValueError("Existing exclusion manifest differs from current sources")
        return {"excluded": len(entries), "manifest": str(out), "resumed": True}
    review_root.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        source, target = Path(entry["source"]), Path(entry["review_path"])
        if source.is_file():
            if target.exists():
                raise ValueError(f"Both source and review copy exist: {source.name}")
            os.replace(source, target)
        if digest(target) != entry["sha256"]:
            raise ValueError(f"Moved capture hash changed: {target.name}")
    write_new(out, manifest)
    return {"excluded": len(entries), "metadata_live": sum(
        entry["live_photo_tag"] for entry in entries), "manifest": str(out)}


def checked_exclusions(draft: Path, path: Path, order_file: Path) -> dict[str, dict]:
    manifest = read_json(path)
    if (manifest.get("schema") != SCHEMA
            or manifest.get("kind") != "excluded-short-captures"
            or Path(manifest.get("draft", "")).resolve() != draft
            or manifest.get("order_sha256") != digest(order_file)):
        raise ValueError("Short-capture evidence changed")
    excluded = {}
    for entry in manifest["entries"]:
        name = entry["name"]
        target = Path(entry["review_path"]).resolve()
        if (name in excluded or target.parent !=
                (draft / ".content-studio" / "live-captures-review").resolve()
                or not target.is_file() or target.stat().st_size != entry["bytes"]
                or digest(target) != entry["sha256"]):
            raise ValueError(f"Short-capture evidence is missing or changed: {name}")
        excluded[name] = entry
    return excluded


def scan_frames(source: Path, info: dict, sample_fps: int,
                tilt_sample_fps: int) -> tuple[list[dict], list[dict]]:
    # Autorotation is deliberate: horizontal motion and scene lines must be
    # measured as the viewer sees them, even when camera pixels are sideways.
    aspect = info["display_width"] / info["display_height"]
    if aspect >= 1:
        width, height = 320, max(2, round(320 / aspect / 2) * 2)
    else:
        height, width = 320, max(2, round(320 * aspect / 2) * 2)
    argv = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
            "-i", str(source), "-an", "-vf",
            f"setpts=PTS-STARTPTS,fps={sample_fps},"
            f"scale={width}:{height}:flags=fast_bilinear,format=gray",
            "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"]
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    frame_bytes = width * height
    window = np.outer(np.hanning(height), np.hanning(width))
    previous = None
    motion, roll = [], []
    index = 0
    try:
        while True:
            raw = process.stdout.read(frame_bytes)
            if not raw:
                break
            if len(raw) != frame_bytes:
                raise ValueError(f"Truncated scan frame: {source.name}")
            frame = np.frombuffer(raw, np.uint8).reshape(height, width)
            if previous is not None:
                dx, dy, peak = fastpan.phase_translation(previous, frame, window)
                motion.append({"time_s": index / sample_fps, "dx": dx, "dy": dy,
                               "peak": peak, "mean_abs_diff": float(np.mean(
                                   np.abs(previous.astype(np.float32) - frame)))})
            if index % (sample_fps // tilt_sample_fps) == 0:
                angle, coherence = tilt.estimate_roll(frame)
                roll.append({"time_s": round(index / sample_fps, 3),
                             "roll_deg": round(angle, 2),
                             "coherence": round(coherence, 3)})
            previous = frame.copy()
            index += 1
    finally:
        process.stdout.close()
        error = process.stderr.read().decode("utf-8", errors="replace")
        process.stderr.close()
        status = process.wait()
    if status:
        raise ValueError(f"Scan failed for {source.name}: {error[-300:]}")
    return motion, roll


def candidate(kind: str, identity: str, start: float, end: float,
              evidence: Path, metrics: dict) -> dict:
    return {"id": f"{kind}-{identity}", "kind": kind,
            "start_s": round(start, 3), "end_s": round(end, 3),
            "cut_start_s": round(start, 3), "cut_end_s": round(end, 3),
            "evidence": str(evidence), "evidence_sha256": digest(evidence),
            "metrics": metrics, "decision": "pending_review", "actor": "",
            "reviewer": "", "review_note": ""}


def scan_one(source: Path, stable: str, source_review: Path, scan_dir: Path,
             sample_fps: int, tilt_sample_fps: int, threshold: float) -> dict:
    info = probe(source)
    source_hash = digest(source)
    report_path = source_review / stable / "report.json"
    blur_path = source_review / stable / "review.csv"
    report = read_json(report_path)
    if report.get("source_sha256") != source_hash or not blur_path.is_file():
        raise ValueError(f"Source blur evidence is missing or stale: {source.name}")
    output = scan_dir / (source.name + ".json")
    key = {"source_sha256": source_hash, "scan_version": SCAN_VERSION,
           "blur_sha256": digest(blur_path), "sample_fps": sample_fps,
           "tilt_sample_fps": tilt_sample_fps, "tilt_threshold_deg": threshold}
    if output.is_file():
        old = read_json(output)
        if all(old.get(k) == v for k, v in key.items()):
            return old
        raise ValueError(f"Stale scan report needs a new versioned folder: {output}")
    motion, roll = scan_frames(source, info, sample_fps, tilt_sample_fps)
    width = 320 if info["display_width"] >= info["display_height"] else max(
        2, round(320 * info["display_width"] / info["display_height"] / 2) * 2)
    windows = fastpan.candidate_windows(motion, sample_fps=sample_fps,
                                        width=width, motion_threshold=0.12)
    pans = fastpan.merge_candidates(windows, source_fps=sample_fps,
                                    duration=info["duration_s"])
    tilts = tilt.group_candidates(roll, threshold_deg=threshold,
                                  sample_fps=tilt_sample_fps,
                                  fps=sample_fps, duration=info["duration_s"])
    # High-frequency jitter is advisory. A pan or follow shot can also score
    # high, so stabilization still requires a human comparison and crop check.
    deltas = np.array([row["dx"] / width for row in motion], dtype=np.float32)
    jitter = float(np.percentile(np.abs(deltas[1:] - deltas[:-1]), 95)) if len(deltas) > 2 else 0.0
    value = {**key, "source": str(source), "source_bytes": source.stat().st_size,
             "stable_name": stable, "info": info, "jitter_p95": round(jitter, 4),
             "pan_candidates": pans, "tilt_candidates": tilts,
             "motion_samples": len(motion), "tilt_samples": len(roll)}
    write_new(output, value)
    return value


def scan(draft: Path, excluded_path: Path, sample_fps: int,
         tilt_sample_fps: int, threshold: float, out: Path) -> dict:
    draft = draft.resolve(strict=True)
    if sample_fps < 2 or sample_fps > 8 or tilt_sample_fps < 1 or sample_fps % tilt_sample_fps:
        raise ValueError("Scan rates must be 2â€“8 fps and divisible by tilt sample rate")
    if not 1 <= threshold <= 44:
        raise ValueError("Tilt threshold must be 1â€“44 degrees")
    order_file, rows = ordered(draft)
    exclusions = checked_exclusions(draft, excluded_path, order_file)
    scan_dir = out.parent / "day6-scan-v001"
    scan_dir.mkdir(parents=True, exist_ok=True)
    source_review = draft / ".content-studio" / "analysis" / "source-review"
    sources = []
    for row in rows:
        name = row["new_name"]
        if name in exclusions:
            continue
        source = draft / "original" / name
        if not source.is_file():
            raise ValueError(f"Ordered source is missing: {name}")
        report = scan_one(source, row["original_name"], source_review,
                          scan_dir, sample_fps, tilt_sample_fps, threshold)
        evidence = scan_dir / (name + ".json")
        candidates = []
        with (source_review / row["original_name"] / "review.csv").open(
                newline="", encoding="utf-8-sig") as stream:
            for item in csv.DictReader(stream):
                start, end = float(item["start"]), float(item["end"])
                end = min(end, report["info"]["duration_s"])
                if 0 <= start < end:
                    candidates.append(candidate("blur", str(item["id"]), start,
                                                end,
                                                source_review / row["original_name"] / "review.csv",
                                                {"score": item.get("score", "")}))
        for kind, group in (("pan", report["pan_candidates"]),
                            ("tilt", report["tilt_candidates"])):
            for item in group:
                candidates.append(candidate(kind, str(item["id"]),
                                            item["start_s"], item["end_s"],
                                            evidence, {k: v for k, v in item.items()
                                                       if k not in {"id", "start_frame",
                                                                    "end_frame", "start_s", "end_s"}}))
        candidates.sort(key=lambda item: (item["start_s"], item["id"]))
        info = report["info"]
        needs_selection = info["duration_s"] <= 3 or info["display_height"] > info["display_width"]
        sources.append({"order": int(row["order"]), "name": name,
                        "source": str(source), "source_sha256": report["source_sha256"],
                        "source_bytes": report["source_bytes"], "info": info,
                        "scan_evidence": str(evidence), "scan_sha256": digest(evidence),
                        "source_decision": "pending_review" if needs_selection else "include",
                        "source_actor": "", "source_reviewer": "", "source_note": "",
                        "stabilize_decision": "pending_review" if report["jitter_p95"] >= .04 else "skip",
                        "stabilize_actor": "", "stabilize_reviewer": "",
                        "stabilize_note": "", "candidates": candidates})
        print(f"scanned {len(sources)}/{len(rows) - len(exclusions)}: {name}", flush=True)
    value = {"schema": SCHEMA, "kind": "source-review",
             "draft": str(draft), "order_file": str(order_file),
             "order_sha256": digest(order_file), "excluded": str(excluded_path.resolve()),
             "excluded_sha256": digest(excluded_path),
             "proposal_path": str(out.resolve()), "sources": sources}
    seal = out.with_suffix(out.suffix + ".sha256.json")
    if out.is_file():
        if read_json(out) != value or read_json(seal).get("proposal_sha256") != digest(out):
            raise ValueError("Existing source proposal differs from current scan evidence")
    else:
        write_new(out, value)
        write_new(seal, {"proposal_sha256": digest(out)})
    return {"proposal": str(out), "sources": len(sources),
            "candidates": sum(len(item["candidates"]) for item in sources),
            "source_decisions": sum(item["source_decision"] == "pending_review" for item in sources),
            "stabilize_decisions": sum(item["stabilize_decision"] == "pending_review"
                                       for item in sources)}


def kept_ranges(duration: float, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    merged = []
    for start, end in sorted(cuts):
        if not 0 <= start < end <= duration + .02:
            raise ValueError("Reviewed cut is outside source duration")
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    ranges, cursor = [], 0.0
    for start, end in merged:
        if start - cursor >= .05:
            ranges.append((cursor, start))
        cursor = end
    if duration - cursor >= .05:
        ranges.append((cursor, duration))
    return ranges


def reviewed_sources(review_path: Path) -> tuple[dict, list[dict]]:
    manifest = read_json(review_path)
    if manifest.get("schema") != SCHEMA or manifest.get("kind") != "source-review":
        raise ValueError("Unsupported source review manifest")
    proposal_path = Path(manifest.get("proposal_path", "")).resolve(strict=True)
    baseline = read_json(proposal_path)
    seal = read_json(proposal_path.with_suffix(proposal_path.suffix + ".sha256.json"))
    if seal.get("proposal_sha256") != digest(proposal_path):
        raise ValueError("Original source proposal changed after scan")
    for field in ("schema", "kind", "draft", "order_file", "order_sha256",
                  "excluded", "excluded_sha256", "proposal_path"):
        if manifest.get(field) != baseline.get(field):
            raise ValueError(f"Reviewed proposal field changed: {field}")
    if len(manifest.get("sources", [])) != len(baseline.get("sources", [])):
        raise ValueError("Reviewed source list changed")
    immutable_source = ("order", "name", "source", "source_sha256", "source_bytes",
                        "info", "scan_evidence", "scan_sha256")
    immutable_candidate = ("id", "kind", "start_s", "end_s", "evidence",
                           "evidence_sha256", "metrics")
    for selected, original in zip(manifest["sources"], baseline["sources"]):
        if any(selected.get(key) != original.get(key) for key in immutable_source):
            raise ValueError("Reviewed source metadata changed")
        if len(selected.get("candidates", [])) != len(original["candidates"]):
            raise ValueError("Reviewed candidate list changed")
        for chosen, detected in zip(selected["candidates"], original["candidates"]):
            if any(chosen.get(key) != detected.get(key) for key in immutable_candidate):
                raise ValueError(f"Detector candidate changed: {detected['id']}")
    draft = Path(manifest["draft"]).resolve(strict=True)
    order_file, rows = ordered(draft)
    if manifest.get("order_sha256") != digest(order_file):
        raise ValueError("Capture order changed after review")
    excluded_path = Path(manifest["excluded"]).resolve(strict=True)
    if manifest.get("excluded_sha256") != digest(excluded_path):
        raise ValueError("Excluded-capture evidence changed")
    excluded = checked_exclusions(draft, excluded_path, order_file)
    names = [row["new_name"] for row in rows if row["new_name"] not in excluded]
    if names != [item["name"] for item in manifest["sources"]]:
        raise ValueError("Reviewed sources do not match capture order")
    selections = []
    for item in manifest["sources"]:
        source = Path(item["source"]).resolve(strict=True)
        if (source != (draft / "original" / item["name"]).resolve()
                or source.stat().st_size != item["source_bytes"]
                or digest(source) != item["source_sha256"]
                or probe(source) != item["info"]):
            raise ValueError(f"Source changed after review: {item['name']}")
        evidence = Path(item["scan_evidence"]).resolve(strict=True)
        baseline = read_json(evidence)
        if (digest(evidence) != item["scan_sha256"]
                or baseline.get("source_sha256") != item["source_sha256"]):
            raise ValueError(f"Scan evidence changed: {item['name']}")
        decision = item["source_decision"]
        if decision not in {"include", "exclude"}:
            raise ValueError(f"Source still needs review: {item['name']}")
        if (item["info"]["duration_s"] <= 3
                or item["info"]["display_height"] > item["info"]["display_width"]
                or decision == "exclude"):
            if (item.get("source_actor") != "human"
                    or not item.get("source_reviewer") or not item.get("source_note")):
                raise ValueError(f"Source decision lacks human review: {item['name']}")
        if decision == "exclude":
            continue
        stabilization = item["stabilize_decision"]
        if stabilization not in {"skip", "apply"}:
            raise ValueError(f"Shake decision still needs review: {item['name']}")
        if stabilization == "apply" or baseline.get("jitter_p95", 0) >= .04:
            if (item.get("stabilize_actor") != "human"
                    or not item.get("stabilize_reviewer") or not item.get("stabilize_note")):
                raise ValueError(f"Stabilization needs human review: {item['name']}")
        cuts = []
        for candidate_item in item["candidates"]:
            evidence = Path(candidate_item["evidence"]).resolve(strict=True)
            if digest(evidence) != candidate_item["evidence_sha256"]:
                raise ValueError(f"Candidate evidence changed: {candidate_item['id']}")
            if candidate_item["decision"] not in {"cut", "keep"}:
                raise ValueError(f"Candidate still needs review: {candidate_item['id']}")
            if (candidate_item.get("actor") != "human"
                    or not candidate_item.get("reviewer")
                    or not candidate_item.get("review_note")):
                raise ValueError(f"Candidate lacks human decision: {candidate_item['id']}")
            if candidate_item["decision"] == "cut":
                start, end = float(candidate_item["cut_start_s"]), float(candidate_item["cut_end_s"])
                if (start >= candidate_item["end_s"]
                        or end <= candidate_item["start_s"]):
                    raise ValueError(f"Cut does not overlap candidate: {candidate_item['id']}")
                cuts.append((start, end))
        ranges = kept_ranges(float(item["info"]["duration_s"]), cuts)
        if not ranges:
            raise ValueError(f"Reviewed cuts remove all footage: {item['name']}")
        selections.append({"source": source, "source_sha256": item["source_sha256"],
                           "ranges": ranges, "stabilize": stabilization == "apply",
                           "name": item["name"]})
    if not selections:
        raise ValueError("No footage remains after review")
    return manifest, selections


def build(draft: Path, review: Path, width: int, height: int, fps: int,
          fit: str, color: str, out: Path, cache_dir: Path | None = None,
          min_free_gib: float | None = None) -> dict:
    # Explicit resumable caches belong to the caller. Ordinary runs own their segments.
    if cache_dir is None:
        with task_temp.scratch("long-cut") as folder:
            return build(draft, review, width, height, fps, fit, color, out,
                         Path(folder), min_free_gib)
    draft = draft.resolve(strict=True)
    review = review.resolve(strict=True)
    out = out.resolve()
    if (out.exists() or width != 1920 or height != 1080 or fps != 30
            or fit != "blur" or color not in {"auto", "hlg", "sdr",
                                            "hlg-to-bt709-mobius"}):
        raise ValueError("Long Cut build requires a new 1080p/30 blurred-fit output")
    manifest, selections = reviewed_sources(review)
    if Path(manifest["draft"]).resolve() != draft:
        raise ValueError("Review belongs to another draft")
    if out == review or any(out == item["source"] for item in selections):
        raise ValueError("Output would overwrite evidence or source")
    requested = "sdr" if color == "hlg-to-bt709-mobius" else color
    policy = editing.output_color_policy(
        [editing.probe(item["source"])[1] for item in selections], requested)
    # A reviewed per-job floor can use available space on separate cache/output
    # volumes while keeping the default conservative threshold for other jobs.
    if min_free_gib is not None and (not math.isfinite(min_free_gib) or min_free_gib < 1):
        raise ValueError("--min-free-gib must be a finite value of at least 1")
    min_free_bytes = (MIN_FREE_BYTES if min_free_gib is None
                      else int(min_free_gib * 1024**3))
    floor_label = ("5 GiB" if min_free_gib is None else f"{min_free_gib:g} GiB")
    if shutil.disk_usage(out.parent if out.parent.exists() else draft).free < min_free_bytes:
        raise ValueError(f"Less than {floor_label} free before long render")
    cache = cache_dir.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    log_path = cache / "render-log.json"
    review_hash = digest(review)
    log = read_json(log_path) if log_path.is_file() else {"review_sha256": review_hash,
                                                       "color_policy": policy,
                                                       "segments": []}
    if (log["review_sha256"] != review_hash
            or log.get("color_policy") != policy):
        raise ValueError("Render cache belongs to a different review revision")
    segments = []
    for index, item in enumerate(selections, 1):
        if shutil.disk_usage(cache).free < min_free_bytes:
            raise ValueError(f"Less than {floor_label} free; stopped before next segment")
        segment = cache / f"{index:04d}.mp4"
        if segment.is_file():
            prior = next((row for row in log["segments"] if row["index"] == index), None)
            if not prior or prior["sha256"] != digest(segment) or prior["name"] != item["name"]:
                raise ValueError(f"Stale or incomplete render segment: {segment}")
        else:
            temporary = cache / f"{index:04d}.partial.mp4"
            # An interrupted segment is generated cache, not review evidence.
            # Never resume it as if FFmpeg had finished an exact source range.
            temporary.unlink(missing_ok=True)
            editing.normalized_segment(item["source"], None, temporary,
                                       ranges=item["ranges"], size=(width, height),
                                       fit=fit, stabilize=item["stabilize"],
                                       color_policy=policy)
            os.replace(temporary, segment)
            log["segments"].append({"index": index, "name": item["name"],
                                    "source_sha256": item["source_sha256"],
                                    "ranges": item["ranges"],
                                    "stabilize": item["stabilize"],
                                    "sha256": digest(segment),
                                    "bytes": segment.stat().st_size})
            write_atomic(log_path, log)
        segments.append(segment)
        print(f"rendered {index}/{len(selections)}: {item['name']}", flush=True)
    # The packet-concatenated master duplicates the segment bytes on the output
    # volume until verification, so reserve its full size before starting join.
    required_output_bytes = sum(segment.stat().st_size for segment in segments)
    if shutil.disk_usage(out.parent).free < required_output_bytes + min_free_bytes:
        raise ValueError(f"Less than {floor_label} free after estimated joined output; "
                         "keep resumable segments and choose a roomier staging volume")
    editing.join_normalized(segments, out, scratch=cache, size=(width, height),
                            color_policy=policy)
    record = {"schema": SCHEMA, "kind": "render-record", "review": str(review),
              "review_sha256": review_hash, "output": str(out),
              "output_sha256": digest(out), "bytes": out.stat().st_size,
              "color_policy": policy,
              "dolby_vision_rpu_preserved": False,
              "segments": log["segments"]}
    write_new(out.with_suffix(out.suffix + ".render.json"), record)
    (cache / "complete.txt").write_text(record["output_sha256"] + "\n", encoding="utf-8")
    return {"output": str(out), "sha256": record["output_sha256"],
            "sources": len(selections), "bytes": record["bytes"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    isolate = actions.add_parser("isolate")
    isolate.add_argument("--draft", type=Path, required=True)
    isolate.add_argument("--extension", required=True)
    isolate.add_argument("--max-seconds", type=float, required=True)
    isolate.add_argument("--out", type=Path, required=True)
    scan_parser = actions.add_parser("scan")
    scan_parser.add_argument("--draft", type=Path, required=True)
    scan_parser.add_argument("--excluded", type=Path, required=True)
    scan_parser.add_argument("--pan-sample-fps", type=int, required=True)
    scan_parser.add_argument("--tilt-sample-fps", type=int, required=True)
    scan_parser.add_argument("--tilt-threshold-deg", type=float, required=True)
    scan_parser.add_argument("--out", type=Path, required=True)
    render = actions.add_parser("build")
    render.add_argument("--draft", type=Path, required=True)
    render.add_argument("--review", type=Path, required=True)
    render.add_argument("--width", type=int, required=True)
    render.add_argument("--height", type=int, required=True)
    render.add_argument("--fps", type=int, required=True)
    render.add_argument("--fit", required=True)
    render.add_argument("--color", default="auto",
                        choices=["auto", "hlg", "sdr", "hlg-to-bt709-mobius"])
    render.add_argument("--out", type=Path, required=True)
    render.add_argument("--cache-dir", type=Path)
    render.add_argument("--min-free-gib", type=float)
    args = parser.parse_args(argv)
    try:
        if args.action == "isolate":
            result = isolation(args.draft, args.extension, args.max_seconds, args.out)
        elif args.action == "scan":
            result = scan(args.draft, args.excluded, args.pan_sample_fps,
                          args.tilt_sample_fps, args.tilt_threshold_deg, args.out)
        else:
            result = build(args.draft, args.review, args.width, args.height,
                           args.fps, args.fit, args.color, args.out, args.cache_dir,
                           args.min_free_gib)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError,
            editing.EditError) as exc:
        parser.exit(2, f"Day 6 {args.action} failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
