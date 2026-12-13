#!/usr/bin/env python3
"""Local Qwen3-TTS Base voice cloning for supported languages."""

from __future__ import annotations

import json
from pathlib import Path


REQUIRED_MODEL_FILES = (
    "config.json",
    "model.safetensors",
    "speech_tokenizer/config.json",
    "speech_tokenizer/model.safetensors",
)

# Qwen3-TTS Base documents these ten languages; do not guess for others.
LANGUAGES = {
    "zh": "Chinese",
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean",
    "de": "German",
    "fr": "French",
    "ru": "Russian",
    "pt": "Portuguese",
    "es": "Spanish",
    "it": "Italian",
}


def language_name(profile_language: str) -> str:
    """Resolve a declared profile language without silent translation."""
    code = str(profile_language).strip().lower().split("-", 1)[0]
    if code not in LANGUAGES or "-" in str(profile_language):
        raise SystemExit(
            "Qwen3-TTS does not support profile language " + repr(profile_language)
        )
    return LANGUAGES[code]


def validate_model_dir(model_dir: Path) -> Path:
    """Reject incomplete local weights before importing the optional runtime."""
    root = Path(model_dir).expanduser().resolve()
    missing = [name for name in REQUIRED_MODEL_FILES if not (root / name).is_file()]
    if missing:
        raise SystemExit("Qwen3-TTS model directory is incomplete: " + ", ".join(missing))
    try:
        config = json.loads((root / "config.json").read_text(encoding="utf-8"))
    except (ValueError, OSError) as error:
        raise SystemExit("Qwen3-TTS model config is invalid") from error
    if (config.get("model_type") != "qwen3_tts"
            or config.get("tts_model_type") != "base"
            or config.get("tts_model_size") != "0b6"):
        raise SystemExit("Qwen3-TTS requires the 0.6B Base checkpoint")
    return root


def load_backend(model_dir: Path, device: str):
    """Load the approved 0.6B Base route at FP32 with SDPA."""
    root = validate_model_dir(model_dir)
    try:
        import torch
        from qwen_tts import Qwen3TTSModel
    except ImportError as error:
        raise SystemExit(
            "Qwen3-TTS requires qwen-tts in an isolated environment"
        ) from error
    if device not in {"cpu", "cuda"}:
        raise SystemExit("Qwen3-TTS --device must be cpu or cuda")
    if device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("Qwen3-TTS CUDA requested but unavailable")
    return Qwen3TTSModel.from_pretrained(
        str(root), device_map="cuda:0" if device == "cuda" else "cpu",
        dtype=torch.float32, attn_implementation="sdpa",
    )


def synthesize(model, reference: Path, reference_text: str, text: str,
               language: str, seed: int):
    """Generate one natural-speed mono take with the exact reference transcript."""
    import numpy as np
    import torch

    if not reference_text.strip():
        raise ValueError("Qwen3-TTS requires the exact reference transcript")
    torch.manual_seed(seed)
    wavs, sample_rate = model.generate_voice_clone(
        text=text, language=language, ref_audio=str(reference),
        ref_text=reference_text, x_vector_only_mode=False,
    )
    if len(wavs) != 1:
        raise ValueError("Qwen3-TTS returned an unexpected batch size")
    audio = np.asarray(wavs[0], dtype=np.float32)
    if audio.ndim == 2 and audio.shape[0] == 1:
        audio = audio[0]
    if (audio.ndim != 1 or not audio.size or not np.isfinite(audio).all()
            or np.max(np.abs(audio)) > 1.1 or int(sample_rate) <= 0):
        raise ValueError("Qwen3-TTS returned invalid mono audio")
    return audio, int(sample_rate)
