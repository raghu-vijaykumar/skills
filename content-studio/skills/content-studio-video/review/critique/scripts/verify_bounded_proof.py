"""Verify a narrated picture proof against its exact master frame interval.

This is a structural and audio-identity gate. A pass does not assess the
depicted mechanism, visual quality, captions, camera, or neighboring seams.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np


def run(args: list[str], *, binary: bool = False):
    result = subprocess.run(args, capture_output=True, text=not binary)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout)[-1200:])
    return result.stdout


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def probe(path: Path, count_video_frames: bool) -> dict:
    args = ["ffprobe", "-v", "error"]
    if count_video_frames:
        args.append("-count_frames")
    args += ["-show_entries", "stream=codec_type,r_frame_rate,nb_frames,nb_read_frames,start_time,duration:format=duration",
             "-of", "json", str(path)]
    return json.loads(run(args))


def stream(info: dict, kind: str) -> dict | None:
    matches = [item for item in info.get("streams", []) if item.get("codec_type") == kind]
    if len(matches) > 1:
        raise ValueError(f"Expected at most one {kind} stream")
    return matches[0] if matches else None


def pcm(path: Path, start: float, duration: float) -> np.ndarray:
    # Decode after seeking the same intended source range. Downsampling keeps
    # the correlation bounded for long source masters and short proof clips.
    data = run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.9f}",
                "-t", f"{duration:.9f}", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "4000",
                "-f", "f32le", "-"], binary=True)
    return np.frombuffer(data, dtype="<f4").astype(np.float64)


def correlate_audio(reference: np.ndarray, candidate: np.ndarray,
                    maximum_lag_samples: int = 320) -> tuple[float, int]:
    """Find the best raw-audio cosine match within ±80 ms at 4 kHz."""
    count = min(len(reference), len(candidate))
    if count < 4000:
        raise ValueError("At least one second of decoded audio is required")
    reference = reference[:count]
    candidate = candidate[:count]
    if max(np.sqrt(np.mean(reference * reference)),
           np.sqrt(np.mean(candidate * candidate))) < 1e-5:
        raise ValueError("Audio is silent; identity cannot be established")
    best = (-1.0, 0)
    for lag in range(-maximum_lag_samples, maximum_lag_samples + 1):
        left = reference[max(0, lag):min(count, count + lag)]
        right = candidate[max(0, -lag):min(count, count - lag)]
        energy = np.linalg.norm(left) * np.linalg.norm(right)
        if energy:
            score = float(np.dot(left, right) / energy)
            if score > best[0]:
                best = (score, lag)
    return best


def assess(proof: dict, master: dict, first: int, last: int,
           fps: Fraction, audio_score: float, audio_lag: int) -> dict:
    if first < 0 or last <= first or fps <= 0:
        raise ValueError("Supply a positive, half-open master frame interval and frame rate")
    expected = last - first
    duration = expected / float(fps)
    picture = stream(proof, "video")
    master_picture = stream(master, "video")
    sound = stream(proof, "audio")
    master_sound = stream(master, "audio")
    issues = []
    if picture is None or master_picture is None:
        raise ValueError("Both proof and master need a video stream")
    if Fraction(picture["r_frame_rate"]) != fps:
        issues.append("proof frame rate differs from the declared master clock")
    if Fraction(master_picture["r_frame_rate"]) != fps:
        issues.append("master frame rate differs from the declared clock")
    master_frames = int(master_picture.get("nb_frames") or master_picture.get("nb_read_frames") or -1)
    if master_frames > 0 and last > master_frames:
        issues.append("requested proof range exceeds the master frame count")
    observed = int(picture.get("nb_read_frames") or -1)
    if observed != expected:
        issues.append(f"decoded proof frames {observed} != expected {expected}")
    video_duration = float(picture.get("duration") or proof.get("format", {}).get("duration") or 0)
    if abs(video_duration - duration) > 0.5 / float(fps):
        issues.append("proof picture duration differs by more than half a frame")
    if sound is None or master_sound is None:
        issues.append("proof and master both need audio for narration identity")
    else:
        audio_duration = float(sound.get("duration") or 0)
        if abs(audio_duration - duration) > 0.08:
            issues.append("proof audio duration differs from the intended range")
        if abs(float(sound.get("start_time") or 0)) > 0.05:
            issues.append("proof audio starts away from zero")
    if audio_score < 0.90:
        issues.append(f"master audio correlation {audio_score:.4f} < 0.9000")
    if abs(audio_lag / 4000) > 1 / float(fps):
        issues.append("master audio offset exceeds one frame")
    return {"status": "PASS" if not issues else "REVIEW", "issues": issues,
            "master_range_frames": [first, last], "fps": str(fps), "expected_frames": expected,
            "decoded_frames": observed, "expected_duration_seconds": round(duration, 6),
            "picture_duration_seconds": round(video_duration, 6),
            "audio_correlation": round(audio_score, 6),
            "audio_lag_seconds": round(audio_lag / 4000, 6),
            "scope": "structure and master-audio identity only; visual/creative review remains open"}


def verify(video: Path, master: Path, first: int, last: int, fps: Fraction) -> dict:
    if not video.is_file() or not master.is_file():
        raise FileNotFoundError("Proof and master files must exist")
    if video.resolve() == master.resolve():
        raise ValueError("Proof and master must be distinct files")
    duration = (last - first) / float(fps)
    proof_info = probe(video, count_video_frames=True)
    master_info = probe(master, count_video_frames=False)
    if stream(proof_info, "audio") and stream(master_info, "audio"):
        score, lag = correlate_audio(pcm(master, first / float(fps), duration),
                                     pcm(video, 0, duration))
    else:
        score, lag = 0.0, 0
    report = assess(proof_info, master_info, first, last, fps, score, lag)
    report.update({"proof": str(video.resolve()), "proof_sha256": sha256_file(video),
                   "master": str(master.resolve()), "master_sha256": sha256_file(master)})
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--master", required=True, type=Path)
    parser.add_argument("--first-frame", required=True, type=int)
    parser.add_argument("--last-frame", required=True, type=int)
    parser.add_argument("--fps", default="30")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.video, args.master, args.first_frame, args.last_frame,
                    Fraction(args.fps))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['status']}: {report['decoded_frames']}/{report['expected_frames']} frames; "
          f"audio match {report['audio_correlation']:.4f}; "
          f"offset {report['audio_lag_seconds']:.4f} s")
    if report["issues"]:
        print("; ".join(report["issues"]))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
