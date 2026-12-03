"""Reject unnatural silence added while fitting narration to picture windows.

The cue manifest names each natural-speed take and the corresponding placed
take. This audit runs before timeline approval, so a technically valid render
cannot hide pauses inserted inside a sentence to fill a cue window.
"""

from __future__ import annotations

import argparse
from array import array
import json
import math
from pathlib import Path
import subprocess


RATE = 16000
BLOCK = RATE // 100


def decode(path: Path) -> list[float]:
    if not path.is_file():
        raise ValueError(f"Missing narration take: {path}")
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-i", str(path),
         "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "pipe:1"],
        capture_output=True,
    )
    if result.returncode:
        raise ValueError(f"Cannot decode {path}: {result.stderr.decode(errors='replace')[-500:]}")
    samples = array("f")
    samples.frombytes(result.stdout)
    if not samples:
        raise ValueError(f"Empty narration take: {path}")
    return samples


def audible_regions(samples: list[float]) -> dict:
    # A relative RMS floor tracks both the raw take and a separately mastered
    # placed take without mistaking a change in overall gain for new silence.
    levels = [math.sqrt(sum(value * value for value in samples[offset:offset + BLOCK])
                        / min(BLOCK, len(samples) - offset))
              for offset in range(0, len(samples), BLOCK)]
    ordered = sorted(levels)
    threshold = max(.0015, ordered[min(len(ordered) - 1, int(.95 * len(ordered)))] * .045)
    active = [index for index, level in enumerate(levels) if level > threshold]
    if not active:
        raise ValueError("Narration take has no measurable speech")
    first, last = active[0], active[-1] + 1
    quiet = [index for index in range(first, last) if levels[index] <= threshold]
    longest = 0
    late_pause = 0
    run = 0
    late_start = first + int((last - first) * .65)
    for index in range(first, last):
        run = run + 1 if levels[index] <= threshold else 0
        longest = max(longest, run)
        # A long quiet run immediately before a closing word can sound as if
        # synthesis stalled, even when no silence was added during assembly.
        if run and index - run + 1 >= late_start and index < last - 1:
            late_pause = max(late_pause, run)
    return {"first": first / 100, "last": last / 100,
            "internal_quiet": len(quiet) / 100, "longest_quiet": longest / 100,
            "late_pause": late_pause / 100}


def audit(manifest: dict, *, max_added_silence: float = .35,
          max_internal_pause: float = .9, max_late_pause: float = .75,
          min_gap: float = 1.0,
          max_gap: float | None = None) -> dict:
    cues = manifest.get("cues")
    if not isinstance(cues, list) or not cues:
        raise ValueError("Manifest needs a nonempty cues array")
    result = {"status": "pass", "cues": [], "gaps": [], "failures": []}
    previous = None
    for cue in cues:
        identifier = cue["id"]
        start = float(cue["start"])
        visual_end = float(cue["visual_end"])
        raw = audible_regions(decode(Path(cue["raw_wav"])))
        placed = audible_regions(decode(Path(cue["placed_wav"])))
        first = start + placed["first"]
        last = start + placed["last"]
        added = placed["internal_quiet"] - raw["internal_quiet"]
        flags = []
        if added > max_added_silence + .01:
            flags.append("added_internal_silence")
        if placed["longest_quiet"] > max_internal_pause + .01:
            flags.append("long_internal_pause")
        if placed["late_pause"] > max_late_pause + .01:
            flags.append("late_word_pause")
        if last > visual_end + .02:
            flags.append("scene_overrun")
        if previous is not None:
            gap = first - previous["last_audible"]
            result["gaps"].append({"after": previous["id"], "before": identifier,
                                   "seconds": round(gap, 3)})
            # A long pause between complete thoughts may carry music or the
            # source action. Enforce an upper bound only for a specific brief.
            if gap < min_gap - .01 or (max_gap is not None and gap > max_gap + .01):
                flags.append("intercue_gap")
        row = {"id": identifier, "first_audible": round(first, 3),
               "last_audible": round(last, 3),
               "added_internal_silence": round(added, 3),
               "longest_internal_pause": round(placed["longest_quiet"], 3),
               "late_pause": round(placed["late_pause"], 3),
               "flags": flags}
        result["cues"].append(row)
        if flags:
            result["failures"].append({"id": identifier, "flags": flags})
        previous = row
    if result["failures"]:
        result["status"] = "fail"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-added-silence", type=float, default=.35)
    parser.add_argument("--max-internal-pause", type=float, default=.9)
    parser.add_argument("--max-late-pause", type=float, default=.75)
    parser.add_argument("--min-gap", type=float, default=1.0)
    parser.add_argument("--max-gap", type=float, default=None,
                        help="Optional project-specific maximum between audible cues")
    args = parser.parse_args()
    report = audit(json.loads(args.manifest.read_text(encoding="utf-8")),
                   max_added_silence=args.max_added_silence,
                   max_internal_pause=args.max_internal_pause,
                   max_late_pause=args.max_late_pause,
                   min_gap=args.min_gap, max_gap=args.max_gap)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Cadence {report['status']}: {len(report['cues'])} cues; "
          f"{len(report['failures'])} failed cues; report {args.out}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
