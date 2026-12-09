"""Retention and performance reporting from the YouTube Analytics API or Studio."""

from __future__ import annotations

import csv
import json
import re
import secrets
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from lifecycle import upload_receipts
import studio
from common import (Log, channel_path, channel_root, channel_settings, human_size, now, read_json,
                    select_channels, write_json)

SCOPES = ["https://www.googleapis.com/auth/yt-analytics.readonly",
          "https://www.googleapis.com/auth/youtube.readonly"]
AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REPORTS = "https://youtubeanalytics.googleapis.com/v2/reports"
VIDEOS = "https://www.googleapis.com/youtube/v3/videos"
TOKEN_DIR = Path.home() / ".config" / "content-helper"


class OAuthError(SystemExit):
    pass


class ApiDisabled(RuntimeError):
    pass


class ApiClient:
    def __init__(self, settings: dict, log: Log, reauthorize: bool = False):
        config = settings.get("analytics") or {}
        creds = config.get("credentials")
        if not creds:
            raise OAuthError(
                "analytics.credentials is not set for this channel.\n"
                "Create an OAuth client (Desktop app) in Google Cloud, enable the "
                "YouTube Analytics API, download the JSON and point "
                'channels.<slug>.analytics.credentials at it.')
        self.credentials = Path(creds).expanduser()
        self.token_path = Path(config.get("token") or
                               (TOKEN_DIR / f"token-{settings['slug']}.json")).expanduser()
        self.log = log
        self.token = self._authorize() if reauthorize else self._load_token()

    def _load_token(self) -> dict:
        if self.token_path.exists():
            token = read_json(self.token_path)
            if token.get("refresh_token"):
                if token.get("expiry", 0) > time.time() + 60:
                    return token
                return self._refresh(token)
        return self._authorize()

    def _credentials(self) -> dict:
        if not self.credentials.exists():
            if self.token_path.exists():
                # The token cache retains the original client pair for grant recovery.
                cached = read_json(self.token_path)
                if cached.get("client_id") and cached.get("client_secret"):
                    return cached
            raise OAuthError(
                f"missing OAuth client file: {self.credentials}\n"
                "Google Cloud -> APIs & Services -> Credentials -> Create OAuth client ID "
                "-> Desktop app -> download JSON, then save it at that path.")
        data = read_json(self.credentials)
        block = data.get("installed") or data.get("web") or {}
        if not block.get("client_id"):
            raise OAuthError(f"{self.credentials} is not an OAuth client file")
        return block

    def _authorize(self) -> dict:
        block = self._credentials()
        result: dict = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                result.update({k: v[0] for k, v in query.items()})
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"<h2>content-helper is authorised. Close this tab.</h2>")

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        redirect = f"http://127.0.0.1:{server.server_port}/"
        url = AUTH + "?" + urllib.parse.urlencode({
            "client_id": block["client_id"], "redirect_uri": redirect,
            "response_type": "code", "scope": " ".join(SCOPES),
            "access_type": "offline", "prompt": "consent",
        })
        self.log("opening the browser for Google consent")
        webbrowser.open(url)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        deadline = time.time() + 300
        while "code" not in result and "error" not in result and time.time() < deadline:
            time.sleep(0.5)
        server.shutdown()
        if "code" not in result:
            detail = result.get("error_description") or result.get("error") or "no response"
            raise OAuthError(f"authorisation was not completed: {detail}")
        token = self._post({"code": result["code"], "client_id": block["client_id"],
                            "client_secret": block["client_secret"],
                            "redirect_uri": redirect, "grant_type": "authorization_code"})
        token["client_id"] = block["client_id"]
        token["client_secret"] = block["client_secret"]
        token["expiry"] = time.time() + float(token.get("expires_in", 3600)) - 30
        write_json(self.token_path, token)
        return token

    def _refresh(self, token: dict) -> dict:
        refreshed = self._post({"client_id": token.get("client_id"),
                                "client_secret": token.get("client_secret"),
                                "refresh_token": token["refresh_token"],
                                "grant_type": "refresh_token"})
        token.update(refreshed)
        token["expiry"] = time.time() + float(refreshed.get("expires_in", 3600)) - 30
        write_json(self.token_path, token)
        return token

    def _post(self, payload: dict) -> dict:
        data = urllib.parse.urlencode(payload).encode()
        request = urllib.request.Request(TOKEN, data=data)
        try:
            with urllib.request.urlopen(request, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8", "replace"))
            except (ValueError, UnicodeError):
                body = {}
            reason = body.get("error", "token exchange failed")
            raise OAuthError(f"Google OAuth {exc.code}: {reason}. Reauthorize the owned channel's Analytics token; public metrics remain available separately.") from None

    def _get(self, endpoint: str, params: dict, *, retry: bool = True) -> dict:
        request = urllib.request.Request(endpoint + "?" + urllib.parse.urlencode(params), headers={
            "Authorization": f"Bearer {self.token['access_token']}"})
        try:
            with urllib.request.urlopen(request, timeout=60) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code == 401 and retry:
                exc.close()
                self.token = self._refresh(self.token)
                return self._get(endpoint, params, retry=False)
            raise

    def report(self, **params) -> dict:
        try:
            return self._get(REPORTS, params)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            if exc.code == 403 and ("has not been used in project" in body
                                    or "it is disabled" in body):
                link = re.search(r"https://console\.developers\.google\.com/\S+", body)
                raise ApiDisabled(
                    "the YouTube Analytics API is disabled for this OAuth client's project.\n"
                    "Enable it once, then re-run:\n  "
                    + (link.group(0) if link else
                       "https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com"))
            raise SystemExit(f"YouTube Analytics API {exc.code}: {body[:300]}")

    def published_receipts(self, channel_id: str, receipts: dict[str, Path], log: Log) -> list[dict]:
        ids = list(receipts)
        videos = []
        for start in range(0, len(ids), 50):
            batch = ids[start:start + 50]
            try:
                payload = self._get(VIDEOS, {"part": "snippet,status,contentDetails", "id": ",".join(batch)})
            except (OSError, ValueError) as exc:
                # A Data API problem should leave the archived channel report usable.
                log(f"upload receipt verification unavailable: {exc}")
                continue
            for item in payload.get("items", []):
                vid = item.get("id")
                snippet = item.get("snippet", {})
                if (vid not in batch or snippet.get("channelId") != channel_id
                        or item.get("status", {}).get("privacyStatus") != "public"):
                    continue
                published_at = snippet.get("publishedAt")
                if not published_at:
                    continue
                draft = receipts[vid]
                creative_file = draft / "creative.json"
                format_name = read_json(creative_file).get("format") if creative_file.is_file() else None
                kind = {"short": "shorts", "shorts": "shorts", "portrait": "shorts",
                        "long": "long", "landscape": "long"}.get(format_name, "unknown")
                videos.append({
                    "id": vid, "title": snippet.get("title") or draft.name, "kind": kind,
                    "duration": duration_seconds(item.get("contentDetails", {}).get("duration", "")),
                    "upload_date": pacific_date(published_at).isoformat(), "published_at": published_at,
                    "metadata_source": "verified_public_upload_receipt", "folder": draft,
                })
        return videos

    def collect(self, channel_id: str, videos: list[dict], log: Log, *, first_days: int | None = None) -> dict:
        collected = {}
        today = datetime.now(ZoneInfo("America/Los_Angeles")).date() if first_days else date.today()
        for video in videos:
            vid = video["id"]
            start = video.get("upload_date") or "2000-01-01"
            window_end = date.fromisoformat(start) + timedelta(days=first_days - 1) if first_days else today
            end = min(today, window_end).isoformat()
            window = {"start": start, "end": window_end.isoformat(), "query_end": end, "first_days": first_days,
                      "date_basis": "published_timestamp" if video.get("published_at") else "archive_upload_date"}
            filters = f"video=={vid}"
            base = {"ids": f"channel=={channel_id}", "startDate": start, "endDate": end,
                    "dimensions": "video", "filters": filters}
            metrics = {}
            for key in ("views,estimatedMinutesWatched,averageViewDuration,"
                        "averageViewPercentage,likes,comments,shares,subscribersGained",):
                try:
                    payload = self.report(metrics=key, **base)
                except SystemExit as exc:
                    log(f"{vid}: metrics failed ({exc})")
                    continue
                metrics.update(rows_to_dict(payload))
            # Thumbnail CTR comes from owned Studio reach, not this Analytics report.
            retention = []
            try:
                payload = self.report(ids=f"channel=={channel_id}", startDate=start,
                                      endDate=end, metrics="audienceWatchRatio,"
                                      "relativeRetentionPerformance",
                                      dimensions="elapsedVideoTimeRatio",
                                      filters=filters, sort="elapsedVideoTimeRatio")
                retention = retention_rows(payload)
            except SystemExit as exc:
                log(f"{vid}: retention unavailable ({exc})")
            collected[vid] = {"metrics": metrics, "retention": retention, "source": "api", "window": window}
            if metrics or retention:
                log(f"{vid}: {len(retention)} retention points, "
                    f"{metrics.get('views', '?')} views")
            else:
                log(f"{vid}: YouTube returned no metrics for the requested dates")
        return collected


def rows_to_dict(payload: dict) -> dict:
    headers = [h["name"] for h in payload.get("columnHeaders", [])]
    rows = payload.get("rows") or []
    return dict(zip(headers, rows[0])) if rows else {}


def retention_rows(payload: dict) -> list[dict]:
    headers = [h["name"] for h in payload.get("columnHeaders", [])]
    points = []
    for row in payload.get("rows") or []:
        item = dict(zip(headers, row))
        points.append({"position": float(item.get("elapsedVideoTimeRatio", 0)),
                       "watch_ratio": float(item.get("audienceWatchRatio", 0)),
                       "relative": item.get("relativeRetentionPerformance")})
    return sorted(points, key=lambda p: p["position"])


def pacific_date(timestamp: str) -> date:
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(ZoneInfo("America/Los_Angeles")).date()


def duration_seconds(value: str) -> int | None:
    iso_duration = re.fullmatch(r"P(?:(\d+)D)?T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if iso_duration and any(iso_duration.groups()):
        days, hours, minutes, seconds = (int(part or 0) for part in iso_duration.groups())
        return days * 86400 + hours * 3600 + minutes * 60 + seconds
    return None


def collect_videos(root: Path, args) -> list[dict]:
    videos = []
    for kind in ("long", "shorts"):
        for meta in (root / kind).glob("*/metadata.json"):
            info = read_json(meta)
            if not info.get("id"):
                continue
            upload = str(info.get("upload_date") or "")
            receipt_path = meta.parent / "publish-receipt.json"
            publish_at = read_json(receipt_path).get("publishAt") if receipt_path.is_file() else None
            videos.append({
                "id": info["id"],
                "title": info.get("title") or meta.parent.name,
                "kind": kind,
                "duration": int(info.get("duration") or 0),
                "upload_date": (f"{upload[:4]}-{upload[4:6]}-{upload[6:8]}"
                                if len(upload) == 8 else "2000-01-01"),
                "published_at": publish_at,
                "metadata_source": "archive",
                "views": info.get("view_count"),
                "folder": meta.parent,
            })
    videos.sort(key=lambda v: v["upload_date"], reverse=True)
    if args.video:
        videos = [v for v in videos if v["id"] == args.video]
    else:
        videos = videos[:args.last]
    return videos


def extract_points(payloads: list) -> tuple[list[dict], dict]:
    """Studio returns {videoId, retentionValues[], metricTotals{}} per card."""
    points: list[dict] = []
    metrics: dict = {}

    def walk(node):
        nonlocal points, metrics
        if isinstance(node, dict):
            if isinstance(node.get("metricTotals"), dict):
                totals = node["metricTotals"]
                values = node.get("retentionValues") or []
                if len(values) > 1:
                    last = len(values) - 1
                    points = [{"position": index / last,
                               "watch_ratio": float(value) / 100.0,
                               "relative": None}
                              for index, value in enumerate(values)]
                metrics = {
                    "views": totals.get("views"),
                    "averageViewDuration": (totals.get("avgViewDurationMillis") or 0) / 1000,
                    "averageViewPercentage": (totals.get("avgPercentageWatched") or 0) * 100,
                    "shortsFeedImpressionsVtr": totals.get("shortsFeedImpressionsVtr"),
                    "impressions": totals.get("videoThumbnailImpressions") or totals.get("impressions"),
                    "impressionsClickThroughRate": (totals.get("videoThumbnailImpressionsCtr")
                                                    if totals.get("videoThumbnailImpressionsCtr") is not None
                                                    else totals.get("impressionsClickThroughRate")),
                }
                return
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for payload in payloads:
        walk(payload)
        if points:
            break
    return points, {k: v for k, v in metrics.items() if v is not None}


def studio_collect(cfg: dict, settings: dict, videos: list[dict], log: Log) -> dict:
    port = int(cfg["browserDebugPort"])
    browser = settings["browser"]
    if not studio.launch(browser, port, log):
        raise SystemExit("could not open a debuggable browser for Studio analytics")
    if not studio.channel_accessible(port, settings["channel_id"], log):
        studio.stop(browser, log)
        raise SystemExit("switch to this channel in the browser, then re-run")
    collected = {}
    try:
        for video in videos:
            url = (f"https://studio.youtube.com/video/{video['id']}"
                   "/analytics/tab-content/period-default")
            payloads = studio.harvest_json(port, url, ("metricTotals",), log)
            points, metrics = extract_points(payloads)
            if not points:
                payloads = studio.harvest_json(port, url, ("metricTotals",), log, wait=25)
                points, metrics = extract_points(payloads)
            collected[video["id"]] = {"metrics": metrics, "retention": points,
                                      "source": "studio"}
            vtr = metrics.get("shortsFeedImpressionsVtr")
            log(f"{video['id']}: {len(points)} points, {metrics.get('views', '?')} views"
                + (f", VTR {vtr:.1f}%" if isinstance(vtr, (int, float)) else ""))
    finally:
        studio.stop(browser, log)
    return collected


def svg_chart(points: list[dict], title: str, path: Path) -> None:
    width, height, pad = 720, 260, 44
    if not points:
        return
    plot_w, plot_h = width - pad * 2, height - pad * 1.6
    coords = []
    for point in points:
        x = pad + point["position"] * plot_w
        y = pad + (1 - min(max(point["watch_ratio"], 0), 1)) * plot_h
        coords.append(f"{x:.1f},{y:.1f}")
    grid = "".join(
        f'<line x1="{pad}" y1="{pad + f * plot_h:.0f}" x2="{pad + plot_w}" '
        f'y2="{pad + f * plot_h:.0f}" stroke="#e5e7eb"/>'
        f'<text x="{pad - 8}" y="{pad + f * plot_h + 4:.0f}" text-anchor="end" '
        f'font-size="11" fill="#6b7280">{int((1 - f) * 100)}%</text>'
        for f in (0, 0.25, 0.5, 0.75, 1))
    ticks = "".join(
        f'<text x="{pad + f * plot_w:.0f}" y="{height - 8}" text-anchor="middle" '
        f'font-size="11" fill="#6b7280">{int(f * 100)}%</text>'
        for f in (0, 0.25, 0.5, 0.75, 1))
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="#ffffff"/>'
        f'<text x="{pad}" y="24" font-size="13" fill="#111827">'
        f'{escape(title)}</text>{grid}{ticks}'
        f'<polyline fill="none" stroke="#2563eb" stroke-width="2" '
        f'points="{" ".join(coords)}"/></svg>', encoding="utf-8")


def escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def at(points: list[dict], position: float) -> float | None:
    if not points:
        return None
    return min(points, key=lambda p: abs(p["position"] - position))["watch_ratio"]


def biggest_drop(points: list[dict]) -> tuple[float, float] | None:
    if len(points) < 2:
        return None
    best = (0.0, 0.0)
    for prev, cur in zip(points, points[1:]):
        drop = prev["watch_ratio"] - cur["watch_ratio"]
        if drop > best[1]:
            best = (cur["position"], drop)
    return best


def build_report(root: Path, settings: dict, videos: list[dict], data: dict,
                 out: Path, log: Log) -> None:
    out.mkdir(parents=True, exist_ok=True)

    def median(kind: str) -> str:
        values = [float(d["metrics"]["averageViewPercentage"])
                  for v in videos if v["kind"] == kind
                  for d in [data.get(v["id"])] if d
                  and isinstance(d["metrics"].get("averageViewPercentage"), (int, float))]
        return f"{sorted(values)[len(values) // 2]:.1f}%" if values else "unavailable"

    medians = {kind: median(kind) for kind in ("long", "shorts")}

    lines = [f"# Retention report - {settings['name']}", "",
             f"Generated {now()} from "
             f"{'YouTube Analytics API' if any(v['source'] == 'api' for v in data.values()) else 'YouTube Studio'}.",
             "", "| video | kind | views | avg view | avg % | VTR | @25% | @50% | @75% | biggest drop |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]

    windows = []
    for video in videos:
        entry = data.get(video["id"])
        if not entry:
            continue
        metrics, retention = entry["metrics"], entry["retention"]
        avg = metrics.get("averageViewDuration")
        avg_txt = f"{int(avg // 60)}:{int(avg % 60):02d}" if isinstance(avg, (int, float)) else "-"
        pct = metrics.get("averageViewPercentage")
        pct_txt = f"{pct:.1f}%" if isinstance(pct, (int, float)) else "-"
        vtr = metrics.get("shortsFeedImpressionsVtr")
        vtr_txt = f"{vtr:.1f}%" if isinstance(vtr, (int, float)) else "-"
        cells = [f"{v:.0%}" if (v := at(retention, p)) is not None else "-"
                 for p in (0.25, 0.5, 0.75)]
        drop = biggest_drop(retention)
        drop_txt = f"{drop[0]:.0%} ({drop[1]:.0%})" if drop else "-"
        title = video["title"][:60].replace("|", "/")
        lines.append(f"| [{title}](https://youtu.be/{video['id']}) | {video['kind']} | "
                     f"{metrics.get('views', '-')} | {avg_txt} | {pct_txt} | {vtr_txt} | "
                     f"{' | '.join(cells)} | {drop_txt} |")

        folder = out / video["id"]
        folder.mkdir(parents=True, exist_ok=True)
        window = entry.get("window")
        if window and window["first_days"]:
            span = f"{window['start']} to {window['end']}"
            windows.append(f"- `{video['id']}` requests {span} Pacific time."
                           + (f" The query currently ends on {window['query_end']}."
                              if window["end"] != window["query_end"] else ""))
        write_json(folder / "metrics.json",
                   {"video": {k: video.get(k) for k in ("id", "title", "kind", "duration",
                                                        "upload_date", "published_at", "metadata_source")},
                    "metrics": metrics, "source": entry["source"], "window": window, "collected_at": now()})
        if retention:
            with (folder / "retention.csv").open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=["position", "watch_ratio", "relative"])
                writer.writeheader()
                writer.writerows(retention)
            svg_chart(retention, video["title"][:70], folder / "retention.svg")

    lines += ["", f"Medians: long {medians['long']}, shorts {medians['shorts']}.",
              "A dash indicates that the selected provider did not return the measurement.", "",
              "Numbers only; read `insights.json` or `dataset.csv` for the machine-readable set."]
    if windows:
        lines += ["", "## Requested age windows", "",
                  "Each window includes publication day. YouTube may return fewer processed dates.",
                  *windows]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"wrote {out / 'report.md'} ({len(videos)} videos)")
    if not any(d["retention"] for d in data.values()):
        log("no retention curves returned; check that the channel has enough watch data")


def run(cfg: dict, args, log: Log) -> int:
    slug, raw = select_channels(cfg, args.channel)[0]
    settings = channel_settings(cfg, slug, raw)
    root = channel_root(cfg, slug)
    videos = collect_videos(root, args)
    provider = args.provider or settings["analytics"].get("provider", "api")
    first_days = getattr(args, "first_days", None)
    if first_days is not None and (provider != "api" or not 1 <= first_days <= 365):
        raise SystemExit("--first-days requires the Analytics API and a value from 1 to 365")
    archived_ids = {video["id"] for video in videos}
    receipts = {}
    if provider == "api" and not (args.video and videos):
        for folder, receipt in upload_receipts(root):
            vid = receipt["youtubeId"]
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) and vid not in archived_ids and (
                    not args.video or args.video == vid):
                if vid in receipts:
                    raise SystemExit(f"multiple drafts claim YouTube ID {vid}")
                receipts[vid] = folder
    if not videos and not receipts:
        log(f"no archive metadata or matching YouTube upload receipt under {root}")
        return 1
    out = Path(args.out).expanduser() if args.out else channel_path(root, "analytics")
    if not args.out and first_days:
        out = out / f"first-{first_days}-days"
    if not args.out and args.video and (first_days or receipts):
        out = out / "videos" / args.video
    if provider == "api":
        channel_id = settings["channel_id"] or yt_channel_id(settings, log)
        client = ApiClient(settings, log, reauthorize=getattr(args, "reauthorize", False))
        try:
            videos.extend(client.published_receipts(channel_id, receipts, log))
            if not videos:
                log("no matching upload receipt confirmed public on this YouTube channel")
                return 1
            if first_days:
                for video in videos:
                    if video.get("published_at"):
                        video["upload_date"] = pacific_date(video["published_at"]).isoformat()
                    if video["upload_date"] == "2000-01-01":
                        raise SystemExit(f"{video['id']}: publication date is needed for --first-days")
            videos.sort(key=lambda v: v["published_at"] or v["upload_date"], reverse=True)
            if not args.video:
                videos = videos[:args.last]
            log(f"analytics {slug}: {len(videos)} videos via {provider}")
            data = client.collect(channel_id, videos, log, first_days=first_days)
        except ApiDisabled as exc:
            log(str(exc))
            return 1
        except ZoneInfoNotFoundError:
            log("Pacific calendar reporting requires IANA timezone data. Install the Python tzdata package and retry.")
            return 1
    else:
        log(f"analytics {slug}: {len(videos)} videos via {provider}")
        data = studio_collect(cfg, settings, videos, log)
    build_report(root, settings, videos, data, out, log)
    return 0


def yt_channel_id(settings: dict, log: Log) -> str:
    import ytdlp

    return ytdlp.resolve_channel_id(settings, log)
