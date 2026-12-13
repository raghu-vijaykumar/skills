# Qwen3-TTS voice-cloning default

Use the local `Qwen/Qwen3-TTS-12Hz-0.6B-Base` checkpoint for new cloning in
supported languages. Day 5's reviewed English clone used this model, the
speaker's consented take 2 WAV, its exact transcript, FP32, SDPA, and natural
speed. New takes still need transcription and listening review; a liked take
does not approve the whole script.

The [official model card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base)
lists Chinese, English, Japanese, Korean, German, French, Russian, Portuguese,
Spanish, and Italian and licenses the checkpoint under Apache 2.0. Kannada is
not on that list. Keep IndicF5 as the explicit Kannada fallback; never send
Kannada text to Qwen under an `Auto` language setting.

Use an isolated environment and weights outside Git. The reviewed Day 5 pilot
used `qwen-tts==0.1.1`, FP32, and SDPA. The model folder must contain
`config.json`, `model.safetensors`, and the speech tokenizer's config and
weights. `voice.py` checks that this is the 0.6B Base checkpoint and that the
bundled profile's model and reference hashes match before synthesis. On an
RTX 2070 Super, use FP32 rather than FP16; the pilot's FP16 attempt failed.

```powershell
$voicePy = 'content-studio/skills/content-studio-video/audio/voice-cloning/scripts/voice.py'
& '<qwen-python.exe>' $voicePy --workspace '<draft>' synthesize --profile en-rakshitha --script '<approved-script.json>' --model-dir '<local-0.6B-Base-model>' --reference-variant take2 --device cpu --dry-run
& '<qwen-python.exe>' $voicePy --workspace '<draft>' synthesize --profile en-rakshitha --script '<approved-script.json>' --model-dir '<local-0.6B-Base-model>' --reference-variant take2 --device cpu
```

The bundled `en-rakshitha`, `en-raghu` take 2, and `raghu` references include
reviewed transcripts. `en-raghu` take 3 needs its exact transcript via
`--reference-text` before it can be used. A newly enrolled profile also needs
`--reference` and `--reference-text` when it has no named reference.
`--dry-run` checks the model and reference hashes without loading weights.
The manifest binds the model, reference, transcript, language, and text so a
changed setting cannot silently reuse an old take.

Chatterbox Turbo is deprecated. Existing projects with pinned Chatterbox
profiles or the bundled profiles' `legacy_backends` setting can be reproduced
only with `--allow-deprecated-chatterbox`; do not select it for a new voice.
Keep its historical backend and reference guide for old timelines and manifests.
