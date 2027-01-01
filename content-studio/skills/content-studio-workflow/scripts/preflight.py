#!/usr/bin/env python3
"""Prepare and gate a reviewed, draft-specific Content Studio production plan."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import re
import runpy
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

PLAN_DIR = Path(".content-studio/preflight")
ASSETS = runpy.run_path(str(Path(__file__).resolve().parents[2] /
                            "content-studio-asset-library/scripts/assets.py"))
AUTHORED = runpy.run_path(str(Path(__file__).with_name("authored_gate.py")))
SCENES = runpy.run_path(str(Path(__file__).with_name("scene_review.py")))
# Resolve beside this script even when a caller imports it by absolute file path.
HDR_POLICY = runpy.run_path(str(Path(__file__).with_name("hdr_policy.py")))


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise ValueError(f"Missing {path}; run preflight init first")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def confirmed_preferences(scope: str, project: str) -> dict:
    """Show saved explicit preferences in every new plan without creating a database."""
    script = Path(__file__).resolve().parents[2] / "content-studio-video" / "memory" / "scripts" / "memory.py"
    spec = importlib.util.spec_from_file_location("content_studio_editing_memory", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    database = module.default_db_path()
    if not database.is_file():
        return {"database": str(database), "database_exists": False, "scope": scope,
                "project": project or None, "preferences": {}}
    connection = module.connect(database)
    try:
        result = module.retrieve(connection, scope, project)
    finally:
        connection.close()
    return {"database": str(database), "database_exists": True, **result}


def published_video_insights(draft: Path) -> dict:
    """Expose archived insight notes to a plan without copying them into the draft."""
    if draft.parent.name != "drafts":
        return {"available": False, "reason": "draft is outside a configured channel layout"}
    channel = draft.parent.parent
    candidates = [channel / "analysis" / "analytics", channel / "analytics"]
    store = next((path for path in candidates if (path / "video-insights.md").is_file()), None)
    if store is None:
        return {"available": False, "reason": "published Video Insights have not been prepared for this channel"}
    note = store / "video-insights.md"
    index = store / "published-index.json"
    return {"available": True, "channel_note": str(note), "channel_note_sha256": _hash_file(note),
            "published_index": str(index) if index.is_file() else None,
            "guidance": "Review relevant per-video notes by published ID; cite evidence in the editable plan"}


def plan_hash(plan_file: Path) -> str:
    # Hash the actual review file, so even formatting or numeric JSON changes make approval stale.
    return hashlib.sha256(plan_file.read_bytes()).hexdigest()


def paths(draft: Path) -> tuple[Path, Path, Path, Path]:
    base = draft / PLAN_DIR
    return base / "system.json", base / "plan.json", base / "approval.json", base / "checklist.json"


def run_quiet(argv: list[str], timeout: int = 20) -> subprocess.CompletedProcess:
    # FFprobe can echo UTF-8 metadata even when Windows defaults to a legacy code page.
    return subprocess.run(argv, text=True, capture_output=True, timeout=timeout,
                          check=False, encoding="utf-8", errors="replace",
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def memory_gib() -> float | None:
    if os.name == "nt":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                        ("total_physical", ctypes.c_ulonglong), ("available_physical", ctypes.c_ulonglong),
                        ("total_page", ctypes.c_ulonglong), ("available_page", ctypes.c_ulonglong),
                        ("total_virtual", ctypes.c_ulonglong), ("available_virtual", ctypes.c_ulonglong),
                        ("available_extended", ctypes.c_ulonglong)]

        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return round(status.total_physical / 2**30, 1)
    elif Path("/proc/meminfo").is_file():
        first = Path("/proc/meminfo").read_text().splitlines()[0].split()
        return round(int(first[1]) * 1024 / 2**30, 1)
    return None


def _rate(value: object) -> float | None:
    """Keep absent or malformed frame rates unknown instead of inventing 30 fps."""
    try:
        rate = float(Fraction(str(value)))
    except (ValueError, ZeroDivisionError):
        return None
    return round(rate, 3) if 0 < rate < 1000 else None


def _sample_frame_timing(sample: Path, duration: float) -> dict:
    """Sample displayed PTS in bounded source windows; this is VFR evidence, not a full scan."""
    windows = [0.0]
    if duration > 6:
        windows.append(max(0.0, duration / 2 - 1))
    observations = []
    for start in windows:
        result = run_quiet(["ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-read_intervals", f"{start:.3f}%+2", "-show_entries",
                            "frame=best_effort_timestamp_time", "-of", "json", str(sample)], timeout=20)
        if result.returncode:
            return {"status": "unknown", "reason": result.stderr.strip()[-300:] or "frame probe failed"}
        try:
            frames = json.loads(result.stdout).get("frames", [])
            stamps = sorted({float(frame["best_effort_timestamp_time"]) for frame in frames
                             if frame.get("best_effort_timestamp_time") not in (None, "N/A")})
        except (ValueError, TypeError, KeyError):
            return {"status": "unknown", "reason": "frame timestamps were unreadable"}
        deltas = [right - left for left, right in zip(stamps, stamps[1:]) if right > left]
        if deltas:
            median = statistics.median(deltas)
            observations.append({"start_seconds": round(start, 3), "frames": len(stamps),
                                 "median_interval_seconds": round(median, 6),
                                 "min_interval_seconds": round(min(deltas), 6),
                                 "max_interval_seconds": round(max(deltas), 6),
                                 "variable_suspected": any(abs(delta - median) > max(.002, median * .1)
                                                           for delta in deltas)})
    if not observations:
        return {"status": "unknown", "reason": "too few sampled frames"}
    medians = [item["median_interval_seconds"] for item in observations]
    between_windows = len(medians) > 1 and max(medians) - min(medians) > max(.002, statistics.median(medians) * .1)
    return {"status": "sampled", "variable_frame_rate_suspected":
            between_windows or any(item["variable_suspected"] for item in observations),
            "windows": observations}


def _method_components(method: str) -> list[tuple[str, str]] | None:
    """Bind known timeline method IDs to the FFmpeg components their adapter actually uses."""
    # The source scanners decode sampled frames; the long-cut planner only
    # inspects existing reports and FFprobe metadata, with no FFmpeg filter.
    if method in {"prepare-clips", "fastpan-scan", "tilt-scan"}:
        return [("filter", "fps"), ("filter", "scale"), ("filter", "format")]
    if method in {"long-cut-propose", "long-cut-build"}:
        return []
    if method == "day6-compatible-review":
        # This specialist route normalizes mixed HDR and rotated sources,
        # preserves camera audio, and can stabilize only reviewed ranges.
        return [("filter", name) for name in
                ("zscale", "tonemap", "gblur", "overlay", "fps", "format",
                 "trim", "atrim", "concat", "vidstabdetect", "vidstabtransform")] + [
                    ("encoder", "libx264"), ("encoder", "libx265"),
                    ("encoder", "aac")]
    picture = {"crop": "crop", "lens-correction": "lenscorrection",
               "denoise-light": "hqdn3d", "denoise-medium": "hqdn3d",
               "deflicker": "deflicker", "upscale-lanczos": "scale",
               "color-eq": "eq", "sharpen-light": "cas", "sharpen-medium": "cas"}
    audio = {"highpass": "highpass", "audio-denoise": "afftdn",
             "compress": "acompressor", "loudnorm": "loudnorm"}
    if method in picture:
        return [("filter", picture[method]), ("encoder", "libx264")]
    if method in audio:
        return [("filter", audio[method]), ("encoder", "aac")]
    if method in {"title", "text-behind-subject"}:
        return [("filter", "drawtext"), ("filter", "overlay"), ("encoder", "libx264")]
    if method == "motion-graphics-ass":
        return [("filter", "ass"), ("encoder", "libx264")]
    if method == "object-blur":
        return [("filter", "gblur"), ("filter", "alphamerge"),
                ("filter", "overlay"), ("encoder", "libx264")]
    if method == "timeline-delivery":
        return [("filter", "concat"), ("encoder", "libx264"), ("encoder", "aac")]
    if method == "reviewed-hero-range":
        # Clipping hands selected picture/audio ranges and crop windows to one export.
        return ([("filter", name) for name in ("trim", "atrim", "crop", "scale", "concat")]
                + [("encoder", "libx264"), ("encoder", "aac")])
    if method in {"hdr-audio-only", "picture-copy-audio-replace"}:
        # Both routes copy coded picture packets and encode only the audio mix.
        return [("encoder", "aac")]
    if method == "inspect-exact-master":
        return [("filter", name) for name in
                ("blackdetect", "freezedetect", "scale", "signalstats", "metadata",
                 "silencedetect", "loudnorm", "drawbox")] + [("encoder", "png")]
    if method == "captions-ass":
        return [("filter", "ass"), ("encoder", "libx264")]
    if method == "sync-recorder":
        return [("filter", "aresample"), ("encoder", "pcm_s16le")]
    if method == "external-sync":
        return ([("filter", name) for name in
                 ("atrim", "asetpts", "atempo", "adelay", "amix")]
                + [("encoder", "aac")])
    if method == "smart-cut-candidate":
        # The comparison copies complete GOPs and encodes picture edges plus
        # one final retained-source audio track.
        return ([("filter", name) for name in ("trim", "atrim", "concat")]
                + [("encoder", "libx264"), ("encoder", "aac")])
    if method in {"retime-speed", "retime-freeze", "retime-reverse", "retime-loop"}:
        filters = {"retime-speed": ("setpts", "atempo"),
                   "retime-freeze": ("tpad", "anullsrc"),
                   "retime-reverse": ("reverse", "areverse"),
                   "retime-loop": ("loop", "aloop")}[method]
        return ([("filter", name) for name in (*filters, "trim", "concat")]
                + [("encoder", "libx264"), ("encoder", "aac")])
    if method in {"cross-fade", "wipe-left", "wipe-right", "push-left", "push-right",
                  "push-up", "push-down", "zoom-in", "zoom-out", "pixelate", "reveal",
                  "exchange", "horizontal-banding", "diagonal-soft-wipe", "blinds",
                  "bloom", "collage", "page-turn", "liquid-streaks", "liquid-drops",
                  "fire", "spin", "heart", "cross-blur", "fade-through-black",
                  "fade-through-white"}:
        return [("filter", "xfade"), ("filter", "acrossfade"), ("encoder", "libx264")]
    if method == "burn":
        return [("filter", "color"), ("filter", "fade"),
                ("filter", "overlay"), ("encoder", "libx264")]
    if method == "glitch":
        return [("filter", "rgbashift"), ("filter", "noise"), ("encoder", "libx264")]
    if method == "glitch-reveal":
        return [("filter", "rgbashift"), ("filter", "noise"),
                ("filter", "eq"), ("encoder", "libx264")]
    return None


def capability_report(methods: list[str]) -> dict:
    """Distinguish unavailable components from listings that could not be inspected."""
    if not methods:
        return {"methods": {}}
    ffmpeg = shutil.which("ffmpeg")
    version = None
    if ffmpeg is not None:
        try:
            result = run_quiet([ffmpeg, "-version"], timeout=10)
            if result.returncode == 0:
                version = result.stdout.splitlines()[0] if result.stdout else None
        except subprocess.TimeoutExpired:
            pass
    listings = {}
    for kind, flag in (("filter", "-filters"), ("encoder", "-encoders")):
        if ffmpeg is None:
            listings[kind] = {"status": "missing", "names": set(), "reason": "ffmpeg not found"}
            continue
        try:
            result = run_quiet([ffmpeg, "-hide_banner", flag], timeout=10)
        except subprocess.TimeoutExpired:
            listings[kind] = {"status": "unknown", "names": set(), "reason": "listing timed out"}
            continue
        if result.returncode:
            listings[kind] = {"status": "unknown", "names": set(),
                              "reason": result.stderr.strip()[-300:] or "listing failed"}
            continue
        # FFmpeg tables prefix each component with capability flags; the next token is its name.
        names = set(re.findall(r"(?m)^\s*[.A-Z|]{2,9}\s+([\w-]+)\s", result.stdout))
        listings[kind] = ({"status": "available", "names": names} if names else
                          {"status": "unknown", "names": set(), "reason": "listing format unrecognized"})
    answer = {}
    for method in dict.fromkeys(methods):
        requirements = _method_components(method)
        if requirements is None:
            answer[method] = {"status": "unknown", "requirements": [],
                              "reason": "no declared FFmpeg requirements for this method"}
            continue
        checked = []
        for kind, name in requirements:
            listing = listings[kind]
            status = ("available" if name in listing["names"] else "missing") if listing["status"] == "available" else listing["status"]
            checked.append({"kind": kind, "name": name, "status": status})
        overall = ("missing" if any(item["status"] == "missing" for item in checked) else
                   "unknown" if any(item["status"] == "unknown" for item in checked) else "available")
        answer[method] = {"status": overall, "requirements": checked}
    return {"ffmpeg": ffmpeg, "version": version, "methods": answer,
            "detection": {kind: {key: value for key, value in listing.items() if key != "names"}
                          for kind, listing in listings.items()}}


def probe(sample: Path) -> dict:
    result = run_quiet(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                        "-of", "json", str(sample)])
    if result.returncode:
        raise ValueError(f"ffprobe failed: {result.stderr.strip()[-500:]}")
    data = json.loads(result.stdout)
    video = next((stream for stream in data.get("streams", []) if stream.get("codec_type") == "video"), None)
    if video is None:
        raise ValueError("Sample has no video stream")
    duration = float(data.get("format", {}).get("duration") or 0)
    side_items = video.get("side_data_list") or []
    rotation = next((item.get("rotation") for item in side_items if item.get("rotation") is not None),
                    (video.get("tags") or {}).get("rotate", 0))
    try:
        rotation = int(round(float(rotation))) % 360
    except (ValueError, TypeError):
        rotation = 0
    width, height = video.get("width"), video.get("height")
    transfer = video.get("color_transfer", "unknown")
    side_data = json.dumps(side_items)
    audio_streams = [{key: stream.get(key) for key in
                      ("index", "codec_name", "channels", "channel_layout", "sample_rate", "start_time", "duration")}
                     for stream in data.get("streams", []) if stream.get("codec_type") == "audio"]
    return {"path": str(sample), "sha256": _hash_file(sample),
            "duration_seconds": round(duration, 2), "width": width, "height": height,
            "display": {"width": height if rotation in {90, 270} else width,
                        "height": width if rotation in {90, 270} else height, "rotation": rotation},
            "fps": _rate(video.get("avg_frame_rate")),
            "nominal_fps": _rate(video.get("r_frame_rate")),
            "frame_timing": _sample_frame_timing(sample, duration),
            "audio_streams": audio_streams,
            "pixel_format": video.get("pix_fmt"), "color_transfer": transfer,
            "color_primaries": video.get("color_primaries"), "color_space": video.get("color_space"),
            "hdr_or_dv": transfer in {"arib-std-b67", "smpte2084"} or "DOVI" in side_data.upper()}


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media:
        for block in iter(lambda: media.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def timed_ffmpeg(sample: Path, filter_graph: str | None, seconds: float = 2.0) -> dict:
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-ss", "0", "-i", str(sample),
               "-t", str(seconds), "-an"]
    if filter_graph:
        command += ["-vf", filter_graph]
    command += ["-f", "null", os.devnull]
    start = time.monotonic()
    try:
        result = run_quiet(command, timeout=90)
        return {"seconds": round(time.monotonic() - start, 3), "sample_seconds": seconds,
                "ok": result.returncode == 0, "error": result.stderr.strip()[-300:] if result.returncode else ""}
    except subprocess.TimeoutExpired:
        return {"seconds": None, "sample_seconds": seconds, "ok": False, "error": "90-second timeout"}


def profile(draft: Path, sample: Path | None, planned_minutes: float | None,
            ai_seconds_per_frame: float | None, social: bool = False,
            methods: list[str] | None = None) -> dict:
    # The bounded FFmpeg runs characterize this machine; AI inference needs its own representative pilot.
    tools = {name: shutil.which(name) for name in ("ffmpeg", "ffprobe", "nvidia-smi", "realesrgan-ncnn-vulkan")}
    disk = shutil.disk_usage(draft)
    report = {"captured_at": timestamp(), "machine": {"os": platform.platform(),
              "cpu_logical": os.cpu_count(), "memory_gib": memory_gib(),
              "free_disk_gib": round(disk.free / 2**30, 1)}, "tools": tools,
              "sample": None, "benchmarks": {}, "estimates": {}, "recommendations": [],
              "default_color_policy": "source-aware-preserve",
              "capabilities": capability_report(methods or [])}
    if tools["nvidia-smi"]:
        gpu = run_quiet([tools["nvidia-smi"], "--query-gpu=name,memory.total", "--format=csv,noheader"], timeout=10)
        if gpu.returncode == 0:
            report["machine"]["gpu"] = gpu.stdout.strip().splitlines()
    if sample:
        if not sample.is_file() or not tools["ffprobe"]:
            raise ValueError("A readable sample and ffprobe are required for media profiling")
        report["sample"] = probe(sample)
        media = report["sample"]
        if tools["ffmpeg"]:
            measured_seconds = min(2.0, media["duration_seconds"]) if media["duration_seconds"] > 0 else 2.0
            report["benchmarks"]["decode_2s"] = timed_ffmpeg(sample, None, measured_seconds)
            report["benchmarks"]["lanczos_2s"] = timed_ffmpeg(sample, "scale=3840:2160:flags=lanczos", measured_seconds)
        if planned_minutes:
            frames = planned_minutes * 60 * (media["fps"] or 30)
            if ai_seconds_per_frame:
                report["estimates"]["ai_upscale_hours"] = round(frames * ai_seconds_per_frame / 3600, 2)
                report["estimates"]["basis"] = "supplied representative AI seconds per frame; sustained throughput may differ"
                if report["estimates"]["ai_upscale_hours"] >= 2:
                    report["recommendations"].append("AI upscale is a multi-hour route on the supplied pilot: defer it until the completed edited video, benchmark sustained throughput, and review storage/thermal headroom before a long render.")
            else:
                report["estimates"]["ai_upscale_hours"] = None
                report["estimates"]["basis"] = "run a short AI pilot on this machine before estimating full duration"
            for key in ("decode_2s", "lanczos_2s"):
                bench = report["benchmarks"].get(key, {})
                if bench.get("ok"):
                    report["estimates"][key.replace("_2s", "_hours")] = round(bench["seconds"] * planned_minutes * 60 / bench["sample_seconds"] / 3600, 2)
        if media["hdr_or_dv"]:
            report["recommendations"].append(
                "HDR/Dolby Vision: preserve source HDR and bit depth by default; "
                "use packet copy for audio-only edits or a verified 10-bit HDR "
                "picture route. Edited Dolby Vision needs a truthful base-layer "
                "label; never convert to SDR without an explicit reviewed choice.")
        elif (media["width"] or 0) < 3840:
            report["recommendations"].append("If the completed edited video needs 4K, compare short Lanczos and live-action AI previews on that master; do not upscale the raw clips.")
        else:
            report["recommendations"].append("Source is already 4K width; diagnose detail before proposing upscale.")
    elif not social:
        report["recommendations"].append("No sample supplied; media-specific routes and time estimates remain unverified.")
    if social:
        report["recommendations"].append("Text-only posts need no media benchmark. Profile a representative asset when an image, GIF, document carousel or video is selected.")
    else:
        report["recommendations"].append("Diagnose color first; preview a bounded correction and compare the exact affected output before committing to a grade.")
        report["recommendations"].append("For review, produce a small contact sheet or short frame/clip preview; streaming frames is an optional review route, never the sole quality gate.")
    return report


# Keep the audio policy on existing plan steps so approved revisions and IDs stay stable.
AUDIO_DISCOVERY = (
    "Search the live YouTube Studio Audio Library for each new video. "
    "Use only YouTube Audio Library music and relevant SFX for reels, Shorts and long-form videos. "
    "Plan a music bed by default and map effects to meaningful actions or sounds. "
    "Record source, credits, hashes and cue times, or the creator's explicit exception. "
)
AUDIO_CHECK = (
    "Listen to the full master. Check music under speech, smooth rises in pauses, "
    "SFX timing and tails, loudness, peak and attribution. Document any omitted cues."
)


def default_steps(kind: str, stage: str | None = None) -> list[dict]:
    if kind == "album":
        # Keep selection and proof review separate from final page inspection.
        return [
            dict(id="A01", title="Review sources and rights", method_id="scan",
                 route="Inspect sheets, exclusions, permissions and full-size selects",
                 estimated_time="Time one sheet and scale by sheet count", output="index.json",
                 acceptance="Confirm subjects, story order and must-keep moments", required=True),
            dict(id="A02", title="Proof album", method_id="proof",
                 route="Compare themes and review every frame and caption",
                 estimated_time="Scale by measured proof time", output="Page proofs and album plan",
                 acceptance="Confirm crops, type, voice and sequence", required=True),
            dict(id="A03", title="Export album", method_id="render",
                 route="Compose approved pages from originals",
                 estimated_time="Benchmark a representative page", output="PDF, JPEGs and review.json",
                 acceptance="All pages present and source hashes match", required=True),
            dict(id="A04", title="Review exact album",
                 route="Inspect final PDF and individual pages",
                 estimated_time="Estimate from page count", output="Page review notes",
                 acceptance="Resolve enlargement, crop, text and privacy concerns", required=True),
        ]
    if kind == "design":
        return [
            dict(id="I01", title="Review sources and rights", required=True,
                 route="Identify each guide and brief. Confirm provenance and review rights.",
                 estimated_time="Inspect each design", output="Hashed guides and briefs",
                 acceptance="All named source files match the approved plan"),
            dict(id="I02", title="Review exact design sheets", method_id="character-prompt", required=True,
                 route="Reuse matching designs first. Generate only for declared misses. Review matched views and calibration with the creator.",
                 estimated_time="Benchmark one design", output="references.json and explicit sheet decisions",
                 acceptance="Each sheet is complete, calibrated and approved separately by a person")]
    if kind == "linkedin":
        # A text-only opinion has no camera source or rendered master.
        return [
            {"id": "S01", "title": "Review sources and rights", "route": "Record the original stance, factual claims, source links and asset rights", "estimated_time": "Estimate after intake", "output": "idea.md and sources.json", "acceptance": "No invented personal experience; factual claims and rights are reviewable", "required": True},
            {"id": "S02", "title": "Approve angle and format", "route": "Compare text, image, GIF, document carousel and video; select audience, preset, narration and exact production method", "estimated_time": "Estimate after format proposal", "output": "brief.json and reviewed plan", "acceptance": "User approved the plan revision, stance and format", "required": True},
            {"id": "S03", "title": "Review copy and visual draft", "route": "Draft first-person copy and the chosen image, animation, slide or video concept", "estimated_time": "Estimate from research and chosen format", "output": "post.md and creative.json", "acceptance": "User approved the exact draft and factual framing", "required": True},
            {"id": "S04", "title": "Produce chosen edition", "route": "Export the selected text, 1080x1350 image or GIF, portrait PDF document carousel, or 45-90 second video; inspect each slide or motion beat, mobile framing and captions", "estimated_time": "Text is immediate; benchmark media after format choice", "output": "final copy and optional media", "acceptance": "Required format checks and exact-output review evidence passed", "required": True},
            {"id": "S05", "title": "Review exact LinkedIn package", "route": "Review final copy, sources, alt text and exact media before separate publication authorization", "estimated_time": "At least full media runtime plus inspection", "output": "final package approval", "acceptance": "Approved hashes match every delivered file", "required": True},
        ]
    if kind == "edited" and stage != "edited-render":
        # Raw footage yields evidence and originals for manual editing;
        # permanent changes belong to the later approved delivery timeline.
        return [
            {"id": "S01", "title": "Review sources and rights", "route": "Inspect camera files, channel rules, originals, capacity, and allowed changes", "estimated_time": "Estimate after intake", "output": "source and rights notes", "acceptance": "Sources and constraints recorded", "required": True},
            {"id": "S02", "title": "Order and diagnose clips", "route": "Inspect capture times and duplicates; measure audio, blur, motion, and HDR/DV before choosing methods", "estimated_time": "Estimate after source sample", "output": "capture order and per-clip issue report", "acceptance": "Each issue has evidence and a SKIP/FIX/REVIEW/UNSUPPORTED decision", "required": True},
            {"id": "S03", "title": "Prepare source review", "route": "Number originals in place and use their existing folder for Kdenlive import. Run analysis-only blur/media review; record proposed permanent changes for the later delivery timeline, without enhanced clip masters", "estimated_time": "Estimate from source duration and bounded analysis pilot", "output": "Existing camera folder, .content-studio/analysis/source-review/ and .content-studio/_timeline.csv", "acceptance": "Originals retained in place with no import copies or hard links and no permanent picture or audio change rendered", "required": True},
            {"id": "S04", "title": "Review source handoff", "route": "Verify the numbered originals against .content-studio/_timeline.csv, link their folder directly and stop for the user's manual edit; later edits need a new delivery plan and timeline", "estimated_time": "Sample each source and inspect flagged ranges", "output": "source review and manual-edit handoff", "acceptance": "Proposed changes are reviewable and remain unapplied", "required": True},
        ]
    if kind == "edited":
        # The approved plan is followed by a separately reviewed timeline.
        return [
            {"id": "S01", "title": "Review sources and rights", "route": "Inspect the supplied manual render, source hash, channel rules, and requested post-edit stages", "estimated_time": "Estimate after intake", "output": "render and rights notes", "acceptance": "Manual render and constraints recorded", "required": True},
            {"id": "S02", "title": "Plan requested operations", "route": AUDIO_DISCOVERY + "Name requested picture, voice, music, audio, transition, and graphic methods; benchmark bounded candidates and select only timeline-ready adapters", "estimated_time": "Estimate from bounded samples", "output": "approved methods, costs, fallbacks, and review criteria", "acceptance": "Every method has timeline support or is marked unsupported before export", "required": True},
            {"id": "S03", "title": "Create delivery timeline", "route": "Record source ranges, approved cuts, timed picture and audio operations, voice assets, transitions, graphics, and output settings in an immutable timeline revision", "estimated_time": "Estimate from edit and cue count", "output": ".content-studio/timeline/timeline-v001.json and review summary", "acceptance": "Resolved duration, timing, asset hashes, and supported methods validate", "required": True},
            {"id": "S04", "title": "Review and approve timeline", "route": "Show the exact revision, voice and effect previews, timing and output settings; obtain separate human approval of its fingerprint", "estimated_time": "At least affected ranges plus voice listening", "output": "human timeline approval record", "acceptance": "Approval matches the plan, timeline, assets, and render settings", "required": True},
            {"id": "S05", "title": "Render approved timeline once", "route": "Compile all supported approved picture and audio operations into one delivery export; refuse unsupported operations before encode", "estimated_time": "Estimate from used frames, inference pilot, and one encode", "output": "final master and render record", "acceptance": "One delivery encode with all approved operations and no full intermediate master", "required": True},
            {"id": "S06", "title": "Review exact final render", "route": "Watch affected ranges and full delivered picture and audio; check timing, sync, quality, and side effects", "estimated_time": "At least full runtime plus inspection", "output": "reviewed master and evidence", "acceptance": AUDIO_CHECK + " Confirm the approved picture and audio.", "required": True},
        ]
    # Decide what belongs in the film before spending time refining individual objects.
    # Keep this in new authored plans only. Approved checklists and manual edits keep their own order.
    return AUTHORED["ordered_steps"]([
        {"id": "S01", "title": "Review sources and rights", "route": AUDIO_DISCOVERY + "Inspect source, channel rules, existing work and approvals", "estimated_time": "Estimate after intake", "output": "source and rights notes", "acceptance": "Source and usage constraints recorded", "required": True},
        {"id": "S02", "title": "Approve illustrated storyboard",
         "route": "Generate draft storyboard sheets by default, three panels per scene and up to four related scenes per image. Review each timed panel with dialogue and sound cues in the same PDF after every revision.",
         "estimated_time": "Estimate after outline", "output": "storyboard.pdf",
         "acceptance": "Each scene and the whole arc scored at least 4.5 per applicable axis. Creator reviewed the current PDF and scores.", "required": True},
        {"id": "S03", "title": "Build the editable timeline and shot samples",
         "route": "Author all scenes on the approved audio clock. Check representative heroes and technical blockers. Log polish for later.",
         "estimated_time": "Estimate from scene and cue counts", "output": "editable full timeline and object inventory",
         "acceptance": "Every planned beat has picture and intended audio", "required": True},
        {"id": "S04", "title": "Render the full review copy",
         "route": "Render every shot and join with continuous narration where applicable. Keep the existing master separate.",
         "estimated_time": "Use measured seconds per frame and remaining frame count", "output": "versioned review MP4 and SHA-256",
         "acceptance": "Verify complete duration, decoded picture, audio and sync against the timeline", "required": True},
        {"id": "S05", "title": "Review the whole cut with the creator",
         "route": "Share the playable copy. Watch and listen at normal speed. Wait for creator feedback unless this review was explicitly delegated.",
         "estimated_time": "Full runtime plus feedback", "output": "timecoded decisions tied to the review hash",
         "acceptance": "Resolve narration, pacing, story, framing and missing or unnecessary objects before detailed visual fixes", "required": True},
        {"id": "S06", "title": "Revise the cut and refine visuals",
         "route": "Update narration, cue timing, scenes and inventory first. Repeat whole-cut review after structural changes. Then score isolated assets and narrated actions, fix and retest affected ranges and joins.",
         "estimated_time": "Estimate from changed shots and comparison renders", "output": "updated cut, proof scores and retests",
         "acceptance": "All applicable object and scene axes meet 4.5/5 with no unresolved defects", "required": True},
        {"id": "S07", "title": "Diagnose upscale and color", "route": "Use system profile and short source-linked previews; choose SKIP/FIX/REVIEW per issue; favor used timeline ranges", "estimated_time": "See system profile; AI unknown until pilot", "output": "comparison frames/clips and decision report", "acceptance": "Measured gains and side effects reviewed; HDR/DV handled explicitly", "required": True},
        {"id": "S08", "title": "Review audio and music", "route": AUDIO_CHECK, "estimated_time": "Estimate after audio diagnosis", "output": "audio review evidence", "acceptance": "Music, relevant SFX, speech ducking and rights evidence reviewed", "required": True},
        {"id": "S09", "title": "Review exact final render", "route": "Render the revised master, watch and listen at normal speed, rescore the inventory and check affected ranges", "estimated_time": "Render estimate plus full runtime and inspection", "output": "final master and review note", "acceptance": "Human reviewed delivered frames and audio", "required": True},
        {"id": "S10", "title": "Prepare publication package", "route": "Derive metadata from evidence; review thumbnail, rights, credits and package", "estimated_time": "Estimate after metadata review", "output": "title, description, thumbnail and package review", "acceptance": "Publication candidate reviewed; publishing separately authorized", "required": True},
    ])


def shorts_plan(plan):
    """Recognize Shorts even when the brief omits the explicit format flag."""
    if plan.get("kind") not in {"edited", "remotion"} or plan.get("stage") == "source-prep":
        return []
    episodes = plan.get("shorts", [])
    if not episodes and (str(plan.get("format", "")).lower() in {"short", "shorts", "youtube shorts"} or
                         re.search(r"(?i)\b(shorts|reels?|short (video|film)|youtube short)\b", str(plan.get("goal", "")))):
        raise ValueError("List each Short under shorts with script, master and both ledger paths")
    if not isinstance(episodes, list) or not all(isinstance(x, dict) for x in episodes):
        raise ValueError("shorts must be a list")
    for episode in episodes:
        if not all(isinstance(episode.get(k), str) and episode[k].strip()
                   for k in ("script", "script_ledger", "master", "master_ledger")):
            raise ValueError("Missing Short artifact or ledger path")
        if not set(episode.get("inputs", [])) <= set(plan["inputs"]):
            raise ValueError("Each Short must use approved inputs")
        if episode["master"] not in plan["deliverables"]:
            raise ValueError("Short master must be an approved deliverable")
    if episodes and set().union(*(set(x.get("inputs", plan["inputs"])) for x in episodes)) != set(plan["inputs"]):
        raise ValueError("Shorts must cover the complete input inventory")
    if len({x["master"] for x in episodes}) != len(episodes):
        raise ValueError("Duplicate Short master")
    return episodes


def verify_shorts(draft, plan, checklist, phase):
    # Recompute the gates from evidence. A copied pass flag must never unlock a render.
    scripts = Path(__file__).resolve().parents[2] / "content-studio-video/review/critique/scripts"
    sys.path.insert(0, str(scripts))
    try:
        import score_artifacts
        import short_quality
    finally:
        sys.path.pop(0)
    checked = {}
    for episode in shorts_plan(plan):
        for stage in (("script", "master") if phase == "complete" else ("script",)):
            ledger_path = draft / episode[stage + "_ledger"]
            artifact = draft / episode[stage]
            ledger = read_json(ledger_path)
            if ledger.get("stage") != stage or ledger.get("format") != "short":
                raise ValueError(f"Wrong Shorts ledger for {artifact}")
            if plan.get("category") == "travel" and ledger.get("genre") != "travel":
                raise ValueError("Travel Shorts need landmark research")
            if stage == "master" and (ledger.get("genre"), ledger.get("stops")) != brief:
                raise ValueError("Master and script must cover the same genre and stops")
            if stage == "script":
                brief = ledger.get("genre"), ledger.get("stops")
                roots = {(ledger_path.parent / folder).resolve() for folder in ledger.get("inputs", [])}
                approved_roots = {(draft / folder).resolve() for folder in episode.get("inputs", plan["inputs"])}
                if roots != approved_roots:
                    raise ValueError("Scan all approved Short input folders")
            sha = _hash_file(artifact)
            try:
                short_quality.evidence(ledger, ledger_path.parent, sha, artifact)
                result = score_artifacts.summarize(ledger, None, sha)
            except (KeyError, TypeError, StopIteration) as error:
                raise ValueError(f"Incomplete Shorts evidence for {artifact}") from error
            if result["short_gate"] != "pass":
                raise ValueError(f"Revise {artifact} before proceeding")
            if stage == "script":
                checked[episode["master"]] = [sha, _hash_file(ledger_path)]
    if phase == "complete" and checked != checklist.get("before_render"):
        raise ValueError("Run verify --phase before-render against the current script and evidence")
    return checked


def storyboard_engine():
    script = Path(__file__).resolve().parents[2] / "content-studio-video/planning/styles/scripts/storyboard_pdf.py"
    return runpy.run_path(str(script))


def storyboard_paths(draft, cfg):
    paths = []
    for key, extension in (("input", ".json"), ("pdf", ".pdf")):
        value = Path(cfg[key])
        path = (draft / value).resolve()
        if value.is_absolute() or not path.is_relative_to(draft.resolve()) or path.suffix.lower() != extension:
            raise ValueError(f"Invalid storyboard {key} path")
        paths.append(path)
    return paths


def check_storyboard(draft, plan, checklist, step=None, evidence=(), reason=""):
    # Legacy authored plans need a review step too. An approval note cannot replace scores.
    cfg = plan.get("storyboard_review")
    if not cfg:
        if AUTHORED["applies"](plan):
            raise ValueError("Missing storyboard_review. Replan before production.")
        return
    items = checklist["items"]
    ids = [i["id"] for i in items]
    index = ids.index(cfg["step"])
    if step and ids.index(step) < index:
        return
    item = items[index]
    source, pdf = storyboard_paths(draft, cfg)
    if step == cfg["step"]:
        if cfg["pdf"] not in evidence or not reason.strip():
            raise ValueError("Supply the storyboard PDF path as evidence and the creator decision as --reason")
    elif item["status"] != "done":
        raise ValueError("Review the illustrated storyboard before continuing")
    stamp = storyboard_engine()["stamp"](source, pdf)
    if "authored_review" in plan:
        scenes = read_json(source)["scenes"]
        inv = plan["authored_review"]["inventory"]
        spoken = [s["id"] for s in scenes if not s.get("silent_reason")]
        declared = inv.get("spoken_scenes", inv["scenes"] if inv["audio"] in ("dialogue", "narration") else [])
        if inv["scenes"] != [s["id"] for s in scenes] or spoken != declared:
            raise ValueError("Reconcile inventory scenes and spoken_scenes with the storyboard and replan")
        if any(not s.get("shots") for s in scenes):
            raise ValueError("Authored scenes need timed shots, sound and transition directions")
    previous = item.get("storyboard")
    if step != cfg["step"] and (not previous or previous.get("pdf") != stamp["pdf"]):
        raise ValueError("The storyboard changed. Review the current PDF again.")
    report = SCENES["review"](source, pdf, stamp, storyboard_engine()["lines"])
    stamp["scores_sha256"] = report["scores_sha256"]
    if previous != stamp:
        if step != cfg["step"]:
            raise ValueError("The storyboard changed. Review the current PDF again.")
        # A replacement cannot inherit completion of downstream creative work.
        for later in items[index + 1:]:
            key = later["id"]
            gates = later.get("gates")
            later.clear()
            if gates is not None:
                later["gates"] = gates
            later.update(id=key, status="pending", evidence=[], reason="")
        for key in ("before_render", "before_render_root"):
            checklist.pop(key, None)
        item["storyboard"] = stamp


def validate_plan(plan: dict) -> None:
    if plan.get("schema_version") != 1 or plan.get("kind") not in {"edited", "remotion", "linkedin", "album", "design"}:
        raise ValueError("Plan needs schema_version 1 and kind edited, remotion, linkedin, album or design")
    shorts_plan(plan)
    if plan["kind"] == "album":
        # Use the same units and allocation limits before approval and export.
        parser = Path(__file__).resolve().parents[2] / "content-studio-photo-album/scripts/page_size.py"
        runpy.run_path(str(parser))["dimensions"](plan.get("page_size"), 300)
    for field in ("goal", "inputs", "deliverables", "steps", "system_profile"):
        if not plan.get(field):
            raise ValueError(f"Plan needs {field}")
    if not isinstance(plan["steps"], list):
        raise ValueError("Plan steps must be a list")
    if not isinstance(plan["system_profile"], dict):
        raise ValueError("Plan system_profile must be an object")
    # A direct FFmpeg plan can reuse an old narration without invoking mix_into_video.
    # Check generated narration inputs, never unrelated recordings or source videos.
    if plan["kind"] == "edited":
        inputs = [value for value in plan["inputs"] if isinstance(value, str)]
        for step in plan["steps"]:
            if isinstance(step, dict) and isinstance(step.get("command"), list):
                command = step["command"]
                inputs.extend(command[i+1] for i, arg in enumerate(command[:-1]) if arg == "-i")
        for value in set(x for x in inputs if isinstance(x, str)):
            if not value.lower().endswith((".wav", ".mp3", ".m4a")):
                continue
            voice = Path(value)
            if voice.is_file():
                scripts = Path(__file__).resolve().parents[2] / "content-studio-video/audio/narration/scripts"
                sys.path.insert(0, str(scripts))
                try:
                    from mix_into_video import require_cadence
                    require_cadence(voice.resolve())
                finally:
                    sys.path.pop(0)
    ids = set()
    capabilities = plan["system_profile"].get("capabilities", {}).get("methods", {})
    for step in plan["steps"]:
        if not isinstance(step, dict) or any(not str(step.get(key, "")).strip() for key in ("id", "title", "route", "estimated_time", "output", "acceptance")):
            raise ValueError("Every step needs id, title, route, estimated_time, output and acceptance")
        if step["id"] in ids:
            raise ValueError(f"Duplicate step ID: {step['id']}")
        if "command" in step and (not isinstance(step["command"], list) or not step["command"] or
                                  not all(isinstance(arg, str) and arg for arg in step["command"])):
            raise ValueError(f"Step {step['id']} command must be a nonempty argv array")
        if step.get("method_id"):
            if not isinstance(step["method_id"], str):
                raise ValueError(f"Step {step['id']} method_id must be a string")
            if plan["kind"] == "design" and step["method_id"] == "character-prompt":
                ids.add(step["id"])
                continue
            # Album operations use Pillow, outside the FFmpeg capability table.
            if plan["kind"] == "album" and step["method_id"] in {"scan", "proof", "render"}:
                ids.add(step["id"])
                continue
            if plan.get("kind") == "linkedin" and step["method_id"] in {
                    "text-copy", "content-card", "videogen"}:
                # LinkedIn's established copy/card/Remotion routes have their
                # own production validation. They are not FFmpeg filter IDs.
                ids.add(step["id"])
                continue
            # A named production method must match the selected profile; a route string alone is not capability proof.
            state = capabilities.get(step["method_id"], {}).get("status", "unknown")
            if state != "available":
                raise ValueError(f"Step {step['id']} method {step['method_id']} capability is {state}; "
                                 "profile it or choose a supported fallback before plan approval")
        ids.add(step["id"])
    if AUTHORED["applies"](plan) and not plan.get("storyboard_review"):
        raise ValueError("Missing storyboard_review. Replan before production.")
    if "storyboard_review" in plan:
        cfg = plan["storyboard_review"]
        if not isinstance(cfg, dict) or not all(isinstance(cfg.get(k), str) and cfg[k].strip()
                                               for k in ("input", "pdf", "step")):
            raise ValueError("Storyboard review needs input, pdf and step")
        if not any(s["id"] == cfg["step"] and s.get("required") for s in plan["steps"]):
            raise ValueError("Storyboard review needs a required step")
        for step in plan["steps"]:
            if step["id"] == cfg["step"]:
                break
            if AUTHORED["applies"](plan) and step["title"] not in ("Review sources and rights", "Approve design references"):
                raise ValueError("Schedule storyboard review before production steps")
    required_review = ("Review exact design sheets" if plan["kind"] == "design" else
                       "Review exact album" if plan["kind"] == "album" else
                       "Review exact LinkedIn package" if plan.get("kind") == "linkedin" else
                       "Review source handoff" if plan.get("stage") == "source-prep" else "Review exact final render")
    for title in ("Review sources and rights", required_review):
        if not any(step["title"] == title and step.get("required") is True for step in plan["steps"]):
            raise ValueError(f"Required review step missing: {title}")


def approved(draft: Path, *, check_media: bool = True) -> tuple[dict, dict, dict]:
    _, plan_file, approval_file, checklist_file = paths(draft)
    plan = read_json(plan_file)
    validate_plan(plan)
    if not approval_file.is_file():
        raise ValueError("Preflight approval is missing; show the plan for human review first")
    approval = read_json(approval_file)
    digest = plan_hash(plan_file)
    if approval.get("plan_sha256") != digest or not approval.get("review_note"):
        raise ValueError("Preflight approval is missing or stale; review the edited plan again")
    checklist = read_json(checklist_file)
    if checklist.get("plan_sha256") != digest or [item.get("id") for item in checklist.get("items", [])] != [step["id"] for step in plan["steps"]]:
        raise ValueError("Preflight checklist does not match the approved plan")
    if approval.get("gate_version") == 1 and checklist.get("gate_version") != 1:
        raise ValueError("Missing review gates")
    if check_media:
        HDR_POLICY["check"](draft, plan)
    # Legacy approvals stay intact. Replay new sourcing decisions even on resume.
    if approval.get("asset_policy") or "asset_library" in plan:
        ASSETS["gate"](draft, plan)
    AUTHORED["scope"](draft, plan)
    return plan, approval, checklist


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", required=True, type=Path, help="existing draft directory")
    sub = parser.add_subparsers(dest="command", required=True)
    profile_parser = sub.add_parser("profile")
    profile_parser.add_argument("--sample", type=Path)
    profile_parser.add_argument("--planned-minutes", type=float)
    profile_parser.add_argument("--ai-seconds-per-frame", type=float)
    profile_parser.add_argument("--social", action="store_true", help="skip video-only advice for text-first plans")
    profile_parser.add_argument("--method", action="append", default=[],
                                help="selected method ID to check against this FFmpeg build; repeatable")
    init = sub.add_parser("init")
    init.add_argument("--kind", required=True, choices=("edited", "remotion", "linkedin", "album", "design"))
    init.add_argument("--page-size", help="Required for albums, width x height with units e.g. 8x10in")
    init.add_argument("--stage", choices=("source-prep", "edited-render"),
                      help="edited kind: raw-folder handoff (default) or supplied-render continuation")
    init.add_argument("--category", choices=("global", "travel", "cooking", "daily"), default="global")
    init.add_argument("--project", default="")
    init.add_argument("--shorts", type=Path, help="JSON array of per-Short artifacts and review ledgers")
    init.add_argument("--goal", required=True)
    init.add_argument("--input", action="append", required=True, dest="inputs")
    init.add_argument("--deliverable", action="append", required=True, dest="deliverables")
    sub.add_parser("refresh-hdr", help="Rebuild the camera inventory and reset to the source colour default")
    sub.add_parser("review")
    approve = sub.add_parser("approve")
    approve.add_argument("--note", required=True, help="record the user's explicit review decision")
    sub.add_parser("rubric", help="Expand the authored inventory into every required observation")
    sub.add_parser("storyboard", help="Refresh the draft's paired review PDF in place")
    scene = sub.add_parser("storyboard-review", help="Validate the current PDF and every scene score")
    scene.add_argument("--prepare", action="store_true", help="Create a blank scorecard without overwriting")
    repair = sub.add_parser("repair", help="Execute a bounded, approved animation repair")
    repair.add_argument("--stage", required=True, choices=("proof", "master"))
    update = sub.add_parser("set")
    update.add_argument("--id", required=True)
    update.add_argument("--status", required=True, choices=("done", "not_applicable"))
    update.add_argument("--evidence", action="append", default=[])
    update.add_argument("--reason", default="")
    verify = sub.add_parser("verify")
    verify.add_argument("--phase", choices=("start", "before-render", "complete"), default="start")
    args = parser.parse_args(argv)
    draft = args.folder.expanduser().resolve()
    if not draft.is_dir():
        raise ValueError(f"Draft folder not found: {draft}")
    system_file, plan_file, approval_file, checklist_file = paths(draft)
    if args.command == "profile":
        if args.planned_minutes is not None and args.planned_minutes <= 0:
            raise ValueError("--planned-minutes must be positive")
        if args.ai_seconds_per_frame is not None and args.ai_seconds_per_frame <= 0:
            raise ValueError("--ai-seconds-per-frame must be positive")
        report = profile(draft, args.sample.expanduser().resolve() if args.sample else None,
                          args.planned_minutes, args.ai_seconds_per_frame, args.social, args.method)
        write_json(system_file, report)
        print(json.dumps(report, indent=2))
        return 0
    if args.command == "init":
        if plan_file.exists():
            raise ValueError(f"Plan exists: {plan_file}; edit it and request another review")
        system = read_json(system_file)
        if args.kind != "edited" and args.stage:
            raise ValueError("--stage applies only to edited plans")
        plan = {"schema_version": 1, "kind": args.kind,
                "stage": args.stage or ("source-prep" if args.kind == "edited" else args.kind),
                "goal": args.goal.strip(),
                "inputs": args.inputs, "deliverables": args.deliverables,
                "system_profile": system,
                "editing_memory": confirmed_preferences(args.category, args.project),
                "published_video_insights": published_video_insights(draft),
                "steps": default_steps(args.kind, args.stage),
                "notes": "Edit routes, steps, estimates and review criteria before asking for approval."}
        if args.kind in ("design", "remotion"):
            plan["asset_library"] = {}
        if args.kind == "design":
            plan.update(designs={}, reference_record="references.json")
        if args.kind == "remotion":
            plan["storyboard_review"] = {"step": "S02", "input": "storyboard.json", "pdf": "storyboard.pdf"}
            # Fill these fields during storyboarding, before exact-plan approval.
            plan["authored_review"] = {
                "inventory": {},
                "proof": {"step": "S06", "render": "", "ledger": "proof-ledger.json"},
                "master": {"step": "S09", "render": "", "ledger": "master-ledger.json"}}
        if args.shorts:
            if plan["stage"] == "source-prep":
                raise ValueError("Use --stage edited-render for Shorts production")
            plan.update(format="short", category=args.category,
                        shorts=json.loads(args.shorts.read_text(encoding="utf-8-sig")))
        if args.kind == "album":
            plan["page_size"] = args.page_size
        if args.kind in {"edited", "remotion"} and plan["stage"] != "source-prep":
            plan["hdr_policy"] = HDR_POLICY["inventory"](draft, plan)
        validate_plan(plan)
        write_json(plan_file, plan)
        print(plan_file)
        return 0
    if args.command == "refresh-hdr":
        plan = read_json(plan_file)
        if plan["kind"] not in {"edited", "remotion"} or plan["stage"] == "source-prep":
            raise ValueError("HDR refresh applies to video delivery plans")
        plan["hdr_policy"] = HDR_POLICY["inventory"](draft, plan)
        validate_plan(plan)
        write_json(plan_file, plan)
        print("Refreshed HDR sources. Review any revised plan before approval.")
        return 0
    if args.command in ("storyboard", "storyboard-review"):
        cfg = read_json(plan_file).get("storyboard_review")
        if not cfg:
            raise ValueError("Configure storyboard_review in the plan first")
        source, pdf = storyboard_paths(draft, cfg)
        if args.command == "storyboard-review":
            engine = storyboard_engine()
            print(json.dumps(SCENES["review"](source, pdf, engine["stamp"](source, pdf),
                                              engine["lines"], args.prepare)))
            return 0
        storyboard_engine()["render"](source, pdf)
        print(f"Review the current illustrated storyboard: {pdf}")
        return 0
    if args.command == "rubric":
        plan = read_json(plan_file)
        config = AUTHORED["scope"](draft, plan)
        if not config:
            raise ValueError("No authored inventory")
        inv = config["inventory"]
        evaluator = AUTHORED["engine"]()
        required = {"plan_sha256": plan_hash(plan_file),
                    **evaluator.coverage(inv),
                    "structure": evaluator.structure(inv, {}, 0)["missing"],
                    "phase_cells": AUTHORED["required_cells"](inv),
                    "inventory": inv}
        if required["properties"]["requirements"]:
            required["source_review"] = evaluator.incremental.evaluate(
                draft, required["properties"], {})
        target = plan_file.parent / "required-observations.json"
        write_json(target, required)
        print(f"{len(required['axes'])} axes, {len(required['structure'])} structural checks: {target}")
        return 0
    if args.command == "review":
        plan = read_json(plan_file)
        validate_plan(plan)
        AUTHORED["validate_steps"](draft, plan)
        AUTHORED["scope"](draft, plan)
        choices = ASSETS["gate"](draft, plan)
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        if choices:
            print("Reviewed asset choices")
            print(json.dumps(choices, indent=2, ensure_ascii=False))
        print("Await explicit human review before approve; plan edits invalidate prior approval.")
        return 0
    if args.command == "approve":
        plan = read_json(plan_file)
        validate_plan(plan)
        AUTHORED["validate_steps"](draft, plan)
        HDR_POLICY["check"](draft, plan)
        AUTHORED["scope"](draft, plan)
        # Reject ambiguous crops on new plans without rewriting earlier receipts.
        if plan.get("kind") == "design" and any(
                d.get("framing") not in ("portrait", "full-body", "standalone-face", "eye-insert") for d in plan["designs"].values()):
            raise ValueError("Declare portrait, full-body, standalone-face or eye-insert framing for each design")
        note = args.note.strip()
        if not note:
            raise ValueError("Human review note is required")
        digest = plan_hash(plan_file)
        ASSETS["gate"](draft, plan)
        write_json(approval_file, {"approved_at": timestamp(), "review_note": note, "plan_sha256": digest,
                                   "gate_version": 1, "asset_policy": ASSETS["POLICY"]})
        # A changed plan starts a fresh checklist so old completion evidence cannot carry across revisions.
        phases = AUTHORED["phase_plan"](plan)
        write_json(checklist_file, {"plan_sha256": digest, "evaluation_version": 2, "gate_version": 1, "items": [
            {"id": step["id"], "status": "pending", "evidence": [], "reason": "",
             **({"gates": phases[step["id"]]} if step["id"] in phases else {})} for step in plan["steps"]]})
        print(f"Approved {digest}; checklist reset to {len(plan['steps'])} pending steps")
        return 0
    plan, _, checklist = approved(draft, check_media=args.command == "verify" and args.phase == "start")
    if AUTHORED["applies"](plan) and checklist.get("gate_version") != 1 and (
            args.command in ("repair", "set") or (args.command == "verify" and args.phase == "complete")):
        raise ValueError("Reconcile legacy prerequisites before resuming production or delivery")
    if args.command == "repair":
        stage_step = plan["authored_review"][args.stage]["step"]
        AUTHORED["prerequisites"](draft, plan, checklist, write_json, stage_step)
        check_storyboard(draft, plan, checklist)
        print(AUTHORED["repair"](draft, plan, checklist["plan_sha256"], args.stage, write_json))
        return 0
    if args.command == "set":
        step = next((step for step in plan["steps"] if step["id"] == args.id), None)
        item = next((item for item in checklist["items"] if item["id"] == args.id), None)
        if step is None or item is None:
            raise ValueError(f"Unknown step: {args.id}")
        evidence = [entry.strip() for entry in args.evidence if entry.strip()]
        if args.status == "done" and not evidence:
            raise ValueError("Done needs at least one evidence path or review note")
        if args.status == "not_applicable" and (step.get("required") or not args.reason.strip()):
            raise ValueError("Only optional steps may be not_applicable, with a reason")
        # Human notes accompany the rubric. Replay the actual evidence before recording done.
        check_storyboard(draft, plan, checklist, args.id, evidence, args.reason)
        if args.status == "done":
            AUTHORED["prerequisites"](draft, plan, checklist, write_json, args.id)
            if "authored_review" in plan:
                ids = [row["id"] for row in plan["steps"]]
                for stage in ("master", "proof"):
                    reviewed = plan["authored_review"][stage]["step"]
                    if ids.index(reviewed) < ids.index(args.id):
                        AUTHORED["verify"](draft, plan, checklist, write_json, reviewed)
                        break
        if args.status == "done" and item.get("gates", {}).get("identity"):
            AUTHORED["stage_identity"](draft, plan, step, item, write_json, True, checklist["plan_sha256"])
        elif args.status == "done" and "identity" in step:
            item["identity"] = AUTHORED["character_step"](draft, step, write_json, plan_hash=checklist["plan_sha256"])
        if args.status == "done" and "evaluation" in step:
            item["evaluation"] = AUTHORED["step_review"](
                draft, step, write_json, submission=True, plan_hash=checklist["plan_sha256"])
        scans = {}
        stamps = AUTHORED["check"](draft, plan, write_json, args.id, checklist["plan_sha256"], scans)
        if scans:
            item["scans"] = scans
        if stamps:
            item["reviewed"] = stamps
        item.update({"status": args.status, "evidence": evidence, "reason": args.reason.strip(), "updated_at": timestamp()})
        write_json(checklist_file, checklist)
        print(f"{args.id}: {args.status}")
        return 0
    if args.command == "verify":
        # Resume replays completed evidence only. Never request future media to start.
        next_step = next((i["id"] for i in checklist["items"] if i["status"] == "pending"), None)
        AUTHORED["prerequisites"](draft, plan, checklist, write_json, next_step)
        board_step = plan.get("storyboard_review", {}).get("step")
        if args.phase != "start" or any(i["id"] == board_step and i["status"] == "done"
                                        for i in checklist["items"]):
            check_storyboard(draft, plan, checklist)
        if args.phase == "before-render" and AUTHORED["applies"](plan):
            runpy.run_path(str(Path(__file__).with_name("render_guard.py")))["dispatch"](draft, "proof")
        if args.phase == "before-render" and not shorts_plan(plan) and not board_step:
            raise ValueError("No Shorts declared in the approved plan")
        if args.phase != "start" and shorts_plan(plan):
            checked = verify_shorts(draft, plan, checklist, args.phase)
            if args.phase == "before-render":
                checklist["before_render_root"] = str(draft.resolve())
                checklist["before_render"] = checked
                write_json(checklist_file, checklist)
        if args.phase == "complete":
            incomplete = [item["id"] for step, item in zip(plan["steps"], checklist["items"])
                          if not ((item.get("status") == "done" and item.get("evidence")) or
                                  (item.get("status") == "not_applicable" and not step.get("required") and item.get("reason")))]
            if incomplete:
                raise ValueError("Preflight checklist incomplete: " + ", ".join(incomplete))
            AUTHORED["verify"](draft, plan, checklist, write_json)
            HDR_POLICY["check"](draft, plan, complete=True)
        print(f"Preflight {args.phase} gate passed: {len(checklist['items'])} approved steps")
        return 0
    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, json.JSONDecodeError, subprocess.TimeoutExpired) as error:
        raise SystemExit(f"preflight: {error}") from error
