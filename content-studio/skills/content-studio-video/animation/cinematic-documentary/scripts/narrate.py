#!/usr/bin/env python3
"""Build a cinematic documentary voice track and measured word clock together."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time


HERE = Path(__file__).resolve()
WORD_SYNTH = HERE.parents[2] / "videogen" / "scripts" / "edge_tts_words.py"


def run(*args: str) -> str:
    result = subprocess.run(args, text=True, capture_output=True, check=False)
    if result.returncode:
        raise RuntimeError(f"{' '.join(args[:2])} failed: {result.stderr[-1200:]}")
    return result.stdout.strip()


def duration(media: Path) -> float:
    return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", str(media)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--voice", default="en-US-AndrewNeural")
    parser.add_argument("--rate", default="+0%")
    args = parser.parse_args()
    project = args.project.resolve()
    script = json.loads((project / "script.json").read_text(encoding="utf-8"))
    lines = [line for take in script["takes"] for line in take["lines"]]
    if not lines or len({line["id"] for line in lines}) != len(lines):
        raise ValueError("script.json requires unique line IDs")

    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "audio/narration/scripts"))
    import audit_cadence
    groups = audit_cadence.paragraphs(lines)
    audio_dir = project / "audio"
    phrase_dir = audio_dir / ".phrases"
    phrase_dir.mkdir(parents=True, exist_ok=True)
    segments = []
    files = []
    cursor = 0.0
    for index, line in enumerate(lines):
        # The word timestamps and audio bytes come from the same provider stream.
        spoken = line.get("spoken") or line["text"]
        media = phrase_dir / f"{index:04d}.mp3"
        word_file = phrase_dir / f"{index:04d}-words.json"
        for attempt in range(3):
            try:
                # A signed slower rate must stay attached to its argparse option.
                run(sys.executable, str(WORD_SYNTH), "--text", spoken, "--voice", args.voice,
                    f"--rate={args.rate}", "--output-media", str(media), "--output-words", str(word_file))
                break
            except RuntimeError:
                if attempt == 2:
                    raise
                time.sleep(1 + attempt)
        words = json.loads(word_file.read_text(encoding="utf-8"))
        speech_end = duration(media)
        # Never infer a pause from a camera cut or the recording batch.
        default_gap = 0.6 if index == len(lines)-1 else (0 if groups[index] == groups[index+1] else 1)
        gap = float(line.get("gap_after", default_gap))
        if gap < 0:
            raise ValueError(f"negative gap after line {line['id']}")
        if gap:
            padded = phrase_dir / f"{index:04d}-padded.mp3"
            run("ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(media),
                "-af", f"apad=pad_dur={gap}", "-c:a", "libmp3lame", "-q:a", "4", str(padded))
            padded.replace(media)
        # MP3 concat copies each file's encoder padding and can drift by nearly
        # a second over a short film. Decode each final phrase once to PCM and
        # count its samples before assembling the voice master.
        pcm = phrase_dir / f"{index:04d}.wav"
        run("ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(media),
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(pcm))
        end = cursor + duration(pcm)
        if any(w["endSeconds"] > speech_end + 0.12 for w in words):
            raise ValueError(f"word boundary beyond voice in line {line['id']}")
        segments.append({"id": line["id"], "paragraph": groups[index], "vo": spoken, "start": cursor,
                         "end": end, "words": [{"text": w["text"],
                                                  "start": cursor + w["startSeconds"],
                                                  "end": cursor + w["endSeconds"]} for w in words]})
        files.append(pcm)
        cursor = end

    listing = phrase_dir / "concat.txt"
    listing.write_text("\n".join("file '" + str(f).replace("'", "'\\''") + "'" for f in files) + "\n", encoding="utf-8")
    output = audio_dir / "narration.wav"
    run("ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
        "-i", str(listing), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(output))
    audit_cadence.check_track(output, segments)
    if abs(duration(output) - cursor) > 0.002:
        raise RuntimeError("PCM narration length differs from measured segment durations")
    # An MP3 listening copy is convenient, but the sample-exact WAV is the
    # render clock and must be used by the final video mux.
    run("ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(output),
        "-c:a", "libmp3lame", "-q:a", "4", str(audio_dir / "narration.mp3"))
    (audio_dir / "timing.json").write_text(json.dumps({"total_duration": cursor,
                                                        "segments": segments}, indent=2) + "\n",
                                             encoding="utf-8")
    print(f"Narration: {len(lines)} lines, {cursor:.2f}s, {sum(len(s['words']) for s in segments)} measured words")


if __name__ == "__main__":
    main()
