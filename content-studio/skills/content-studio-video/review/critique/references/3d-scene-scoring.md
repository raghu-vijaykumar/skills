# Score authored 3D scenes

Review the finished composition at proof and exact-master checkpoints. Keep the [per-part object rubric](object-scoring.md#production-checkpoints) for construction and physical motion. This rubric adds the assembled environment, object–environment interactions, the hero in context, and the actual shot. Keep the setting, evidence and timing appropriate to the intended style, including schematic work.

## Environment

Use one `scene_environment` entry per distinct setting. Add a separate entry when a change in viewpoint or scene state could hide a weakness in that setting.

When the setting explains the mechanism, inspect the establishing shot and each close-up that depends on it. Before reading labels or listening to the line, identify the visible cues for place, scale and relevant conditions. For example, a door and mounting pad locate an outdoor unit at house scale, frost makes the cold legible, and a lit lamp locates the indoor unit in a room. Carry a landmark, surface or motivated light source from the wide view into each detail shot. A schematic handoff can show an enclosing shape or continuous path that maps the detail to the established location. Judge each view at delivery size and keep the working part readable against the setting.

| Axis | Evidence to look for |
| --- | --- |
| `place_identity` | The rendered setting establishes where the hero is and what it does there. Recognizable features such as a waterline, landing or work surface support the identification. A label alone leaves this axis below the floor when place matters to the explanation. |
| `world_scale` | Known dimensions and familiar scale cues agree across the model, environment, and camera views. |
| `spatial_layout` | Mounts, access, limits of travel, and nearby structure make functional sense. A viewer can trace where an internal part sits. |
| `grounding_and_support` | Feet, brackets, suspension points, and waterlines meet their support at the expected location, including during movement. |
| `spatial_depth` | Foreground, midground, and background establish depth. Parallax through a move helps locate the hero and adjoining parts. |
| `set_materials` | Surface response, texture scale, repetition, and visible detail remain credible in the wide view and close-up. |
| `shared_lighting` | Hero and setting share a coherent light direction, softness, color, and exposure. Visible or implied sources make sense from both sides of a cut. |
| `contact_shadows_and_bounce` | Contact shadows anchor the object, track its motion, and agree with the apparent source. Indirect light relates the object to nearby surfaces where visible. |
| `reflections_and_transparency` | Reflections respond to environment and viewpoint. Transparent surfaces preserve the relevant geometry, boundaries, and intended depth. |
| `atmosphere_and_medium` | Haze, smoke, air effects, or water depth have a plausible extent and purpose. The action remains visible where the medium crosses it. |
| `background_motion` | Independent sky, water, traffic, or machinery moves coherently and gives the hero useful speed and direction cues. |
| `surface_history` | Wear, moisture, seams, paint, and other use marks appear where the material and its history support them. Judge the detail at delivery size. |
| `visual_hierarchy` | Background dressing establishes use, place, or scale. The hero, its working surfaces, and any teaching accent stay distinguishable from the setting at delivery size. For a palette revision, compare matching wide and detail shots with overlays to check whether a dominant hue or bright background reduces the contrast needed to follow the action. |
| `setting_continuity` | Landmarks, materials, weather, light, and motion states remain coherent through the camera path and neighboring cuts. Inspect both sides of each handoff and name the visible surroundings that locate the close-up or cutaway in the established world. |

## Object–environment interactions

Use one `scene_interaction` entry per key contact or environmental effect. Review the pair together, including before, onset, peak, and settled states where applicable.

Where a solid meets water, spray, or another translucent effect, watch the overlap through the authored camera move. Check that the intended foreground and background surfaces occlude each other correctly and that wake lines or particles stay on their intended side of the solid. Keep opaque materials solid during an ordinary reveal. Use a deliberate section or a clearly staged cutaway when the lesson needs a view through the object. Retest the most oblique view and the frame with the most overlap in the proof and exact master.

When liquid or air drives the mechanism, review the resting level, the connected path, and the changes at solid and fluid boundaries against the documented device. Show a continuous liquid body where the mechanism requires one, with tracers carried by the flow when they help. Use a cutaway if the geometry hides a passage needed for the explanation. Verify the onset, intentional breaks, and recovery in native-speed picture.

| Axis | Evidence to look for |
| --- | --- |
| `contact` | The correct surfaces meet at the intended point throughout the action. Check approach, contact and release for gaps, sliding or penetration. |
| `reaction_origin` | Wake, spray, pressure, vibration, moving shadows, or loose material originates where the action causes it. |
| `reaction_direction_and_scale` | The response follows the plausible direction and relative intensity for the object, movement, load, and medium. Document any illustrative rescaling. |
| `reaction_timing_and_settling` | The response progresses on the same clock as its cause and carries through the following state or cut. |

## Hero and assembly in context

Use one `scene_object` entry per hero or important assembly. Link its stable part and action IDs from the object inventory.

| Axis | Evidence to look for |
| --- | --- |
| `variant_reference` | Exterior and internals match the documented model or disclosed abstraction. Use visual sources for appearance and independent operating evidence for motion. |
| `silhouette_at_distance` | The wide silhouette identifies the object, the medium view locates the working assembly, and the close-up reveals the named detail. |
| `geometry_detail` | Thickness, bevels, edges, openings, seams and fasteners read at the planned shot distances and agree with how the object is constructed. Match the silhouette and proportions to a reference in the story view, then use characteristic structural detail and scale cues that still read in that view. |
| `material_light_response` | Materials remain distinguishable across broad and grazing light. Inspect roughness, reflections, and relief at the close-up distance. |
| `assembly` | The visible assembly explains how parts connect and where loads or movement travel. Exploded views preserve join alignment. Check intermediate states when parts appear or disappear for detached slivers, gaps, or supports that vanish too soon. |
| `motion_constraints` | Pivots, axes, guides, travel limits, and clearances hold through the complete state change. Inspect intermediate frames near the smallest gap. |
| `weight_and_settling` | Acceleration, braking, resistance, vibration, and recovery give a plausible sense of mass and direction. |
| `flexible_parts` | Cables, hoses, springs, or cloth stay attached. Bends, slack, and tension agree with motion and load. |
| `working_contact` | The operative faces meet in the correct order. Their movement and subsequent response remain legible through approach, contact, and release. |
| `faithful_simplification` | Cutaway, color, altered scale, or slow motion preserves causal order, direction, and relevant relationships. Label approximations that affect interpretation. |

## Narrated shot and delivery

Use one `scene_shot` entry per explanatory shot or camera handoff. Review at normal speed, intended framing, and phone size for Shorts.

| Axis | Evidence to look for |
| --- | --- |
| `spatial_path` | The camera establishes context, locates the assembly, and reveals the detail while retaining an identifiable landmark or causal path. Re-establish context when it clarifies the result. |
| `action_readability` | Establish the start state and keep the named part visible through the trigger, motion, contact, and result. At the hook, check that a phrase like “this box” points to one identifiable object. Hold the result long enough to understand it. |
| `lens_and_focus` | Perspective preserves meaningful proportions. Focus and motion blur keep the contact readable. Inspect clipping, occlusion, and changes of camera direction. |
| `narration_sync` | Meaningful words and teaching beats align with the visible action, environmental reaction, labels, and resulting state. |
| `controlled_comparison` | Match framing, starting conditions, lighting, and relevant inputs. For several inputs, review each [controlled teaching beat](teaching-scoring.md#controlled-demonstrations) on its own. Disclose illustrative deviations that change how to interpret the result. |
| `sound_fit` | Action and ambience sound cues have plausible timing, source position, and balance with the narration. |
| `encoded_stability` | Check thin geometry, water, shadows, reflections, haze, and labels for shimmer, pops, flicker, softening, or compression breakup. Inspect both sides of affected cuts. |

When the hero and a working part must remain visible together, list them in the shot's acceptance criteria. Check the full travel and camera move, including the smallest clearance to a frame edge or text band. Use the [Blender camera framing audit](../../../animation/engineering-3d/references/headless-preview.md#camera-framing-audit) to find frames to inspect, and confirm visibility and readability in the playable proof and exact master.

When one part triggers another, carry the connecting part or path in a recognizable screen position until the receiving part is clear. For a grip or other small contact, choose an angle and light that show the gap closing and the contact edge through the result. Check for glare in motion at delivery size and compare softer lighting or a less reflective material if the edge disappears.

### Story and physical detail

Build the explanation into the story through visual action, narration, or both. Open on a recognizable subject and an action that sets up the teaching question. Let the viewer follow the change through the visible mechanism to an outcome that answers the opening question. A return to the opening situation can show the change. Spoken lines can carry the story where they help the viewer follow it.

When a human detail helps the viewer feel the event, choose whose view to show and keep their reaction brief. A hand stopping mid-task, a reflection crossing a window, or liquid settling in a cup can do the work within one shot. Give each emphasized detail a plausible visible cause and carry its state across cuts. When the tone supports humor, a small visual gag, a short spoken line, or a prop callback can land inside the existing beat. Keep the hook immediate and the main explanation easy to follow.

At proof and exact master, watch the beat at delivery size and normal speed. Check that the first shot and any visual callback read on mute, then listen to verify the question, answer, and timing. Use the existing contact, reaction, continuity, and sound criteria for the shots and interactions that carry the beat. Record timecodes when a detail obscures the cause, implies an unsupported effect, or distracts from the payoff, then revise and retest that range.

## Feedback loop

1. **Inventory.** Add stable IDs for the settings, contacts, objects, and explanatory shots to the draft plan. Record the expected physical relationship or teaching result and the credible reference. List every planned review ID in `required_ids`. Use one ledger per proof or master with the exact render SHA-256 in `render_sha256`. Keep the audience, scope, IDs, and applicable axes stable when comparing revisions of that ledger.
2. **Inspect and score.** Capture an establishing still, a detail still for the contact or result, and a playable range containing the action. Review at native speed and use adjacent frames to diagnose short events. For each scored axis, record what the reviewer saw, where in the render they saw it, and how it meets or misses that axis. Rate applicable axes in half-point increments from 1 to 5. **4.5/5** is the passing floor and requires rendered evidence that the criterion is met at delivery size. Reserve 5 for a specifically evidenced strength beyond the floor. Score a visible failure below the floor. Use `pending` with a reason for missing evidence and `not_applicable_axes` with a reason for each axis outside the shot's scope.
3. **Diagnose.** For a low score, visible blocker, or regression, record the ID and axis, timecode, baseline evidence, viewer impact, suspected source cause, bounded change or comparison, and the visible or audible result required to close it. Identify the responsible mesh, transform, shader, light, simulation, camera, cue, or encode setting. When the cause is uncertain, test the suspected cause in a bounded candidate and retain the baseline. Use `blockers` for observed failures even when numeric scores meet the floor. Set `retest` to the specific action and acceptance criterion.
4. **Retest.** Within the approved production plan, change the smallest affected range. Compare baseline and candidate at the same cue, framing, and playback rate where possible. For a setting fix, keep paired frames for each affected view and record its before and after scores and what changed at the matched cue. Recheck neighboring joins and other affected axes. Run the scorer against the preceding report and write new outputs. Keep the review open when a deficit, blocker, or regression persists. If a change legitimately redefines an axis or removes an action, record the change in the plan and start a new comparison scope with the superseded evidence linked.
5. **Verify the exact master.** Reinspect the same IDs, axes, and affected seams in the encoded file. Carry any proof findings that still need confirmation into the master ledger. A fix closes with passing scores, no material blocker or unresolved regression, and matching evidence from the delivered file. Record any remaining issues and the last tested result with the delivery review.

Example feedback entry:

| Review | Baseline and likely cause | Candidate change and passing retest |
| --- | --- | --- |
| Ship wake · `reaction_origin` | At 00:14, foam begins ahead of the hull and slides sideways in the tracking shot. The emitter appears to use the camera transform. | Attach the emitter to the intended hull location. Compare the same approach and tracking pass at normal speed. The wake should originate on the hull, move aft relative to it, and stay continuous across the cut. |

Run the [artifact scorer](artifact-scoring.md#report) for each reviewed file:

```powershell
python scripts/score_artifacts.py --ledger scene-ledger.json --render proof.mp4 --out scene-report.json --retests scene-retests.md
python scripts/score_artifacts.py --ledger scene-ledger-r2.json --render proof-r2.mp4 --previous scene-report.json --out scene-report-r2.json --retests scene-retests-r2.md
```

The scorer checks the render hash, ratings, coverage carried from the prior report, and retest entries. The reviewer supplies the rendered observations and judges whether the proposed correction worked.

For a new authored physical 3D package, set `"checkpoint": "master"` in the final ledger and write the report to `research/scene-master-report.json`. Include the required setting, hero, and shot entries and the applicable interaction entries from the plan. [Package evidence](../../final-render/SKILL.md#authored-package-evidence) defines the companion master files.
