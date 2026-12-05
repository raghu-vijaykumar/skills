# Reconstruct a narrated motion reference

Use a full reel or finished video to develop a repeatable method for a new subject. Keep reference picture, original narration, graphics and sound in the analysis workspace. Author the candidate from its own script, assets, voice and effects. Asset titles and layer names are for the project. Use the reference's readable pacing and composition to decide what belongs onscreen.

Begin before a candidate exists. Run `python scripts/survey_reference.py --reference SOURCE --out NEW_PRIVATE_FOLDER` for complete-duration inspection windows, likely cuts, source hash, and an editable actor inventory template. Optional `--region NAME:LEFT,TOP,RIGHT,BOTTOM` flags motion separately in named parts of the square viewing canvas. This pass samples at 8 fps. When a gesture, fall, or switch happens between tiles, trace the relevant frames at their native cadence.

After a long narrated master exists, run `python scripts/survey_narrated_master.py --video MASTER --events word-sync.json --out NEW_REVIEW_FOLDER` to inspect one requested frame at every narration beat. Its contact sheets expose repeated visual-treatment weaknesses across chapters before expensive part-by-part fixes. Record observed patterns and source hashes, then move to native-resolution action and object evidence; the broad sheet is not a score or frame-accurate motion proof. If the event file is bound to an older master, use `--allow-stale-cues` only when the survey is explicitly labelled broad and verify timing separately.

## Checklist for each source and result

| Pass | Evidence to record | Completion criterion |
| --- | --- | --- |
| Source coverage | Exact file hash and duration, complete shot list, independently aligned spoken-word timestamps and regional frame traces | Every reference interval is surveyed. Step through consecutive frames at busy moments, including captions, actor poses, small props, bursts, camera moves and transitions. Label uncertain or obscured details. |
| Object and action inventory | Source in and out, named hero and secondary actors, start and end states, z-order and masks, action and timing, expression and gaze, typography, palette and lighting, sound cue, evidence frame | Split shots at every meaningful change. Record continued motion, swaps, entrances and exits. Track the same actor across a handoff. A motion score or a chapter midpoint does not identify the action. |
| Script and voice | An original spoken line for each beat, spoken-word onset and end from the selected audio, and a read-through | Start with a concrete hook, then make the object, action and consequence audible. Rewrite a wordy or flat phrase before speed-fitting. Check pauses, emphasis, natural delivery and audible sync. Keep raw voice and measured cues together. |
| Asset construction | Layered hero and prop assets with provenance, axes and pivots, expression/gesture poses, independent controls and isolated hero evidence | Draw separate silhouettes, screens, faces or parts. Use 2D paths for flat mechanisms, a rig for joints and expressions, and editable 3D when the shot needs load-bearing depth or perspective. Check contact, occlusion and held states. |
| Word choreography | Each audible word mapped to a visible event and a caption cue, with an actor and concrete change named | Use action words and emphasized nouns for entries, impacts, transfers, feature reveals and emotional turns. Connect short words with an intentional ongoing motion, an expression or an editorial cue, and name the continuity. Review caption-only emphasis separately from meaningful motion. Treat pauses and breath windows as authored holds. |
| Composition and mix | An isolated action render, a narrated shot render and boundary evidence across adjacent shots | Verify the mechanism with a fixed camera first. Apply framing, focus, layer order, typography, movement easing, cuts, expressive poses and original effects on the audio clock. Inspect onset, impact and settle at delivery size, then play with sound at real speed. |
| Exact comparison and revision | Full-range beat map, paired review, ranked action omissions, native-frame evidence and fixed-render rechecks | Use consecutive frames around cues and cuts. In a dense shot, compare [named landmarks](frame-tracing.md) for the same arrival, action and result across both edits. Look for edge clips, occluded hands, misplaced focal words, late props, lost identity, frozen expressions, audio masking and missing micro-actions. Diagnose, change, render and retest. Track structural coverage separately from observed motion and creative similarity. |
| Object quality | [Object scores](object-scoring.md) for paired hero and supporting actors, with before/after render evidence and a ranked list of retests | Retest deficits in form, material, staging, mechanics, timing and continuity. An improvement in one axis does not close a deficit in another. |

For a private experiment the author can run the creative comparisons without asking the requester to act as the editor. Follow the production precheck when the task is a production edit. Publication has its own authorization.

## Reuse the production plan across visual presets

- Keep the research, narration, word clock, stable actor IDs, rig targets, state changes, handoffs, and retest criteria together. Use real-world photos and observed or documented action when beginning without a video reference. This includes photos of specific people for cartoons and caricatures.
- A visual preset owns shapes, textures, linework, shading, palette, and the matching geometry for its rig targets. Rebuild those layers for a different look, such as cel shading or pixel art. Use the [word choreography runtime](../../../animation/videogen/scene-authoring/references/word-choreography.md) to sample the same action channels for each render. Recheck posing, material, contrast and staging at delivery size.
- The editorial treatment owns the pacing. Rapid Take expects a visible cue from each spoken word and strong focal color. Core Explainer uses the same assets and frame clock for deliberate state changes and readable holds.
- For a private automated pass, diagnose and rank deficits from the exact render, revise the affected assets or cue ranges, then rerender and score those actions in context. Record remaining deficits and their evidence so a next pass can resume. Use the same loop inside successive chapters for a long-form video, and check handoffs across chapter boundaries in the final master.

For a timing deficit, map the first visible action and its contact or settled
state in every cut. Compare the motion interval and the offset from the
spoken cue independently. A prop can enter on its word and still take too
long to land. Use the [landmark evidence](frame-tracing.md) when retesting the
action and its subsequent reading hold.

## Inspect the word clock

Store a private JSON plan with `fps`, `durationFrames` and contiguous half-open `shots`. A shot has `startFrame`, `endFrame`, `asset`, `emotion`, `inventory`, `script` and `words`. Each word has `text`, `startFrame`, `endFrame`, `actor` and `action`. Give each word its own onset frame. The runtime caption also takes a `line` number so it can accumulate a short readable group. Use the final narration's frame clock; if only provider offsets are available after retiming, label them estimates until playback or alignment verifies them.

Set `"style": "rapid-take"` at the plan root for Rapid Take. Its words also require `cueKind`. Use `object` for an independently animated prop or mechanism, `character` for acting, `continuation` for a specified next state in an ongoing action, and `editorial` for a meaningful framing or cut cue. This distinguishes a planned visual cue from caption highlighting. The audit records the declared kinds. Verify that the rendered actor actually does the named action. `artPreset` can label the visual treatment and has no effect on cue validation.

```text
python scripts/audit_word_cues.py --plan word-plan.json --video candidate.mp4 --out word-review
```

For a new art preset, add `--same-cues-as previous-word-plan.json`. The audit fails if the shot ranges, spoken words, frames, caption groups or actor/action bindings drift. `cue_sha256` records those fields and `artPreset` records the chosen artwork. Compare the actual narration and visible action as part of the rendered review.

Omit `--video` for a structural check during authoring. With a render, the tool compares the preceding frame with each of the first four frames of the word, stopping at the next cue or shot. The strongest change supplies the comparison tile so a one-frame impact remains visible in the audit. Rapid Take measures per-pixel color channel changes as well as brightness shifts, so it can flag a visual accent that changes hue at the same brightness. Use `--region LEFT TOP RIGHT BOTTOM` to focus the full audit. Inspect low-motion cues and the state changes shown on their before/after tiles. Joint movement, flicker and a moving camera may register as change. Compare the relevant native frames and audio before calling an action captured.

For selected onsets, pass `--target-regions targets.json` with
`{"targets":[{"frame":123,"region":[0.14,0.35,0.62,0.54]}]}`. Each frame is an
exact word onset. Give its actor an independent region that covers the
relevant travel and excludes unrelated motion and captions. The audit reports a
target percentage and strongest frame alongside the regular measurement and
writes cropped `targets-*.jpg` sheets. These are downscaled triage images.
Review tiny movements, occlusion, and held results in a native frame trace.

## Transfer the method to new subjects

Reuse camera, rig and cue plumbing. Choose actors and actions that explain the new story. For a keyboard, the word “press” could lower a keycap and move a linkage, “contact” could close the circuit and light a trace, and “release” could return the cap while preserving the closed/open state change. For an optical mouse, use a lit surface, sensor samples, a motion vector and cursor movement across successive words. Carry the same object through the relevant detail shots and verify the visible result before adding decoration.
