"""Qwen routing and output contracts without loading model weights."""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import qwen_backend


class QwenBackendTests(unittest.TestCase):
    def test_model_checkpoint_must_be_complete(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaisesRegex(SystemExit, "model directory is incomplete"):
                qwen_backend.validate_model_dir(root)
            for name in qwen_backend.REQUIRED_MODEL_FILES:
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"fixture")
            (root / "config.json").write_text(
                '{"model_type":"qwen3_tts","tts_model_type":"base",'
                '"tts_model_size":"0b6"}', encoding="utf-8",
            )
            self.assertEqual(qwen_backend.validate_model_dir(root), root)
            (root / "config.json").write_text(
                '{"model_type":"qwen3_tts","tts_model_type":"custom",'
                '"tts_model_size":"0b6"}', encoding="utf-8",
            )
            with self.assertRaisesRegex(SystemExit, "0.6B Base checkpoint"):
                qwen_backend.validate_model_dir(root)

    def test_language_gate_rejects_unsupported_kannada_and_mixed_profile(self):
        self.assertEqual(qwen_backend.language_name("en"), "English")
        self.assertEqual(qwen_backend.language_name("fr"), "French")
        for language in ("kn", "kn-en", "en-kn"):
            with self.subTest(language=language), self.assertRaisesRegex(
                SystemExit, "does not support profile language"
            ):
                qwen_backend.language_name(language)

    def test_synthesis_passes_reference_transcript_and_rejects_bad_audio(self):
        import numpy as np

        calls = []

        class Model:
            def generate_voice_clone(self, **kwargs):
                calls.append(kwargs)
                return [np.array([0.1, -0.2], dtype=np.float32)], 24000

        with patch.dict(sys.modules, {"torch": SimpleNamespace(manual_seed=lambda seed: calls.append(seed))}):
            audio, rate = qwen_backend.synthesize(
                Model(), Path("reference.wav"), "Exact spoken words.",
                "Hello there.", "English", 42,
            )
        self.assertEqual(rate, 24000)
        self.assertEqual(audio.tolist(), [float(np.float32(0.1)), float(np.float32(-0.2))])
        self.assertEqual(calls[0], 42)
        self.assertEqual(calls[1]["ref_text"], "Exact spoken words.")
        self.assertFalse(calls[1]["x_vector_only_mode"])
        with self.assertRaisesRegex(ValueError, "exact reference transcript"):
            qwen_backend.synthesize(Model(), Path("reference.wav"), "", "Hello", "English", 42)

        class BadModel:
            def generate_voice_clone(self, **kwargs):
                return [np.zeros((2, 4), dtype=np.float32)], 24000

        with patch.dict(sys.modules, {"torch": SimpleNamespace(manual_seed=lambda seed: None)}):
            with self.assertRaisesRegex(ValueError, "invalid mono audio"):
                qwen_backend.synthesize(
                    BadModel(), Path("reference.wav"), "Exact words.",
                    "Hello", "English", 42,
                )


if __name__ == "__main__":
    unittest.main()
