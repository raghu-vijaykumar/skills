# Narration placement capability matrix

Place approved recorded or generated narration on a supplied edited-video timeline.
The committed excerpt is a real mix of synthetic text-to-speech over a synthetic
clip; it is not a private voice.

**Status:** `Supported` means the skill manifest provides a runnable script. `Unsupported` means the manifest declares no script and this document makes no capability claim. **Delivery timeline:** `Yes` means the single-render delivery timeline consumes an equivalent operation; `Specialist only` means use this skill with a bounded preview and carry the approved result forward; `No` means unsupported or intentionally outside the one-render route. Previews are synthetic and illustrative, not delivery masters.

## Capability matrix

| Capability | Status | Input → Output | Delivery timeline | Evidence | Limits |
| --- | --- | --- | --- | --- | --- |
| `mix-into-video` | Supported | Edited master + approved narration WAV → separate voiced master | Specialist only | [Voiced excerpt](previews/voiced-preview.mp3) | Narration must fit the edit; script authoring and synthesis are separate skills; timing and mix require human listening. |
| `audit-cadence` | Supported | Raw and placed cue WAVs + scene bounds → JSON pass/fail report | Pre-placement gate | [Cadence audit script](scripts/audit_cadence.py) | Stops when silence was inserted inside a cue, an internal pause is long, a scene is overrun, or audible cue gaps miss the approved range. It does not replace listening. |

Write one complete thought as a spoken paragraph. Keep a question with its answer, a claim with its explanation and a setup with its payoff, even across cuts. Prefer a single natural take. When splitting, give all related cues the same nonempty `paragraph` string and carry it from script to cadence manifest. Start a fresh ID only for a new thought. Never spread sentences evenly over footage. Shorten the paragraph or move it intact if it cannot fit. Leave space after it for the scene. Use confirmed experience and relevant facts. Omit invented frustration, memory asides, visible-action commentary and generic advice. Preserve meaningful uncertainty about claims.

The cadence manifest has a `cues` array in timeline order. Each item supplies `id`, `paragraph`, `start`, `visual_end`, `raw_wav` and either `placed_wav` or a shared top-level `master` path. Run `python scripts/audit_cadence.py --manifest cues.json --out cadence-review.json` before approving a narration timeline. Default gates are at most 0.35 seconds of added internal silence, at most 0.9 seconds for one internal pause, and at most 0.9 seconds between audible phrases in one paragraph. Between paragraphs allow at least one second with no default ceiling. Reject ungrouped multi-take manifests. Reassemble old recordings with reviewed groups before delivery. Require `paragraphs_checked: true` on new reviews. A failed report is a production stop; revise words or timing and generate a natural-speed take instead of filling the window with silence.

## Evidence note

All committed previews are generated from synthetic cards, tones, or text-to-speech, or are labelled command/output examples. No private footage, private voice, credentials, licensed music, or full masters are included.
