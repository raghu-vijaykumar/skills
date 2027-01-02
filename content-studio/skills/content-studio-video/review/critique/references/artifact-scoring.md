# Score the video package

Require at least 4.5/5 on each applicable axis for every artifact. Weighted scores describe performance. The weakest rating governs readiness.

Inventory the selected deliverables before review. Score each generated item against its own evidence and delivery conditions. A review can cover a draft or a proof if it names that scope. Recheck the actual audiovisual result in the full cut.

| Artifact | Review |
| --- | --- |
| Script | Verify facts. Record when the viewer gets a concrete question, what renews curiosity in each chapter, and whether the ending delivers what the opening promises. Timecode repetitive wording, examples, or transitions. |
| Storyboard | Check cue timing, visible cause and effect, framing, and how often the representation changes when the idea calls for it. |
| Hero and animation | Link the exact render's [object checkpoint report](object-scoring.md#production-checkpoints) and retest checklist. Keep per-part and per-action findings visible alongside package-level ratings. |
| Narration | Use the [narration review loop](narration-scoring.md) to score the script and recorded performance by beat, compare fixes, and listen to the exact master. |
| Audio mix | Listen at delivery loudness on headphones and ordinary speakers when available. Check voice balance, noise, dynamics and continuity. Record loudness, peaks and dropouts when measured and review them with the listening evidence. |
| Captions, music, SFX and thumbnail | Review generated items at delivery size or loudness. Check text accuracy, timing and legibility. Check music and SFX fit, cue and balance. Confirm the thumbnail makes a legible promise the video fulfills. |
| Editable source and final master | Verify reproducible source and traceable inputs. Watch the exact master for hook, rehooks, variety, payoff, and continuity through cuts. |

Use **1** for missing or misleading, **2** for a material problem, **3** for clear baseline quality, **4** for polished delivery and **5** for exceptional, evidence-backed craft. The scorer gates factual and caption accuracy at 4 and other axes at 3. It also surfaces blockers and per-axis regressions. Hook, rehook and variety scores concern editorial retention potential. Report audience retention data separately if measured.

For a high-school explainer, also run [teaching scoring](teaching-scoring.md) on the mechanisms and keep the learner checks distinct from creative scores.

Use the [3D scene rubric](3d-scene-scoring.md) for the environment, interactions, heroes in context, and rendered shots. These scene entries use half-point scores and a 4.5/5 floor on every applicable axis. Supply their render with `--render` and record its SHA-256 in the ledger.

## Report

Run `python scripts/score_artifacts.py --ledger artifact-review.json --out artifact-scores.json`. For a revised cut, pass `--previous artifact-scores.json` and a fresh output path. Add `--retests review.md` for a checklist of low scores, pending reviews, and regressions.

- Supply top-level `scope`, `audience`, and `artifacts`. Give each item a stable `id`, a `kind` from the scorer’s `ARTIFACT_AXES`, and `state`. Use `required_ids` to check that planned review entries are present in the initial and revised reports.
- Set generated, inspected items to `scored`. Record `evidence` identifying the file, version or hash, and `ratings` keyed by the kind’s axes. Each rating has a `score` and an `observation` with a timecode, cue, or source line.
- Mark absent or unassessed items `pending`, `not_generated`, or `not_applicable` and give a `reason`. Keep them visible until covered or excluded by the selected scope. Use `blockers` for material failures and give each item needing revision a concrete `retest`.
- Reuse the same IDs and audience on retest. Compare each changed axis. Watch the full export for regressions at shot boundaries and across longer stretches of narration.

## Shorts

**1080p HDR Shorts** (1080×1920 or 1920×1080) · Default new encodes to 12–15 Mbps average video bitrate with variable peaks. Start at 15 Mbps. Preserve 10-bit HDR, transfer, color metadata, cadence and audio. Leave stream copies and approved masters intact.

Compare challenging motion, fine detail and gradients at playback speed and 100% against the same graded frames before compression. Check text edges, banding, blocking and smearing. If quality drops, raise the target above 15 Mbps as needed and retest from source. Hold for review if unresolved. Record the measured video-only rate, comparison ranges and any exception on the exact master. Keep every existing quality gate.

Use the [picture and research evidence contract](short-quality.md) before recording, before export and on the exact master.

For every Short in every channel run the following command per episode before recording or rendering, then again before accepting the delivered master. Use fresh paths for each run.

`python scripts/score_artifacts.py --short --ledger review.json --render EXACT_FILE --out scores.json --retests retests.md`

Set `format` to `short` and `render_sha256` to the SHA-256 of EXACT_FILE. At `stage` = `script`, use the exact timed script and shot plan with script, virality and video_quality ratings. At `stage` = `master`, watch and listen to the complete encoded file, then score narration, virality and video_quality anew against that file. Preserve the script review and the separate performance review. Never infer heard delivery from text. For intentionally voiceless Shorts score the visual narrative using the script axes at both stages, setting `voiceless` to true. Do not invent a vocal performance.

Rate each axis from 1 to 5 in half points with located observations. A 3 is generic, a 4 is clear and specific, and a 5 needs unusually strong evidence. Evaluate these eight axes independently.

| Virality axis | Weight | Evidence to look for |
| --- | --- | --- |
| scroll_stop | 20% | A first frame or line that interrupts scrolling |
| first_three_seconds | 15% | A clear promise worth staying for by three seconds |
| retention | 25% | New questions, discoveries or stakes through the middle |
| share_save | 15% | A concrete reason to send it or keep it |
| emotion | 5% | A moment of surprise, identification, delight or relief |
| replay | 10% | A detail, sequence or demonstration worth seeing twice |
| distinctiveness | 5% | Firsthand evidence or perspective that sets this apart |
| ending | 5% | A satisfying answer to the opening promise |

Multiply each rating by its percentage and divide the sum by 100. Use the exact weighted result for virality and the arithmetic mean for narration. The report exposes `weights_percent`, `contributions` and `weighted_score`. For example, all 4.5 ratings except share_save at 5 and replay at 4 give 4.525. Keep earlier reports intact. To rescore an older ledger, add the checks to a new copy and verify the same file hash.

On the virality item supply a `checks` object with all seven keys below. Each value needs a status and concrete evidence, for example `"loop": {"status":"reviewed","evidence":"0:56 street fades into 0:00 museum. The restart is clear but offers no seamless loop."}`. Use `reviewed` for assessed evidence. Use `revise` for a blocking defect and supply the item's correction and retest. A missing check or empty reason is invalid. Feed findings into the relevant ratings without adding bonus points.

| Key | Evidence at script and master |
| --- | --- |
| hook_comparison | Compare the first three seconds with a relevant competing Short. Identify source, observed hook and difference. Mark unavailable with a reason for missing footage. Titles alone cannot establish the opening. |
| information_density | Count distinct useful facts or decisions, list them and divide by runtime in seconds. Identify rushed or empty stretches. |
| discovery_gaps | Time the visual discoveries from opening to end. Identify the longest gap and whether a longer hold serves the story. |
| repetition | Locate redundant speech or shots and distinguish purposeful callbacks. |
| loop | Compare the final and first visual and spoken beats. Note whether the restart rewards replay. |
| practical_details | Check useful prices, timings, routes or distances against evidence. Omit unsupported specifics. Allow not_applicable with a reason outside practical topics. |
| channel_history | Cite comparable channel Shorts and window. Compare available viewed versus swiped, retention, average percentage viewed, shares and subscribers per view. Use unavailable with a reason when no comparable data exists. Never infer rewatches from a single aggregate. |

Require independent unrounded means of at least 4.5/5 for narration, virality potential and video quality, at least 4.5 for the script hook and first three seconds, and at least 4.5 on every gated axis. Keep stricter existing checks. Never average across episodes. Include a concrete retest for weak items. Require exit 0 and short_gate pass. Exit 1 indicates invalid or incomplete evidence. Exit 2 retains feedback and blocks progression. Revise and rescore with the new hash. Ratings are editorial judgments. Only audience data can establish actual retention or reach.
