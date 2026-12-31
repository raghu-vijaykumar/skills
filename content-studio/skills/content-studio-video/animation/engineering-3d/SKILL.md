---
name: content-studio-video-engineering-3d
description: Render approved engineering assets and authored Blender event timelines.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-engineering-3d

During planning, use the [asset library](../../../content-studio-asset-library/SKILL.md) before creating visual assets. Search local versions first, then free sources. Reuse a verified fit or adapt it. Require 4.5/5 per applicable criterion and a documented search miss before any new generation.

Use the [code-first 3D workflow](references/code-first-explainer.md) for a mechanism explainer that starts from an idea or a reference video. Carry stable IDs from the timed storyboard into the model sources, scene code, and critique evidence.

Before creating a reusable model for a channel, search that channel's `assets/3d/library/catalog.py` when it exists. Verify the candidate's exact ID and version, rights, source hashes, per-part review, motion proof, and known video uses. Pin the version in the draft asset lock; an experimental asset may be used only in a held proof, and a rejected asset must not enter a master. Keep the editable mesh, rig, textures and motion evidence in the channel asset library rather than this skill repository. A verified hash or passing mesh audit does not replace the narrated-shot and exact-master visual gates.

Run [headless previews and benchmarks](references/headless-preview.md) against an authored scene or the assembly builder. Choose start, action, and result frames to check the intended components, then use the actual render timings and frame sizes in the production plan.

For a camera move or moving mechanism that must keep specific parts in view, run the [camera framing audit](references/headless-preview.md#camera-framing-audit) across the full shot before committing to a long render. Name every part that needs to remain visible together. Use the worst clearance frames to choose bounded proofs, then inspect occlusion and overlay placement in the paced composition.

For a rigged hand, foot, wheel, hull or other mesh expected to touch another mesh, run the [full-frame mesh contact audit](references/headless-preview.md#mesh-contact-audit) on the same builder and action range. A good wrist target or isolated still cannot prove surface contact. Treat triangle overlaps and open/non-manifold targets as review failures; inspect the rendered interaction before scoring it.

For two moving sets of rigid parts, such as gear teeth and pinion staves, run the [moving mesh-pair audit](references/headless-preview.md#moving-mesh-pair-audit) over every frame of the action. It reports proximity and triangle crossings; it does not establish realistic tooth profiles, fluid response, motion quality or a passing visual score. Inspect the native-speed and exact-delivery render after fixing any flagged range.

Before production edits, complete the mandatory `content-studio-workflow` precheck with the selected method, exact script, output, estimate, fallback, and review criterion. Use `scripts/model_assets.py` to import approved geometry and `scripts/engineering_blender.py` for assembly separation and supported events from `scripts/engineering_timeline.py`. Author project-specific `bpy` code for other motion and validate its headless render separately. The CPU example uses illustrative geometry. Preview representative hero and detail ranges, then follow the [whole-film review order](references/code-first-explainer.md#workflow-in-order) before detailed fixes and delivery.
