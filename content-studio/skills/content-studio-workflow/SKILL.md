---
name: content-studio-workflow
description: Profile a Content Studio draft, agree an editable production plan and checklist with the user, then run a resumable workflow after mandatory human review.
---

Every new reel, Short and long-form video includes music by default. For each new video or audio production, search the live [YouTube Studio Audio Library](https://www.youtube.com/audiolibrary) for music and relevant sound effects. Use only this library for added tracks and effects. Follow the creator’s explicit sound direction, including silence, and preserve existing approved mixes. Keep isolated stems clean. Follow the [music and SFX workflow](../content-studio-video/audio/music/SKILL.md) at intake, on the timeline and during exact-master review.

Shorts · [Gate](../content-studio-video/review/critique/references/artifact-scoring.md#shorts) narration, virality and video quality at ≥4.5 each before recording/rendering and on the exact master. For new 1080p HDR Shorts, target 12–15 Mbps average video bitrate and raise it if quality drops.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.
# Content Studio Workflow

During planning, use the [asset library](../content-studio-asset-library/SKILL.md) before creating visual assets. Search local versions first, then free sources. Reuse a verified fit or adapt it. Require 4.5/5 per applicable criterion and a documented search miss before any new generation.

At I01 declare [sheet framing](references/identity-review.md#portrait-and-body-coverage) per character. Require matched full-body evidence at I02 and replay it before rigging. Limit [anonymous eye insert](references/identity-review.md#anonymous-eye-insert) review to one source-bound shot. Require the complete design for any recurring actor. At I02 share only identical background silhouette inspections and retain each identity decision separately. Read-only excerpts require a pinned proof and ledger within the original diagnostic windows. They cannot launch a workflow command. At I02 resume outstanding panel criteria from current review drafts. Require human decisions bound to identity, sheet and evaluator before advancing. Limit every film repair to its own target’s approved preview range, including identity and specialist retries. At I02 and S01I follow the grouped reference checks in `resume.work.packets`. Resolve likeness across the drawing before detail work. Register independent visual findings in `design_screen`. Follow `correct` and `collect` before detail work. A screen cannot approve a drawing. Keep decisions separate for each character. At S02A compare matched facial contours across characters before rigging. Missing traces and identical geometry block progress until resolved. Distinct contours earn no likeness credit. Verify whole likeness, proportions, silhouette and style across the character's matched asset views before scheduling detail reviews or repairs. Redraw a mismatched design first.

Approve pose-independent model traits at S02A. Reuse the versioned model across actions. Inspect deformation at S02R, then acting, anatomy, contact and physics in each action. Use the model for drift. Only explicit staging can require a particular pose.

Apply [incremental review](references/incremental-review.md) to every rubric, including direct calls. Bind each check to its inputs and dependencies before approval. Reuse only verified observations at the same scope and revision. Keep each applicable score at least 4.5/5. Escalate unresolved checks.

For authored videos, run the [mandatory scene review](references/scene-review.md) before recording or production. Use separate writing and image passes. Run `storyboard-review --prepare`, fill in evidence and run `storyboard-review`. Require 4.5/5 per applicable rating on the current illustrated PDF, then obtain the creator decision. Repeat after changes. Playback and first-viewer evidence are separate proof and master requirements.

For every authored animation, including direct calls, use the [mandatory authored review](references/authored-review.md). Before approval, inventory each assembly, part, joint and movement and generate the rubric with preflight's `rubric` command. At proof and master, submit the raw evidence through the checklist. Every applicable rating must reach 4.5/5 independently. Resolve defects through bounded approved repairs or leave the review open. Never close a step with a summary note.

Declare Shorts with `init --shorts episodes.json`. Require `verify --phase before-render` before recording and export.

## Background processes

Run noninteractive Windows tasks without opening terminal windows. Set `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)` on each Python `run` and `Popen` call for background tools, including FFmpeg, FFprobe, per-frame checks and generated project scripts. New console settings are per launch. Hiding the parent or redirecting output alone does not hide its children. Use `windowsHide: true` in Node and `Start-Process -WindowStyle Hidden` in PowerShell. Preserve logs and exit codes. Keep user-requested interactive tools visible.

## Planning

For every video, apply [HDR preservation](references/planning.md#hdr-preservation) before selecting tools. Inspect originals alongside the supplied edit, require an HDR-capable path through every stage, and probe the delivered file. An SDR proxy or preset never authorizes SDR conversion.

Use `init --kind album --page-size <width>x<height><unit>` for [photo albums](../content-studio-photo-album/SKILL.md). Benchmark a representative photo page and include the page plan in the reviewed revision.

For creator-led vlogs, speak in first person from inside the visit. Use I for personal observations, we for shared experience and direct invitations to the viewer. Use the source conversation as evidence. Say what caught your eye or ask the actual question instead of reporting that you discussed it. Keep other people's opinions, offers and product claims attributed. Never invent a reaction or force a pronoun into every sentence. Review every line, including reused takes, in the original language. Apply a different perspective only on explicit direction.

Author one complete thought per natural take before assigning visual windows. Keep related sentences together across cuts. Give split cues the same contiguous `paragraph` ID. Start a new ID only for a completed topic. Never space sentences evenly over footage. Listen to the actual joins. Allow up to 0.9 s within a thought and at least 1 s between topics. Move cuts or revise the paragraph if it cannot fit at natural speed.

Repeat `--method <timeline-method-id>` on `profile` for selected methods. The source report records every audio stream, display rotation, sampled frame timing, and a full SHA-256; the capability report distinguishes available, missing, and unknown FFmpeg components. Set `method_id` on each production plan step that runs a selected method; plan validation refuses it unless the matching profile capability is available. A listing is planning evidence, so a bounded preview and the exact output still verify the actual graph.

For text-first LinkedIn work, `preflight.py profile --social` and `init --kind linkedin` create a media-optional plan. Review sources and rights, the angle and format, copy and visual draft, and the exact final package. The LinkedIn skill records those decisions against hashes; publishing still requires separate authorization.

Before any Content Studio editing or production, run the integrated precheck in `scripts/preflight.py` for the target draft. Profile the current machine and representative media, including bounded decode/Lanczos measurements and honest AI upscale estimates. Raw camera input defaults to `--kind edited --stage source-prep`: order and analyze originals without permanent enhancements, then stop for the user's manual edit. Use the existing camera folder itself as the Kdenlive import folder. Number retained originals in place, preserving the original filename after the sequence number. Do not create a separate `Kdenlive-Import` folder, copies, hard links or symlinks by default. Leave existing import folders untouched. Review relinking before renaming media already used by a project. Link the actual media folder and `.content-studio/_timeline.csv` at handoff. A supplied manual render uses `--stage edited-render` for only requested continuation. The edited-render route builds a delivery timeline after plan approval, seeks separate human approval of its exact revision and voice/effects, then renders the supported edit once. Refuse unsupported timeline operations before export. Draft an editable plan naming each operation, method ID, exact script command and arguments, inputs, outputs, time estimate, fallback, and review criterion. Show the full plan to the user, incorporate requested changes, and obtain explicit human approval of the current revision. This review is mandatory and cannot be skipped. Read [precheck planning and benchmarks](references/planning.md).

For each new video, show the [compact theme gallery](../content-studio-video/edit/motion-graphics/references/themes.md) during intake. Let the creator select one of ten themes or skip graphics before any graphics are authored. Record the choice per video in the plan. Honor explicit choices and graphics-free work without another prompt. Theme selection can wait until the graphics stage for source-only work.

For every video plan, resolve and record the creator's [watermark choice](../content-studio-video/SKILL.md#video-watermark) during intake.

For authored video, review [one illustrated storyboard PDF](../content-studio-video/planning/styles/SKILL.md#illustrated-storyboard) with exact narration and low-resolution frames from [multi-panel sheets](../content-studio-video/planning/styles/SKILL.md#multi-panel-storyboard-sheets) by default. Update that same file after every change. Follow the [identity and render gates](references/identity-review.md) before [a complete first cut](references/planning.md#first-full-cut) with narration when applicable. Score every prerequisite before dispatch. Schedule creator feedback before optional polish. Keep the review copy separate from the exact master.

Plan [temporary file cleanup](references/planning.md#temporary-file-cleanup) during production, at delivery, and after release. Check free space before a long render and clear confirmed obsolete scratch at each checkpoint.

For a draft under a channel with [Published Video Insights](../content-studio-video/planning/video-insights/SKILL.md), `init` records the channel note path and hash in the plan. Read that note and relevant published-video notes before making story or edit suggestions. Cite the supporting published IDs and apply a suggestion only through the reviewed plan and timeline. Do not copy the insight history into the draft.

After approval, `preflight.py` generates the exact step checklist from the reviewed plan. Run `verify --phase start` before editing, update each step with evidence, and run `verify --phase complete` before package approval. A plan edit invalidates approval and requires another human review. The lifecycle checklist and publish authorization remain separate gates. Direct specialist editing calls also start here.

For every proposed enhancement, keep one issue record through the checklist:
identify the source-linked problem and baseline, set a measurable or human
review criterion, compare a bounded candidate with leaving the source alone,
and record `SKIP`, `FIX`, `REVIEW`, or `UNSUPPORTED` plus rejected alternatives.
After a `FIX`, inspect the affected range in the exact delivered output and
recheck side effects. A failed final check returns to a bounded candidate or
`REVIEW`; never treat a preview or encode success as closure. Diagnostic
findings such as intentional black or silence can close as reviewed `SKIP`.

For authored hero animation, include the [object checkpoints](../content-studio-video/review/critique/references/object-scoring.md#production-checkpoints) in the proof and final steps. List the exact scorer commands, inventory and report paths, and a bounded rerender budget. Require the per-ID results and open retests in the step evidence.

For authored 3D scenes, include the [scene rubric and feedback loop](../content-studio-video/review/critique/references/3d-scene-scoring.md) in the same proof and final steps. Record the setting, interaction, hero and shot IDs, the `score-artifacts --render` commands, and the paths to the issue evidence and retest reports.

Present every user-facing video plan as concise numbered bullets in dependency order. Group independent work under **Parallel** and name any shared prerequisite. Mark each **Human review** with the artifact to inspect, the decision needed, and the step that resumes afterward. Link the editable plan with exact commands and keep each bullet focused on the work and its result. The [copy-and-edit prompts](../../prompts/) use the same format.

Run `python content-studio/skills/content-studio-workflow/scripts/workflow.py --prompt content-studio/examples/vlog-workflow.json`. Each command step must declare `plan_step` matching an approved plan item, whose `command` argv array must exactly match the workflow command. The workflow stores durable step state under `.content-studio/workflow/state.json`, uses input/config hashes to invalidate stale steps, and retries transient command failures. `--resume` reuses successful steps; `--reset-step STEP` invalidates a step and descendants. `--status` shows progress.

Only explicitly configured commands execute. Each step can declare dependencies, a command array, output files, retries and `approval_required`. Approval checkpoints stop execution until a human supplies an approval record with the expected input fingerprint; do not auto-approve. Publication always requires separate explicit authorization and is not an automatic workflow step. Inputs and originals are never overwritten by this runner. Do not use shell strings, and do not store API keys or voice samples in the prompt.

Only for explicitly requested legacy stock review, an approved workflow plan may bind a `shot-sfx-select` step to the exact `content-studio-video-stock-library/scripts/library.py suggest-sfx` argv. Supply a reviewed edited-shot manifest with situation tags and audio context, then store its JSON proposals as an output. The selector skips dialogue and natural sound, requires passed sound identities, and excludes reference-only effects in delivery mode. Treat proposals as an editor review checkpoint; converting a cleared proposal into an `sfx` timeline cue requires separate timing and mix approval. See the [stock selection contract](../content-studio-video/stock-library/README.md#shot-aware-sound-effect-selection).

At S02A a [T4 cloud study](../content-studio-video/animation/cloud-render/SKILL.md) requires approved views, individual 4.5 scores, private upload authorization, a full-job included-unit budget and an owned release receipt. It cannot authorize rigging or film output.

An [isolated shape study](references/identity-review.md#reference-readiness-before-shape-generation) may track repairable reference defects for S02A. No open correction can pass into rigging.

## Reusable characters

Follow the [component workflow](references/identity-review.md#editable-characters) for every character. Start from an existing version, template or one isolated reconstruction. Inspect the underlying body, separate movable pieces and test the assembled likeness and every applicable component at S02A before rigging. Keep diagnostic candidates out of the production library until reviewed.
