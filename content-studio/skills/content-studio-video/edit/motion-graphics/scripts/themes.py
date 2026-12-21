"""Build a private, offline comparison on a bounded sample or resolve an explicit choice."""
import argparse
import base64
import json
import math
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def catalog():
    return json.loads((ROOT / "presets/themes.json").read_text(encoding="utf8"))


def resolve(key):
    data = catalog()
    if not isinstance(key, str) or key not in data["themes"]:
        raise ValueError("Select a theme ID from the preview gallery")
    return {"id": key, "scale": data["scale"], **data["themes"][key]}


def gallery(source=None, start=0):
    if not math.isfinite(start) or start < 0:
        raise ValueError("Choose a nonnegative preview start")
    # Draw a neutral test background when no usable SDR footage exists yet.
    inputs = ["-f", "lavfi", "-i", "gradients=s=1280x720:c0=0x233346:c1=0xbed0dd:r=24"]
    if source:
        inputs = ["-stream_loop", "-1", "-ss", str(start), "-i", str(source.resolve())]
    clip = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", *inputs, "-t", "12", "-map", "0:v:0",
        "-an", "-map_metadata", "-1", "-vf",
        "fps=24,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
        "-c:v", "libx264", "-threads", "3", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p", "-movflags", "frag_keyframe+empty_moov",
        "-f", "mp4", "pipe:1"], check=True, stdout=subprocess.PIPE).stdout
    if len(clip) < 1024:
        raise ValueError("No usable sample frames")
    template = (ROOT / "previews/themes.html").read_text(encoding="utf8")
    return template.replace("/* THEME_CATALOG */ null", json.dumps(catalog())).replace(
        "__PREVIEW_CLIP__", "data:video/mp4;base64," + base64.b64encode(clip).decode("ascii"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    preview = sub.add_parser("preview")
    preview.add_argument("--source", type=Path)
    preview.add_argument("--start", type=float, default=0)
    preview.add_argument("--output", type=Path, required=True)
    choice = sub.add_parser("resolve")
    choice.add_argument("theme", choices=list(catalog()["themes"]))
    args = parser.parse_args()
    if args.command == "resolve":
        print(json.dumps(resolve(args.theme), indent=2))
        return
    if args.output.suffix.lower() != ".html" or args.output.exists():
        parser.error("Choose a new .html output")
    page = gallery(args.source, args.start)
    with args.output.open("x", encoding="utf8") as out:
        out.write(page)


if __name__ == "__main__":
    main()
