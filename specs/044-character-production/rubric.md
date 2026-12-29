# Evaluation and autonomous repair

See the [runtime review gates](../../content-studio/skills/content-studio-workflow/references/authored-review.md) and [15-category catalogue](../../content-studio/skills/content-studio-video/review/critique/references/authored-axes.json). The pilot metrics below that require rig geometry or labeled input still need their own providers.

These are proposed pilot targets, subject to creator calibration. Each listed check is independent. The stage result is the lowest applicable result. A hard failure cannot be averaged away.

## Common rules

- **Hard gates** require complete evidence, input rights, matching revisions, valid outputs and no required missing controls. Evaluate deterministic checks as pass or fail.
- **Visual scores** use 1 for unusable, 2 for a major defect, 3 for a distracting defect, 4 for a visible minor defect, 4.5 for a trace issue visible only on close inspection and 5 for no observed defect under the specified test. Require at least 4.5/5 on each applicable visual criterion. Record timestamps, observations and the evaluator version. Separate machine estimates from human verdicts.
- **PASS** needs all required checks and decisions. **FIX** permits one scoped attempt within plan. **REVIEW** means uncertain, subjective approval missing or retries exhausted. **UNSUPPORTED** means the chosen method lacks capability. **SKIP** requires an approved optional omission and reason. Invalid permissions or an invalid plan block execution immediately.
- Inspect start, middle, extremes, end and real-time playback of each motion. Preserve matched views, a baseline, changes, scores and rejected alternatives. Do not use self-reported tool success as a visual score.

## Stage gates

| Stage | Required evidence and pass conditions | First permitted response to a defect |
|---|---|---|
| 00 • Intake | Rights and source digest, visible vs inferred overlay, all required regions visible or explicitly marked unknown. Score annotation fidelity. | Correct mask or mark unknown. Hold unsupported anatomy. |
| 01 • Precheck | Every required capability resolves, versions and costs recorded, resource probe inside plan, exact revision approved. | Report missing prerequisite or replan. No automatic installation. |
| 02 • Fit | Matched front projection, eight evenly spaced views and turntable. Median visible landmark error at most 3% of subject height against reviewed labels. Score silhouette, palette and identity separately. | Refit bounded proportions. Seek review for hidden-detail choices. |
| 03 • Body | Rest, squat, reach, walk and planted pivot. Required skeleton complete, no unweighted deforming vertices, planted foot drifts at most 1% of body height. Score joint volume, balance and contacts. | Adjust joint placement, weights or foot constraint. |
| 04 • Face | Neutral, left and right wink, blink, gaze, brow raise, smile, frown, surprise, jaw and smile plus speech. Return to neutral within 0.1% of head height. Score likeness, eyelids and emotional clarity. | Limit conflicting weights or add a corrective. |
| 05 • Clothing | Toggle garment independently. Squat, reach and twist with front and rear playback. Zero visible body breakthroughs. Score silhouette, seams and folds. | Adjust clearance or garment weights. Repeat body checks. |
| 06 • Hair | Turn, stop and settle with profile playback. Root displacement relative to scalp at most 1% of head height. No visible face penetration. Score silhouette and follow-through. | Adjust anchors or damping and retest face visibility. |
| 07 • Speech | Validate ordered, non-overlapping bounded intervals and rest in silence. Compare at least ten manually labeled lip closures. At least 90% within two frames at 24 fps. Score articulation and expression layering separately. | Correct mapping or test another preapproved provider on the same take. |
| 08 • Integrated acting | Full sound-on and muted clip, matched beat sheet and isolated action views. All required beats in order, physical contacts within two frames of reviewed anchors. Score weight, timing, eye line and secondary motion. | Change the failing action and recheck its neighbors. |
| 09 • Package | Fresh reopen without temporary paths, edit a control and replay. All required resources resolve. Compare source and reopen at matching frames. Score look and motion preservation. | Relink resources or reject lossy optional export. |
| 10 • Episode reuse | Two pinned appearances, one isolated story and exact composed proof. Zero unintended revisions or leaked references. Score visual continuity and story fit. | Restore a valid pin and rerender dependent shots. |
| 11 • Improvement | Frozen inputs, held-out results, cost delta, prior decisions and rollback record. Zero new hard failures, no worse criterion and a demonstrated improvement on the target. | Retain the last approved default when evidence is insufficient. |

Use the same camera and frame clock for comparisons. Measure landmark error only on the reviewed visible set, fixed before fitting. Foot drift is maximum world displacement over each annotated contact. Test rest recovery against the neutral vertex positions. Human review is required for likeness, acting and ambiguous contact. Missing labels make a metric unavailable and trigger REVIEW.

## Closed loop

1. Save a baseline and independent evaluator report. Key an issue to one stage, criterion, affected range and revision. Freeze the rubric and fixture hashes.
2. Permit at most two additional candidates per failed stage within the approved time, VRAM, disk and attempt caps. Count failed launches against the cap. Separate transport retry from creative variation under one total budget.
3. Change one documented variable, rerun the affected checks and adjacent dependencies. Keep a candidate only if the target improves, no other applicable score drops and no hard pass regresses. Preserve the last approved version until promotion.
4. On uncertainty, repeated identical output, conflicting reviewers, exceeded limits or a needed plan change, stop and surface the comparison. Resume only with applicable decisions.
5. Aggregate approved outcomes by provider version, style and hardware. Compare a proposed preset on at least three held-out characters spanning different proportions or costumes. Report failures and human overrides alongside improvements. Require an explicit maintenance decision to change a default. Never train on private assets, rewrite criteria or self-approve.

**Example.** Baseline sleeve 3.0, wrist 5.0. Candidate A reaches sleeve 4.5 but wrist 4.0, so reject it. Candidate B reaches sleeve 4.5 and preserves wrist 5.0. Retain B for review if all other checks pass. A failed wrist remains visible even when the overall average is high.
