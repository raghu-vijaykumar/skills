import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analytics


class AnalyticsReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.log = Mock()
        self.vid = "testpublic1"
        self.draft = self.root / "drafts" / "sample"
        self.draft.mkdir(parents=True)
        (self.draft / "draft.json").write_text(json.dumps({"youtubeId": self.vid}), encoding="utf-8")
        (self.draft / "creative.json").write_text(json.dumps({"format": "shorts"}), encoding="utf-8")

    def item(self, vid, channel="owner", privacy="public"):
        return {
            "id": vid,
            "snippet": {"channelId": channel, "publishedAt": "2026-10-02T02:00:00Z", "title": "A Short"},
            "status": {"privacyStatus": privacy},
            "contentDetails": {"duration": "PT1M2S"},
        }

    def test_receipts_require_public_status_and_matching_channel(self):
        client = object.__new__(analytics.ApiClient)
        ids = [self.vid, "testprivate", "testforeign"]
        with patch.object(client, "_get", return_value={"items": [
                self.item(self.vid), self.item(ids[1], privacy="private"), self.item(ids[2], channel="other"),
        ]}) as lookup:
            rows = client.published_receipts("owner", dict.fromkeys(ids, self.draft), self.log)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["upload_date"], "2026-10-01")
        self.assertEqual(rows[0]["kind"], "shorts")
        self.assertEqual(rows[0]["duration"], 62)
        self.assertEqual(lookup.call_args.args[0], analytics.VIDEOS)

    def test_targeted_analytics_reads_verified_receipt_and_saves_age_window_separately(self):
        client = object.__new__(analytics.ApiClient)
        out = self.root / "report-output"
        args = SimpleNamespace(channel="sample", provider="api", video=self.vid, last=5, out=str(out),
                               first_days=7)
        settings = {"name": "Sample", "channel_id": "owner", "analytics": {}}
        with patch.object(analytics, "select_channels", return_value=[("sample", {})]), \
                patch.object(analytics, "channel_settings", return_value=settings), \
                patch.object(analytics, "channel_root", return_value=self.root), \
                patch.object(analytics, "ApiClient", return_value=client), \
                patch.object(client, "_get", return_value={"items": [self.item(self.vid)]}), \
                patch.object(client, "report", return_value={}) as report:
            self.assertEqual(analytics.run({}, args, self.log), 0)
        for call in report.call_args_list:
            self.assertEqual(call.kwargs["startDate"], "2026-10-01")
            self.assertEqual(call.kwargs["endDate"], "2026-10-07")
        result = json.loads((out / self.vid / "metrics.json").read_text(encoding="utf-8"))
        self.assertEqual(result["video"]["metadata_source"], "verified_public_upload_receipt")
        self.assertEqual(result["window"]["first_days"], 7)
        self.assertEqual(result["metrics"], {})
        self.assertIn("shorts unavailable", (out / "report.md").read_text(encoding="utf-8"))
