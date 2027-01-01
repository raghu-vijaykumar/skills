import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import music


def make_track(folder, file, title, artist, category, license_name,
               duration=120, mood="", attribution="", required=False):
    path = folder / "local" / Path(file)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"audio:{title}".encode())
    return {
        "file": file,
        "title": title,
        "artist": artist,
        "category": category,
        "mood": mood,
        "duration_seconds": duration,
        "license": license_name,
        "attribution_required": required,
        "attribution_text": attribution,
        "sha256": "0" * 64,
    }


class MusicSelectionTest(unittest.TestCase):
    def make_catalog(self, root):
        tracks = [
            make_track(root, "cinematic/morning.mp3", "Morning Run",
                       "Test Artist", "cinematic", "youtube-audio-library",
                       duration=90, mood="Inspirational"),
            make_track(root, "cinematic/night.mp3", "Night Drive",
                       "Other Artist", "cinematic", "pixabay",
                       duration=240, mood="Dark"),
            make_track(root, "dance-electronic/pulse.mp3", "Pulse",
                       "Beat Maker", "dance-electronic", "youtube-audio-library-cc-by",
                       duration=180, mood="Energetic",
                       attribution="Music: Pulse by Beat Maker", required=True),
            make_track(root, "rnb-soul/velvet.mp3", "Velvet",
                       "Soul Artist", "rnb-soul", "pixabay",
                       duration=150, mood="Romantic"),
        ]
        (root / "library.json").write_text(json.dumps({"tracks": tracks}), encoding="utf-8")
        return tracks

    def test_filters_accept_genre_labels_and_duration(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            self.make_catalog(root)
            _, tracks = music.load_catalog(root)
            selected = music.filter_tracks(tracks, category="Dance & Electronic")
            self.assertEqual([track["title"] for track in selected], ["Pulse"])
            selected = music.filter_tracks(tracks, category="R&B & Soul")
            self.assertEqual([track["title"] for track in selected], ["Velvet"])
            selected = music.filter_tracks(tracks, mood="inspir", max_duration=120)
            self.assertEqual([track["title"] for track in selected], ["Morning Run"])
            selected = music.filter_tracks(tracks, query="other artist")
            self.assertEqual([track["title"] for track in selected], ["Night Drive"])

    def test_missing_audio_is_hidden_unless_requested(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            self.make_catalog(root)
            (root / "local" / "cinematic" / "night.mp3").unlink()
            _, tracks = music.load_catalog(root)
            visible = music.filter_tracks(tracks)
            self.assertNotIn("Night Drive", [track["title"] for track in visible])
            all_tracks = music.filter_tracks(tracks, available_only=False)
            self.assertIn("Night Drive", [track["title"] for track in all_tracks])

    def test_candidate_is_discoverable_but_cannot_be_selected_or_mixed(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            draft = root / "draft"
            draft.mkdir()
            candidate = {
                "status": "candidate", "file": None,
                "title": "Crimson Fly", "artist": "Huma-Huma",
                "category": "pop", "mood": "bright, upbeat",
                "duration_seconds": None, "license": None,
                "attribution_required": None, "sha256": None,
                "preview_url": "https://www.youtube.com/watch?v=Sn6z_5NcPnA",
            }
            (root / "library.json").write_text(
                json.dumps({"tracks": [candidate]}), encoding="utf-8")
            _, tracks = music.load_catalog(root)
            selected = music.filter_tracks(tracks, category="Pop", mood="bright")
            self.assertEqual([track["title"] for track in selected], ["Crimson Fly"])
            self.assertFalse(selected[0]["available"])
            self.assertEqual(selected[0]["absolute_path"], "")
            self.assertIsNone(selected[0]["duration_seconds"])
            self.assertEqual(music.filter_tracks(tracks, min_duration=60), [])
            review = music.write_review(draft, selected, root, draft / "music-review.html")
            page = review.read_text(encoding="utf-8")
            self.assertIn("Reference preview", page)
            self.assertIn("License pending Studio check", page)
            self.assertNotIn("<audio", page)
            with mock.patch.object(music, "draft_for", return_value=("out-of-office", draft)):
                with self.assertRaisesRegex(SystemExit, "download it in YouTube Studio"):
                    music.run(["select", "--catalog", str(root),
                               "--channel", "out-of-office", "--draft", "day5",
                               "--track", "Crimson Fly"])
            self.assertFalse((draft / "music-selection.json").exists())

    def test_resolve_track_handles_exact_and_ambiguous_titles(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            self.make_catalog(root)
            _, tracks = music.load_catalog(root)
            self.assertEqual(music.resolve_track(tracks, "Morning Run")["title"], "Morning Run")
            self.assertEqual(music.resolve_track(tracks, "cinematic/morning.mp3")["title"],
                             "Morning Run")
            with self.assertRaises(SystemExit):
                music.resolve_track(tracks, "i")

    def test_review_writes_audio_players_and_selection_records_credits(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            draft = root / "draft"
            draft.mkdir()
            self.make_catalog(root)
            _, tracks = music.load_catalog(root)
            selected = music.filter_tracks(tracks, category="cinematic")
            review = music.write_review(draft, selected, root,
                                        draft / "analysis" / "music-review.html")
            page = review.read_text(encoding="utf-8")
            self.assertIn("Morning Run", page)
            self.assertIn("file:///", page)
            self.assertIn("<audio", page)

            track = music.resolve_track(tracks, "Pulse")
            selection, credits = music.write_selection(draft, track, root,
                                                       "out-of-office", "trip")
            payload = json.loads(selection.read_text(encoding="utf-8"))
            self.assertEqual(payload["track"]["title"], "Pulse")
            self.assertEqual(payload["credits"], "Music: Pulse by Beat Maker")
            text = credits.read_text(encoding="utf-8")
            self.assertIn("Attribution: Music: Pulse by Beat Maker", text)
            self.assertIn("License: YouTube Audio Library (CC BY 4.0)", text)

    def test_mix_music_writes_a_new_master_with_ducking(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            video = root / "video.mp4"
            track = root / "music.wav"
            subprocess.run(["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                            "-f", "lavfi", "-i", "color=c=blue:s=320x180:r=30:d=2",
                            "-f", "lavfi", "-i",
                            "sine=frequency=440:sample_rate=48000:duration=2",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                            "-shortest", str(video)], check=True, capture_output=True)
            subprocess.run(["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                            "-f", "lavfi", "-i",
                            "sine=frequency=880:sample_rate=48000:duration=1",
                            "-c:a", "pcm_s16le", str(track)], check=True,
                           capture_output=True)
            output = root / "video-with-music.mp4"
            result = music.mix_music(video, track, output, volume=0.2,
                                     duck=True, fade=0.25)
            self.assertTrue(output.exists())
            duration, audio = music.probe_media(output)
            self.assertAlmostEqual(duration, 2.0, delta=0.2)
            self.assertTrue(audio)
            self.assertTrue(result["duck"])

            # A zero-gain music bed should leave the voice near its input
            # loudness; FFmpeg's default amix normalization used to drop 6 dB.
            quiet = root / "quiet.mp4"
            music.mix_music(video, track, quiet, volume=0, duck=False, fade=0)
            def mean_volume(media):
                check = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(media),
                                        "-vn", "-af", "volumedetect", "-f", "null", "-"],
                                       capture_output=True, text=True, check=True)
                return float(re.search(r"mean_volume:\s*(-?[\d.]+) dB", check.stderr).group(1))
            self.assertAlmostEqual(mean_volume(quiet), mean_volume(video), delta=0.8)


class StudioDownloadTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root / "fixture.mp3"
        self.file.write_bytes(b"fixture")
        self.args = ["attach", "--channel", "channel", "--draft", "day",
                     "--title", "Test", "--query", "quiet", "--file", str(self.file)]

    def attach(self, *args):
        with mock.patch.object(music, "draft_for", return_value=("channel", self.root)), \
             mock.patch.object(music, "probe_media", return_value=(2.0, True)), \
             mock.patch.object(music, "load_catalog", side_effect=AssertionError):
            return music.run(self.args + list(args))

    def test_direct_music_selection_and_changed_file(self):
        self.assertEqual(self.attach("--artist", "Test", "--credit", "Studio line"), 0)
        saved = json.loads((self.root / "music-selection.json").read_text())
        self.assertIsNone(saved["catalog"])
        self.assertEqual(saved["credits"], "Studio line")
        self.assertEqual(saved["track"]["absolute_path"], str(self.file.resolve()))
        with self.assertRaisesRegex(SystemExit, "Preserve"):
            self.attach("--artist", "Other", "--no-attribution")
        self.file.write_bytes(b"different")
        with mock.patch.object(music, "draft_for", return_value=("channel", self.root)):
            with self.assertRaisesRegex(SystemExit, "changed"):
                music.run(["mix", "--channel", "channel", "--draft", "day"])

    def test_effects_need_time_event_and_terms(self):
        with self.assertRaisesRegex(SystemExit, "credit"):
            self.attach("--kind", "sfx", "--credit", " ")
        for bad in ("nan", "-1"):
            with self.assertRaisesRegex(SystemExit, "event"):
                self.attach("--kind", "sfx", "--at", bad, "--event", "door", "--no-attribution")
        for at in ("3", "1", "3"):
            self.attach("--kind", "sfx", "--at", at, "--event", "door", "--no-attribution")
        cues = json.loads((self.root / "sfx-cues.json").read_text())
        self.assertEqual([row["at"] for row in cues], [1, 3])
        self.assertEqual(cues[0]["asset"]["source"], "YouTube Audio Library")
        self.assertFalse((self.root / "music-selection.json").exists())


if __name__ == "__main__":
    unittest.main()
