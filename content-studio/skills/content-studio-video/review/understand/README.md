# Understand capability matrix

Analyze sparse frames from an approved edit, combine verified visual evidence with
human context, and draft timestamped voiceover. The committed contact sheet is a real
extraction from a synthetic clip.

**Status:** `Supported` means the skill manifest provides a runnable script. `Unsupported` means the manifest declares no script and this document makes no capability claim. **Delivery timeline:** `Yes` means the single-render delivery timeline consumes an equivalent operation; `Specialist only` means use this skill with a bounded preview and carry the approved result forward; `No` means unsupported or intentionally outside the one-render route. Previews are synthetic and illustrative, not delivery masters.

## Capability matrix

| Capability | Status | Input → Output | Delivery timeline | Evidence | Limits |
| --- | --- | --- | --- | --- | --- |
| `inspect` | Supported | Approved edit or review candidate → sampled frames + contact sheets + evidence.json | No | [Contact sheet](previews/contact-sheet.jpg) | Sparse frames only; timestamps approximate; never infer landmarks, identities, or events from filenames. |
| `voiceover` | Supported | voiceover.json + evidence.json → voiceover.md + teleprompter + CSV + report with advisory rhythm notes | No | [Draft example](previews/example-voiceover.md) | Fails on overlap, out-of-range times, unknown frames, or pace; rhythm does not change status; validate text internally, then obtain human approval of the complete audio before video placement. |
| `cue-scene-review` | Supported | Exact picture + script → cue boundary/middle frames, contact sheets, pending scene-review.json | No | [Synthetic scene-review test](tests/test_scene_review.py); generated frames stay per draft | Frame extraction and hash checks are automatic; a vision reviewer must set the visual bounds and scene match for every cue. |
| `narrative-gate` | Supported | Script + creator context → hash-bound stance/literal/repetition screen | No | [Regression test](tests/test_narrative_gate.py) | Keyword screening does not establish creator truth or creative quality. Resolve flags and review context manually. |
| `script-review` | Supported | Exact script + completed scene review + narrative screen + sourced chapter research and ratings → pass/fail report | Pre-synthesis editorial gate | [Regression test](tests/test_script_review.py) | Requires a recorded internet research attempt per chapter, supported claim URLs when available, all cues in story order, chapter evidence, 4.5/5 overall and 4/5 per axis. Ratings and source relevance need human/editorial verification. |

For a new vlog, run `narrative_gate.py` with the latest creator context, then `script_review.py prepare --script <voiceover.json> --scene-review <scene-review.json> --narrative-screen <narrative-gate.json> --creator-context <context.json> --out <script-review.json>`. Fill each chapter's `research_attempt`, `research_outcome` (`sourced`, `no_relevant_source`, or `not_applicable`), `research_sources` (direct URL, supported claim, version/date, linked cue IDs), and note when no sourced claim is useful. Fill the internal chapter/axis evidence, then run `script_review.py check` with those same four inputs plus `--review <script-review.json> --out <script-review-report.json>`. A changed script, picture review or creator correction invalidates the scorecard. Resolve a failed report internally before the full voice batch. The tool does not verify the truth or relevance of a web source; inspect it. The final audio still needs listening and natural-speed cadence review.

## Evidence note

All committed previews are generated from synthetic cards, tones, or text-to-speech, or are labelled command/output examples. No private footage, private voice, credentials, licensed music, or full masters are included.
