# en-raghu English voice profile

The speaker supplied one English recording, listened to clone previews made
from take 2 and take 3, liked both, and explicitly asked to add this profile to
Content Studio and commit and push it. Both references are preserved so a later
script can choose the delivery that fits its narration.

| Field | Value |
| --- | --- |
| Profile | `en-raghu` |
| Language | English (`en`) |
| Backend | Local Qwen3-TTS 0.6B Base; Chatterbox is legacy only |
| References | `take2` and `take3`, 9.7 s each |
| Model weights | External to Git; approved weight hash recorded in `profile.json` |

Use `voice.py status --profile en-raghu` to inspect the profile. For a reviewed
English script, pass `--reference-variant take2` to `voice.py synthesize`.
Take 3 also requires `--reference-text` with the exact spoken words. The
full command and model setup are in [Qwen3-TTS guidance](../../references/qwen3-tts.md).

The WAV files contain biometric voice data. They are committed only because
the speaker explicitly requested this repository addition. Removing files in
a later commit would not erase them from Git history. Generated narration
still needs exact-word and human listening review before production use.
