"""Validate immutable delivery timelines and resolve cut/transition timing."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path

SCHEMA = "content-studio.delivery-timeline.v1"
# Delivery modes are capabilities even though they are not timed operations.
DELIVERY_METHODS = {"timeline-delivery", "picture-copy-audio-replace",
                    "hdr-audio-only", "external-sync",
                    "retime-speed", "retime-freeze", "retime-reverse", "retime-loop"}
PICTURE_METHODS = {
    "crop", "lens-correction",
    "denoise-light", "denoise-medium", "deflicker",
    "upscale-lanczos", "color-eq", "sharpen-light", "sharpen-medium",
}
GRAPHIC_METHODS = {"title", "motion-graphics-ass", "text-behind-subject", "object-blur"}
AUDIO_METHODS = {"highpass", "audio-denoise", "compress", "loudnorm"}
# Keep the single-export join vocabulary aligned with the specialist catalog.
# Native variants map to FFmpeg xfade; eight authored expressions use custom.
JOIN_TRANSITIONS = {
    "horizontal-banding": "hlwind", "diagonal-soft-wipe": "diagtl",
    "blinds": "hlslice", "bloom": "zoomin", "pixelate": "pixelize",
    "exchange": "slideleft", "reveal": "revealleft",
    "cross-fade": "fade", "fade-through-black": "fadeblack",
    "fade-through-white": "fadewhite", "zoom-in": "zoomin",
    "cross-blur": "hblur",
    "wipe-left": "wipeleft", "wipe-right": "wiperight",
    "push-left": "slideleft", "push-right": "slideright",
    "push-up": "slideup", "push-down": "slidedown",
    "collage": "custom", "page-turn": "custom",
    "liquid-streaks": "custom", "liquid-drops": "custom",
    "fire": "custom", "zoom-out": "custom",
    "spin": "custom", "heart": "custom",
}
POINT_TRANSITIONS = {
    "burn", "fade-through-black", "fade-through-white",
    "cross-blur", "glitch", "glitch-reveal",
}
VIDEO_PRESETS = {"medium", "fast", "veryfast"}
RETIME_METHODS = {"speed", "freeze", "reverse", "loop"}


def sha256_file(path: Path) -> str:
    """Hash actual bytes so a replaced asset invalidates approval."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _approved_sfx_asset(asset_id: str, digest: str) -> None:
    """Bind a final bank cue to the current audited listening decision."""
    path = Path(__file__).resolve().parents[2] / "stock-library" / "assets" / "catalogue.json"
    items = json.loads(path.read_text(encoding="utf-8"))["assets"]
    item = next((row for row in items if row.get("id") == asset_id), None)
    if (not item or item.get("sha256") != digest or
            item.get("rights") not in {"owned", "licensed", "permission"} or
            item.get("reuse_status") != "reusable" or
            item.get("effect_review") != "passed" or
            item.get("sfx_profile", {}).get("identification_review") != "passed" or
            item.get("origin", {}).get("audit", {}).get("status") != "passed"):
        raise ValueError(f"SFX asset {asset_id} lacks current catalogue listening approval")


def write_new(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as target:
        json.dump(value, target, indent=2, ensure_ascii=False)
        target.write("\n")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def snapshot_preflight(plan: Path, timeline_path: Path) -> Path:
    """Keep the approved plan bytes beside one immutable timeline revision."""
    if plan.name != "plan.json":
        raise ValueError("Preflight source must be plan.json")
    sources = [plan, plan.with_name("approval.json"),
               plan.with_name("checklist.json")]
    if not all(path.is_file() for path in sources):
        raise ValueError("Approved preflight plan, approval, or checklist is missing")
    snapshot = timeline_path.resolve().with_suffix(".preflight")
    if snapshot.exists():
        raise ValueError(f"Preflight snapshot already exists: {snapshot}")
    snapshot.mkdir(parents=True)
    for source in sources:
        (snapshot / source.name).write_bytes(source.read_bytes())
    return snapshot / "plan.json"


def asset_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError(f"Asset path must be relative to source_root: {relative!r}")
    resolved = (root / relative).resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError(f"Missing or unsafe asset: {relative}")
    return resolved


def _number(value: object, name: str, *, minimum: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(number) or number < minimum:
        raise ValueError(f"{name} must be finite and >= {minimum}")
    return number


def _retime_source(path: Path, fps: float) -> dict:
    """Reject uncertain picture timing before a retime enters final export."""
    def probe(*options: str) -> dict:
        result = subprocess.run(["ffprobe", "-v", "error", *options,
                                 "-of", "json", str(path)], capture_output=True,
                                text=True, encoding="utf-8", errors="replace")
        if result.returncode:
            raise ValueError("Cannot probe retime source: " + result.stderr[-300:])
        return json.loads(result.stdout)
    data = probe("-show_streams", "-show_format")
    streams = [item for item in data.get("streams", []) if item.get("codec_type") == "video"]
    if len(streams) != 1:
        raise ValueError("Retime needs one video stream")
    video = streams[0]
    if (video.get("codec_name") != "h264" or video.get("pix_fmt") != "yuv420p"
            or video.get("color_primaries") == "bt2020"
            or video.get("color_transfer") not in {"bt709", "smpte170m", "bt470bg",
                                                   "iec61966-2-1", "gamma22", "gamma28"}
            or any("dovi" in json.dumps(side).lower() or
                   "dolby vision" in json.dumps(side).lower()
                   for side in video.get("side_data_list", []))
            or any(int(side.get("rotation", 0)) for side in video.get("side_data_list", []))):
        raise ValueError("Retime needs zero-rotation, explicitly tagged SDR H.264 8-bit source")
    rate = Fraction(video.get("avg_frame_rate", "0/1"))
    if not rate or abs(float(rate) - fps) > .001 or rate != Fraction(video.get("r_frame_rate", "0/1")):
        raise ValueError("Retime needs source CFR matching output frame rate")
    frames = probe("-select_streams", "v:0", "-show_frames", "-show_entries",
                   "frame=best_effort_timestamp_time").get("frames", [])
    if not frames or len(frames) > 2_000_000:
        raise ValueError("Retime source frame count is unavailable or excessive")
    for index, frame in enumerate(frames):
        if abs(float(frame["best_effort_timestamp_time"]) - index / fps) > .002:
            raise ValueError("Retime source has variable frame timing")
    return {"frames": len(frames), "duration": len(frames) / fps,
            "width": int(video["width"]), "height": int(video["height"]),
            "has_audio": any(s.get("codec_type") == "audio"
                             for s in data.get("streams", []))}


def _resolve_retime(clip: dict, fps: float, source: dict) -> dict:
    """Convert one finite source span into frame-aligned output timing."""
    retime = clip.get("retime")
    if not isinstance(retime, dict) or retime.get("method") not in RETIME_METHODS:
        raise ValueError(f"Unsupported retime on {clip['id']}")
    method = retime["method"]
    allowed = {"method", "audio"} | {
        "speed": {"factor"}, "freeze": {"hold_seconds"},
        "reverse": set(), "loop": {"count"}}[method]
    if set(retime) - allowed:
        raise ValueError(f"Unknown retime parameters on {clip['id']}")
    first = round(clip["source_in"] * fps)
    last = round(clip["source_out"] * fps)
    if (abs(clip["source_in"] - first / fps) > .002
            or abs(clip["source_out"] - last / fps) > .002
            or first < 0 or last > source["frames"] or last <= first):
        raise ValueError(f"Retime source span must align with existing frames: {clip['id']}")
    input_frames = last - first
    audio = retime.get("audio")
    if method == "speed":
        factor = _number(retime.get("factor"), "retime.factor", minimum=.25)
        if factor > 4 or abs(factor - 1) < .01 or audio not in {"tempo", "mute"}:
            raise ValueError("Speed needs factor 0.25-4 away from 1 and tempo or mute audio")
        output_frames = round(input_frames / factor)
        if output_frames < 2 or output_frames > fps * 60:
            raise ValueError("Speed output must span 2 frames to 60 seconds")
        effective_factor = input_frames / output_frames
    elif method == "freeze":
        hold = _number(retime.get("hold_seconds"), "retime.hold_seconds", minimum=.1)
        if input_frames != 1 or hold > 10 or audio != "mute":
            raise ValueError("Freeze needs one source frame, hold <= 10 seconds, and mute audio")
        output_frames = round(hold * fps)
        if abs(output_frames / fps - hold) > .002:
            raise ValueError("Freeze hold must align with output frames")
        effective_factor = None
    elif method == "reverse":
        if input_frames > fps * 15 or audio not in {"reverse", "mute"}:
            raise ValueError("Reverse needs <= 15 seconds and reverse or mute audio")
        if input_frames * source["width"] * source["height"] * 3 // 2 > 512 * 1024 * 1024:
            raise ValueError("Reverse frame buffer exceeds the 512 MiB method limit")
        output_frames, effective_factor = input_frames, None
    else:
        count = retime.get("count")
        if (not isinstance(count, int) or isinstance(count, bool) or not 2 <= count <= 8
                or input_frames > fps * 10 or input_frames * count > fps * 60
                or audio not in {"repeat", "mute"}):
            raise ValueError("Loop needs count 2-8, <=10-second input, <=60-second output and repeat or mute audio")
        if input_frames * source["width"] * source["height"] * 3 // 2 > 256 * 1024 * 1024:
            raise ValueError("Loop frame buffer exceeds the 256 MiB method limit")
        output_frames, effective_factor = input_frames * count, None
    if audio != "mute" and not source["has_audio"]:
        raise ValueError("Retime requested source audio but the source is silent")
    return {**retime, "input_frames": input_frames, "output_frames": output_frames,
            "effective_factor": effective_factor, "duration": output_frames / fps}


def make_initial(plan: Path, source: Path, output: Path, *, fps: int,
                 width: int, height: int) -> dict:
    plan = plan.resolve()
    source = source.resolve()
    output = output.resolve()
    if not plan.is_file() or not source.is_file():
        raise ValueError("Approved plan and source must exist")
    root = source.parent
    if output == source or output == plan:
        raise ValueError("Output cannot overwrite an input")
    return {
        "schema": SCHEMA, "revision": 1, "parent_sha256": None,
        "plan_file": str(plan), "plan_sha256": sha256_file(plan),
        "source_root": str(root),
        "output": str(output),
        "fps": fps, "width": width, "height": height,
        "color_policy": "sdr",
        "audio_policy": "mix", "video_policy": "encode", "video_preset": "medium",
        "picture": [{"id": "p0001", "source": source.name,
                     "sha256": sha256_file(source), "source_in": 0}],
        "transitions": [], "operations": [], "audio": [],
    }


def validate(timeline: dict, *, require_review: bool = True) -> dict:
    if timeline.get("schema") != SCHEMA:
        raise ValueError("Unsupported delivery timeline schema")
    if not isinstance(timeline.get("revision"), int) or timeline["revision"] < 1:
        raise ValueError("Invalid timeline revision")
    root = Path(timeline["source_root"]).resolve()
    if not root.is_dir():
        raise ValueError("Missing source_root")
    plan = Path(timeline["plan_file"]).resolve()
    if not plan.is_file() or sha256_file(plan) != timeline.get("plan_sha256"):
        raise ValueError("Production plan changed or is missing")
    plan_data = load(plan)
    if (plan.name != "plan.json"
            or plan_data.get("schema_version") != 1
            or plan_data.get("kind") != "edited"
            or plan_data.get("stage") != "edited-render"
            or not isinstance(plan_data.get("steps"), list)
            or not plan_data["steps"]):
        raise ValueError("A versioned edited-render Content Studio plan is required")
    plan_approval = plan.with_name("approval.json")
    if not plan_approval.is_file():
        raise ValueError("Human plan approval is missing")
    approved_plan = load(plan_approval)
    if (approved_plan.get("plan_sha256") != timeline["plan_sha256"]
            or not approved_plan.get("review_note")):
        raise ValueError("Production plan approval is stale or incomplete")
    checklist = plan.with_name("checklist.json")
    if not checklist.is_file():
        raise ValueError("Approved plan checklist is missing")
    checklist_data = load(checklist)
    if (checklist_data.get("plan_sha256") != timeline["plan_sha256"]
            or [item.get("id") for item in checklist_data.get("items", [])]
            != [step.get("id") for step in plan_data["steps"]]):
        raise ValueError("Approved plan checklist is stale")
    fps = _number(timeline.get("fps"), "fps", minimum=1)
    width, height = timeline.get("width"), timeline.get("height")
    if (not isinstance(width, int) or not isinstance(height, int)
            or width < 2 or height < 2 or width % 2 or height % 2):
        raise ValueError("Output dimensions must be positive even integers")
    video_policy = timeline.get("video_policy", "encode")
    if video_policy not in {"encode", "copy_source"}:
        raise ValueError("Unsupported video_policy")
    if (video_policy == "encode" and timeline.get("color_policy") != "sdr") or (
            video_policy == "copy_source" and timeline.get("color_policy") != "preserve"):
        raise ValueError("SDR encoding or exact source-picture preservation is required")
    audio_policy = timeline.get("audio_policy", "mix")
    if audio_policy not in {"mix", "copy_source"}:
        raise ValueError("Unsupported audio_policy")
    video_preset = timeline.get("video_preset", "medium")
    if video_preset not in VIDEO_PRESETS:
        raise ValueError("Unsupported video_preset")
    output = Path(timeline["output"]).resolve()

    picture = timeline.get("picture")
    if not isinstance(picture, list) or not picture:
        raise ValueError("Timeline needs at least one picture clip")
    ids: set[str] = set()
    resolved: list[dict] = []
    verified_sources: dict[Path, str] = {}
    retime_sources: dict[Path, dict] = {}
    for clip in picture:
        clip_id = clip.get("id")
        if not isinstance(clip_id, str) or not clip_id or clip_id in ids:
            raise ValueError("Duplicate or missing picture clip ID")
        ids.add(clip_id)
        source = asset_path(root, clip.get("source"))
        # Reused source spans share one byte identity; hash a long original
        # once per validation while still checking every clip's declared hash.
        if source not in verified_sources:
            verified_sources[source] = sha256_file(source)
        if verified_sources[source] != clip.get("sha256"):
            raise ValueError(f"Picture source changed: {clip_id}")
        gain = _number(clip.get("audio_gain", 1), f"{clip_id}.audio_gain")
        if gain > 2:
            raise ValueError("Source audio gain must be <= 2")
        source_in = _number(clip.get("source_in"), f"{clip_id}.source_in")
        source_out = clip.get("source_out")
        if source_out is None:
            raise ValueError(f"{clip_id}.source_out is required before approval")
        source_out = _number(source_out, f"{clip_id}.source_out")
        if source_out <= source_in:
            raise ValueError(f"Invalid source range: {clip_id}")
        result = {**clip, "path": source, "duration": source_out - source_in,
                  "source_duration": source_out - source_in,
                  "source_in": source_in, "source_out": source_out}
        if "retime" in clip:
            if require_review and clip.get("retime_review_status") != "approved":
                raise ValueError(f"Retime {clip_id} lacks human motion and sound review")
            if video_policy != "encode" or audio_policy != "mix":
                raise ValueError("Retime needs SDR picture encode and mixed audio")
            if source not in retime_sources:
                retime_sources[source] = _retime_source(source, fps)
            result["retime_resolved"] = _resolve_retime(result, fps, retime_sources[source])
            result["duration"] = result["retime_resolved"]["duration"]
        resolved.append(result)
    transitions = timeline.get("transitions", [])
    if not isinstance(transitions, list):
        raise ValueError("transitions must be a list")
    by_after: dict[str, dict] = {}
    for cue in transitions:
        after = cue.get("after")
        if after not in ids or after == resolved[-1]["id"] or after in by_after:
            raise ValueError(f"Invalid transition boundary: {after}")
        if cue.get("id") not in JOIN_TRANSITIONS:
            raise ValueError(f"Unsupported join transition: {cue.get('id')}")
        if require_review and cue.get("review_status") != "approved":
            raise ValueError(f"Transition after {after} lacks human review")
        duration = _number(cue.get("duration"), "transition.duration", minimum=0.15)
        if duration > 3:
            raise ValueError("transition.duration must be <= 3 seconds")
        by_after[after] = {**cue, "duration": duration}
    cursor = 0.0
    for clip in resolved:
        clip["start"] = cursor
        clip["end"] = cursor + clip["duration"]
        overlap = by_after.get(clip["id"], {}).get("duration", 0.0)
        if overlap and overlap >= clip["duration"]:
            raise ValueError("Transition overlap must be shorter than its clip")
        cursor = clip["end"] - overlap
    duration = resolved[-1]["end"]
    for index in range(len(resolved) - 1):
        overlap = by_after.get(resolved[index]["id"], {}).get("duration", 0.0)
        if overlap and overlap >= resolved[index + 1]["duration"]:
            raise ValueError("Transition overlap must be shorter than the next clip")
    if any("retime_resolved" in clip for clip in resolved):
        for index, clip in enumerate(resolved):
            if "retime_resolved" in clip and (
                    clip["id"] in by_after or
                    (index and resolved[index - 1]["id"] in by_after)):
                raise ValueError("Retime with adjacent join transition is unsupported")
    operations = timeline.get("operations", [])
    if not isinstance(operations, list):
        raise ValueError("operations must be a list")
    for item in operations:
        op_id = item.get("id")
        if not isinstance(op_id, str) or not op_id or op_id in ids:
            raise ValueError("Duplicate or missing operation ID")
        ids.add(op_id)
        kind = item.get("method")
        if kind not in PICTURE_METHODS | GRAPHIC_METHODS | AUDIO_METHODS | POINT_TRANSITIONS:
            raise ValueError(f"Unsupported timeline method: {kind}")
        if require_review and item.get("review_status") != "approved":
            raise ValueError(f"Operation {op_id} lacks human review")
        start = _number(item.get("start"), f"{op_id}.start")
        end = _number(item.get("end"), f"{op_id}.end")
        if not start < end <= duration + 1e-6:
            raise ValueError(f"Operation {op_id} is outside the resolved timeline")
        if kind == "loudnorm" and (abs(start) > 1e-6 or abs(end - duration) > 1e-6
                                    or sum(other.get("method") == "loudnorm"
                                           for other in operations) != 1):
            raise ValueError("Final-mix loudnorm must be one operation spanning the whole timeline")
        if kind in POINT_TRANSITIONS and not .15 <= end - start <= 3:
            raise ValueError(f"Point transition {op_id} must last 0.15-3 seconds")
        if kind in PICTURE_METHODS:
            affected = [c for c in resolved if start < c["end"] and end > c["start"]]
            if not affected:
                raise ValueError(f"Picture operation {op_id} affects no surviving frames")
            if any("retime_resolved" in c for c in affected):
                raise ValueError(f"Picture operation {op_id} overlaps a retimed clip")
        if kind == "color-eq":
            for field, low, high, default in (
                    ("brightness", -.3, .3, 0),
                    ("contrast", .5, 1.5, 1),
                    ("saturation", 0, 2, 1)):
                value = _number(item.get(field, default), f"{op_id}.{field}",
                                minimum=low)
                if value > high:
                    raise ValueError(f"{op_id}.{field} exceeds {high}")
        if kind == "crop":
            coordinates = {
                name: _number(item.get(name), f"{op_id}.{name}")
                for name in ("x", "y", "w", "h")
            }
            if (coordinates["w"] <= 0 or coordinates["h"] <= 0
                    or coordinates["x"] + coordinates["w"] > 1
                    or coordinates["y"] + coordinates["h"] > 1):
                raise ValueError(f"{op_id} crop must fit within normalized source bounds")
            # Hero crops keep their selection, crop proposal, and source
            # evidence together so later edits cannot reuse stale approval.
            bindings = (("clip_selection", "selection"),
                        ("clip_proposal", "proposal"),
                        ("clip_manifest", "manifest"))
            present = [item.get(f"{prefix}_file") is not None
                       or item.get(f"{prefix}_sha256") is not None
                       for prefix, _ in bindings]
            if any(present) and not all(present):
                raise ValueError(f"Hero crop needs all evidence bindings: {op_id}")
            for prefix, label in bindings:
                path_value = item.get(f"{prefix}_file")
                digest = item.get(f"{prefix}_sha256")
                if path_value is None and digest is None:
                    continue
                if not isinstance(path_value, str) or not Path(path_value).is_absolute():
                    raise ValueError(f"Clip {label} path must be absolute: {op_id}")
                evidence_path = Path(path_value).resolve()
                if (not evidence_path.is_file() or not isinstance(digest, str)
                        or sha256_file(evidence_path) != digest):
                    raise ValueError(f"Clip {label} changed or is missing: {op_id}")
            if item.get("clip_framing_file") or item.get("clip_framing_sha256"):
                raw_path = item.get("clip_framing_file")
                if not isinstance(raw_path, str) or not Path(raw_path).is_absolute():
                    raise ValueError(f"Clip framing path must be absolute: {op_id}")
                evidence_path = Path(raw_path).resolve()
                if (not evidence_path.is_file()
                        or sha256_file(evidence_path) != item.get("clip_framing_sha256")):
                    raise ValueError(f"Clip framing evidence changed or is missing: {op_id}")
        if kind == "lens-correction":
            for field in ("k1", "k2"):
                value = _number(item.get(field, 0), f"{op_id}.{field}", minimum=-.5)
                if value > .5:
                    raise ValueError(f"{op_id}.{field} must be between -0.5 and 0.5")
        if kind == "upscale-lanczos" and item.get("scale") not in (2, 4):
            raise ValueError("Lanczos upscale scale must be 2 or 4")
        if kind == "cross-blur":
            strength = _number(item.get("blur_sigma", 10), f"{op_id}.blur_sigma",
                               minimum=1)
            if strength > 80:
                raise ValueError(f"{op_id}.blur_sigma must be <= 80")
        if kind == "title":
            font = asset_path(root, item.get("font_source"))
            if sha256_file(font) != item.get("font_sha256"):
                raise ValueError(f"Title font changed: {op_id}")
        if kind == "text-behind-subject":
            # The matte is an explicit, reviewable foreground layer. Guessing a
            # person's outline during final render would make the edit unstable.
            font = asset_path(root, item.get("font_source"))
            matte = asset_path(root, item.get("matte_source"))
            if sha256_file(font) != item.get("font_sha256"):
                raise ValueError(f"Title font changed: {op_id}")
            if sha256_file(matte) != item.get("matte_sha256"):
                raise ValueError(f"Foreground matte changed: {op_id}")
            if matte.suffix.lower() not in {".png", ".mp4", ".mov", ".mkv"}:
                raise ValueError(f"Foreground matte format is unsupported: {op_id}")
            title = item.get("text")
            if not isinstance(title, str) or not 1 <= len(title.strip()) <= 80:
                raise ValueError(f"Text-behind-subject title is invalid: {op_id}")
            for name, default in (("from_y", .55), ("to_y", .12),
                                  ("font_height", .09)):
                value = _number(item.get(name, default), f"{op_id}.{name}")
                if value > 1 or (name == "font_height" and value < .02):
                    raise ValueError(f"{op_id}.{name} must fit in the canvas")
            rise = _number(item.get("rise_seconds", 1), f"{op_id}.rise_seconds",
                           minimum=.1)
            if rise > end - start:
                raise ValueError(f"{op_id}.rise_seconds exceeds the cue range")
            # One matte represents one source range. A join overlap contains
            # pixels from two shots and needs a separately authored composite.
            if not any(start >= clip["start"] and end <= clip["end"]
                       for clip in resolved):
                raise ValueError(f"Foreground matte cue crosses shots: {op_id}")
            for clip in resolved[:-1]:
                overlap = by_after.get(clip["id"], {}).get("duration", 0)
                if overlap and start < clip["end"] and end > clip["end"] - overlap:
                    raise ValueError(f"Foreground matte cue overlaps a join: {op_id}")
        if kind == "object-blur":
            # A reviewed full-frame matte aligns only to the untouched manual
            # render. Reject remapped pictures rather than blur the wrong pixels.
            if (len(resolved) != 1 or resolved[0]["source_in"] != 0
                    or by_after or abs(start) > 1e-6 or abs(end - duration) > 1e-6
                    or video_policy != "encode" or timeline["color_policy"] != "sdr"
                    or any(other is not item and other["method"] not in AUDIO_METHODS
                           for other in operations)):
                raise ValueError("Object blur needs one uncut SDR picture without other picture effects")
            mask = asset_path(root, item.get("mask_source"))
            analysis_path = asset_path(root, item.get("analysis_source"))
            if (mask.suffix.lower() != ".mkv"
                    or sha256_file(mask) != item.get("mask_sha256")
                    or sha256_file(analysis_path) != item.get("analysis_sha256")):
                raise ValueError(f"Object-blur mask or analysis changed: {op_id}")
            analysis = load(analysis_path)
            expected_frames = round(duration * fps)
            if (analysis.get("schema") != "content-studio.object-blur.v1"
                    or analysis.get("source_sha256") != resolved[0]["sha256"]
                    or analysis.get("mask_sha256") != item["mask_sha256"]
                    or analysis.get("target") != item.get("target")
                    or analysis.get("frames") != expected_frames
                    or analysis.get("width") != width or analysis.get("height") != height
                    or abs(float(analysis.get("fps", -1)) - fps) > 1e-6
                    or abs(float(analysis.get("duration", -1)) - duration) > .01):
                raise ValueError(f"Object-blur analysis does not match the picture: {op_id}")
            if (analysis.get("detections_sha256") != sha256_file(
                    analysis_path.with_name("detections.jsonl"))
                    or analysis.get("frames_sha256") != sha256_file(
                        analysis_path.with_name("frames.jsonl"))):
                raise ValueError(f"Object-blur frame evidence changed: {op_id}")
            flags = analysis.get("flagged_frames")
            if (not isinstance(flags, list)
                    or any(not isinstance(frame, int) or not 0 <= frame < expected_frames
                           for frame in flags)
                    or flags != sorted(set(flags))):
                raise ValueError(f"Object-blur uncertainty list is invalid: {op_id}")
            # Probe the mask's actual stream; a manifest cannot make a short or
            # mismatched sidecar safe for a full-length redaction.
            probe = subprocess.run([
                "ffprobe", "-v", "error", "-show_streams", "-show_format",
                "-of", "json", str(mask)], capture_output=True, text=True, check=True)
            media = json.loads(probe.stdout)
            stream = next((part for part in media["streams"]
                           if part.get("codec_type") == "video"), None)
            if (not stream or stream.get("codec_name") != "ffv1"
                    or stream.get("width") != width or stream.get("height") != height
                    or abs(float(Fraction(stream.get("r_frame_rate", "0/1"))) - fps) > 1e-6
                    or float(media["format"].get("duration", 0)) + 1 / fps + .002 < duration):
                raise ValueError(f"Object-blur mask stream is incomplete: {op_id}")
            review_path = item.get("coverage_review_source")
            if review_path:
                review = asset_path(root, review_path)
                if sha256_file(review) != item.get("coverage_review_sha256"):
                    raise ValueError(f"Object-blur coverage review changed: {op_id}")
                evidence = load(review)
                if (evidence.get("actor") != "human" or not evidence.get("reviewer")
                        or not evidence.get("review_note")
                        or evidence.get("source_sha256") != resolved[0]["sha256"]
                        or evidence.get("analysis_sha256") != item["analysis_sha256"]
                        or evidence.get("mask_sha256") != item["mask_sha256"]
                        or evidence.get("frames_reviewed") != expected_frames
                        or evidence.get("resolved_frames") != flags):
                    raise ValueError(f"Object-blur coverage review is incomplete: {op_id}")
            elif require_review:
                raise ValueError(f"Object-blur full-frame coverage review is missing: {op_id}")
        if kind == "motion-graphics-ass":
            # ASS cues carry their own times, so the sidecar spans the full edit.
            if abs(start) > 1e-6 or abs(end - duration) > 1e-6:
                raise ValueError("ASS sidecar must span the full timeline")
            sidecar = asset_path(root, item.get("source"))
            if sidecar.suffix.lower() != ".ass" or sha256_file(sidecar) != item.get("sha256"):
                raise ValueError(f"Motion-graphics sidecar changed or is invalid: {op_id}")
            if "font_source" in item or "font_sha256" in item:
                # Captions bind the exact font bytes as well as the ASS script.
                font = asset_path(root, item.get("font_source"))
                if sha256_file(font) != item.get("font_sha256"):
                    raise ValueError(f"ASS font changed or is invalid: {op_id}")
    audio = timeline.get("audio", [])
    if not isinstance(audio, list):
        raise ValueError("audio must be a list")
    for cue in audio:
        cue_id = cue.get("id")
        if not isinstance(cue_id, str) or not cue_id or cue_id in ids:
            raise ValueError("Duplicate or missing audio cue ID")
        ids.add(cue_id)
        if cue.get("kind") not in {"voice", "music", "sfx", "external_sync"}:
            raise ValueError(f"Unsupported audio cue: {cue.get('kind')}")
        source = asset_path(root, cue.get("source"))
        if sha256_file(source) != cue.get("sha256"):
            raise ValueError(f"Audio asset changed: {cue_id}")
        if require_review and cue.get("review_status") != "approved":
            raise ValueError(f"Audio cue {cue_id} lacks human review")
        if require_review and cue.get("sound_review_required"):
            raise ValueError(f"SFX cue {cue_id} lacks sound listening review")
        if require_review and cue.get("kind") == "sfx" and cue.get("asset_id"):
            _approved_sfx_asset(cue["asset_id"], cue["sha256"])
        at = _number(cue.get("start"), f"{cue_id}.start")
        if at >= duration:
            raise ValueError(f"Audio cue {cue_id} starts outside the timeline")
        if cue["kind"] == "external_sync":
            if any("retime_resolved" in clip for clip in resolved):
                raise ValueError("External recorder sync cannot cross a retime")
            # A raw-camera sync cannot be transferred across unknown manual cuts.
            # The analysis must be rerun against the one supplied edited picture.
            if (len(resolved) != 1 or resolved[0]["source_in"] != 0
                    or by_after or video_policy != "encode"
                    or timeline["color_policy"] != "sdr"
                    or audio_policy != "mix"
                    or float(resolved[0].get("audio_gain", 1)) != 0
                    or sum(item.get("kind") == "external_sync" for item in audio) != 1
                    or at != 0 or cue.get("loop")):
                raise ValueError("External sync needs one uncut SDR manual edit, muted source audio, and start zero")
            report_path = asset_path(root, cue.get("sync_report_source"))
            if sha256_file(report_path) != cue.get("sync_report_sha256"):
                raise ValueError(f"External sync report changed: {cue_id}")
            report = load(report_path)
            confidence = _number(report.get("confidence"), "sync report confidence")
            if (report.get("status") != "REVIEW"
                    or report.get("method") != "rms-envelope-correlation-v1"
                    or not .4 <= confidence <= 1
                    or report.get("reference_sha256") != resolved[0]["sha256"]
                    or report.get("external_sha256") != cue["sha256"]
                    or abs(resolved[0]["source_out"] -
                           _number(report.get("reference_duration_seconds"),
                                   "sync report duration")) > .1):
                raise ValueError(f"External sync report does not match the approved sources: {cue_id}")
            offset = _number(cue.get("offset_seconds"), f"{cue_id}.offset_seconds",
                             minimum=-180)
            report_offset = _number(report.get("offset_seconds"), "sync report offset",
                                    minimum=-180)
            if offset > 180 or abs(offset - report_offset) > .0001:
                raise ValueError(f"External sync offset differs from analysis: {cue_id}")
            drift = _number(cue.get("drift_ppm", 0), f"{cue_id}.drift_ppm",
                            minimum=-5000)
            if drift > 5000:
                raise ValueError(f"External sync drift exceeds adapter limit: {cue_id}")
            measured_drift = report.get("drift_ppm")
            if measured_drift is None:
                if (drift != 0 or cue.get("drift_assumption") != "zero_for_short_clip"
                        or report["reference_duration_seconds"] >= 30):
                    raise ValueError(f"External sync needs explicit short-clip drift assumption: {cue_id}")
            elif abs(drift - _number(measured_drift, "sync report drift", minimum=-5000)) > .1:
                raise ValueError(f"External sync drift differs from analysis: {cue_id}")
        gain = _number(cue.get("gain", 1), f"{cue_id}.gain")
        if gain > 2:
            raise ValueError("Audio cue gain must be <= 2")
        if "loop" in cue:
            # A repeated licensed music bed stays an input to the single final
            # encode; its finite span is explicit in the reviewed timeline.
            if cue.get("loop") is not True or cue["kind"] != "music":
                raise ValueError(f"Only music cues support loop=true: {cue_id}")
            length = _number(cue.get("duration"), f"{cue_id}.duration",
                             minimum=.001)
            if at + length > duration + .001:
                raise ValueError(f"Looped music cue exceeds timeline: {cue_id}")
            for fade in ("fade_in", "fade_out"):
                value = _number(cue.get(fade, 0), f"{cue_id}.{fade}")
                if value > min(length / 2, 10):
                    raise ValueError(f"{cue_id}.{fade} exceeds the music span")
    if video_policy == "copy_source":
        # Audio revisions may mute the finished source's old mix while every
        # coded picture packet still bypasses the video filter graph.
        if (len(resolved) != 1 or resolved[0]["source_in"] != 0 or
                by_after or any(item["method"] not in AUDIO_METHODS
                                for item in operations) or audio_policy != "mix"):
            raise ValueError("copy_source video needs one uncut picture and audio-only changes")
    if audio_policy == "copy_source":
        # Stream copy is valid only when the picture edit cannot shift source audio.
        if (len(resolved) != 1 or resolved[0]["source_in"] != 0
                or transitions or audio
                or any(item["method"] in AUDIO_METHODS for item in operations)
                or float(resolved[0].get("audio_gain", 1)) != 1):
            raise ValueError("copy_source requires one uncut clip and no audio edits")
    input_paths = [c["path"] for c in resolved]
    input_paths += [asset_path(root, c["source"]) for c in audio]
    input_paths += [asset_path(root, c["sync_report_source"]) for c in audio
                    if c["kind"] == "external_sync"]
    input_paths += [asset_path(root, o["font_source"]) for o in operations if o["method"] == "title"]
    input_paths += [asset_path(root, o["source"]) for o in operations if o["method"] == "motion-graphics-ass"]
    input_paths += [asset_path(root, o["font_source"]) for o in operations
                    if o["method"] == "motion-graphics-ass" and o.get("font_source")]
    input_paths += [asset_path(root, o["matte_source"]) for o in operations
                    if o["method"] == "text-behind-subject"]
    input_paths += [asset_path(root, o["font_source"]) for o in operations
                    if o["method"] == "text-behind-subject"]
    input_paths += [asset_path(root, o[key]) for o in operations
                    if o["method"] == "object-blur"
                    for key in ("mask_source", "analysis_source")]
    input_paths += [asset_path(root, o["coverage_review_source"]) for o in operations
                    if o["method"] == "object-blur" and o.get("coverage_review_source")]
    input_paths += [Path(o[key]).resolve() for o in operations
                    if o["method"] == "crop"
                    for key in ("clip_selection_file", "clip_proposal_file",
                                "clip_manifest_file", "clip_framing_file")
                    if o.get(key)]
    if output in input_paths or output == plan:
        raise ValueError("Output cannot overwrite an input")
    return {"clips": resolved, "transitions": by_after, "operations": operations,
            "audio": audio, "duration": duration, "fps": fps, "width": width,
            "height": height, "root": root, "output": output,
            "audio_policy": audio_policy, "video_policy": video_policy,
            "video_preset": video_preset}


def revise(timeline: dict, changes: dict, *, new_output: str) -> dict:
    """A revision is a copy; the old bytes remain eligible for audit."""
    allowed = {"picture", "transitions", "operations", "audio", "fps",
               "width", "height", "color_policy", "audio_policy", "video_policy",
               "video_preset"}
    if not isinstance(changes, dict) or not changes or set(changes) - allowed:
        raise ValueError("Revision changes contain unsupported fields")
    updated = copy.deepcopy(timeline)
    for key, value in changes.items():
        updated[key] = value
    updated["revision"] = timeline["revision"] + 1
    updated["parent_sha256"] = hashlib.sha256(
        json.dumps(timeline, sort_keys=True).encode("utf-8")).hexdigest()
    updated["output"] = str(Path(new_output).resolve())
    return updated
