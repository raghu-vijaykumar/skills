#!/usr/bin/env python3
"""Consented voice enrollment and local narration synthesis by profile backend."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import narration  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "review" / "understand" / "scripts"))
import scene_review  # noqa: E402
import narrative_gate  # noqa: E402
import script_review  # noqa: E402


def require_story_review(workspace, script_path, script, args):
    # A plain segments file in a planned batch is still production narration.
    explicit = getattr(args, "script_review_report", None)
    planned = any((folder / ".content-studio/preflight/plan.json").is_file()
                  for folder in (Path(workspace), script_path.parent))
    if getattr(args, "dry_run", False) or not (
            explicit or planned or script.get("source_sha256") or script.get("narration_perspective")
            or str(script.get("kind", "")).lower() in ("vlog", "short", "shorts", "reel")):
        return
    report = Path(explicit).expanduser() if explicit else script_path.with_suffix(".review.json")
    try:
        script_review.verify_for_voice(script_path, report)
    except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
        _fail(f"Run script_review.py check for this script and supply --script-review-report {report}: {exc}")


def checked_segments(script):
    """Check the full vlog before --only filtering, reuse or assembly."""
    segments = narration.validate_script(script)
    if script.get("narration_perspective") or script.get("source_sha256") or script.get("kind") == "vlog":
        findings = narrative_gate.viewpoint_findings(script)
        if findings:
            _fail("Review first-person vlog cues before recording: " +
                  ", ".join(str(row["cue"]) for row in findings))
    return segments

SAMPLE_RATE = 24000


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def probe(path):
    p = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=sample_rate,channels:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if p.returncode or not p.stdout.strip():
        raise ValueError("Cannot decode audio: " + str(path))
    data = json.loads(p.stdout)
    if not data.get("streams"):
        raise ValueError("No audio stream: " + str(path))
    return float(data.get("format", {}).get("duration", 0))


def media_duration(path):
    p = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if p.returncode or not p.stdout.strip():
        raise SystemExit("Cannot read media duration: " + str(path))
    return float(p.stdout.strip())


BUNDLED_PROFILES = Path(__file__).resolve().parents[1] / "profiles"


def local_profile_dir(workspace, profile):
    return (
        Path(workspace).expanduser().resolve()
        / ".content-studio"
        / "voice"
        / "profiles"
        / profile
    )


def profile_dir(workspace, profile):
    """Prefer a workspace profile, then fall back to a bundled profile."""
    local = local_profile_dir(workspace, profile)
    if local.exists():
        return local
    bundled = BUNDLED_PROFILES / profile
    if bundled.exists():
        return bundled
    return local


def require_consent(profile_root):
    manifest = profile_root / "profile.json"
    if not manifest.is_file():
        raise SystemExit("No enrolled voice profile: " + str(manifest))
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not data.get("consent", {}).get("affirmed"):
        raise SystemExit("Profile has no affirmed consent; refusing to clone")
    missing = [
        sample["file"]
        for sample in data.get("samples", [])
        if not (profile_root / sample["file"]).is_file()
    ]
    if missing:
        raise SystemExit("Profile samples are missing: " + ", ".join(missing))
    return data


def profile_backend(profile_data):
    """Use Qwen for supported new profiles while honoring pinned legacy ones."""
    declared = profile_data.get("backend", {}).get("name")
    if not declared:
        declared = default_backend_for_language(profile_data.get("language"))["name"]
    backend = declared.lower()
    if backend not in {"indicf5", "chatterboxturbo", "qwen3tts"}:
        raise SystemExit("Unsupported voice backend: " + backend)
    return backend


def default_backend_for_language(language):
    """Choose the new-profile route; Kannada has an explicit fallback."""
    import qwen_backend

    language = str(language or "").lower()
    if language in qwen_backend.LANGUAGES:
        return {
            "name": "Qwen3TTS",
            "model_id": "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
            "configured": False,
            "defaults": {"seed_base": 20261201},
        }
    if language in {"kn", "kn-en"}:
        return {
            "name": "IndicF5",
            "configured": False,
            "defaults": {"nfe_step": 32, "cfg_strength": 2.0, "speed": 1.0},
        }
    raise SystemExit("No supported voice-cloning backend for language: " + language)


def select_named_reference(profile_root, profile_data, variant):
    """Bind a named, hash-checked profile clip before loading a clone model."""
    references = profile_data.get("references") or {}
    if not isinstance(references, dict) or not references:
        _fail("Profile has no named reference variants")
    if not variant:
        if len(references) != 1:
            _fail("Choose --reference-variant from: " + ", ".join(sorted(references)))
        variant = next(iter(references))
    if variant not in references:
        _fail("Unknown reference variant: " + variant)
    entry = references[variant]
    filename = entry.get("file", "") if isinstance(entry, dict) else ""
    reference = (profile_root / filename).resolve()
    if not filename or not reference.is_relative_to(profile_root.resolve()):
        _fail("Reference variant must point inside its profile folder")
    if not reference.is_file():
        _fail("Reference audio not found: " + str(reference))
    expected = str(entry.get("sha256", "")).lower()
    if not expected or sha(reference) != expected:
        _fail("Reference audio hash does not match profile: " + variant)
    return reference, variant


def select_qwen_reference(profile_root, profile_data, args):
    """Pair a consented reference with its exact transcript for Qwen."""
    references = profile_data.get("references") or {}
    if references:
        if args.reference:
            _fail("Use --reference-variant for this profile's named clips")
        reference, variant = select_named_reference(
            profile_root, profile_data, args.reference_variant
        )
        entry = references[variant]
        saved_text = str(entry.get("text", "")).strip()
        supplied_text = args.reference_text.strip()
        if saved_text and supplied_text and supplied_text != saved_text:
            _fail("--reference-text differs from this profile's reviewed transcript")
        reference_text = saved_text or supplied_text
    else:
        if args.reference_variant:
            _fail("This profile has no named reference variants")
        if not args.reference:
            _fail("Qwen3-TTS requires --reference and --reference-text")
        reference = Path(args.reference).expanduser().resolve()
        if not reference.is_file():
            _fail("Reference audio not found: " + str(reference))
        variant = "supplied"
        reference_text = args.reference_text.strip()
    if not reference_text:
        _fail("Qwen3-TTS requires the exact --reference-text for this clip")
    return reference, variant, reference_text


def non_latin_script_ids(segments):
    """Reject scripts the English-only checkpoint was not trained to speak."""
    return [
        segment["id"]
        for segment in segments
        if any(
            char.isalpha() and "LATIN" not in unicodedata.name(char, "")
            for char in segment["text"]
        )
    ]


def _fail(message):
    raise SystemExit(message)


def cmd_synthesize(workspace, args):
    voice_root = Path(workspace).expanduser().resolve() / ".content-studio" / "voice"
    profile_root = profile_dir(workspace, args.profile)
    profile_data = require_consent(profile_root)
    backend = profile_backend(profile_data)
    backend_settings = profile_data.get("backend", {})
    if backend == "qwen3tts" and getattr(args, "allow_deprecated_chatterbox", False):
        # Bundled profiles retain the old model identity for reproducible
        # historical renders, but never select it without an explicit flag.
        backend_settings = profile_data.get("legacy_backends", {}).get("chatterboxturbo")
        if not backend_settings:
            _fail("This profile has no legacy Chatterbox Turbo configuration")
        backend = "chatterboxturbo"
    if backend == "chatterboxturbo":
        if not getattr(args, "allow_deprecated_chatterbox", False):
            _fail("Chatterbox Turbo is deprecated; select a Qwen3-TTS profile "
                  "or pass --allow-deprecated-chatterbox for an old project")
        print("Warning: using deprecated Chatterbox Turbo for legacy reproduction", file=sys.stderr)

    script_path = Path(args.script).expanduser().resolve()
    if not script_path.is_file():
        _fail("Narration script not found: " + str(script_path))
    script = narration.load_json(script_path)
    segments = checked_segments(script)
    require_story_review(workspace, script_path, script, args)
    if args.only:
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        unknown = wanted - {segment["id"] for segment in segments}
        if unknown:
            _fail("Unknown segment ids: " + ", ".join(sorted(unknown)))
        segments = [segment for segment in segments if segment["id"] in wanted]

    # IndicF5 can skip Latin tokens inside Kannada cues. Require a deliberate
    # pronunciation sample before an editor opts into this risky script form.
    if backend == "indicf5" and profile_data.get("language", "").lower().startswith("kn") and not args.allow_mixed_script:
        risky = narration.mixed_kannada_latin_ids(segments)
        if risky:
            _fail(
                f"IndicF5 Kannada TTS text mixes Kannada and Latin in {len(risky)} "
                f"cue(s): {', '.join(risky[:8])}. Write English words phonetically "
                "in Kannada for the synthesis script; keep the approved source "
                "text separately. --allow-mixed-script is only for a bounded, "
                "round-trip-reviewed pronunciation sample."
            )

    if backend == "indicf5":
        if args.reference_variant:
            _fail("--reference-variant is only for Chatterbox Turbo profiles")
        if not args.reference:
            _fail("IndicF5 requires --reference")
        reference = Path(args.reference).expanduser().resolve()
        if not reference.is_file():
            _fail("Reference audio not found: " + str(reference))
        if not args.reference_text.strip():
            _fail("--reference-text must match the reference clip exactly")
        params = {
            "backend": "indicf5",
            "nfe_step": args.nfe_step,
            "cfg_strength": args.cfg_strength,
            "speed": args.speed,
            "seed_base": 20261107,
            "reference_sha256": narration.sha256_file(reference),
        }
    elif backend == "chatterboxturbo":
        if profile_data.get("language") != "en":
            _fail("Chatterbox Turbo profile must declare language en")
        if args.reference:
            _fail("Use --reference-variant for the profile's consented English clips")
        if args.reference_text.strip():
            _fail("Chatterbox Turbo does not use --reference-text")
        indic_options_changed = (
            (args.nfe_step, args.cfg_strength, args.speed) != (32, 2.0, 1.0)
            or getattr(args, "allow_partial_weights", False)
            or args.allow_mixed_script
        )
        if indic_options_changed:
            _fail("IndicF5 synthesis options are unsupported for Chatterbox Turbo")
        non_latin = non_latin_script_ids(segments)
        if non_latin:
            _fail("English voice script contains non-Latin text: " + ", ".join(non_latin))
        reference, variant = select_named_reference(
            profile_root, profile_data, args.reference_variant
        )
        model = backend_settings
        params = {
            "backend": "chatterbox-turbo",
            "model_id": model.get("model_id"),
            "model_revision": model.get("revision"),
            "seed_base": model.get("defaults", {}).get("seed_base", 20261119),
            "reference_variant": variant,
            "reference_sha256": narration.sha256_file(reference),
        }
    else:
        import qwen_backend

        # The Base checkpoint has a finite language list; unsupported scripts
        # stop before any model load or generated file is written.
        language = qwen_backend.language_name(profile_data.get("language", ""))
        if args.allow_mixed_script or getattr(args, "allow_partial_weights", False):
            _fail("IndicF5 synthesis overrides are unsupported for Qwen3-TTS")
        if (args.nfe_step, args.cfg_strength, args.speed) != (32, 2.0, 1.0):
            _fail("Qwen3-TTS uses natural speed; IndicF5 controls are unsupported")
        if language == "English":
            non_latin = non_latin_script_ids(segments)
            if non_latin:
                _fail("English voice script contains non-Latin text: " + ", ".join(non_latin))
        reference, variant, reference_text = select_qwen_reference(
            profile_root, profile_data, args
        )
        model_root = qwen_backend.validate_model_dir(Path(args.model_dir))
        weights_sha256 = sha(model_root / "model.safetensors")
        tokenizer_sha256 = sha(model_root / "speech_tokenizer" / "model.safetensors")
        model = backend_settings
        expected = model.get("model_weights_sha256")
        if expected and expected != weights_sha256:
            _fail("Qwen3-TTS model weights changed from this profile's approved checkpoint")
        expected_tokenizer = model.get("speech_tokenizer_weights_sha256")
        if expected_tokenizer and expected_tokenizer != tokenizer_sha256:
            _fail("Qwen3-TTS speech tokenizer changed from this profile's approved checkpoint")
        model_id = model.get("model_id", "Qwen/Qwen3-TTS-12Hz-0.6B-Base")
        if model_id != "Qwen/Qwen3-TTS-12Hz-0.6B-Base":
            _fail("Qwen3-TTS requires the 0.6B Base model ID")
        params = {
            "backend": "qwen3-tts",
            "model_id": model_id,
            "model_weights_sha256": weights_sha256,
            "speech_tokenizer_weights_sha256": tokenizer_sha256,
            "dtype": "float32",
            "attention": "sdpa",
            "device": args.device,
            "seed_base": model.get("defaults", {}).get("seed_base", 20261201),
            "language": language,
            "reference_variant": variant,
            "reference_sha256": narration.sha256_file(reference),
            "reference_text_sha256": narration.sha256_text(reference_text),
        }
    narration_root = voice_root / "narration"
    segments_dir = narration_root / "segments"
    manifest_path = narration_root / "manifest.json"
    manifest = (
        narration.load_json(manifest_path)
        if manifest_path.is_file()
        else {"schema_version": 1, "segments": {}}
    )
    manifest.setdefault("segments", {})
    manifest["params"] = params

    if args.dry_run:
        plan = []
        for segment in segments:
            audio_path = segments_dir / f"{segment['id']}.wav"
            plan.append(
                {
                    "id": segment["id"],
                    "reuse": narration.is_reusable(
                        manifest["segments"].get(segment["id"]),
                        segment["text"],
                        params,
                        audio_path,
                    ),
                    "audio": str(audio_path),
                }
            )
        print(json.dumps({"params": params, "segments": plan}, indent=2))
        return

    if backend == "indicf5":
        import indicf5_backend

        indicf5_backend.keep_system_awake()
        print("Loading IndicF5...", flush=True)
        model, vocoder = indicf5_backend.load_backend(
            Path(args.model_dir),
            device=args.device,
            allow_partial_weights=args.allow_partial_weights,
        )
        reference_audio, reference_text = indicf5_backend.prepare_reference(
            reference, args.reference_text
        )
    elif backend == "chatterboxturbo":
        import chatterbox_backend

        print("Loading Chatterbox Turbo...", flush=True)
        model = chatterbox_backend.load_backend(Path(args.model_dir), args.device)
    else:
        import qwen_backend

        print("Loading Qwen3-TTS Base...", flush=True)
        model = qwen_backend.load_backend(Path(args.model_dir), args.device)
    segments_dir.mkdir(parents=True, exist_ok=True)

    failures = []
    for index, segment in enumerate(segments, start=1):
        segment_id = segment["id"]
        audio_path = segments_dir / f"{segment_id}.wav"
        if (
            narration.is_reusable(
                manifest["segments"].get(segment_id),
                segment["text"],
                params,
                audio_path,
            )
            and not args.force
        ):
            # A regrouped script can reuse speech, but never stale placement metadata.
            manifest["segments"][segment_id].update(
                paragraph=segment["paragraph"], slot=[segment["start"], segment["end"]])
            print(
                f"[{index}/{len(segments)}] {segment_id} reuse "
                f"{manifest['segments'][segment_id]['seconds']}s",
                flush=True,
            )
            continue
        started = time.time()
        print(
            f"[{index}/{len(segments)}] {segment_id} chars={len(segment['text'])}",
            flush=True,
        )
        try:
            import numpy as np
            import soundfile as sf
            import torch

            if backend == "indicf5":
                audio, sample_rate = indicf5_backend.synthesize(
                    model,
                    vocoder,
                    reference_audio,
                    reference_text,
                    segment["text"],
                    nfe_step=args.nfe_step,
                    cfg_strength=args.cfg_strength,
                    speed=args.speed,
                    device=args.device,
                    seed=params["seed_base"] + index,
                )
            elif backend == "chatterboxturbo":
                audio, sample_rate = chatterbox_backend.synthesize(
                    model, reference, segment["text"], params["seed_base"] + index
                )
            else:
                audio, sample_rate = qwen_backend.synthesize(
                    model, reference, reference_text, segment["text"], language,
                    params["seed_base"] + index,
                )
            peak = float(np.max(np.abs(audio))) if audio.size else 0.0
            if peak > 0.99:
                audio = audio / peak * 0.99
            sf.write(str(audio_path), audio, sample_rate, subtype="PCM_16")
            manifest["segments"][segment_id] = {
                "paragraph": segment["paragraph"],
                "text_hash": narration.sha256_text(segment["text"]),
                "params": params,
                "seconds": round(len(audio) / sample_rate, 3),
                "sample_rate": sample_rate,
                "slot": [segment["start"], segment["end"]],
                "render_seconds": round(time.time() - started, 1),
                "rendered_at": datetime.datetime.now(
                    datetime.timezone.utc
                ).isoformat(),
            }
            narration.write_json(manifest_path, manifest)
            print(
                f"[{index}/{len(segments)}] {segment_id} done "
                f"{manifest['segments'][segment_id]['seconds']}s",
                flush=True,
            )
        except Exception as error:  # keep going so one bad section is not fatal
            failures.append({"id": segment_id, "error": repr(error)})
            print(f"[{index}/{len(segments)}] {segment_id} FAILED {error!r}", flush=True)
            narration.write_json(manifest_path, manifest)
        finally:
            try:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass

    narration.write_json(manifest_path, manifest)
    print(json.dumps({"failures": failures}, ensure_ascii=False), flush=True)
    if failures:
        raise SystemExit(1)


def _run(command):
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(
            "Command failed: " + " ".join(command) + "\n" + result.stderr[-3000:]
        )


def assembly_target(video_arg, duration_arg, preview):
    """Resolve a voice-only timeline without requiring a picture render."""
    if video_arg:
        video = Path(video_arg).expanduser().resolve()
        if not video.is_file():
            _fail("Video not found: " + str(video))
        return video, media_duration(video)
    if preview:
        _fail("--preview requires --video")
    if duration_arg is None or not math.isfinite(duration_arg) or duration_arg <= 0:
        _fail("--duration must be a positive finite number of seconds")
    return None, duration_arg


def cmd_assemble(workspace, args):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        _fail("FFmpeg and FFprobe are required")

    voice_root = Path(workspace).expanduser().resolve() / ".content-studio" / "voice"
    narration_root = voice_root / "narration"
    segments_dir = narration_root / "segments"
    manifest_path = narration_root / "manifest.json"
    if not manifest_path.is_file():
        _fail("No narration manifest; run synthesize first")
    manifest = narration.load_json(manifest_path)

    script_path = Path(args.script).expanduser().resolve()
    if not script_path.is_file():
        _fail("Narration script not found: " + str(script_path))
    script = narration.load_json(script_path)
    segments = checked_segments(script)

    missing = [
        segment["id"]
        for segment in segments
        if segment["id"] not in manifest["segments"]
        or not (segments_dir / f"{segment['id']}.wav").is_file()
    ]
    if missing:
        _fail("Missing rendered segments: " + ", ".join(missing))
    stale = [segment["id"] for segment in segments
             if manifest["segments"][segment["id"]].get("text_hash") != narration.sha256_text(segment["text"])]
    if stale:
        _fail("Audio was generated for older text; resynthesize: " + ", ".join(stale))
    # A partial rerender with a different voice reference must not silently mix
    # incompatible takes in the final assembled narration.
    active_params = manifest.get("params")
    if active_params:
        mixed = [
            segment["id"]
            for segment in segments
            if manifest["segments"][segment["id"]].get("params") != active_params
        ]
        if mixed:
            _fail("Audio was generated with different voice settings; resynthesize: " + ", ".join(mixed))

    video, video_seconds = assembly_target(args.video, args.duration, args.preview)
    review_path = Path(args.scene_review).expanduser().resolve()
    review = narration.load_json(review_path)
    review_errors = scene_review.validate(
        review, script, scene_review.sha256(script_path),
        scene_review.sha256(video) if video else None, review_path.parent,
    )
    if review_errors:
        _fail("Scene review failed: " + "; ".join(review_errors))
    durations = {
        # Probe the real WAV; a stale manifest must not hide a cue overrun.
        segment["id"]: probe(segments_dir / f"{segment['id']}.wav")
        for segment in segments
    }
    cadence = narration.audit_cadence
    # Preserve the precise overrun diagnostic before measuring voice edges.
    for row in segments:
        if row["start"] + durations[row["id"]] > row["end"] + .05:
            raise ValueError(f"{row['id']}: 1.0x audio ends after visual end; shorten the script and resynthesize")
    edges = {key: cadence.audible_regions(cadence.decode(segments_dir / f"{key}.wav"))
             for key in durations} if len(segments) > 1 else None
    placed = narration.fit_timeline(
        segments,
        durations,
        video_seconds,
        max_tempo=1.0,
        gap=args.gap,
        fit_slot=False,
        min_tempo=1.0,
        strict_scene_slots=True, edges=edges,
    )
    summary = narration.timeline_summary(placed, video_seconds)
    if video is not None:
        # The planned 0.4 s voice-only tail is silence, not narration. Bound a
        # picture-backed WAV to its video so the native timeline never discards speech.
        summary["mix_seconds"] = narration.picture_mix_seconds(placed, video_seconds)
    # Measure every gap, but a complete action beat may intentionally remain
    # unvoiced. Enforce a maximum only when the current brief supplies one.
    if (args.max_narration_gap is not None and
            summary["max_narration_gap_seconds"] > args.max_narration_gap + 0.05):
        _fail(
            f"Actual narration gap {summary['max_narration_gap_seconds']:.3f}s exceeds "
            f"{args.max_narration_gap:.3f}s; revise cue text/timing at 1.0x"
        )

    mix_seconds = summary["mix_seconds"]
    inputs = [
        "-f",
        "lavfi",
        "-t",
        f"{mix_seconds:.3f}",
        "-i",
        "anullsrc=r=24000:cl=mono",
    ]
    filters = [f"[0:a]atrim=0:{mix_seconds:.3f},asetpts=PTS-STARTPTS[base]"]
    labels = ["[base]"]
    for index, item in enumerate(placed, start=1):
        source = segments_dir / f"{item['id']}.wav"
        inputs.extend(["-i", str(source)])
        chain = [f"[{index}:a]"]
        delay = int(round(item["start"] * 1000))
        if delay > 0:
            chain.append(f"adelay={delay},")
        chain.append(f"aresample={SAMPLE_RATE},aformat=channel_layouts=mono[a{index}]")
        filters.append("".join(chain))
        labels.append(f"[a{index}]")
    filters.append(
        "".join(labels)
        + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0,"
        + "alimiter=limit=0.95[out]"
    )
    mix_24k = narration_root / "narration-24k.wav"
    _run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[out]",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(mix_24k),
        ]
    )

    output = narration_root / "narration.wav"
    _run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(mix_24k),
            "-af",
            f"loudnorm=I={args.lufs}:TP=-1.5:LRA=11,aresample=48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(output),
        ]
    )

    # A reusable take or an old passing report cannot attest to a new placement.
    cue_manifest = {"master": str(output.resolve()), "cues": [
        {"id": row["id"], "paragraph": row["paragraph"], "start": row["start"],
         "visual_end": row["user_slot"][1],
         "raw_wav": str((segments_dir / (row["id"] + ".wav")).resolve())}
        for row in placed]}
    narration.write_json(narration_root / "cue-manifest.json", cue_manifest)
    audit = cadence.audit(cue_manifest, max_gap=args.max_narration_gap)
    audit["script_sha256"] = sha(script_path)
    narration.write_json(narration_root / "cadence-review.json", audit)
    if audit["status"] != "pass":
        _fail(f"Narration cadence failed: {audit['failures']}")
    report = {"schema_version": 1, **summary, "segments": placed}
    narration.write_json(narration_root / "timeline.json", report)
    print(json.dumps(summary, ensure_ascii=False), flush=True)

    if args.preview:
        extra = max(0.0, summary["mix_seconds"] - video_seconds)
        filters = [f"scale=-2:{args.preview_height}"]
        if extra > 0.05:
            filters.append(f"tpad=stop_mode=clone:stop_duration={extra:.3f}")
        preview = narration_root / "preview.mp4"
        _run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(video),
                "-i",
                str(output),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-vf",
                ",".join(filters),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "21",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-t",
                f"{summary['mix_seconds']:.3f}",
                "-movflags",
                "+faststart",
                str(preview),
            ]
        )
        print(json.dumps({"preview": str(preview)}), flush=True)


def main():
    ap = argparse.ArgumentParser(
        description="Bootstrap a consented local voice profile and synthesize narration"
    )
    ap.add_argument("--workspace", required=True)
    sub = ap.add_subparsers(dest="action", required=True)

    init = sub.add_parser("enroll")
    init.add_argument("--samples", nargs="+", required=True)
    init.add_argument("--profile", default="my-voice")
    init.add_argument("--language", default="en")
    init.add_argument(
        "--consent",
        action="store_true",
        help="I own this voice or have explicit permission to clone it",
    )
    init.add_argument("--consent-note", required=True)

    status = sub.add_parser("status")
    status.add_argument("--profile", default="my-voice")

    synth = sub.add_parser("synthesize")
    synth.add_argument("--profile", default="my-voice")
    synth.add_argument("--script", required=True)
    synth.add_argument("--model-dir", required=True)
    synth.add_argument("--reference")
    synth.add_argument("--reference-text", default="")
    synth.add_argument("--reference-variant", default="")
    synth.add_argument("--nfe-step", type=int, default=32)
    synth.add_argument("--cfg-strength", type=float, default=2.0)
    synth.add_argument("--speed", type=float, default=1.0)
    synth.add_argument("--device", default="cuda")
    synth.add_argument("--script-review-report", help="Bound script_review.py check output")
    synth.add_argument("--only", default="")
    synth.add_argument("--force", action="store_true")
    synth.add_argument("--allow-partial-weights", action="store_true")
    synth.add_argument("--dry-run", action="store_true")
    synth.add_argument("--allow-mixed-script", action="store_true",
                       help="Permit mixed Kannada/Latin TTS only for a reviewed sample")
    synth.add_argument("--allow-deprecated-chatterbox", action="store_true",
                       help="Reproduce an old Chatterbox project; not a new default")

    assemble = sub.add_parser("assemble")
    assemble.add_argument("--script", required=True)
    assemble.add_argument("--scene-review", required=True,
                          help="approved frame-backed cue review for this exact script and picture")
    target = assemble.add_mutually_exclusive_group(required=True)
    target.add_argument("--video")
    target.add_argument("--duration", type=float)
    assemble.add_argument("--gap", type=float, default=0.3)
    assemble.add_argument("--max-narration-gap", type=float, default=None,
                          help="Optional project-specific maximum between audible cues")
    assemble.add_argument("--lufs", type=float, default=-16.0)
    assemble.add_argument("--preview", action="store_true")
    assemble.add_argument("--preview-height", type=int, default=1080)

    args = ap.parse_args()
    root = local_profile_dir(args.workspace, getattr(args, "profile", "my-voice"))

    if args.action == "status":
        root = profile_dir(args.workspace, args.profile)
        manifest = root / "profile.json"
        if not manifest.exists():
            raise SystemExit("No enrolled voice profile")
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
        missing = [
            sample["file"]
            for sample in data["samples"]
            if not (root / sample["file"]).exists()
        ]
        print(
            json.dumps(
                {
                    "profile": args.profile,
                    "path": str(root),
                    "backend": {"qwen3tts": "Qwen3TTS", "indicf5": "IndicF5",
                                "chatterboxturbo": "ChatterboxTurbo"}[profile_backend(data)],
                    "backend_deprecated": profile_backend(data) == "chatterboxturbo",
                    "reference_variants": sorted(data.get("references", {})),
                    "samples": len(data["samples"]),
                    "duration_seconds": data["total_duration_seconds"],
                    "consent": data["consent"],
                    "missing_samples": missing,
                    "synthesis_ready": bool(
                        data.get("consent", {}).get("affirmed")
                    ),
                },
                indent=2,
            )
        )
        return

    if args.action == "synthesize":
        cmd_synthesize(args.workspace, args)
        return

    if args.action == "assemble":
        cmd_assemble(args.workspace, args)
        return

    if not args.consent:
        raise SystemExit("Explicit --consent is required")
    if not args.consent_note.strip():
        raise SystemExit("Consent note must not be empty")
    if (root / "profile.json").exists():
        raise SystemExit("Profile exists; use another name (no implicit overwrite)")
    samples = [Path(s).expanduser().resolve() for s in args.samples]
    if not all(s.is_file() for s in samples):
        raise SystemExit("One or more samples do not exist")
    durations = [probe(s) for s in samples]
    if any(d < 3 for d in durations):
        raise SystemExit("Each sample must contain at least 3 seconds of audio")
    if sum(durations) < 20:
        raise SystemExit("Provide at least 20 seconds of total speech samples")
    # Reject unsupported languages before creating a partially enrolled profile.
    default_backend = default_backend_for_language(args.language)
    root.mkdir(parents=True, exist_ok=True)
    records = []
    try:
        for i, (src, duration) in enumerate(zip(samples, durations)):
            dest = root / f"sample-{i:03d}.wav"
            subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-nostdin",
                    "-n",
                    "-i",
                    str(src),
                    "-vn",
                    "-ac",
                    "1",
                    "-ar",
                    str(SAMPLE_RATE),
                    "-c:a",
                    "pcm_s16le",
                    str(dest),
                ],
                check=True,
            )
            records.append(
                {
                    "file": dest.name,
                    "sha256": sha(dest),
                    "duration_seconds": round(duration, 2),
                    "source_name": src.name,
                }
            )
        data = {
            "schema_version": 1,
            "name": args.profile,
            "language": args.language,
            "samples": records,
            "total_duration_seconds": round(sum(durations), 2),
            "consent": {
                "affirmed": True,
                "note": args.consent_note,
                "recorded_at": datetime.datetime.now(
                    datetime.timezone.utc
                ).isoformat(),
            },
            "backend": default_backend,
            "synthesis_ready": True,
        }
        narration.write_json(root / "profile.json", data)
    except Exception:
        for record in records:
            (root / record["file"]).unlink(missing_ok=True)
        raise
    print("Enrolled locally:", root / "profile.json")
    print("Synthesize with: voice.py --workspace <draft> synthesize --profile", args.profile)


if __name__ == "__main__":
    main()
