# Score the video package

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

For every Short in every channel run the following command per episode before recording or rendering, then again before accepting the delivered master. Use fresh paths for each run.

`python scripts/score_artifacts.py --short --ledger review.json --render EXACT_FILE --out scores.json --retests retests.md`

Set `format` to `short` and `render_sha256` to the SHA-256 of EXACT_FILE. At `stage` = `script`, use the exact timed script and shot plan with one script rating and one virality rating. At `stage` = `master`, watch and listen to the complete encoded file, then score narration and virality anew against that file. Preserve the script review and the separate performance review. Never infer heard delivery from text. For intentionally voiceless Shorts score the visual narrative using the script axes at both stages, setting `voiceless` to true. Do not invent a vocal performance.

Rate each axis from 1 to 5 in half points with located observations. A 3 is generic, a 4 is clear and specific, and a 5 needs unusually strong evidence. Evaluate these eight axes independently.

| Virality axis | Evidence to look for |
| --- | --- |
| scroll_stop | A first frame or line that interrupts scrolling |
| first_three_seconds | A clear promise worth staying for by three seconds |
| retention | New questions, discoveries or stakes through the middle |
| share_save | A concrete reason to send it or keep it |
| emotion | A moment of surprise, identification, delight or relief |
| replay | A detail, sequence or demonstration worth seeing twice |
| distinctiveness | Firsthand evidence or perspective that sets this apart |
| ending | A satisfying answer to the opening promise |

Require independent unrounded means of at least 4.5/5 for narration and virality potential, at least 4.5 for the script hook and first three seconds, and at least 4 on every paired axis. Keep stricter existing checks. Never average across episodes. Include a concrete retest for weak items. Require exit 0 and short_gate pass. Exit 1 indicates invalid or incomplete evidence. Exit 2 retains feedback and blocks progression. Revise and rescore with the new hash. Ratings are editorial judgments. Only audience data can establish actual retention or reach.
