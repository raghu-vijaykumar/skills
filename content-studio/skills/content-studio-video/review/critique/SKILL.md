---
name: content-studio-video-critique
description: Review rendered video, score hero assets and motion, and retest fixes against references with timecoded evidence.
---

Shorts · [Gate](references/artifact-scoring.md#shorts) narration, virality and video quality at ≥4.5 each before recording/rendering and on the exact master.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# Content Studio video critique

Follow the [identity and render gates](../../../content-studio-workflow/references/identity-review.md). Declare `framing` for every identity. Register pixel bounds on shared sheets and the ordered guide panels for each distinct movement. For faceless background silhouettes register the head and torso anchors at design and retest connectivity on the isolated redraw. Supply separate matched body references for portraits. Pin the editable sources and run the design check before review. Approve every character design at intake and compare the first asset before rigging. Require 4.5/5 on every applicable prerequisite before full rendering or resume. Use only affected views and ranges for evaluation and repairs. Bind camera-based exclusions to the original cast occurrences and the source-pinned visibility scan at blocking. Keep uncertain intervals open. For unilateral identity features, check side independently using matched landmarks and declared uncertainty.

Apply [incremental review](../../../content-studio-workflow/references/incremental-review.md) to every rubric, including direct calls. Bind each check to its inputs and dependencies before approval. Reuse only verified observations at the same scope and revision. Keep each applicable score at least 4.5/5. Escalate unresolved checks.

For every authored animation, including direct calls, use the [mandatory authored review](../../../content-studio-workflow/references/authored-review.md). Before approval, inventory each assembly, part, joint and movement and generate the rubric with preflight's `rubric` command. At proof and master, submit the raw evidence through the checklist. Every applicable rating must reach 4.5/5 independently. Resolve defects through bounded approved repairs or leave the review open. Never close a step with a summary note.

Use for a creative reconstruction, style study, or two revisions with different cuts. For same-cut technical fidelity use [quality](../quality/SKILL.md). For a native grid of processing variants use [benchmark](../benchmark/SKILL.md).

For a dense, narrated reconstruction, use the [full reconstruction checklist](references/reconstruction.md). Start with the source-only survey, then follow the complete source from word timing and actor inventory through asset construction and independent render reviews.

Start an authored film review with [the complete cut](../../../content-studio-workflow/references/planning.md#first-full-cut). Resolve timecoded feedback on narration, pacing, framing and required objects before the detailed scoring loop. Keep the review and delivery hashes distinct in the evidence.

For an authored long-form cut, run `python scripts/survey_narrated_master.py --video MASTER --events word-sync.json --out NEW_REVIEW_FOLDER` before narrowing in on individual defects. Inspect every contact sheet at the requested narration beats and record chapter-wide visual weaknesses; repeated failures across chapters require a treatment/asset rethink, not a sequence of isolated 4.5 scores. The manifest binds samples to the exact master hash and labels time-seeked frames as broad triage. A cue file bound to an earlier master is rejected unless `--allow-stale-cues` is supplied for an explicitly labelled broad survey; then independently verify narration timing before any exact sync claim. This survey never replaces full-frame part, motion, camera, atmosphere, seam or exact-master scoring.

For authored 2D, 2.5D, 3D, or hybrid hero motion, run the [object review loop](references/object-scoring.md#production-checkpoints) on the scene proof and exact master. Track each hero, independently moving part and distinct action from the storyboard. Score form, material, and staging separately from mechanics, timing, and continuity. Fix the smallest affected range, rerender, and rescore against the same evidence.

For every new authored film, break composite heroes into visible construction parts and action states before proof scoring. Run `scan_temporal.py` over the exact encoded master and inspect each reported frame pop against adjacent frames. Reopen any 4.5 rating contradicted by the render, including weak silhouettes, detached anatomy, lost framing, surface shimmer, or implausible contact. Do not carry a passing rating forward merely because the source code or an earlier proof looked sound.

For physical 3D parts, score every applicable category in each six-direction by five-state orbit frame. Keep the 18 detailed subaxes and native-speed diagnostics as independent gates; a good front view cannot conceal a weak back view or a failed contact state. The [object review loop](references/object-scoring.md) defines the score record.

Select an object-specific `quality_profile` for each physical 3D part and score its five facets with distinct rendered observations. The report exposes the weakest category and facet; fix that source defect, rerender the affected action, and reassess the exact master before closing the loop. A numeric record alone does not prove realism.

For rotating 3D parts near a floor, wall or water surface, run `check_sweep_clearance.py` with a source-traced swept radius, pivot, rotation axis and signed plane before accepting the orbit proof. Its conservative envelope catches collisions between sampled states; still inspect the exact narrated frame and native-speed action because a clearance calculation cannot judge surface quality or every mesh-to-mesh contact.

For a new topic without a video reference, use the [real-world photo workflow](references/photo-reference.md). Compare photographed views with the rendered hero and score motion against separate evidence for the operation.

When replacing modeled scenes with licensed live footage, use the [filmed-source review loop](references/filmed-source-review.md). Verify that the depicted material and operation actually match each narrated claim. Score the filmed action, word timing, camera, atmosphere and neighboring seams in context; a photographic object does not automatically pass the 4.5 threshold. Reject a transition that ghosts incompatible objects even if it softens a hard cut.

For each bounded narrated comparison, run `python scripts/verify_bounded_proof.py --video PROOF --master EXACT_MASTER --first-frame START --last-frame END --fps 30 --out proof-check.json` before rating it. Use half-open master frames. The tool counts decoded frames and checks master-audio correlation and offset, catching a proof that quietly encoded fewer frames than requested. A `PASS` is a structural prerequisite, never a visual or publication score.

For 3D explainers, use the [3D review checkpoints](../../animation/engineering-3d/references/code-first-explainer.md#critique-a-3d-render). Match a real device view for physical fidelity and the same teaching action for motion. Compare fixed-camera component proofs before judging the narrated camera move and record a code-level fix and retest for each deficit.

At proof and exact master, use the [3D scene rubric and feedback loop](references/3d-scene-scoring.md) for each setting, key environmental response, hero in context, and explanatory shot. Score the rendered evidence with `score-artifacts`, carry the same review IDs and open findings through revisions, and retest on the delivered file.

For a general-audience explainer, verify that the rendered opening presents a recognizable subject and an understandable curiosity question together. Check that technical words have visible referents. Sample the measured spoken onsets to verify the corresponding object movement or state change, and check that the action remains legible at normal speed.

Use [teaching scoring](references/teaching-scoring.md) for educational beats. Verify the mechanism and its visible cause and effect, then track actual learner results separately from the reviewer’s score.

Check [setting, detail and camera](../../animation/videogen/scene-authoring/SKILL.md#setting-detail-and-camera) on the exact master. For each explanatory camera beat, record the timecode, named target, narration cue, and visible result. Review orientation, cue onset and the hold at delivery size. If the part is obscured, too small, or lost during the action, revise the angle, framing or timing and retest the same cue. Verify the shared landmark or causal path across each move or cut.

Use [artifact scoring](references/artifact-scoring.md) to cover the selected script, storyboard, models, animation, narration, mix, accessories, and exact master. Score hook, rehooks, variety and payoff alongside the technical and teaching evidence.

Use the [narration review loop](references/narration-scoring.md) for script and voice revisions. Check that the hook sets up the actual subject, each beat advances one clear goal, and the ending answers the opening question in the delivered cut. Fix weak windows and compare the actual delivery audio before closing a retest.

1. Fingerprint the exact reference and candidate. Agree or infer which qualities should match. Map equivalent beats with independent source and candidate ranges. Use a null candidate for a known omission and explicitly record occlusion or an unreviewed state. For a highlight reel, report coverage separately from quality.
2. Run `python <skill>/scripts/compare.py --reference <local-video> --candidate <local-video> --map <beat-map.json> --out <new-private-folder>`. For a full reconstruction, add `--cut-threshold 0.24` to survey abrupt changes across both videos and break dense chapters into separate actions. Read the [map and report guide](references/critique.md). FFmpeg and FFprobe plus Python Pillow produce a real-speed paired GIF and timestamped still sheet per mapped beat.
3. Inspect playbacks at original speed. When the request concerns animation completeness, choose a bounded sequence and use [frame tracing and object tracks](references/frame-tracing.md). Review all its consecutive frames to find short entrances, handoffs, masked transitions, or pose changes. Use separate object tracks for each edit, and export only verified movement for retargeting. Evaluate audio separately and state what you could inspect.
4. Record strengths and ranked gaps with timestamps for both sides, the viewer impact, a concrete revision, and a visible or audible retest. Mark off-scope and missing material explicitly. Report technical checks separately from the creative decision.
5. Hand the top findings to [scene authoring](../../animation/videogen/scene-authoring/SKILL.md) and update the draft review log. Run the same map on the next exact render, adjusting candidate anchors if the cut changes. When integrating a short proof into a full cut, verify the full render at both seams and check that its object, gesture, and speech cues use the correct scene clock. This is read-only diagnosis. Production corrections follow the [workflow precheck](../../../content-studio-workflow/SKILL.md). Keep reference comparison artifacts outside production media and release packages.
