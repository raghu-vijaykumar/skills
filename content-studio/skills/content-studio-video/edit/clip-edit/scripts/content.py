#!/usr/bin/env python3
"""content-helper: back up channels, manage drafts, prune locals, add intros, read analytics."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Resolve shared helpers from the actual skill, including installed junctions.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared"))
import task_temp


import draftlayout
import drive
import gitrepo
import lifecycle
import intro as intro_mod
import studio
import ytdlp
from common import (DEFAULT_CONFIG, Log, archive_ids, channel_path, channel_root, channel_settings,
                    human_size, load_config, now, resolve_path, select_channels,
                    which_tool, write_json)

LAYOUT = ("long", "shorts", "drafts", "assets")


def prepare(cfg: dict, slug: str) -> Path:
    root = channel_root(cfg, slug)
    for name in LAYOUT:
        (root / name).mkdir(parents=True, exist_ok=True)
    return root


def needs_upload(cfg: dict, args) -> bool:
    return not args.no_upload


def backup(cfg: dict, args, log: Log) -> int:
    if not args.no_upload and not drive.available():
        log("MISSING rclone: winget install Rclone.Rclone")
        return 1
    rc = 0
    for slug, raw in select_channels(cfg, args.channel):
        settings = channel_settings(cfg, slug, raw)
        root = prepare(cfg, slug)
        staging = channel_path(root, ".staging")
        archive = root / "archive.txt"
        ytdlp.resolve_channel_id(settings, log)
        base = f"https://www.youtube.com/channel/{settings['channel_id']}"
        log(f"backup {slug} ({settings['name']})")

        before = len(archive_ids(archive))
        filed = 0
        for kind, tab in (("long", "videos"), ("shorts", "shorts")):
            rc |= ytdlp.download([f"{base}/{tab}"], staging / "public" / kind,
                                 archive, settings["quality"], log)
            filed += ytdlp.promote(staging / "public" / kind, root / kind, log)
        fetched = max(0, len(archive_ids(archive)) - before)

        if settings["include_private"] and not args.no_scheduled:
            priv_rc, priv_fetched, priv_filed = private_pass(settings, cfg, args, root,
                                                            staging, archive, log)
            rc |= priv_rc
            fetched += priv_fetched
            filed += priv_filed

        changed, handoffs = lifecycle.reconcile(root, log)
        if not args.no_upload:
            rc |= drive.copy(root / "long", drive.join(settings["drive_folder"], "long"),
                             log, cfg["transfers"], immutable=True)
            rc |= drive.copy(root / "shorts", drive.join(settings["drive_folder"], "shorts"),
                             log, cfg["transfers"], immutable=True)
            for kind in ("long", "shorts"):
                rc |= drive.copy_public_text(root / kind,
                                             drive.join(settings["drive_folder"], kind),
                                             log, cfg["transfers"])
            rc |= drive.copy(root / "drafts", drive.join(settings["drive_folder"], "drafts"),
                             log, cfg["transfers"], immutable=False)
            rc |= drive.copy(root / "assets", drive.join(settings["drive_folder"], "assets"),
                             log, cfg["transfers"], immutable=False)
            source_cache = channel_path(root, "tmp/source-assets")
            if source_cache.exists():
                rc |= drive.copy(source_cache,
                                 drive.join(settings["drive_folder"], "assets", "source-cache"),
                                 log, cfg["transfers"], immutable=False)
            if rc == 0:
                for draft_path, archive_path in handoffs:
                    remote = drive.join(settings["drive_folder"], archive_path.parent.name,
                                        archive_path.name)
                    if not gitrepo.has_remote(root):
                        log(f"kept {draft_path.name}: Git remote is not configured")
                        rc = 1
                    elif drive.folder_present(remote, archive_path, log):
                        lifecycle.remove_verified_draft(root, draft_path)
                        changed.append(draft_path)
                    else:
                        log(f"kept {draft_path.name}: archive is not verified on Drive")
                        rc = 1
            if changed and rc == 0 and gitrepo.repo_root(root):
                rc |= gitrepo.commit_paths(root, changed, log,
                                           "Back up published YouTube video source and metadata")

        report = {"channel": slug, "name": settings["name"],
                  "channelId": settings["channel_id"],
                  "driveFolder": settings["drive_folder"], "started": now(),
                  "downloads": fetched, "filed": filed, "rc": rc,
                  "long": len([p for p in (root / "long").iterdir() if p.is_dir()]),
                  "shorts": len([p for p in (root / "shorts").iterdir() if p.is_dir()])}
        report["finished"] = now()
        write_json(root / "backup-report.json", report)
        log(f"backup {slug}: +{fetched} downloaded, {report['long']} long, "
            f"{report['shorts']} shorts, rc={rc}")
    return rc


def private_pass(settings: dict, cfg: dict, args, root: Path, staging: Path,
                 archive: Path, log: Log) -> tuple[int, int, int]:
    port = int(cfg["browserDebugPort"])
    browser = settings["browser"]
    launched = False
    cookies = Path(args.cookies).expanduser() if getattr(args, "cookies", None) else None
    # Only exported cookies are disposable. Never delete a supplied cookie file.
    with task_temp.scratch("studio") as folder:
        try:
            if not cookies:
                launched = studio.launch(browser, port, log)
                if not launched:
                    log("could not open a debuggable browser; private pass skipped")
                    return 0, 0, 0
                cookies = Path(folder) / "cookies.txt"
                if studio.export_cookies(port, cookies) != 0 or not cookies.exists():
                    log("cookie export failed; private pass skipped")
                    return 0, 0, 0
                if not studio.channel_accessible(port, settings["channel_id"], log):
                    return 0, 0, 0

            rows = studio.rows(settings["channel_id"], port, log) if launched else []
            have = archive_ids(archive)
            pending = [r for r in rows if r.get("id") and r["id"] not in have
                       and r.get("visibility") in ("Scheduled", "Private", "Unlisted")]
            for row in pending:
                log(f"{row['visibility']}: {row['id']} {str(row.get('title', ''))[:60]}")

            fetched = filed = rc = 0
            if pending:
                before = len(archive_ids(archive))
                rc = ytdlp.download([f"https://www.youtube.com/watch?v={r['id']}" for r in pending],
                                    staging / "scheduled", archive, settings["quality"], log, cookies)
                fetched = max(0, len(archive_ids(archive)) - before)
                filed = ytdlp.promote(staging / "scheduled", root, log)
            return rc, fetched, filed
        finally:
            if launched:
                studio.stop(browser, log)


def sync(cfg: dict, args, log: Log) -> int:
    if not drive.available():
        log("MISSING rclone: winget install Rclone.Rclone")
        return 1
    rc = 0
    for slug, raw in select_channels(cfg, args.channel):
        settings = channel_settings(cfg, slug, raw)
        root = prepare(cfg, slug)
        remote = settings["drive_folder"]
        if not remote:
            log(f"{slug}: no driveFolder configured")
            continue
        log(f"sync {slug} <-> {remote}")
        if args.pull:
            rc |= drive.pull(drive.join(remote, "drafts"), root / "drafts", log, cfg["transfers"])
            rc |= drive.pull(drive.join(remote, "assets"), root / "assets", log, cfg["transfers"])
            rc |= drive.pull(drive.join(remote, "assets", "source-cache"),
                             channel_path(root, "tmp/source-assets"), log, cfg["transfers"])
            continue
        rc |= drive.copy(root / "long", drive.join(remote, "long"), log,
                         cfg["transfers"], immutable=True)
        rc |= drive.copy(root / "shorts", drive.join(remote, "shorts"), log,
                         cfg["transfers"], immutable=True)
        for kind in ("long", "shorts"):
            rc |= drive.copy_public_text(root / kind, drive.join(remote, kind),
                                         log, cfg["transfers"])
        rc |= drive.copy(root / "drafts", drive.join(remote, "drafts"), log,
                         cfg["transfers"], immutable=False)
        rc |= drive.copy(root / "assets", drive.join(remote, "assets"), log,
                         cfg["transfers"], immutable=False)
        source_cache = channel_path(root, "tmp/source-assets")
        if source_cache.exists():
            rc |= drive.copy(source_cache, drive.join(remote, "assets", "source-cache"),
                             log, cfg["transfers"], immutable=False)
        archive = root / "archive.txt"
        if archive.exists():
            rc |= drive.copy_file(archive, drive.join(remote, "archive.txt"), log)
        log(f"sync {slug} done rc={rc}; Drive holds "
            f"{drive.total_size(drive.join(remote, 'long'))} long + "
            f"{drive.total_size(drive.join(remote, 'shorts'))} shorts")
    return rc


def reconcile(cfg: dict, args, log: Log) -> int:
    """Backfill exact public metadata from already downloaded YouTube archives."""
    rc = 0
    for slug, _ in select_channels(cfg, args.channel):
        root = prepare(cfg, slug)
        changed, _ = lifecycle.reconcile(root, log, attach_drafts=False)
        log(f"reconciled {slug}: {len(changed)} archive folders changed")
    return rc


def draft(cfg: dict, args, log: Log) -> int:
    slug, raw = select_channels(cfg, args.channel)[0]
    settings = channel_settings(cfg, slug, raw)
    root = prepare(cfg, slug)
    drafts = root / "drafts"
    if args.action == "list":
        for path in sorted(drafts.iterdir()) if drafts.exists() else []:
            if not path.is_dir():
                continue
            video = draftlayout.master_path(path)
            size = human_size(video.stat().st_size) if video.exists() else "no video yet"
            log(f"{path.name:40} {size}")
        return 0

    name = (args.name or "").strip()
    if not name:
        raise SystemExit("--name is required for 'draft new'")
    # A code-generated draft may use a stable ID distinct from its display title.
    folder_id = (args.id or name).strip()
    if args.id and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", folder_id):
        raise SystemExit("--id must contain only letters, digits, and hyphens")
    folder = drafts / folder_id
    if folder.exists() and not args.force:
        raise SystemExit(f"draft already exists: {folder}")
    draftlayout.ensure_layout(folder)
    (folder / "title.txt").write_text(name + "\n", encoding="utf-8")
    if not (folder / "description.txt").exists():
        (folder / "description.txt").write_text(
            f"# {settings['name']}\n\nWrite the description here.\n\n#tags\n", encoding="utf-8")
    write_json(folder / "draft.json", {"name": name, "sourceId": folder_id, "channel": slug, "created": now(),
                                       "status": "draft"})
    log(f"created {folder}")
    return 0


def intro(cfg: dict, args, log: Log) -> int:
    rc = 0
    for slug, raw in select_channels(cfg, args.channel):
        settings = channel_settings(cfg, slug, raw)
        root = prepare(cfg, slug)
        intro_path = resolve_path(root, args.intro) if args.intro else resolve_path(root, settings["intro"])
        if not intro_path.exists():
            log(f"intro clip not found: {intro_path}")
            return 1
        targets = []
        if args.draft:
            targets = [root / "drafts" / args.draft]
        elif args.all:
            targets = sorted(p for p in (root / "drafts").iterdir() if p.is_dir())
        else:
            raise SystemExit("pass --draft NAME or --all")
        for folder in targets:
            if not folder.is_dir():
                continue
            draftlayout.ensure_layout(folder)
            for moved in draftlayout.migrate(folder, log):
                log(f"intro: layout {moved}")
            video = draftlayout.master_path(folder)
            if not video.exists():
                log(f"skip {folder.name}: no final-video.mp4")
                continue
            rc |= intro_mod.apply(video, intro_path, folder, args.force, log)
    return rc


def prune(cfg: dict, args, log: Log) -> int:
    if not drive.available() and not args.dry_run:
        log("MISSING rclone: needed to verify the Drive copy before deleting")
        return 1
    slug, raw = select_channels(cfg, args.channel)[0]
    settings = channel_settings(cfg, slug, raw)
    root = prepare(cfg, slug)
    remote = settings["drive_folder"]
    candidates: list[tuple[str, Path]] = []
    kinds = ["long", "shorts"] if args.include_shorts else ["long"]
    for kind in kinds:
        for folder in (root / kind).iterdir():
            if folder.is_dir():
                candidates.append((kind, folder))
    candidates.sort(key=lambda item: item[1].name, reverse=args.newest)
    if args.keep:
        candidates = [c for c in candidates if c[1].name >= args.keep]
    chosen = candidates[:args.count]
    if not chosen:
        log("nothing to prune")
        return 0
    freed = 0
    removed = 0
    for kind, folder in chosen:
        target = drive.join(remote, kind, folder.name)
        if args.dry_run:
            log(f"would delete {kind}/{folder.name} (after checking {target})")
            continue
        if not drive.folder_present(target, folder, log):
            log(f"kept {kind}/{folder.name}: Drive copy not verified")
            continue
        size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
        shutil.rmtree(folder)
        freed += size
        removed += 1
        log(f"deleted local {kind}/{folder.name}")
    verb = "would prune" if args.dry_run else "pruned"
    log(f"{verb} {len(chosen) if args.dry_run else removed} item(s), "
        f"freed {human_size(freed)}; Drive untouched at {remote}; "
        f"archive.txt entries kept so backup will not re-download them")
    return 0


def source(cfg: dict, args, log: Log) -> int:
    slug, raw = select_channels(cfg, args.channel)[0]
    settings = channel_settings(cfg, slug, raw)
    root = prepare(cfg, slug)
    remote = settings["drive_folder"]
    if args.action == "init":
        return gitrepo.init(root, log)
    if args.action == "status":
        return gitrepo.status(root, log)
    if args.action == "snapshot":
        return gitrepo.snapshot(root, remote, log, args.message or "", args.allow_dirty)
    if args.action == "restore":
        dest = Path(args.dest).expanduser() if args.dest else root / "code-restored"
        return gitrepo.restore(remote, dest, log, args.name)
    if args.action == "prune":
        return gitrepo.prune(root, remote, args.keep, log, args.dry_run)
    return 1


def listing(cfg: dict, log: Log) -> int:
    for slug, raw in cfg.get("channels", {}).items():
        settings = channel_settings(cfg, slug, raw)
        root = channel_root(cfg, slug)
        drafts = len([p for p in (root / "drafts").iterdir() if p.is_dir()]) if (root / "drafts").exists() else 0
        print(f"{slug:20} {settings['name']:24} {settings['drive_folder'] or '-':48} "
              f"local={root} drafts={drafts}")
    return 0


def doctor(cfg: dict, log: Log) -> int:
    import importlib.util

    checks = [("python yt-dlp", bool(importlib.util.find_spec("yt_dlp"))),
              ("python websocket-client", bool(importlib.util.find_spec("websocket"))),
              ("ffmpeg", which_tool("ffmpeg")), ("ffprobe", which_tool("ffprobe")),
              ("node", which_tool("node")), ("rclone", drive.available())]
    bad = 0
    for name, ok in checks:
        log(f"{'ok  ' if ok else 'MISS'} {name}")
        bad += 0 if ok else 1
    if drive.available():
        result = subprocess.run(["rclone", "listremotes"], capture_output=True, text=True)
        log(f"rclone remotes: {' '.join(result.stdout.split()) or 'none'}")
    log(f"workspace: {cfg['workspace']}")
    return 1 if bad else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--channel")
    sub = parser.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--config", default=argparse.SUPPRESS)
    shared.add_argument("--channel", default=argparse.SUPPRESS)

    sub.add_parser("list", parents=[shared], help="show channels and local roots")
    sub.add_parser("doctor", parents=[shared], help="check tools and remotes")

    p = sub.add_parser("backup", parents=[shared],
                       help="download public/private/scheduled videos to Drive")
    p.add_argument("--no-upload", action="store_true")
    p.add_argument("--no-scheduled", action="store_true")
    p.add_argument("--cookies")

    sub.add_parser("reconcile", parents=[shared],
                   help="backfill exact title and description from local YouTube metadata")

    p = sub.add_parser("sync", parents=[shared],
                       help="push drafts/assets and archive to Drive, or pull drafts")
    p.add_argument("--pull", action="store_true", help="copy Drive drafts/assets down")

    p = sub.add_parser("draft", parents=[shared], help="scaffold or list drafts")
    p.add_argument("action", choices=["new", "list"])
    p.add_argument("--name")
    p.add_argument("--id", help="safe folder ID, separate from the display title")
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("intro", parents=[shared],
                       help="prepend the channel intro to a draft video")
    p.add_argument("--draft")
    p.add_argument("--all", action="store_true")
    p.add_argument("--intro", help="override the intro clip path")
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("prune", parents=[shared],
                       help="delete old published videos locally (Drive untouched)")
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--newest", action="store_true")
    p.add_argument("--keep", help="only consider folders whose name sorts at/after this date")
    p.add_argument("--include-shorts", action="store_true")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("analytics", parents=[shared], help="retention and performance report")
    p.add_argument("--provider", choices=["api", "studio"], default=None)
    p.add_argument("--last", type=int, default=5)
    p.add_argument("--video")
    p.add_argument("--first-days", type=int,
                   help="API only: use the first N Pacific calendar dates including publication day")
    p.add_argument("--out")
    p.add_argument("--reauthorize", action="store_true", help="renew owned-channel Analytics consent")

    p = sub.add_parser("insights", parents=[shared],
                       help="channel dataset, analysis, suggestions and next-video ideas")
    p.add_argument("--refresh", action="store_true", help="ignore cached metrics")
    p.add_argument("--reauthorize", action="store_true", help="renew owned-channel Analytics consent")
    p.add_argument("--vtr-count", type=int, default=12,
                   help="how many shorts to read VTR for (0 disables the browser pass)")
    p.add_argument("--out")

    p = sub.add_parser("competitors", parents=[shared],
                       help="collect observable public comparison videos for a topic")
    p.add_argument("--topic", help="topic to search on YouTube")
    p.add_argument("--video", action="append", help="explicit public YouTube URL or ID; repeatable")
    p.add_argument("--limit", type=int, default=12)
    p.add_argument("--out")

    p = sub.add_parser("media", parents=[shared],
                       help="extract audio, frames or a clip from a video or draft")
    p.add_argument("action", choices=["audio", "frames", "clip", "segment"])
    p.add_argument("--video", help="published video id")
    p.add_argument("--draft", help="draft folder name")
    p.add_argument("--path", help="explicit media file")
    p.add_argument("--start", help="start time: SS, MM:SS or HH:MM:SS")
    p.add_argument("--end", help="end time")
    p.add_argument("--at", help="comma separated frame timestamps")
    p.add_argument("--count", type=int, default=6, help="frames to sample in the range")
    p.add_argument("--copy", action="store_true", help="stream-copy the clip instead of re-encoding")
    p.add_argument("--out")

    p = sub.add_parser("order", parents=[shared],
                       help="number mixed-device camera clips by capture time")
    p.add_argument("--draft", required=True, help="draft folder name")
    p.add_argument("--utc-offset", help="camera location offset, e.g. +04:00")
    p.add_argument("--refresh", action="store_true", help="re-read metadata for every clip")
    p.add_argument("--dry-run", action="store_true", help="preview renames and timeline changes")

    p = sub.add_parser("preprocess", parents=[shared],
                       help="quarantine duplicates, clean voice, and prepare clip review")
    p.add_argument("--analysis-only", action="store_true",
                   help="order and inspect originals without exporting enhanced clips")
    p.add_argument("--draft", help="draft folder with camera clips in original/")
    p.add_argument("--folder", help="any folder of camera clips; deduplicate, order, and process it in place")
    p.add_argument("--path", help="process one explicit camera clip")
    p.add_argument("--clip", help="camera filename in the draft; quarantined duplicates resolve to the kept clip")
    p.add_argument("--utc-offset", help="camera location offset if ordering cannot infer it")
    p.add_argument("--out", help="output folder (default: draft/.content-studio/processed-clips)")
    p.add_argument("--apply-review", action="store_true",
                   help="apply rows marked remove=yes in each review.csv")
    p.add_argument("--dv-approved", action="store_true",
                   help="you verified the prior Dolby Vision proof on your playback device")
    p.add_argument("--dv-proof", action="store_true",
                   help="create or refresh a short Dolby Vision stabilization proof")
    p.add_argument("--final", action="store_true",
                   help="render final.mp4 (16:9 SDR) with enhanced voice and detected blur spans removed")
    p.add_argument("--fit", choices=["pad", "blur", "crop"], default="blur",
                   help="how --final fits mismatched aspect ratios: blurred background (default), pad, or crop")
    p.add_argument("--size",
                   help="final target: auto/max or WxH (default: highest source resolution)")
    p.add_argument("--force", action="store_true", help="rebuild existing analysis and exports")
    p.add_argument("--denoise", choices=["auto", "deepfilter", "ffmpeg", "off"], default="auto",
                   help="auto uses a measured per-clip profile; explicit engines require review")
    p.add_argument("--speech-gain", choices=["auto", "off"], default="auto",
                   help="auto lifts speech over a quiet floor; off skips speech detection and only denoises")
    p.add_argument("--profiles", action="store_true", default=True,
                   help="apply per-clip tuning profiles (default)")
    p.add_argument("--no-profiles", dest="profiles", action="store_false",
                   help="explicitly bypass measured profiles; output requires audio review")
    p.add_argument("--no-auto-tune", dest="auto_tune", action="store_false",
                   default=True, help="skip new tuning; untuned clips keep source audio")

    p = sub.add_parser("tune", parents=[shared],
                       help="score audio-enhancement candidates per clip before preprocessing")
    p.add_argument("--draft", help="draft folder name")
    p.add_argument("--folder", help="any folder of camera clips")
    p.add_argument("--clip", action="append", help="tune only these camera filenames")
    p.add_argument("--limit", type=int, default=5,
                   help="clips to sample across durations (default 5)")
    p.add_argument("--sample", type=float, default=40.0,
                   help="seconds of audio measured per clip (default 40)")
    p.add_argument("--margin", type=float, default=1.5,
                   help="score lead a candidate needs to replace the default")
    p.add_argument("--out", help="output folder (default: draft/.content-studio/analysis/tuning)")
    p.add_argument("--force", action="store_true", help="re-tune existing profiles")
    p.add_argument("--discard-audio", action="store_true",
                   help="delete candidate WAVs after measuring")

    p = sub.add_parser("edit", parents=[shared],
                       help="frame-accurate trim/cut or join ordered clips")
    p.add_argument("action", choices=["trim", "cut", "join"])
    p.add_argument("--input", action="append", help="input video; repeat in sequence for join")
    p.add_argument("--draft", help="ordered draft folder for join")
    p.add_argument("--folder", help="any draft folder for join; no channel config needed")
    p.add_argument("--utc-offset", help="camera location offset if ordering cannot infer it")
    p.add_argument("--start", help="trim start: SS, MM:SS or HH:MM:SS")
    p.add_argument("--end", help="trim end")
    p.add_argument("--remove", action="append", help="cut range START-END; repeatable")
    p.add_argument("--sdr", action="store_true",
                   help="convert HDR/Dolby Vision trim or cut to labeled SDR")
    p.add_argument("--fit", choices=["pad", "blur", "crop"], default="blur",
                   help="join fit for mismatched aspect ratios: blurred background (default), pad, or crop")
    p.add_argument("--orientation", choices=["any", "landscape", "portrait", "square"],
                   default="any", help="join only clips matching this orientation")
    p.add_argument("--include-mismatched", action="store_true",
                   help="keep clips that do not match --orientation")
    p.add_argument("--allow", action="append",
                   help="include a specific mismatched filename; repeatable")
    p.add_argument("--out", help="output file (join defaults to draft/<id>-final.mp4)")
    p.add_argument("--size", help="join target: auto/max or WxH (default: highest source resolution)")

    p = sub.add_parser("code", parents=[shared],
                       help="git-track the sources and snapshot them to Drive")
    p.add_argument("action", choices=["init", "status", "snapshot", "restore", "prune"])
    p.add_argument("--message")
    p.add_argument("--allow-dirty", action="store_true")
    p.add_argument("--name", help="snapshot bundle to restore")
    p.add_argument("--dest", help="clone target for restore")
    p.add_argument("--keep", type=int, default=5)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("enhance",
                       help="diagnose and selectively correct video quality")
    p = sub.add_parser("filters", help="apply color looks to selected video ranges")
    p = sub.add_parser("upscale", help="upscale video with Real-ESRGAN or Lanczos")
    p = sub.add_parser("polish", help="ordered denoise, deflicker, lens, match, sharpen")
    p = sub.add_parser("match", help="shot-to-shot color balance matching")
    p = sub.add_parser("quality", help="SSIM, PSNR, and VMAF measurement")
    p = sub.add_parser("refine", help="iteratively select polish settings per clip")

    args, extras = parser.parse_known_args()
    forwarded = {"enhance", "filters", "upscale", "polish", "match", "quality", "refine"}
    if extras and args.command not in forwarded:
        parser.error(f"unrecognized arguments: {' '.join(extras)}")
    rest = extras
    if args.command == "enhance":
        import enhance
        return enhance.main(rest)
    if args.command == "filters":
        import filters
        return filters.main(rest)
    if args.command == "upscale":
        import upscale
        return upscale.main(rest)
    if args.command == "polish":
        import polish
        return polish.main(rest)
    if args.command == "match":
        import match
        return match.main(rest)
    if args.command == "quality":
        import quality
        return quality.main(rest)
    if args.command == "refine":
        import refine
        return refine.main(rest)
    if args.command == "preprocess" and getattr(args, "folder", None):
        # An arbitrary folder is self-contained; no channel workspace is needed.
        folder = Path(args.folder).expanduser().resolve()
        cfg = {"workspace": str(folder.parent), "channels": {}}
        log = Log()
    else:
        cfg = load_config(Path(args.config))
        log = Log(Path(cfg["workspace"]).expanduser() / "content-helper.log")

    if args.command == "list":
        return listing(cfg, log)
    if args.command == "doctor":
        return doctor(cfg, log)
    if args.command == "backup":
        return backup(cfg, args, log)
    if args.command == "reconcile":
        return reconcile(cfg, args, log)
    if args.command == "sync":
        return sync(cfg, args, log)
    if args.command == "draft":
        return draft(cfg, args, log)
    if args.command == "intro":
        return intro(cfg, args, log)
    if args.command == "prune":
        return prune(cfg, args, log)
    if args.command == "analytics":
        import analytics

        return analytics.run(cfg, args, log)
    if args.command == "insights":
        import insights

        return insights.run(cfg, args, log)
    if args.command == "competitors":
        import competitors

        return competitors.run(cfg, args, log)
    if args.command == "media":
        import media

        return media.run(cfg, args, log)
    if args.command == "order":
        import ordering

        return ordering.run(cfg, args, log)
    if args.command == "preprocess":
        import preprocess

        return preprocess.run(cfg, args, log)
    if args.command == "tune":
        import tune

        return tune.run(cfg, args, log)
    if args.command == "edit":
        import editing

        return editing.run(cfg, args, log)
    if args.command == "code":
        return source(cfg, args, log)
    return 1


if __name__ == "__main__":
    sys.exit(main())
