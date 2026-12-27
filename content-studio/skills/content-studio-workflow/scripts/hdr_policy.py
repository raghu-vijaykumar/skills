"""Keep the camera transfer visible even when the editing proxy is SDR."""
import concurrent.futures
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

VIDEO = {".mov", ".mp4", ".m4v", ".mkv", ".mxf", ".mts", ".m2ts", ".webm", ".avi", ".ts"}
HDR = {"arib-std-b67", "smpte2084"}


def precision(pixel_format):
    match = re.search(r"(10|12|14|16)(?:le|be)?$", pixel_format)
    return int(match[1]) if match else 8


def resolve(draft, value):
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = draft / path
    return path.resolve()


def sources(draft, plan):
    # Nested revision folders live beneath the same draft's .content-studio.
    root = next((p.parent for p in (draft, *draft.parents) if p.name == ".content-studio"), draft)
    sample = plan["system_profile"].get("sample") or {}
    paths = set()
    inputs = list(plan["inputs"])
    if sample.get("path"):
        inputs.append(sample["path"])
    inputs.extend([root / "original", root / "kdenlive-import"])
    # Include actual media used by direct FFmpeg jobs even when the supplied
    # sample is a title or a proxy. Later generated intermediates are outputs.
    for step in plan["steps"]:
        cmd = step.get("command") or []
        if cmd and Path(cmd[0]).stem.lower() == "ffmpeg":
            inputs.extend(cmd[i + 1] for i, flag in enumerate(cmd[:-1]) if flag == "-i"
                          and Path(cmd[i + 1]).suffix.lower() in VIDEO)
    inputs.extend(root.glob("*.kdenlive"))
    # Look through proxies supplied as the only sample. A raw draft can also
    # keep camera files directly in its root beside the manual export.
    inputs.extend(p for p in root.iterdir() if p.is_file() and p.suffix.lower() in VIDEO
                  and (p.suffix.lower() in {".mov", ".mxf", ".mts", ".m2ts"}
                       or re.match(r"^(?:IMG_|VID_|DSC_|GX\d|\d{3,}[-_ ])", p.name, re.I)))

    for value in inputs:
        if not isinstance(value, (str, Path)):
            continue
        path = resolve(draft, value)
        if path.is_dir():
            paths.update(p.resolve() for p in path.iterdir() if p.is_file() and p.suffix.lower() in VIDEO)
        elif path.is_file() and path.suffix.lower() in VIDEO:
            paths.add(path)
        elif path.is_file() and path.suffix.lower() == ".kdenlive":
            try:
                project = ET.parse(path).getroot()
            except ET.ParseError as exc:
                raise ValueError(f"Cannot inspect Kdenlive sources in {path}") from exc
            base = resolve(path.parent, project.get("root") or ".")
            for prop in project.iter("property"):
                if prop.get("name") not in {"resource", "kdenlive:originalurl"} or not prop.text:
                    continue
                if Path(prop.text).suffix.lower() in VIDEO:
                    for directory in (path.parent, base):
                        media = resolve(directory, prop.text)
                        if media.is_file():
                            paths.add(media)
                            break
    outputs = [*plan["deliverables"], *(s.get("output") for s in plan["steps"])]
    return sorted(paths - {resolve(draft, p) for p in outputs
                           if isinstance(p, str) and Path(p).suffix.lower() in VIDEO})


def inspect(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_streams",
         "-of", "json", str(path)], capture_output=True, timeout=60,
        # Detached workers otherwise allocate a console for every source clip.
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode or not (streams := json.loads(result.stdout).get("streams")):
        raise ValueError(f"Cannot verify video colour for {path}")
    stream = streams[0]
    dv = any("dv_profile" in side or "DOVI" in side.get("side_data_type", "").upper()
             for side in stream.get("side_data_list", []))
    transfer = stream.get("color_transfer", "unknown")
    stat = path.stat()
    return dict(path=str(path), size=stat.st_size, modified_ns=str(stat.st_mtime_ns),
                transfer=transfer, primaries=stream.get("color_primaries"),
                matrix=stream.get("color_space"), format=stream.get("pix_fmt", ""),
                dolby_vision=dv, hdr=dv or transfer in HDR)


def inventory(draft, plan):
    sample = plan["system_profile"].get("sample") or {}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        media = list(pool.map(inspect, sources(draft, plan)))
    transfers = {m["transfer"] for m in media if m["hdr"]}
    if sample.get("hdr_or_dv") or sample.get("color_transfer") in HDR:
        transfers.add(sample.get("color_transfer", "unknown"))
    if not transfers:
        return dict(mode="source", sources=media, source_transfers=[])
    depth = max([10, precision(sample.get("pixel_format") or "")] +
                [precision(m["format"]) for m in media if m["hdr"]])
    return dict(mode="preserve", source_transfers=sorted(transfers), sources=media, minimum_bits=depth,
                output_transfer=next(iter(transfers)) if len(transfers) == 1 else "review",
                route="Copy unmodified picture packets or conform HDR originals in 10-bit or higher. "
                      "Match SDR inserts into HDR. Do not retag SDR or assume Dolby Vision metadata survives edits.")


def check(draft, plan, complete=False, master=None):
    if plan["kind"] not in {"edited", "remotion"} or plan.get("stage") == "source-prep":
        return
    policy = plan.get("hdr_policy")
    if policy is None:
        # Legacy plans did not inventory originals. Check them too.
        policy = inventory(draft, plan)
    else:
        current = {str(p): (p.stat().st_size, str(p.stat().st_mtime_ns)) for p in sources(draft, plan)}
        recorded = {m["path"]: (m["size"], m["modified_ns"]) for m in policy["sources"]}
        if current != recorded:
            raise ValueError("HDR source inventory changed. Refresh the plan and review the new sources.")
    if policy.get("mode") == "source" and not policy["source_transfers"]:
        return
    if (policy.get("mode") == "explicit-sdr" and isinstance(policy.get("creator_request"), str)
            and policy["creator_request"].strip()):
        return
    transfer = policy.get("output_transfer")
    if policy.get("mode") != "preserve" or transfer not in HDR:
        raise ValueError("Review the HDR base layer and select an HLG or PQ delivery transfer.")
    if len(policy["source_transfers"]) == 1 and transfer not in policy["source_transfers"]:
        raise ValueError("Preserve the source HDR transfer.")
    for step in plan["steps"]:
        command = step.get("command") or []
        if not command or Path(command[0]).stem.lower() != "ffmpeg":
            continue
        if Path(command[-1]).suffix.lower() not in VIDEO:
            continue
        args = " ".join(command).lower()
        video_inputs = {str(resolve(draft, command[i+1])) for i, flag in enumerate(command[:-1])
                        if flag == "-i" and Path(command[i+1]).suffix.lower() in VIDEO}
        sdr = {m["path"] for m in policy["sources"] if not m["hdr"]}
        if video_inputs and video_inputs <= sdr and not ("zscale" in args and transfer in args
                                                        and command[-1] not in plan["deliverables"]):
            raise ValueError(f"{step['id']} only reads SDR picture. Conform the HDR originals first.")
        if re.search(r"(?:-pix_fmt\s+|format=)(?:yuv(?:420|422|444)p|nv12|rgb24)\b|-color_trc\s+bt709\b", args) or (
                "tonemap" in args and transfer not in args):
            raise ValueError(f"{step['id']} requests SDR or 8-bit video from HDR. Use an HDR-safe route.")
    if not complete:
        return
    outputs = [resolve(draft, p) for p in plan["deliverables"]
               if isinstance(p, str) and Path(p).suffix.lower() in VIDEO]
    if master:
        # Packaging may select a different file from the named review copy.
        outputs = [Path(master).resolve()]
    if not outputs and all(isinstance(p, str) and Path(p).suffix.lower() in
                           {".wav", ".flac", ".mp3", ".m4a", ".aac", ".srt", ".vtt", ".txt", ".json"}
                           for p in plan["deliverables"]):
        return  # A narration-only handoff has no encoded picture to inspect.
    if not outputs:
        raise ValueError("Name the exact HDR video deliverable in the reviewed plan.")
    for path in outputs:
        if not path.is_file():
            raise ValueError(f"Missing HDR master: {path}")
        video = inspect(path)
        if (video["transfer"] != transfer or video["primaries"] != "bt2020"
                or video["matrix"] not in {"bt2020nc", "bt2020c"}
                or precision(video["format"]) < policy["minimum_bits"]):
            raise ValueError(f"HDR preservation failed for {path}: expected at least "
                             f"{policy['minimum_bits']}-bit BT.2020 {transfer}")


if __name__ == "__main__":
    import sys

    folder = Path(sys.argv[1]).resolve()
    document = folder / ".content-studio/preflight/plan.json"
    try:
        check(folder, json.loads(document.read_text(encoding="utf8")), complete=True,
              master=sys.argv[2] if len(sys.argv) > 2 else None)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from error
