# Workflow precheck plan and benchmarks

Repeat `--method <timeline-method-id>` on `profile` for the current method choices. `system.json` records selected filters and encoders as `available`, `missing`, or `unknown`, along with audio streams, display rotation, sampled frame timing, and a full sample SHA-256. Set `method_id` on each production plan step that runs a selected method; plan validation refuses missing or unknown capability. Short timing windows can suggest VFR but do not prove constant timing over the whole file. Copy the current system report into a revised plan and obtain fresh review when method choices change.

The draft stores `.content-studio/preflight/system.json`, `plan.json`, `approval.json`, and `checklist.json`. `plan.json` is editable before review. Its `steps` array determines the checklist after approval; each step has an ID, title, route, output, acceptance criterion, and `required` flag. Keep source review and the stage's required final review step. Add, reorder or change other steps to match the user's workflow. Do not include passwords or unpublished personal data in the plan.

```powershell
python <workflow-skill>/scripts/preflight.py --folder <draft> profile --sample <video> --planned-minutes 10
python <workflow-skill>/scripts/preflight.py --folder <draft> init --kind edited --stage source-prep --category travel --project <id> --goal "..." --input "..." --deliverable "source review and originals for manual edit"
python <workflow-skill>/scripts/preflight.py --folder <draft> review
```

For raw sources, `content-studio-video/source/preprocess/scripts/prepare_clips.py` now forces analysis-only mode. It writes source hashes, media and blur evidence under `.content-studio/analysis/source-review/`, with no enhanced clip export. Carry any selected permanent source change into the later delivery timeline after mapping it onto the manual edit. For a supplied manual edit, start a new plan with `--stage edited-render`; diagnose requested methods, build one delivery timeline after plan approval, obtain separate human approval of the resolved timeline and voice/effects, then render once. Unsupported timeline methods must stop before export. `init` defaults edited work to `source-prep`. Before approval, replace generic routes with the selected operation folder, method ID, exact `command` argv array for each executable workflow step, inputs, outputs, estimated time, fallback, and acceptance/review criterion. The runner rejects any command or argument change from the approved step. The plan includes confirmed global/category/project memory preferences from the shared private database, or an explicit absent-database state. Edit `plan.json` after `init`. If a representative AI preview later measures 2.5 seconds per frame, rerun `profile` with `--ai-seconds-per-frame 2.5`, copy the updated system report into the plan, and present the revised estimate for review. A new `system.json` alone does not update or reapprove the plan.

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
