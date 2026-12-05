"""Create a hash-bound, narration-beat contact survey of a finished master.

This is a visual triage pass. The contact sheets do not certify object quality,
motion, word sync, or source-frame identity; those require the detailed gates.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def probe(video: Path) -> tuple[float, int]:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=avg_frame_rate,nb_frames:format=duration", "-of", "json", str(video)],
        check=True, capture_output=True, text=True,
    )
    data = json.loads(result.stdout)
    stream = data["streams"][0]
    fps = float(Fraction(stream["avg_frame_rate"]))
    frames = int(stream.get("nb_frames") or round(float(data["format"]["duration"]) * fps))
    if fps <= 0 or frames <= 0:
        raise ValueError("Video has no usable positive frame rate or frame count")
    return fps, frames


def make_sheet(rows: list[dict], folder: Path, number: int, font: ImageFont.ImageFont) -> str:
    page = Image.new("RGB", (2560, 1584), "#121c24")
    draw = ImageDraw.Draw(page)
    for position, row in enumerate(rows):
        x, y = position % 4 * 640, position // 4 * 396
        with Image.open(folder / row["file"]) as frame:
            page.paste(frame.convert("RGB"), (x, y))
        label = f'{row["index"]:02d} {row["world"]} · {row["requested_seconds"]:.1f}s · {row["word"]}'
        draw.text((x + 10, y + 363), label, fill="#f3f7fa", font=font)
    filename = f"contact-{number:02d}.jpg"
    page.save(folder / filename, quality=88)
    return filename


def build(video: Path, cues: Path, output: Path, *, allow_stale_cues: bool = False, workers: int = 4) -> dict:
    if output.exists():
        raise ValueError(f"Output already exists: {output}")
    video = video.resolve()
    fps, frames = probe(video)
    master_hash = sha256(video)
    timing = json.loads(cues.read_text(encoding="utf-8"))
    events = timing["events"]
    if not events:
        raise ValueError("No narration events supplied")
    cue_hash = timing.get("master_sha256")
    if cue_hash and cue_hash.lower() != master_hash and not allow_stale_cues:
        raise ValueError("Cue master hash differs; use --allow-stale-cues only for a labelled broad survey")
    for index, event in enumerate(events, start=1):
        frame = int(event.get("sample_frame", event.get("onset_frame", -1)))
        if not 0 <= frame < frames:
            raise ValueError(f"Event {index} requests frame {frame} outside 0..{frames - 1}")
    output.mkdir(parents=True)

    def capture(index_event: tuple[int, dict]) -> dict:
        index, event = index_event
        frame = int(event.get("sample_frame", event.get("onset_frame", -1)))
        identifier = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(event.get("id", index)))
        filename = f"{index:02d}-{identifier}.jpg"
        # Accurate seeking makes a bounded visual survey practical; the
        # manifest labels these as requested times, not certified frame IDs.
        command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                   "-ss", f"{frame / fps:.6f}", "-i", str(video), "-frames:v", "1",
                   "-vf", "scale=640:360:flags=lanczos", "-q:v", "3", str(output / filename)]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode or not (output / filename).is_file():
            raise RuntimeError(f"Frame sample failed for {event.get('id', index)}: {result.stderr[-500:]}")
        return {"id": event.get("id"), "index": index, "world": event.get("world", ""),
                "word": event.get("word", ""), "requested_frame": frame,
                "requested_seconds": frame / fps, "file": filename, "sha256": sha256(output / filename)}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(capture, enumerate(events, start=1)))
    font_path = Path("C:/Windows/Fonts/arial.ttf")
    font = ImageFont.truetype(str(font_path), 23) if font_path.is_file() else ImageFont.load_default()
    sheets = [make_sheet(rows[first:first + 16], output, first // 16 + 1, font)
              for first in range(0, len(rows), 16)]
    report = {
        "master": str(video), "master_sha256": master_hash, "cue_file": str(cues.resolve()),
        "cue_file_sha256": sha256(cues), "cues_master_match": cue_hash is None or cue_hash.lower() == master_hash,
        "purpose": "Broad narration-beat visual survey, not frame-exact object or motion scoring",
        "sampling_limit": "FFmpeg time seeking; inspect native adjacent frames for exact frame and motion claims",
        "fps": fps, "frame_count": frames, "samples": rows,
        "sheets": [{"file": name, "sha256": sha256(output / name)} for name in sheets],
    }
    (output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--events", required=True, type=Path, help="JSON object containing an events array with sample_frame or onset_frame")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--allow-stale-cues", action="store_true", help="Label a broad survey when cue file master hash differs")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1 or args.workers > 8:
        parser.error("--workers must be 1..8")
    result = build(args.video, args.events, args.out, allow_stale_cues=args.allow_stale_cues, workers=args.workers)
    print(f"surveyed {len(result['samples'])} beats in {len(result['sheets'])} sheets; cue hash match={result['cues_master_match']}")


if __name__ == "__main__":
    main()
