# Cinematic documentary capability matrix

This route vendors a pinned MIT renderer, then uses measured narration words to
drive a sourced, original film. It needs local Skia, NumPy, Pillow and FFmpeg.
The Hubble production is in the channel workspace; this bundle contains only
the reusable engine and a synthetic cue example.

## Capability matrix

| Capability | Status | Input → Output | Delivery timeline | Evidence | Limits |
| --- | --- | --- | --- | --- | --- |
| `cinematic-setup` | Supported | Installed local dependencies → setup report | Specialist only | [Setup and proof record](references/renderer-proof.md) | Optional Skia must be installed; no remote media is bundled. |
| `cinematic-scaffold` | Supported | Project title and path → editable draft skeleton | Specialist only | [Setup and proof record](references/renderer-proof.md) | The template is a starting point, not a researched film. |
| `cinematic-narration` | Supported | Script lines and voice → exact WAV and measured word cues | Specialist only | [Synthetic cue example](references/example-word-cues.json) | Voice synthesis needs a working provider; audio changes invalidate timing. |
| `cinematic-render` | Supported | Authored scene and narration WAV → probe, strip or full MP4 | Specialist only | [Setup and proof record](references/renderer-proof.md) | Full film requires exact-master creative review. |

## Evidence note

The linked cue example uses fabricated words to show schema, not a production
claim. The source-linked production review remains in its channel draft.
