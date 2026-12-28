"""Read-only HDR/SDR motion screening. Decisions always require visual review."""
import argparse
import hashlib
import json
import subprocess as sp
import sys
from pathlib import Path

import numpy as np

EDIT = Path(__file__).resolve().parents[3] / "edit"
sys.path.insert(0, str(EDIT / "tilt-cuts/scripts"))
from tilt import estimate_roll, fastpan

VERSION = "shorts-motion-1"
FPS = 30
HIDDEN = getattr(sp, "CREATE_NO_WINDOW", 0)


def measure(frames, start):
    # Never include a cut in the velocity estimate. Ignore title and watermark bands.
    h, w = frames.shape[1:]
    body = frames[:, h // 9:4*h // 5]
    window = np.outer(np.hanning(body.shape[1]), np.hanning(w)).astype("float32")
    shifts = np.array([fastpan.phase_translation(a, b, window)[:2]
                       for a, b in zip(body, body[1:])] or [(0, 0)])
    n = min(12, len(shifts))
    pan = abs(np.convolve(shifts[:, 0], np.ones(n), "valid")) / w
    jerk = np.linalg.norm(np.diff(shifts, axis=0), axis=1) / w
    rolls = [estimate_roll(frame) for frame in body[::3]]
    reliable = [angle for angle, confidence in rolls if confidence >= .16]
    roll = float(np.median(reliable)) if reliable else None
    detail = abs(np.diff(body.astype("float32"), axis=2)).mean(axis=(1, 2))
    flags = []
    if roll is None:
        flags.append("roll uncertain")
    elif abs(roll) >= 4:
        flags.append("tilt")
    if pan.max() >= .30:
        flags.append("pan")
    if len(jerk) and np.percentile(jerk, 95) >= .05:
        flags.append("shake")
    if np.percentile(detail, 10) < 2:
        flags.append("soft or low texture")
    return dict(start=start, end=start+len(frames), flags=flags,
                roll_deg=None if roll is None else round(roll, 2),
                pan_widths=round(float(pan.max()), 3), pan_frame=start+int(pan.argmax()),
                jerk_p95=round(float(np.percentile(jerk, 95)), 4) if len(jerk) else 0,
                detail_p10=round(float(np.percentile(detail, 10)), 2))


def scan(source, output, timeline=None):
    # Normalize only the analysis clock. Never use these frame numbers for a VFR stream copy.
    digest = fastpan.sha256_file(source)
    cuts = fastpan.sha256_file(timeline) if timeline else None
    key = dict(version=VERSION, sha256=digest, timeline_sha256=cuts)
    if output.exists():
        cached = fastpan.read_json(output)
        if all(cached.get(k) == v for k, v in key.items()):
            return cached
        raise ValueError("Stale scan. Choose a new evidence path.")
    info = json.loads(sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_streams", "-of", "json", str(source)], creationflags=HIDDEN))["streams"][0]
    rotated = any(int(x.get("rotation", 0)) % 180 for x in info.get("side_data_list", []))
    aspect = info["width"] / info["height"]
    if rotated:
        aspect = 1 / aspect
    w, h = (144, round(144 / aspect)) if aspect < 1 else (round(144 * aspect), 144)
    spans = fastpan.read_json(timeline)["shots"] if timeline else None
    if timeline and (not spans or fastpan.read_json(timeline)["fps"] != FPS):
        raise ValueError("Supply contiguous 30 fps analysis ranges")
    cmd = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-threads", "3", "-i", str(source),
           "-an", "-filter_threads", "2", "-vf", f"fps={FPS},scale={w}:{h}:flags=area",
           "-pix_fmt", "gray", "-f", "rawvideo", "-"]
    ranges = []
    pos = 0
    with sp.Popen(cmd, stdout=sp.PIPE, creationflags=HIDDEN) as proc:
        try:
            while not spans or len(ranges) < len(spans):
                span = spans[len(ranges)] if spans else dict(frame=pos, count=60)
                if span["frame"] != pos or span["count"] <= 0:
                    raise ValueError("Gap or overlap in shot coverage")
                data = proc.stdout.read(span["count"] * w * h)
                if not data and not spans:
                    break
                frames = np.frombuffer(data, np.uint8).reshape(-1, h, w)
                if spans and len(frames) != span["count"]:
                    raise ValueError("Timeline extends beyond video")
                ranges.append(measure(frames, pos))
                pos += len(frames)
            if proc.stdout.read(1) or proc.wait() or not ranges:
                raise ValueError("Incomplete scan or uncovered video")
        finally:
            if proc.poll() is None:
                proc.kill()
    report = dict(**key, source=str(source.resolve()), fps=FPS, frames=pos,
                  transfer=info.get("color_transfer", "unknown"), ranges=ranges)
    fastpan.write_new(output, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--timeline", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = scan(args.input, args.output, args.timeline)
    print(result["frames"], "frames,", len(result["ranges"]), "ranges")
