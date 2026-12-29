"""Flag one-frame picture pops in an encoded video for independent visual review."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np


def pop_tiles(before, current, after, tile=20, threshold=18.0):
    """A temporary change differs from both neighbors while the neighbors agree."""
    if before.shape != current.shape or current.shape != after.shape:
        raise ValueError("Frames must have matching dimensions")
    height, width = current.shape
    found = []
    for top in range(0, height, tile):
        for left in range(0, width, tile):
            section = np.s_[top:min(top + tile, height), left:min(left + tile, width)]
            a = before[section].astype(np.int16)
            b = current[section].astype(np.int16)
            c = after[section].astype(np.int16)
            # Real motion and a normal cut do not return to the earlier image in one frame.
            score = min(np.abs(b - a).mean(), np.abs(b - c).mean()) - np.abs(a - c).mean()
            if score >= threshold:
                found.append({"box": [left, top, min(left + tile, width), min(top + tile, height)],
                              "score": round(float(score), 2)})
    return sorted(found, key=lambda row: row["score"], reverse=True)


def cluster_candidates(rows, fps, max_gap_seconds=0.4):
    """Group recurring pops at one screen location into a reviewable shot range."""
    groups = []
    gap = max(1, round(max_gap_seconds * fps))
    for row in rows:
        box = row["tiles"][0]["box"]
        previous = groups[-1] if groups else None
        if previous and row["frame"] - previous["end_frame"] <= gap and box == previous["box"]:
            previous["end_frame"] = row["frame"]
            previous["frame_pops"] += 1
            if row["tiles"][0]["score"] > previous["score"]:
                previous["frame"] = row["frame"]
                previous["score"] = row["tiles"][0]["score"]
        else:
            groups.append({"frame": row["frame"], "start_frame": row["frame"],
                           "end_frame": row["frame"], "box": box,
                           "score": row["tiles"][0]["score"], "frame_pops": 1})
    for group in groups:
        group["seconds"] = round(group["frame"] / fps, 4)
        group["range_seconds"] = [round(group["start_frame"] / fps, 4),
                                  round(group["end_frame"] / fps, 4)]
    return groups


def scan(path, width=320, height=180, tile=20, threshold=5.0):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=r_frame_rate,width,height,nb_frames", "-of", "json", str(path)
    ], creationflags=flags)
    info = json.loads(probe)["streams"][0]
    audio = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
        "stream=index", "-of", "csv=p=0", str(path)
    ], creationflags=flags)
    numerator, denominator = (int(x) for x in info["r_frame_rate"].split("/"))
    fps = numerator / denominator
    command = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:v:0",
               "-vf", f"scale={width}:{height}:flags=area,format=gray", "-f", "rawvideo",
               "-pix_fmt", "gray", "-"]
    process = subprocess.Popen(command, creationflags=flags, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    frame_bytes = width * height

    def frame():
        raw = process.stdout.read(frame_bytes)
        if not raw:
            return None
        if len(raw) != frame_bytes:
            raise ValueError("Decoded video ended within a frame")
        return np.frombuffer(raw, dtype=np.uint8).reshape(height, width).copy()

    candidates = []
    count = 0
    try:
        before, current = frame(), frame()
        count = int(before is not None) + int(current is not None)
        while current is not None:
            after = frame()
            if after is None:
                break
            count += 1
            tiles = pop_tiles(before, current, after, tile, threshold)
            if tiles:
                candidates.append({"frame": count - 2, "seconds": round((count - 2) / fps, 4),
                                   "tiles": tiles[:12], "affected_tiles": len(tiles)})
            before, current = current, after
        process.stdout.close()
        error = process.stderr.read().decode("utf-8", "replace")
        if process.wait() != 0:
            raise RuntimeError(error[-1200:])
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"render_sha256": digest, "frames_decoded": count, "fps": fps, "audio_present": bool(audio.strip()),
            "analysis_size": [width, height], "threshold": threshold,
            "candidate_frames": len(candidates), "candidates": cluster_candidates(candidates, fps)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--threshold", type=float, default=5.0)
    args = parser.parse_args()
    result = scan(args.render, threshold=args.threshold)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Decoded {result['frames_decoded']} frames, flagged {result['candidate_frames']} frames in {len(result['candidates'])} temporal ranges")


if __name__ == "__main__":
    main()
