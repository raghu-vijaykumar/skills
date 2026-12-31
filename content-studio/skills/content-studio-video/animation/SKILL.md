---
name: content-studio-video-animation
description: Route code-driven video authoring, rendering, validation, and approved 3D assets.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-animation

During planning, use the [asset library](../../content-studio-asset-library/SKILL.md) before creating visual assets. Search local versions first, then free sources. Reuse a verified fit or adapt it. Require 4.5/5 per applicable criterion and a documented search miss before any new generation.

For every authored animation, including direct calls, use the [mandatory authored review](../../content-studio-workflow/references/authored-review.md). Before approval, inventory each assembly, part, joint and movement and generate the rubric with preflight's `rubric` command. At proof and master, submit the raw evidence through the checklist. Every applicable rating must reach 4.5/5 independently. Resolve defects through bounded approved repairs or leave the review open. Never close a step with a summary note.

For evidence-led STEM stories with a continuous camera world, use the [cinematic documentary](cinematic-documentary/SKILL.md) route. Its new projects generate measured word cues; use those onsets for visual changes and review the full rendered film.

The [Blender director guide](blender/director.md) turns a brief into a reviewable shot proposal inside this existing animation route.

For authored animation, register independent foundation findings in `design_screen` at intake. Resolve each failed or uncertain comparison before approving identity sheets or drawing details. Then review the [illustrated storyboard PDF](../planning/styles/SKILL.md#illustrated-storyboard) with the creator. Generate [multi-panel sheets](../planning/styles/SKILL.md#multi-panel-storyboard-sheets) by default. Use [timed frames](../planning/styles/SKILL.md#show-the-change-between-frames) for each visible change. Include action, camera, sound onset and tail, silence and the handoff to the next scene beside the spoken lines. Keep it current at the same path. For narrated work, then validate and produce the complete narration audio. Give the editor the playable track for listening approval before authoring visual scenes. Update that PDF and the cue clock from that approved voice, then pass the [isolated likeness, rig, motion and shot gates](../../content-studio-workflow/references/identity-review.md) before you [review the full cut](../../content-studio-workflow/references/planning.md#first-full-cut) with the creator. Resolve changes to the narration and object list before optional polish. Rescore the revised shots and exact master. A changed voice requires renewed listening approval and visual retiming.

Use [blender-fk-fixture](blender/README.md#fk-engineering-probe) only for independent tool qualification. Never attach its results to a cast member. Real binding at S02R requires live S02A evidence and a reviewed method. For the standalone Humanoid body, use [blender-fk-candidate](blender/README.md#reviewed-fk-candidate). Pin every model source before approval. Keep S02R open for the actual character tests.

At S02A for a neutral Humanoid study, run [blender-humanoid-audit](blender/README.md#neutral-body-study) and inspect front, side, rear, three-quarter and individual hand views. Keep open sockets, clothing, finger anatomy and identity individually reviewable. Require design clearance before rigging.

For an isolated editable head use the [Blender portrait study](blender/README.md#isolated-portrait-study) and `blender-portrait-audit`. Compare front, three-quarter and profile renders with the same design before rigging. Fit a fixed-mesh camera using landmarks outside the suspected defect. Compare proposed shape changes on all frozen views. Inspect both the rest surface and evaluated geometry at the target frame. Recheck uncertain angles with alternate anchors. The mesh report cannot pass identity or animation.

Approve pose-independent model traits at S02A. Reuse the versioned model across actions. Inspect deformation at S02R, then acting, anatomy, contact and physics in each action. Use the model for drift. Only explicit staging can require a particular pose.

Run `python blender/scripts/audit_roadmap.py --output <report.json>` before updating the [Blender README showcase](blender/README.md); it validates every score record and decodes all selected GIFs.

Use [videogen](videogen/SKILL.md) for Remotion projects and the [headless Blender route](references/blender-art.md) for original 3D props, characters, environments, and visual treatments. Use [engineering 3D](engineering-3d/SKILL.md) for authored cutaway assemblies and the [Blender preview tool](engineering-3d/references/headless-preview.md) for representative object states and frame cost before scaling up. The Blender catalog is planning guidance; its 94 upstream skill names do not imply 94 renderers. Choose a visual representation for each teaching beat, preview hero elements alone, then verify in the narrated render. All production edits require the workflow precheck and rendered review.

For cinematic explanations, storyboard the environmental context, subject travel, camera move, and physical response together. Use wide, side, and detail views where each adds information; carry visible movement through the shot so a still hero does not stand in for an animated mechanism. Test start, middle, and end frames and a playable passage of each important move, then verify the same motion and narrated handoff in the exact master.

For an approved Blender shot in a code-driven video, use the [hashed videogen handoff](blender/README.md#reviewed-videogen-handoff). Its generated scene records the MP4, rights note, narration cue, and exact start frame. Review the composed output and score every full gallery candidate before selecting a README GIF.

For a reviewable Blender asset, run the [screenshot-backed QA pass](blender/qa-review.md) on the saved scene and scored output. Inspect its captures before entering a visual verdict; a technical pass alone leaves the verdict at `REVIEW`.

For 2D, 2.5D, 3D and hybrid work with authored heroes, use the [per-part and per-action review loop](../review/critique/references/object-scoring.md#production-checkpoints) at narrated proof and exact master. Carry the inventory from the storyboard into both reports. Fix gaps with bounded rerenders and rescore the same actions.

For approved multiview shape tests, use [cloud render](cloud-render/SKILL.md) after reference clearance and before rigging. Recheck every angle before promotion.

Separate [reference readiness, model quality and motion](../../content-studio-workflow/references/identity-review.md#reference-readiness-before-shape-generation). Revisit every tracked issue on the assembled 3D model at 4.5 before rigging.

## Reusable characters

Follow the [component workflow](../../content-studio-workflow/references/identity-review.md#editable-characters) for every character. Start from an existing version, template or one isolated reconstruction. Inspect the underlying body, separate movable pieces and test the assembled likeness and every applicable component at S02A before rigging. Keep diagnostic candidates out of the production library until reviewed.
