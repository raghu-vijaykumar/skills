---
name: content-studio-video-scene-authoring
description: Author Remotion teaching scenes with reusable runtime components.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-scene-authoring

Use the [asset library](../../../../content-studio-asset-library/SKILL.md) before building visuals. Read reviewed paths from `CONTENT_STUDIO_ASSETS` by subject. Keep each applicable rating at 4.5/5 or above. A missing or changed asset requires a new review.

Before production edits, complete the mandatory `content-studio-workflow` precheck with the exact method, script, outputs, estimate, and review criterion. Use the shared `../runtime/` components and project scene source. For each beat choose a clear representation, frame a hero element alone, and inspect a detail shot before viewing the narrated scene. Review at delivery size; do not claim a new renderer or asset exists without checking.

For Core Explainer video beats, consider the source-neutral [motion primitives](../runtime/components/motion-lab/README.md) when a kinetic headline, chapter path, or layered system view clarifies the mechanism. Compose them with scene-specific visuals; the private reference used to develop them is not a bundled asset.

For a reusable illustrated presenter, use the [2D presenter rig workflow](references/presenter-rig.md). It covers drawing face layers from a reference, saving a local profile, keying gestures and speech to a scene, and checking the rendered result.

For a motion reference, use the shot breakdown in the motion primitives guide. Plan subshot cuts and actor actions at frame precision. Animate the mechanism in separate geometry or rig layers, then prove the state change in a fixed-camera preview before adding camera, typography, or score.

For word-level motion, start from the [full reconstruction checklist](../../../review/critique/references/reconstruction.md). Use [word choreography and art presets](references/word-choreography.md) to compile actor actions on the speech clock and render them with replaceable artwork. Update the clock when narration or cuts change.

When the number of items teaches the idea, build the repeated units separately and hold the wide view long enough to see their organization. Bring one node, group or path forward when its role changes and carry the same identifying cues into the detail shot. Animate the same state used for its label or count. Check the foreground edges in the wide view, the smallest legible label at phone size and the single action that should remain visible when many units move at once.

## Setting, detail and camera

- Apply the [default portrait layout](../../../SKILL.md#default-portrait-video-layout) while framing each portrait shot. Use the shared `Title` and `Captions` defaults or match their top anchors in a custom scene. Inspect the longest cue and closest framing together before a full render.
- Establish a recognizable setting when it matters to the story. Use the wide shot to locate the main object and plan the [environment cues that carry into the close-ups](../../../review/critique/references/3d-scene-scoring.md#environment).
- Pick the environment, working object, and teaching accent colors together using the project's visual direction. Preview the opening and a key close-up with the real overlays at delivery size. For a palette revision, compare matching shots and verify that the accent still identifies the same state or action.
- When the opening refers to a specific object or part that could be mistaken for another, make it recognizable in the opening shot and identify it by the first spoken reference. Pair a plain-language label with selective lighting, an outline, a pointer, or another highlight that follows the actual geometry. Check the first frame and the spoken cue at delivery size. The viewer should be able to pick out the named object while its shape and working detail remain legible. Clear the highlight once attention moves elsewhere.
- For each explanatory beat, record the camera target (the named part or feature), the word or phrase that cues it, the detail the viewer must see, and the hold through the action. Keep the current view when the detail already reads. Otherwise use a closer view, a better angle, an exposed layer, or a cutaway.
- Let a move lead the spoken cue when viewers need time to orient. Have the target readable at the cue, then hold it through the visible action and result. Check size, contrast, and occlusion against the final overlays. Keep adjacent parts in frame when their relationship explains the result.
- Give each move an explanatory job. Push in to reveal a small connection, track a moving part or flow, arc to reveal depth or an obscured surface, and pull back to show the larger consequence. Use a matching cut when it explains the relationship more clearly. Carry a recognizable part, landmark, or flow path through the move and settle on the detail long enough to read it.
- Keep narration captions and labels readable through camera changes. Review the wide, detail and return views at delivery size and normal speed, including what is visible before, during and after a move.

When an object crosses a cut, preserve its identifying geometry, label, and current state through the cut. Use separate controls for the camera and the object's state. Compare the adjacent pictures with the [seam sheet](../../../review/critique/references/frame-tracing.md) and inspect the full motion on both sides before scoring continuity. For a staged reveal or branching route, map named landmarks for the movements that explain the transition.

Run the [object review loop](../../../review/critique/references/object-scoring.md#production-checkpoints) on narrated proofs and the exact master, using motion footage, real photos or a reviewed design as applicable. Compare the onset, impact, and settle of each important action. Repair missing retries, handoffs, and state changes before polishing the frame. Verify improvements using the same actor IDs and mapped beats.

For composite heroes, score the visible construction parts and the assembled silhouette at both detail and story scale. Keep a hand visibly connected to a person or establish a clear point-of-view crop. Inspect the complete interaction through the camera change so a limb cannot appear detached or vanish without a motivated cut. On the exact master, run the [temporal scan](../../../review/critique/references/object-scoring.md#production-checkpoints), inspect every flagged frame and slower shimmer, then rerender and rescan any fix. A 4.5 review is provisional if a delivered frame contradicts it.

Register a one-frame audit composition that accepts an object ID, named action state, camera direction, target and distance. Use `orbit-proof` to render front, right, back, left, above and below for every physical hero and its independently moving parts. Review rest, onset, contact, maximum travel and settled states. Check pivots, rotation direction, mesh clearance, attachment and occlusion before the narrated camera move. Review the film's actual wide and detail framing separately. If an unseen back or underside is intentionally unfinished, record that limit and keep its score open when it can appear in the final camera.

Build environmental responses on the same scene clock as their cause. A hull should displace water at its waterline; a submerged rotor should bend the current or leave a wake; fire should change nearby light and smoke; moving parts should cast consistent shadows. Render cause-on, cause-off and settled comparisons, then inspect their native-speed transition. Score water, fire and atmosphere as scene actors under the [detailed rubric](../../../review/critique/references/object-scoring.md#detailed-visual-review-for-new-films). A background that hides, contradicts or fails to react to the teaching object remains open even when the object model passes.

When a reference movement needs to carry over, use the critique skill's [frame trace and object tracks](../../../review/critique/references/frame-tracing.md). Feed verified screen-space displacement into original actors. Give fades, masks, object replacements, and track-loss gaps their own authored actions and retest them in consecutive rendered frames.

For a new idea, follow the [Rapid Take chapter workflow](../../../planning/styles/rapid-take/references/rapid-take.md#from-a-new-long-form-idea) for fast word-driven stories or the [frame-indexed Core Explainer route](../references/idea-to-explainer.md) for deliberate mechanism walkthroughs. Replace any archetype whose geometry, interface, or action is too generic to explain the actual claim. Preview hero elements alone, then in narrated context, and record native-size rendered evidence.
