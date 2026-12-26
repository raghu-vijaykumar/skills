---
name: content-studio-video-voice-cloning
description: Use consented voice profiles with Qwen3-TTS by default or IndicF5 for Kannada narration.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.
# Content Studio Voice

For creator-led vlogs, speak in first person from inside the visit. Use I for personal observations, we for shared experience and direct invitations to the viewer. Use the source conversation as evidence. Say what caught your eye or ask the actual question instead of reporting that you discussed it. Keep other people's opinions, offers and product claims attributed. Never invent a reaction or force a pronoun into every sentence. Review every line, including reused takes, in the original language. Apply a different perspective only on explicit direction.

Author one complete thought per natural take before assigning visual windows. Keep related sentences together across cuts. Give split cues the same contiguous `paragraph` ID. Start a new ID only for a completed topic. Never space sentences evenly over footage. Listen to the actual joins. Allow up to 0.9 s within a thought and at least 1 s between topics. Move cuts or revise the paragraph if it cannot fit at natural speed.

Before changing production material, complete the mandatory human-reviewed precheck in `content-studio-workflow` and follow its approved step checklist.

For every new narration, finish the [default story and scene review](../../review/critique/references/narration-scoring.md#default-narration-quality-standard) before a full synthesis batch. Use the most recent creator-approved voice settings as a candidate only when the speaker, language, consent and backend match the new plan; verify the saved configuration and audition varied cues first. A liked pilot is evidence for that cue, not approval of every generated line. If the preferred backend is unavailable, record the limitation and compare a bounded alternative before production.

Use Qwen3-TTS 0.6B Base by default for its supported languages, including the bundled `en-raghu` and `en-rakshitha` English profiles. Kannada is not supported by Qwen; keep IndicF5 for Kannada profiles. Chatterbox Turbo is deprecated and needs an explicit legacy opt-in. This skill does not write scripts; use `content-studio-video-understand` for evidence-linked narration and internal factual, scene, and timing validation before synthesis. Assemble the complete candidate audio and obtain the editor's listening approval before placing it on a video; the editor need not review written text. Weights, virtual environments, workspace reference audio, and production renders stay outside Git. Bundled profile references enter Git only after the requester records the speaker's cloning consent and authorizes the repository addition. Backend setup and quality gates are in [Qwen3-TTS](references/qwen3-tts.md), [IndicF5](references/indicf5.md), and the [legacy Chatterbox guide](references/chatterbox-turbo.md).

## Enroll (after the user supplies samples)

```bash
python content-studio/skills/content-studio-video/audio/voice-cloning/scripts/voice.py --workspace "/path/to/vlog-draft" enroll --profile my-voice --samples "/private/voice/sample1.wav" "/private/voice/sample2.m4a" --language en --consent --consent-note "I am the speaker and authorize cloning my voice for my vlogs"
```

Check enrollment:

```bash
python content-studio/skills/content-studio-video/audio/voice-cloning/scripts/voice.py --workspace "/path/to/vlog-draft" status --profile my-voice
```

Requires FFmpeg and FFprobe. Each sample must have at least 3 seconds of audio and all samples together at least 20 seconds. The tool rejects missing, invalid and non-audio files. It never overwrites an existing profile. Workspace profiles live at `<workspace>/.content-studio/voice/profiles/<profile>/` and are normally kept outside Git. Bundled profiles under this skill's `profiles/<name>/` (for example `rakshitha`) are read-only fallbacks: `--profile` resolves the workspace copy first, then the bundled copy. A bundled profile contains consented biometric audio and is committed only at the owner's explicit request.

## Production narration review

Before synthesis, run the understand skill’s script_review.py check separately per Short. Pass its report to synthesize with `--script-review-report <report.json>` or save it beside speech.json as speech.review.json. Require a 4.5/5 opening hook and overall script, with the other axes at least 4/5. Cite the first and last cues and explain the payoff. Rewrite and recheck failures internally. The command rechecks the bound inputs before cue selection or reuse for planned workspaces, scripts beside plans, sourced or perspective scripts and declared vlogs, Shorts and reels. Standalone technical probes and dry runs remain available. Listen to and score the voice and final mix separately.

## Synthesize with IndicF5

Write the internally validated narration candidate as a JSON script with ordered sections:

```json
{
  "segments": [
    {"id": "v01", "start": 0.0, "end": 14.0, "text": "ನಮಸ್ಕಾರ ಗೈಸ್! ..."},
    {"id": "v02", "start": 14.0, "end": 32.0, "text": "..."}
  ]
}
```

Render the clone with the enrolled profile and a clean 10–15 second reference clip:

```bash
python content-studio/skills/content-studio-video/audio/voice-cloning/scripts/voice.py --workspace "/path/to/vlog-draft" synthesize --profile my-voice --script narration.json --model-dir "/path/to/IndicF5" --reference "/private/voice/reference.wav" --reference-text "exact transcript of the reference clip" --nfe-step 32
```

- `nfe_step=32` is the quality default; use `16` only for drafts.
- For a bundled profile, pass its `reference.wav` and `reference.txt` directly, for example `profiles/rakshitha/reference.wav`.
- Outputs: `<workspace>/.content-studio/voice/narration/segments/<id>.wav` and a resumable `manifest.json`.
- `--dry-run` lists reuse/render decisions. `--only v01,v02` limits the run. `--force` re-renders even when the text hash and settings match.
- Synthesis refuses to run without an affirmed consent note in the profile.
- The reference clip must be one speaker, free of music and noise, and its transcript must match exactly.
- For Kannada speech containing English words, keep the approved source text and
  write the IndicF5 synthesis text with those words phonetically in Kannada
  script. The default synthesis gate stops mixed Kannada/Latin cues before model
  loading; `--allow-mixed-script` is only for a bounded pronunciation sample
  that is round-trip transcribed and heard. A matching text hash or words/sec
  report proves timing and provenance, not intelligible speech.

## Synthesize supported languages with Qwen3-TTS

`en-raghu` retains take 2 and take 3; select one for each render. `en-rakshitha`
uses the selected take 2. The same approved script and timeline format applies:

```powershell
python content-studio/skills/content-studio-video/audio/voice-cloning/scripts/voice.py --workspace "<draft>" status --profile en-raghu
python content-studio/skills/content-studio-video/audio/voice-cloning/scripts/voice.py --workspace "<draft>" synthesize --profile en-raghu --script "<approved-script.json>" --model-dir "<local-qwen3-tts-0.6b-base>" --reference-variant take2 --device cpu
```

Use `--reference-variant take3 --reference-text '<exact transcript>'` for the
other approved Raghu clip. The take 2 transcripts are recorded in the bundled
profiles. The profile binds each reference and the selected model weights to
their SHA-256; a missing or changed asset stops before model load. Keep an
English script in Latin text. `--dry-run` checks the selection and reports
reuse without loading weights. Qwen output uses the same resumable segment
manifest and review and assembly gates below. See [setup and supported
languages](references/qwen3-tts.md). For Rakshitha's selected English voice,
substitute `--profile en-rakshitha --reference-variant take2`.

## Assemble

Place the rendered sections on the frame-reviewed video timeline at their natural speed:

```bash
python content-studio/skills/content-studio-video/audio/voice-cloning/scripts/voice.py --workspace "/path/to/vlog-draft" assemble --script narration.json --scene-review "/path/to/cue-scene-review/scene-review.json" --video "/path/to/master.mp4" --preview
```

For a timeline whose picture edit is planned but has not been rendered, use
`assemble --script narration.json --scene-review /path/to/scene-review.json --duration 952` to create the aligned voice
asset without a temporary full-length video. `--video` and `--duration` are
mutually exclusive. The duration-only route does not create a picture preview;
review bounded voice samples separately and use the approved delivery timeline
for the final picture and audio export.

- Probes each actual generated WAV, places each spoken paragraph inside its reviewed visual windows at **1.0x** speed with a target 0.3 s audible breath across takes, and stops before mixing when speech exceeds its frame-reviewed visual end or crowds the next cue. Shorten the line and resynthesize it; never force a fit by speeding words up.
- Assembly writes `cue-manifest.json` and `cadence-review.json` alongside the WAV. Verify the audio hash and measured joins before mixing, including direct FFmpeg routes. There is no default maximum between topics. Use `--max-narration-gap` only when the current brief sets a limit. Review longer open beats with their intended show audio, dialogue, ambience or music; cue duration estimates do not substitute for measured WAV gaps.
- Requires a completed `scene-review.json` for the exact script and picture. The review covers the meaning of the line as well as its start and end. A duration-only assembly validates the script review but needs later exact-picture verification.
- Writes `narration-24k.wav`, loudness-normalized `narration.wav` (`-16 LUFS`, true peak `-1.5 dBTP`), `timeline.json`, and an optional 1080p `preview.mp4`.
- With `--video`, the assembled WAV ends at the picture duration after checking that the last spoken cue ends inside it. The duration-only route retains its short voice-only tail for review.
- Assembly needs only FFmpeg; synthesis needs the selected backend environment.
- An overlong cue fails before preview encoding. Change the script and regenerate that cue at the accepted pace.

## Compare Indic-Mio emotions with a script

For a bounded, non-production comparison of Rakshitha's consented voice, run:

```powershell
python content-studio/skills/content-studio-video/audio/voice-cloning/scripts/indic_mio_compare.py
```

The script calls the open-source Speech Core LiteRT sidecar directly over
newline-delimited JSON; the Speech Studio UI is not involved. Its defaults
look for the sidecar and `libLiteRt.dll` together under
`%LOCALAPPDATA%/ContentStudio/tools/speech-core-v0.0.10/` and the downloaded
model under `%LOCALAPPDATA%/speech-core/soniqo__Indic-Mio-LiteRT/`.
Use `--sidecar`, `--bundle`, `--profile`, or `--output` to override those paths.
It checks consent and bundle completeness before rendering two fixed-seed
neutral/emotion pairs, then stores four WAVs, hashes, timing, and a manifest
in `%LOCALAPPDATA%/ContentStudio/voice-tests/indic-mio-rakshitha/<run>/`.
This is review evidence only; use a human listening review and the approved
production workflow before placing a voice in a video.

## Review gates

- Consent is explicit and recorded; never treat possession of a recording as consent.
- Round-trip transcribe the first section and spot-check later ones. A clone that does not transcribe back to the intended words is not approved.
- Check for clipping and mispronounced names; delivery tempo remains 1.0x.
- A human listening review is required before the production mux or publication. Synthetic speech is disclosed to viewers where appropriate.
- Only enroll voices owned by the user or cloned with explicit permission.
