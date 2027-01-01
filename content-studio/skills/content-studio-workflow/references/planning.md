# Workflow precheck plan and benchmarks

Every new reel, Short and long-form video includes music by default. For each new video or audio production, search the live [YouTube Studio Audio Library](https://www.youtube.com/audiolibrary) for music and relevant sound effects. Use only this library for added tracks and effects. Follow the creator’s explicit sound direction, including silence, and preserve existing approved mixes. Keep isolated stems clean. Include the search terms, Studio license evidence, verified local file hashes, exact credits, music and timed SFX choices, speech ducking and final listening in the plan. Record an explicit reason if no event benefits from an effect.

Before plan review, run [asset discovery](../../content-studio-asset-library/README.md) for the top-level visual inventory, named designs and each extra sourced asset. Declare `reuse_assets` and `generate_assets` per step. Pin choices in `asset_library`. Require the weakest applicable rating to reach 4.5/5. A generation pin authorizes sourcing only within the approved plan. Recheck the result before using it as a library asset.

For authored videos, run the [mandatory scene review](scene-review.md) before recording or production. Use separate writing and image passes. Run `storyboard-review --prepare`, fill in evidence and run `storyboard-review`. Require 4.5/5 per applicable rating on the current illustrated PDF, then obtain the creator decision. Repeat after changes. Playback and first-viewer evidence are separate proof and master requirements.

For every authored animation, including direct calls, use the [mandatory authored review](authored-review.md). Before approval, inventory each assembly, part, joint and movement and generate the rubric with preflight's `rubric` command. At proof and master, submit the raw evidence through the checklist. Every applicable rating must reach 4.5/5 independently. Resolve defects through bounded approved repairs or leave the review open. Never close a step with a summary note.

## HDR preservation

After adding or replacing footage, run `python scripts/preflight.py --folder <draft> refresh-hdr` from the workflow skill. This resets the colour decision to the source default. Review the revised plan before approval.

Keep HDR in HDR from the first decode through effects, grading, previews and delivery. Include the Kdenlive project and camera paths in the plan. Inspect all sources, including inserts. An 8-bit BT.709 render can hide HLG or PQ originals. Use that render for timing and framing only and conform the camera files. If originals cannot be located, stop and ask for them. Changing tags cannot restore missing highlight detail.

For audio changes copy untouched HDR picture packets. For picture changes use a verified 10-bit or higher path in the source transfer, preserving source precision. Map SDR graphics and inserts into the HDR working space. Review mixed HLG and PQ explicitly. Identify the Dolby Vision base layer and disclose lost dynamic metadata when re-encoding. Never force an unsupported effect through an SDR intermediate. Compare original and graded HDR samples on an HDR display, then check the exact export for matching transfer, gamut, precision, clipping, timing and temporal consistency. Tags alone cannot prove preservation.

Video plan initialization records source metadata under `hdr_policy`. Keep the actual master path in `deliverables`. Refresh the source inventory after input changes and obtain new plan approval. For mixed transfers set `output_transfer` to the reviewed HDR target. Only an explicit creator request for SDR permits `mode: explicit-sdr` with the request recorded in `creator_request` and the tone mapping reviewed. A generic approval does not request SDR.

Repeat `--method <timeline-method-id>` on `profile` for the current method choices. `system.json` records selected filters and encoders as `available`, `missing`, or `unknown`, along with audio streams, display rotation, sampled frame timing, and a full sample SHA-256. Set `method_id` on each production plan step that runs a selected method; plan validation refuses missing or unknown capability. Short timing windows can suggest VFR but do not prove constant timing over the whole file. Copy the current system report into a revised plan and obtain fresh review when method choices change.

The draft stores `.content-studio/preflight/system.json`, `plan.json`, `approval.json`, and `checklist.json`. `plan.json` is editable before review. Its `steps` array determines the checklist after approval; each step has an ID, title, route, output, acceptance criterion, and `required` flag. Keep source review and the stage's required final review step. Add, reorder or change other steps to match the user's workflow. Do not include passwords or unpublished personal data in the plan.

```powershell
python <workflow-skill>/scripts/preflight.py --folder <draft> profile --sample <video> --planned-minutes 10
python <workflow-skill>/scripts/preflight.py --folder <draft> init --kind edited --stage source-prep --category travel --project <id> --goal "..." --input "..." --deliverable "source review and originals for manual edit"
python <workflow-skill>/scripts/preflight.py --folder <draft> review
```

Use the existing camera folder itself as the Kdenlive import folder. Number retained originals in place, preserving the original filename after the sequence number. Do not create a separate `Kdenlive-Import` folder, copies, hard links or symlinks by default. Leave existing import folders untouched. Review relinking before renaming media already used by a project. Confirm the exact folder and any path changes during precheck. Verify the source hashes and CSV mapping after renaming.

For raw sources, `content-studio-video/source/preprocess/scripts/prepare_clips.py` now forces analysis-only mode. It writes source hashes, media and blur evidence under `.content-studio/analysis/source-review/`, with no enhanced clip export. Carry any selected permanent source change into the later delivery timeline after mapping it onto the manual edit. For a supplied manual edit, start a new plan with `--stage edited-render`; diagnose requested methods, build one delivery timeline after plan approval, obtain separate human approval of the resolved timeline and voice/effects, then render once. Unsupported timeline methods must stop before export. `init` defaults edited work to `source-prep`. Before approval, replace generic routes with the selected operation folder, method ID, exact `command` argv array for each executable workflow step, inputs, outputs, estimated time, fallback, and acceptance/review criterion. The runner rejects any command or argument change from the approved step. The plan includes confirmed global/category/project memory preferences from the shared private database, or an explicit absent-database state. Edit `plan.json` after `init`. If a representative AI preview later measures 2.5 seconds per frame, rerun `profile` with `--ai-seconds-per-frame 2.5`, copy the updated system report into the plan, and present the revised estimate for review. A new `system.json` alone does not update or reapprove the plan.

## First full cut

Before a full proof, follow the [mandatory identity and render gates](identity-review.md). The design sheet comes before the storyboard. The first matched redraw comes before rigging. Require all applicable independent scores at 4.5/5 or higher before dispatch or resume.

For an authored Short or long film, plan the following order by default. Keep the precheck, source and rights review, narration preparation, and any agreed approvals. A brief for a single asset, analysis or a bounded technique test stays within its requested scope. Raw footage and supplied edits keep their existing routes.

Before recording, review the [illustrated storyboard](../../content-studio-video/planning/styles/SKILL.md#illustrated-storyboard). New authored plans bind S02 to the paired PDF. Refresh the same path for revisions and once timings are measured. Require a fresh creator decision for changes. Keep script-only analysis, existing edited-video workflows and unvoiced projects free of invented dialogue.

1. **Build the editable timeline.** Use the approved voice clock when narrated. Include all planned scenes, transitions, graphics, sound and ending. Check representative heroes alone and in context. Resolve blockers such as missing media, a misleading mechanism or broken sync. Inspect only the required isolated views and affected ranges. Resolve all prerequisite scores now. Reserve exact playback checks for the cut.
2. **Share one playable review copy.** Render the complete timeline at its intended speed. Preserve prior versions and the approved master. Verify duration, picture coverage, sound and sync. Link the MP4 and record its SHA-256, timeline revision, audio and scene versions, and any known limitations. For Remotion use [full-review](../../content-studio-video/animation/videogen/render/SKILL.md). For Blender, assemble the current shots in timeline order with continuous sound. The review file stays outside delivery and publication.
3. **Watch and listen together.** Have the creator review the full cut at normal speed. Wait for feedback before detailed fixes unless the creator explicitly delegated that review. Record who reviewed which version, timecodes, narration and pacing decisions, unclear explanations, and objects or scenes to add, replace or remove. A request to review together reserves this decision for the creator.
4. **Resolve the story first.** Revise narration, timing, shot order and the object inventory before refining retained parts. Regenerate affected cues and invalidate stale evidence. After structural changes, repeat the full review. Reuse verified unchanged ranges when the picture, sound and timing still match.
5. **Refine and verify.** Run the [object and action checks](../../content-studio-video/review/critique/references/object-scoring.md#production-checkpoints) and applicable scene reviews, fix affected ranges and recheck joins. Preserve the 4.5/5 minimum on every applicable visual axis. Verify the exact revised master at normal speed with sound, timecoded evidence and fresh scores. Publication requires separate authorization.

## Present the plan for review

Use this structure for every video route. Select only the steps needed for the request, and keep the exact method and argv in the linked editable plan.

1. **In order** — Name the prerequisite and the output it produces.
2. **Parallel after step 1** — List independently runnable steps as nested bullets. Include each output and estimated time.
3. **Human review · [Checkpoint]** — Link the artifact and state what the editor should approve or change. Say what starts after approval.
4. **Resume** — Continue from the approved revision. If the stage ends in a handoff, name the input the user supplies to start the next stage.

## Benchmark interpretation

`profile` runs at most two seconds of decode and Lanczos scaling on a representative source, with a 90-second timeout per run. This is a planning probe, not an image-quality result or a sustained encode benchmark. It does not modify the source. The extrapolated decode/Lanczos hours omit writing and encoding; avoid presenting them as delivery time. CPU/GPU thermals, codec, storage speed, frame size and model choice can change sustained throughput. Report the sample and planned used duration alongside every estimate.

AI upscale time is **unknown** until a short model pilot on this machine. Time a representative preview, compute seconds per frame, then rerun `profile` with `--ai-seconds-per-frame`. The existing upscale comparison preview has a three-second minimum and can itself be costly on a slow backend; keep a clear precheck time budget and leave the estimate unknown if a pilot is impractical. Extrapolate over **used** timeline frames, include staging and encode overhead separately, and consider slower sustained throughput. Existing [upscale guidance](../../content-studio-video/edit/clip-edit/references/upscale.md) includes historical 2–12+ hour examples from a specific GPU; these are not machine-specific promises. Prefer source preservation or Lanczos when AI previews do not show a quality-gated improvement. Do not auto-upscale HDR/DV; first decide and review the tone map.

For color, use `enhance analyze` and representative source-linked frames before planning a correction. Compare a bounded candidate with the untouched source; assess temporal consistency and side effects. `SKIP` clean footage. For streaming frame review, use a disposable local preview or a small bounded frame sequence with timestamps, plus saved key frames or a short clip for later verification. A stream alone cannot prove the delivered export.

## Temporary file cleanup

- **At precheck**, give the run a dedicated scratch location and record the output and temp volumes. On Windows use `$env:TEMP\content-studio\<task-id>\<run-id>` and pass its absolute path to the tools that generate scratch. Estimate headroom from the selected render route and concurrent jobs.
- **During production**, check free space before full renders and whenever a proof or candidate is superseded. Keep the comparison clips, key frames, logs, and reports needed for review or recovery. Clear rejected candidate encodes, redundant bundles, extracted frame sequences, and other reproducible scratch once you verify that active processes, resume records, editable projects, and retained evidence have stopped using them. Keep the latest resumable state while a render is active.
- **At delivery and after an authorized upload or archive**, verify the final export and keep required evidence with the draft or archive. Clear the remaining obsolete scratch for that run as soon as the dependency check passes. Retain source media, reusable assets, and the exact master and editable package until any intended local offload has a verified, restorable backup. Review, delivery, and publication are each opportunities to clean up the scratch that has become unnecessary.
- Resolve and verify deletion targets within the run's own scratch scope, including reparse points on Windows. Use native literal paths for removal and Git's worktree command for a clean, disposable registered checkout after its contents are accounted for. Record reclaimed bytes and any large files retained for a named dependency.

## Review and execution commands

```powershell
python <skill>/scripts/preflight.py --folder <draft> review
python <skill>/scripts/preflight.py --folder <draft> approve --note "User approved plan and route choices"
python <skill>/scripts/preflight.py --folder <draft> verify --phase start
python <skill>/scripts/preflight.py --folder <draft> set --id S03 --status done --evidence "rough-cut/review.mp4; user reviewed"
python <skill>/scripts/preflight.py --folder <draft> verify --phase complete
```

After a plan edit, `verify` fails until the revised plan is approved. Reapproval resets the step checklist; prior evidence may be reattached only after confirming it still satisfies the revised step.
