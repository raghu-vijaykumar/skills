#!/usr/bin/env python3
"""Choose, review, and record background music for one draft."""

from __future__ import annotations

import argparse
import html
import hashlib
import math
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
BUNDLE_ROOT = next(parent for parent in Path(__file__).resolve().parents if parent.name == "content-studio")
sys.path.insert(0, str(BUNDLE_ROOT / "skills" / "content-studio-video" / "edit" / "clip-edit" / "scripts"))

from common import DEFAULT_CONFIG, channel_root, load_config, select_channels  # noqa: E402

DEFAULT_CATALOG = BUNDLE_ROOT / "assets" / "music"
LICENSE_LABELS = {
    "youtube-audio-library": "YouTube Audio Library",
    "youtube-audio-library-cc-by": "YouTube Audio Library (CC BY 4.0)",
    "pixabay": "Pixabay Content License",
    "pixabay-cc0": "Pixabay (CC0)",
    "cc-by-4.0": "Creative Commons Attribution 4.0",
    "cc0": "CC0 / public domain",
}


def slugify(value: str) -> str:
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", value.lower().replace("&", "and")))


def category_key(value: str) -> str:
    """Match both genre labels (Dance & Electronic) and slugs (dance-electronic)."""
    normalized = value.lower().replace("r&b", "rnb").replace("r and b", "rnb")
    return slugify(normalized).replace("and", "").replace("-", "")


def format_duration(seconds: float | None) -> str:
    if not seconds:
        return "?:??"
    total = round(float(seconds))
    return f"{total // 60}:{total % 60:02d}"


def source_label(track: dict) -> str:
    if track.get("source"):
        return str(track["source"])
    return "Pixabay Music" if str(track.get("license", "")).startswith("pixabay") \
        else "YouTube Audio Library"


def license_label(track: dict) -> str:
    if track.get("status") == "candidate":
        return "License pending Studio check"
    return LICENSE_LABELS.get(str(track.get("license", "")), str(track.get("license", "unknown")))


def attribution_line(track: dict) -> str:
    if track.get("status") == "candidate":
        return "Attribution pending Studio check."
    if not track.get("attribution_required"):
        return "No attribution required."
    text = str(track.get("attribution_text", "")).strip()
    if text:
        return text
    return f'Music: "{track.get("title", "")}" by {track.get("artist", "")} ({license_label(track)})'


def load_catalog(root: Path) -> tuple[dict, list[dict]]:
    manifest_path = root / "library.json"
    if not manifest_path.is_file():
        raise SystemExit(
            f"music catalog not found: {manifest_path}\n"
            "Search YouTube Studio and use attach. Supply --catalog only for legacy projects."
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    tracks = []
    for raw in manifest.get("tracks", []):
        track = dict(raw)
        track.setdefault("status", "ready")
        file_name = track.get("file")
        file = root / "local" / Path(str(file_name)) if file_name else None
        track["absolute_path"] = str(file.resolve()) if file else ""
        track["available"] = bool(file and file.is_file() and track.get("sha256"))
        # Preserve unknown candidate duration instead of implying a zero-second track.
        track["duration_seconds"] = (None if track.get("status") == "candidate"
                                     else float(track.get("duration_seconds") or 0))
        tracks.append(track)
    return manifest, tracks


def filter_tracks(tracks: list[dict], *, category: str | None = None,
                  mood: str | None = None, query: str | None = None,
                  min_duration: float | None = None, max_duration: float | None = None,
                  available_only: bool = True) -> list[dict]:
    selected = []
    for track in tracks:
        if available_only and not (track.get("available") or track.get("status") == "candidate"):
            continue
        if category and category_key(category) != category_key(str(track.get("category", ""))):
            continue
        if mood and mood.lower() not in str(track.get("mood", "")).lower():
            continue
        if query:
            needle = query.lower()
            haystack = " ".join(str(track.get(key, "")) for key in
                                ("title", "artist", "file", "category", "mood")).lower()
            if needle not in haystack:
                continue
        duration = float(track.get("duration_seconds") or 0)
        if not duration and (min_duration is not None or max_duration is not None):
            continue
        if min_duration is not None and duration < min_duration:
            continue
        if max_duration is not None and duration > max_duration:
            continue
        selected.append(track)
    return sorted(selected, key=lambda item: (str(item.get("category", "")),
                                              str(item.get("title", "")).lower()))


def resolve_track(tracks: list[dict], selector: str) -> dict:
    needle = selector.strip().lower()
    if not needle:
        raise SystemExit("--track cannot be empty")
    exact = [track for track in tracks
             if needle in {str(track.get("file") or "").lower(),
                           Path(str(track.get("file") or "")).name.lower(),
                           str(track.get("title", "")).lower()}]
    if len(exact) == 1:
        return exact[0]
    matches = [track for track in tracks
               if needle in str(track.get("title", "")).lower()
               or needle in str(track.get("file") or "").lower()
               or needle in str(track.get("artist", "")).lower()]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SystemExit(f"no catalog track matches {selector!r}; run list to see titles")
    names = "\n".join(f"  {track.get('title')} — {track.get('artist')} ({track.get('file') or 'candidate'})"
                      for track in matches[:12])
    raise SystemExit(f"{selector!r} matches {len(matches)} tracks; use the exact title or file:\n{names}")


def print_tracks(tracks: list[dict]) -> None:
    if not tracks:
        print("no matching tracks")
        return
    print(f"{'CATEGORY':<18} {'TITLE':<32} {'ARTIST':<22} {'TIME':>6}  STATUS / LICENSE")
    for track in tracks:
        status = "candidate · " if track.get("status") == "candidate" else ""
        print(f"{str(track.get('category', '')):<18} {str(track.get('title', ''))[:32]:<32} "
              f"{str(track.get('artist', ''))[:22]:<22} {format_duration(track.get('duration_seconds')):>6}  "
              f"{status}{license_label(track)}")


def write_review(draft: Path, tracks: list[dict], catalog: Path, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, track in enumerate(tracks, 1):
        if track.get("status") == "candidate":
            preview_url = str(track.get("preview_url") or "")
            preview = (f"<a href='{html.escape(preview_url, quote=True)}'>Reference preview</a>"
                       if preview_url.startswith("https://") else "No local preview")
            preview += "<br><small>Download in YouTube Studio before selection.</small>"
        else:
            uri = Path(track["absolute_path"]).as_uri()
            preview = f"<audio controls preload='none' src='{html.escape(uri, quote=True)}'></audio>"
        rows.append(
            "<tr>"
            f"<td>{index}</td>"
            f"<td><strong>{html.escape(str(track.get('title', '')))}</strong><br>"
            f"<span>{html.escape(str(track.get('artist', '')))}</span></td>"
            f"<td>{html.escape(str(track.get('category', '')))}"
            f"{' · ' + html.escape(str(track.get('mood', ''))) if track.get('mood') else ''}</td>"
            f"<td>{format_duration(track.get('duration_seconds'))}</td>"
            f"<td>{html.escape(license_label(track))}<br>"
            f"<small>{html.escape(attribution_line(track))}</small></td>"
            f"<td>{preview}</td>"
            "</tr>"
        )
    page = (
        "<!doctype html><meta charset='utf-8'><title>Music review</title>"
        "<style>body{font:15px system-ui,sans-serif;max-width:1200px;margin:2rem auto;padding:0 1rem}"
        "table{border-collapse:collapse;width:100%}th,td{padding:.7rem;border-bottom:1px solid #ccc;"
        "vertical-align:top;text-align:left}small{color:#555}audio{width:260px}</style>"
        "<h1>Music review</h1>"
        f"<p>Catalog: <code>{html.escape(str(catalog))}</code></p>"
        "<p>Listen to available tracks. Metadata-only candidates need a manual Studio download "
        "and license check before selection. Audio stays in the local catalog.</p>"
        "<table><tr><th>#</th><th>Track</th><th>Category</th><th>Time</th>"
        "<th>License</th><th>Preview</th></tr>" + "".join(rows) + "</table>"
    )
    output.write_text(page, encoding="utf-8")
    return output


def write_selection(draft: Path, track: dict, catalog: Path | None, channel: str,
                    draft_name: str) -> tuple[Path, Path]:
    if track.get("status") == "candidate" or not track.get("available"):
        raise SystemExit("music candidate needs a verified local Studio download before selection")
    selection = draft / "music-selection.json"
    credits = draft / "music-credits.txt"
    selected_at = datetime.now().astimezone().isoformat(timespec="seconds")
    payload = {
        "schema_version": 1,
        "channel": channel,
        "draft": draft_name,
        "selected_at": selected_at,
        "catalog": str(catalog) if catalog else None,
        "track": track,
        "credits": attribution_line(track),
    }
    selection.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    credits.write_text(
        f"Track: {track.get('title', '')}\n"
        f"Artist: {track.get('artist', '')}\n"
        f"Source: {source_label(track)}\n"
        f"License: {license_label(track)}\n"
        f"Attribution: {attribution_line(track)}\n"
        f"File: {track.get('file', '')}\n"
        f"Selected: {selected_at}\n",
        encoding="utf-8",
    )
    return selection, credits


def probe_media(path: Path) -> tuple[float, bool]:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise SystemExit(f"ffprobe failed for {path}: {result.stderr.strip()[-400:]}")
    data = json.loads(result.stdout or "{}")
    duration = float(data.get("format", {}).get("duration") or 0)
    audio = any(stream.get("codec_type") == "audio" for stream in data.get("streams", []))
    if duration <= 0 or not audio:
        raise SystemExit(f"media needs a positive duration and audio: {path}")
    return duration, audio


def mix_music(video: Path, track: Path, output: Path, *, volume: float = 0.18,
              duck: bool | None = None, fade: float = 1.0) -> dict:
    duration, _ = probe_media(video)
    probe_media(track)
    channels = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=channels", "-of", "json", str(video)], capture_output=True,
        text=True, check=True).stdout)["streams"][0]["channels"]
    if output.exists():
        raise SystemExit(f"output already exists: {output}")
    if duck is None:
        transcript = (video.parent.parent if video.parent.name == "video" else video.parent) / "transcript.json"
        duck = True  # Narrated vlogs often have no transcript.
        if transcript.is_file():
            data = json.loads(transcript.read_text(encoding="utf-8"))
            duck = data.get("speech") is not False
    fade = max(0.0, min(float(fade), duration / 2))
    filters = [f"volume={volume:.4f}", f"atrim=0:{duration:.6f}", "asetpts=PTS-STARTPTS"]
    if fade > 0:
        filters += [f"afade=t=in:st=0:d={fade:.3f}",
                    f"afade=t=out:st={max(0.0, duration - fade):.3f}:d={fade:.3f}"]
    music = "[1:a]" + ",".join(filters) + "[music]"
    # FFmpeg's default mono-to-stereo upmix applies a 3 dB pan-law reduction.
    # Duplicate mono narration explicitly before mixing so its gain survives.
    lead = "[0:a]pan=stereo|c0=c0|c1=c0[lead];" if channels == 1 else "[0:a]anull[lead];"
    if duck:
        graph = (lead + "[lead]asplit=2[voice][key];" + music
                 + ";[music][key]sidechaincompress=threshold=0.05:ratio=4:"
                   "attack=20:release=300[ducked]"
                   # Preserve narration gain; amix's default normalization halves it.
                   ";[voice][ducked]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a]")
    else:
        graph = lead + music + ";[lead][music]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a]"
    output.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(video), "-stream_loop", "-1", "-i", str(track),
         "-filter_complex", graph, "-map", "0:v:0", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
         "-t", f"{duration:.6f}", "-movflags", "+faststart", str(output)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit(f"ffmpeg music mix failed: {result.stderr.strip()[-600:]}")
    actual, _ = probe_media(output)
    if abs(actual - duration) > max(0.2, duration * 0.005):
        output.unlink(missing_ok=True)
        raise SystemExit(f"music mix duration changed: {duration:.3f}s -> {actual:.3f}s")
    return {"duration_seconds": round(actual, 3), "volume": volume,
            "duck": bool(duck), "fade_seconds": fade}


def draft_for(args) -> tuple[str, Path]:
    if not getattr(args, "channel", None) or not getattr(args, "draft", None):
        raise SystemExit("--channel and --draft are required")
    cfg = load_config(Path(args.config))
    slug, _ = select_channels(cfg, args.channel)[0]
    draft = channel_root(cfg, slug) / "drafts" / args.draft
    if not draft.is_dir():
        raise SystemExit(f"draft not found: {draft}")
    return slug, draft


def add_filters(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--category", help="Audio Library genre or catalog category")
    parser.add_argument("--mood", help="mood substring such as calm or inspirational")
    parser.add_argument("--query", help="title, artist, file, category, or mood text")
    parser.add_argument("--min-duration", type=float, help="minimum seconds")
    parser.add_argument("--max-duration", type=float, help="maximum seconds")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Record a verified Studio download or mix an existing selection.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--catalog", default=os.environ.get("CONTENT_STUDIO_MUSIC",
                                                           str(DEFAULT_CATALOG)))
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--config", default=argparse.SUPPRESS)
    shared.add_argument("--catalog", default=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)

    # New productions reference signed-in Studio downloads directly. No shared index.
    attach = sub.add_parser("attach", parents=[shared], help="record a verified YouTube Audio Library download")
    for name in ("channel", "draft", "title", "file", "query"):
        attach.add_argument("--" + name, required=True)
    attach.add_argument("--kind", choices=["music", "sfx"], default="music")
    attach.add_argument("--artist")
    attach.add_argument("--at", type=float, help="SFX time in seconds")
    attach.add_argument("--event", help="action or audible event that motivates the effect")
    rights = attach.add_mutually_exclusive_group(required=True)
    rights.add_argument("--no-attribution", action="store_true", help="confirmed in Studio")
    rights.add_argument("--credit", help="exact attribution from Studio")

    listing = sub.add_parser("list", parents=[shared],
                             help="list catalog tracks with filters")
    add_filters(listing)
    listing.add_argument("--json", action="store_true")
    listing.add_argument("--include-missing", action="store_true",
                         help="include downloaded entries whose audio file is missing")

    review = sub.add_parser("review", parents=[shared],
                            help="build an audio review page for a draft")
    review.add_argument("--channel", required=True)
    review.add_argument("--draft", required=True)
    add_filters(review)
    review.add_argument("--count", type=int, default=5)
    review.add_argument("--out", help="review HTML path")

    select = sub.add_parser("select", parents=[shared],
                            help="record the approved track for a draft")
    select.add_argument("--channel", required=True)
    select.add_argument("--draft", required=True)
    select.add_argument("--track", required=True,
                        help="exact title, file name, or a unique substring")

    mix = sub.add_parser("mix", parents=[shared],
                         help="mix the selected track under the draft master")
    mix.add_argument("--channel", required=True)
    mix.add_argument("--draft", required=True)
    mix.add_argument("--track", help="catalog title/file; default: music-selection.json")
    mix.add_argument("--input", help="video input (default: draft/final-video.mp4)")
    mix.add_argument("--output", help="output (default: draft/video-with-music.mp4)")
    mix.add_argument("--volume", type=float, default=0.18,
                     help="music gain relative to the master (default 0.18)")
    mix.add_argument("--fade", type=float, default=1.0,
                     help="fade in/out seconds (default 1.0)")
    mix.add_argument("--duck", action=argparse.BooleanOptionalAction, default=None,
                     help="duck music under speech; default: on unless speech is explicitly absent")
    mix.add_argument("--force", action="store_true", help="replace an existing output")

    show = sub.add_parser("show", parents=[shared],
                          help="show the recorded selection for a draft")
    show.add_argument("--channel", required=True)
    show.add_argument("--draft", required=True)
    return parser


def studio_asset(args, draft: Path, slug: str) -> None:
    """Record the exact downloaded file. Never infer license from its name."""
    path = Path(args.file).expanduser().resolve()
    if not path.is_file() or not args.title.strip() or not args.query.strip():
        raise SystemExit("Supply a local Studio file, title and search query")
    credit = (args.credit or "").strip()
    if not args.no_attribution and not credit:
        raise SystemExit("Copy the complete Studio credit")
    if args.kind == "music" and not (args.artist or "").strip():
        raise SystemExit("Music requires an artist")
    if args.kind == "sfx" and (not (args.event or "").strip() or args.at is None
                              or not math.isfinite(args.at) or args.at < 0):
        raise SystemExit("An effect needs an event and nonnegative cue time")
    duration, _ = probe_media(path)
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    track = dict(title=args.title.strip(), artist=(args.artist or "").strip(),
                 file=path.name, absolute_path=str(path), sha256=digest, available=True,
                 duration_seconds=duration, source="YouTube Audio Library",
                 source_url="https://www.youtube.com/audiolibrary", search_query=args.query.strip(),
                 license="youtube-audio-library-cc-by" if credit else "youtube-audio-library",
                 attribution_required=bool(credit), attribution_text=credit)
    if args.kind == "music":
        if (draft / "music-selection.json").exists() or (draft / "music-credits.txt").exists():
            raise SystemExit("Preserve the existing music selection and use a new draft revision")
        write_selection(draft, track, None, slug, args.draft)
        return
    # Keep effect credits attached to their event, even for repeated uses.
    cues = draft / "sfx-cues.json"
    rows = json.loads(cues.read_text(encoding="utf-8")) if cues.exists() else []
    cue = dict(at=args.at, event=args.event.strip(), asset=track, credits=attribution_line(track))
    if cue not in rows:
        rows.append(cue)
        rows.sort(key=lambda row: row["at"])
        cues.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def run(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    catalog = Path(args.catalog).expanduser().resolve()

    if args.command == "show":
        _, draft = draft_for(args)
        selection = draft / "music-selection.json"
        if not selection.is_file():
            raise SystemExit(f"no music selection yet: {selection}")
        payload = json.loads(selection.read_text(encoding="utf-8"))
        track = payload.get("track", {})
        print(f"{track.get('title')} — {track.get('artist')}")
        print(f"license: {license_label(track)}")
        print(f"attribution: {attribution_line(track)}")
        print(f"file: {track.get('file')}")
        return 0

    if args.command == "attach":
        slug, draft = draft_for(args)
        studio_asset(args, draft, slug)
        return 0

    # Existing project selections remain usable after retiring the shipped catalog.
    if args.command != "mix" or args.track:
        _manifest, tracks = load_catalog(catalog)

    if args.command == "list":
        selected = filter_tracks(
            tracks, category=args.category, mood=args.mood, query=args.query,
            min_duration=args.min_duration, max_duration=args.max_duration,
            available_only=not args.include_missing)
        if args.json:
            print(json.dumps({"catalog": str(catalog), "tracks": selected}, indent=2))
        else:
            print_tracks(selected)
        return 0

    if args.command == "review":
        slug, draft = draft_for(args)
        selected = filter_tracks(
            tracks, category=args.category, mood=args.mood, query=args.query,
            min_duration=args.min_duration, max_duration=args.max_duration)[:max(1, args.count)]
        if not selected:
            raise SystemExit("no matching tracks; adjust the filters or add tracks to the catalog")
        output = Path(args.out).expanduser().resolve() if args.out \
            else draft / ".content-studio" / "analysis" / "music-review.html"
        write_review(draft, selected, catalog, output)
        print(f"draft: {slug}/{args.draft}")
        print_tracks(selected)
        print(f"review: {output}")
        print("Select an approved local track; attach Studio downloads for candidates first.")
        return 0

    if args.command == "select":
        slug, draft = draft_for(args)
        track = resolve_track(tracks, args.track)
        if track.get("status") == "candidate":
            raise SystemExit(f"{track.get('title')} is a candidate: download it in YouTube Studio "
                             "and use attach with the confirmed license")
        if not track.get("available"):
            raise SystemExit(f"audio file is missing: {track.get('absolute_path')}")
        if track.get("license") not in {"youtube-audio-library", "youtube-audio-library-cc-by"}:
            raise SystemExit("Choose a verified YouTube Audio Library download")
        selection, credits = write_selection(draft, track, catalog, slug, args.draft)
        print(f"selected: {track.get('title')} — {track.get('artist')}")
        print(f"selection: {selection}")
        print(f"credits: {credits}")
        return 0

    if args.command == "mix":
        slug, draft = draft_for(args)
        if args.track:
            track = resolve_track(tracks, args.track)
            if track.get("license") not in {"youtube-audio-library", "youtube-audio-library-cc-by"}:
                raise SystemExit("Choose a verified YouTube Audio Library download")
            selection_note = None
        else:
            selection = draft / "music-selection.json"
            if not selection.is_file():
                raise SystemExit(f"no music selection yet: {selection}")
            payload = json.loads(selection.read_text(encoding="utf-8"))
            track = dict(payload.get("track", {}))
            if not track.get("absolute_path"):
                catalog_root = Path(payload.get("catalog") or catalog)
                track["absolute_path"] = str(
                    (catalog_root / "local" / Path(str(track.get("file", "")))).resolve())
            selection_note = selection.name
        if track.get("status") == "candidate":
            raise SystemExit("candidate music cannot be mixed; attach the Studio download first")
        track_path = Path(str(track.get("absolute_path", "")))
        if not track_path.is_file():
            raise SystemExit(f"selected audio file is missing: {track_path}")
        if track.get("sha256"):
            with track_path.open("rb") as handle:
                if hashlib.file_digest(handle, "sha256").hexdigest() != track["sha256"]:
                    raise SystemExit("Selected music changed since approval")
        current = draft / "final-video.mp4"
        legacy_video = draft / "video" / "with-audio.mp4"
        legacy = draft / "video.mp4"
        video = Path(args.input).expanduser().resolve() if args.input else (
            current if current.is_file() or not (legacy_video.is_file() or legacy.is_file())
            else (legacy_video if legacy_video.is_file() else legacy))
        output = Path(args.output).expanduser().resolve() if args.output \
            else draft / "final-video-with-music.mp4"
        if not video.is_file():
            raise SystemExit(f"master video not found: {video}")
        if output.resolve() == video.resolve():
            raise SystemExit("music mix output must differ from the input master")
        if output.exists():
            if not args.force:
                raise SystemExit(f"output already exists: {output} (use --force)")
            output.unlink()
        result = mix_music(video, track_path, output, volume=args.volume,
                           duck=args.duck, fade=args.fade)
        record = {
            "mixed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "selection": selection_note,
            "track": track,
            "input": str(video),
            "output": str(output),
            **result,
        }
        (draft / "music-mix.json").write_text(json.dumps(record, indent=2) + "\n",
                                              encoding="utf-8")
        print(f"mixed: {track.get('title')} -> {output}")
        print(f"record: {draft / 'music-mix.json'}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(run())
