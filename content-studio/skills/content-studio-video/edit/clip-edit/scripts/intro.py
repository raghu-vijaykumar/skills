"""Prepend a channel intro clip to a draft video with ffmpeg."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from common import Log, now, read_json, write_json
import draftlayout


def probe(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams",
         "-show_format", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise SystemExit(f"ffprobe failed for {path}: {result.stderr.strip()[:200]}")
    data = json.loads(result.stdout)
    video = next((s for s in data["streams"] if s.get("codec_type") == "video"), None)
    audio = next((s for s in data["streams"] if s.get("codec_type") == "audio"), None)
    if not video:
        raise SystemExit(f"{path} has no video stream")
    num, _, den = (video.get("avg_frame_rate") or "25/1").partition("/")
    fps = (float(num) / float(den or 1)) if float(den or 1) else 25.0
    return {
        "transfer": video.get("color_transfer", "unknown"),
        "primaries": video.get("color_primaries", "unknown"),
        "matrix": video.get("color_space", "unknown"),
        "range": video.get("color_range", "unknown"),
        "pixel_format": video.get("pix_fmt", ""),
        "width": int(video["width"]),
        "height": int(video["height"]),
        "fps": round(fps, 3) or 25.0,
        "duration": float(data.get("format", {}).get("duration") or 0.0),
        "has_audio": audio is not None,
    }


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()[:16]


def hlg_intro_filter(lead: dict, width: int, height: int) -> str:
    """Match the channel asset to HLG, including untagged HD SDR artwork."""
    fit = (f"scale={width}:{height}:force_original_aspect_ratio=increase")
    crop = f"crop={width}:{height},setsar=1"
    if lead["transfer"] == "arib-std-b67":
        require_hlg(lead)
        return f"{fit},{crop},format=yuv420p10le"
    if (lead["transfer"] not in {"unknown", "bt709", "iec61966-2-1"}
            or lead["primaries"] not in {"unknown", "bt709"}
            or lead["matrix"] not in {"unknown", "bt709", "bt470bg", "smpte170m"}):
        raise ValueError("Review intro colour tags before converting to HLG")
    # The channel's full-range JPEG-style YUV uses a 601 matrix. Decode it
    # before the transfer conversion so cream backgrounds and logo hues survive.
    matrix = "bt601" if lead["matrix"] in {"bt470bg", "smpte170m"} else "bt709"
    full = lead["range"] == "pc" or lead["pixel_format"].startswith("yuvj")
    transfer = "iec61966-2-1" if lead["transfer"] == "iec61966-2-1" else "709"
    # SDR diffuse white at 203 cd/m² corresponds to 75% HLG. Never lift the main footage.
    return (f"{fit}:in_range={'full' if full else 'tv'}:out_range=tv:"
            f"in_color_matrix={matrix}:out_color_matrix=bt709,{crop},format=yuv420p10le,"
            f"zscale=pin=709:tin={transfer}:min=709:rin=limited:p=2020:"
            "t=arib-std-b67:m=2020_ncl:r=limited:npl=203,format=yuv420p10le")


def require_hlg(info: dict) -> None:
    if (info["transfer"], info["primaries"], info["matrix"], info["range"]) != (
            "arib-std-b67", "bt2020", "bt2020nc", "tv"):
        raise ValueError("Expected limited-range BT.2020 HLG. Review HDR metadata first.")


def apply(video: Path, intro_path: Path, folder: Path, force: bool, log: Log) -> int:
    marker = folder / ".intro.json"
    state = read_json(marker)
    original = draftlayout.internal_dir(folder) / "before-intro.mp4"
    source = video

    if state and not force:
        log(f"{folder.name}: intro already applied ({state.get('applied')}); use --force")
        return 0
    if force and original.exists():
        source = original

    target = probe(source)
    lead = probe(intro_path)
    log(f"{folder.name}: {target['width']}x{target['height']}@{target['fps']}fps "
        f"+ intro {lead['duration']:.1f}s")

    width, height, fps = target["width"], target["height"], target["fps"]
    hlg = target["transfer"] == "arib-std-b67"
    try:
        if hlg:
            require_hlg(target)
            intro_chain = hlg_intro_filter(lead, width, height)
        elif (target["transfer"] == "smpte2084" or target["primaries"] == "bt2020"
              or target["matrix"].startswith("bt2020") or lead["matrix"].startswith("bt2020")
              or lead["transfer"] in {"smpte2084", "arib-std-b67"}
              or lead["primaries"] == "bt2020"):
            raise ValueError("Unsupported HDR intro combination. Review colour conversion first.")
    except ValueError as exc:
        log(str(exc))
        return 1
    if not original.exists():
        original.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(video, original)
        log(f"kept the un-introed cut at {original.relative_to(folder)}")
    filters = []
    for index, info in enumerate((lead, target)):
        chain = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                 f"crop={width}:{height},setsar=1")
        if hlg:
            chain = intro_chain if index == 0 else "format=yuv420p10le,setsar=1"
        filters.append(f"[{index}:v]{chain},fps={fps}[v{index}]")
        if info["has_audio"]:
            filters.append(
                f"[{index}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{index}]")
        else:
            filters.append(
                f"anullsrc=channel_layout=stereo:sample_rate=48000,"
                f"atrim=0:{info['duration']:.3f}[a{index}]")
    filters.append("[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")

    temp = draftlayout.internal_dir(folder) / "intro-tmp.mp4"
    encoder = (["-c:v", "libx265", "-preset", "fast", "-crf", "20",
                "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1", "-color_range", "tv",
                "-color_primaries", "bt2020", "-colorspace", "bt2020nc",
                "-color_trc", "arib-std-b67", "-x265-params",
                "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:log-level=error"]
               if hlg else ["-c:v", "libx264", "-preset", "medium", "-crf", "18",
                            "-pix_fmt", "yuv420p"])
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-i", str(intro_path), "-i", str(source),
           "-filter_complex", ";".join(filters),
           "-map", "[v]", "-map", "[a]",
           *encoder,
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(temp)]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                            errors="replace")
    if result.returncode != 0 or not temp.exists():
        temp.unlink(missing_ok=True)
        log(f"ffmpeg failed: {(result.stderr or '').strip()[:400]}")
        return 1
    out = probe(temp)
    if hlg:
        try:
            require_hlg(out)
            if out["pixel_format"] != "yuv420p10le":
                raise ValueError("Intro export lost 10-bit HLG precision")
        except ValueError as exc:
            log(str(exc))
            return 1
    temp.replace(video)
    write_json(marker, {"applied": now(), "intro": str(intro_path),
                        "intro_hash": digest(intro_path),
                        "source_hash": digest(source),
                        "duration": round(out["duration"], 2)})
    log(f"{folder.name}: wrote {video.name} ({out['duration']:.1f}s, "
        f"{human(out['duration'])})")
    return 0


def human(seconds: float) -> str:
    minutes, sec = divmod(int(seconds), 60)
    return f"{minutes}m{sec:02d}s"
