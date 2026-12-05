# Score objects and animation against a reference

Give every visible actor a stable ID in the source inventory. Include hero objects, persistent props, faces and secondary actors that explain an action. Keep a reusable asset score for repeated artwork, then rate its animation for each distinct action and pose. Rate a genuinely absent actor as missing. Group incidental repeats only when they share the same art, movement, and purpose.

## Production minimum

Content Studio requires **at least 4.5/5 on every applicable appearance and motion axis** for each authored object and distinct action at the proof and exact-master checkpoints. Score each inventoried part separately. A strong score on another axis, a strong hero elsewhere in the shot, or a weak reference cannot close a lower score. Use 4.5 when the whole action or detail is convincing at delivery size and any remaining polish has no effect on readability or physical credibility. Record the exact flaw, change the asset or its staging, and retest it on the rendered evidence. Use an unscored motion category only for genuinely static objects. Keep unresolved findings visible at handoff.

A numeric score is a reviewer judgment, not an automated image-quality measurement. A composite object needs a construction inventory. For example, a boat includes hull silhouette, bow, stern, gunwale, deck, keel, mast seat, rigging, sail and water contact; the whole boat also needs a separate wide-view readability check. A person needs attached arm, wrist, hand, fingers and a credible body or point-of-view crop. Rate the interaction in close and wide views. Do not reuse a single 4.5 score across views where its visibility or anatomy changes. A generic observation or a source-code assertion cannot establish a score. If a creator reports a visible defect, reopen the affected rating and package gate immediately.

For each physical 3D part, set `representation: "physical3d"` in its `detailed_reviews` requirement. The checkpoint then requires six rendered directions (`front`, `right`, `back`, `left`, `above`, `below`) and at least five distinct action states. Record what is visible in each proof, including internal cutaways when a solid outer shell hides a part. The script verifies coverage and score thresholds; the reviewer must judge the actual frames and cannot equate a filled record with visual quality.
Each physical view and state record must declare `visibility: "clear"`. An occluded view, a camera below the floor, or an unverified record stays open even if the still file exists. Move the audit camera or use a cutaway and rerender that proof; do not mark the hidden part clear.

The six-view, five-state orbit is a **30-cell minimum**, not eleven independent snapshots. For each `proof.frames[state][view]`, record the rendered frame `evidence`, a specific `observation`, `visibility: "clear"`, and separate 1–5 half-point `scores` for `construction`, `surface`, and `shot`; include `animation` for moving parts and `reaction` for reactive parts. Every applicable cell category must reach 4.5. These compact frame-category ratings locate the weak angle or pose; the detailed subaxis ratings below explain *why* it is weak. Score a hidden or clipped frame below the floor or keep its visibility open, then rerender it. A 4.5 score cannot override an observed defect or a failed diagnostic. Treat an isolated orbit as construction evidence; verify native-speed motion and the narrated camera separately.

Every physical 3D part also declares `quality_profile`: `person`, `boat`, `fire`, `water`, `machine`, `setting`, or `prop`. The shared [profile catalogue](quality-profiles.json) lists five facets for each. In `candidate.quality_facets`, give each facet its own `{ "score": 4.5, "evidence": "...", "observation": "..." }` record. A missing or below-4.5 facet keeps the checkpoint open even when the orbit cells and 18 generic subaxes pass. Select profiles for composite parts as well as their parent assembly. The checkpoint's `quality_matrix` reports the minimum and weakest axis in each category and the limiting profile facet. The numbers diagnose a source defect for a bounded rerender; they never replace inspection of the stills, native-speed action and exact master.

Score these independent categories for every applicable part or action, each axis from 1 to 5 in half-point steps. A score under 4.5 keeps the film open:

| Category | Independent axes | What the review should inspect |
| --- | --- | --- |
| Construction | silhouette, proportions, assembly, clearance | Recognizable shape from six directions; connected subparts; no unintended intersections or floating gaps at five action states. |
| Surface | material, lighting, depth | Credible texture, shading and volume at delivery size; no plastic stand-ins for wood, skin, metal or water. |
| Animation | kinematics, rotation, contact, timing, stability | Path and pivot, speed/direction, physical touch, narration cue and recovery; no flicker, snapping or aliasing at native cadence. |
| Shot | framing, continuity, context | The camera reveals the named mechanism and keeps the same object identifiable across a cut; anatomy and scale hold in wide and close views. |
| Reaction, when applicable | environment, atmosphere, coupling | Water responds where a hull or rotor moves; fire illuminates nearby surfaces; particles, haze and background support the causal event without hiding it. |

Inspect an isolated orbit, the native-speed action clip and the full narrated frame. A bounding-box overlap can nominate a possible collision but cannot establish a mesh intersection or a visually acceptable contact. Record the exact time, affected part, viewpoint and evidence for any unresolved collision, water/fire response, or atmosphere problem. Keep that part open until the changed render demonstrates the fix.

For a rotor or swinging part near a planar boundary, add an analytic sweep check before rating clearance. Declare the pivot, rotation axis, conservative radial `radius`, `axial_half_extent`, plane normal and offset, safe side, and required margin in a JSON `checks` list. The plane offset is a distance along its unit normal. Trace both extents to the actual model in `geometry_evidence`; the calculation is only as trustworthy as those bounds. Run `python scripts/check_sweep_clearance.py --manifest sweep.json --out sweep-report.json`. A `review` result exits `2`. A passing swept envelope proves separation from that plane for all rotation angles, but the rendered proof must still be checked for other geometry, deformations and camera visibility. Recalculate after changing rotor dimensions, support height, seabed or water level.

For a `physical3d` requirement, the candidate proof also needs independent `diagnostics` records for `intersection`, `attachments`, `camera_crop`, and, when moving, `pivot_rotation` and `contact_path`. A reactive object additionally needs `environment_coupling`. Each record has `result: "pass"`, `evidence`, and a specific `observation`; a failed or missing record keeps the checkpoint open. Use contact crops and native-speed playback for these records. A written pass without inspecting the actual rendered evidence is invalid.

Mark a new authored inventory `inventory_complete: true` only after surveying the full scene graph and narrated cut for independently reviewable parts, actions and appearances. Keep it `false` during expansion; a score on the listed items cannot approve an incomplete film. Package approval requires this attestation and a resolved checkpoint.

## Production checkpoints

1. **Storyboard.** Save an inventory of stable hero, moving-part, and action IDs. Record the reference and expected start, action, contact and settled states for each. Use separate IDs for independent joints, rotors, layers, or repeated actions with different cues. Name inherited motion under its parent. Use traceable real images for physical objects and people, including stylized treatments. For fictional designs or schematics, record visual sources for real features and use the reviewed design or documented behavior to define the comparison target.
   Declare `assemblies` with the parent ID and at least two part IDs for composite heroes. Include separate inventory IDs for close and wide appearances, camera handoffs, and physical contacts that can fail independently. Identify each shot where the part appears and record its frame range.
2. **Proof.** Inspect isolated assets at matching angles, then watch the full action in the narrated composition at delivery size. Score all in-scope IDs and save the report and retests. For 2D, inspect contours, anatomy, rig joints and overlaps. For 2.5D, inspect layer depth, parallax, masks and edge reveals through the camera move. For 3D, inspect pivots, contact, clearance, occlusion and surface response. All three use the same six axes.
3. **Fix and rescore.** For each gap, record the ID, time or cue, observed problem, proposed source-level change and what visible result would pass. Within the approved plan, compare the smallest useful rerender with the previous cut and the original benchmark. Watch at normal speed and step through the entire affected action at native cadence. Keep the better version and repeat within the plan's iteration budget. Bring unresolved evidence, regressions or exhausted retries to the existing human review checkpoint with the last comparison and open fix.
4. **Exact master.** Run the same scorer on the encoded export with the full delivery inventory. Compare intersecting IDs with the latest comparable proof or master report, check cue sync and seams, and rescore from the master frames. Report individual scores, changes and remaining issues alongside the package scorecard. A short proof covers its own inventory only.
   Run `python scripts/scan_temporal.py --render final.mp4 --out temporal.json`. It checks every decoded frame for one-frame local changes that return to their earlier appearance. Inspect each candidate in its full shot and a detail crop. Fix actual flicker and rescan the new exact master. In the ledger, record `temporal_reviews` for intentional or false-positive candidates with frame, observation and evidence. Do not clear a candidate by calling a real defect intentional. Also inspect slower shimmer, collision and disappearing parts at normal speed; the scanner does not detect every visual defect.

In the precheck, name `score-objects`, its exact checkpoint commands, output paths and acceptance criteria. Put the score report, retest checklist and source/previous/current evidence in the approved step outputs. At scene proof and exact-master human review, show those files and any unresolved issues.

## Rubric

Use the same criteria and viewing conditions on both sides. Match the scale, action state and viewing area when judging craft, then inspect the real frame to judge staging and legibility. For motion, watch the complete action at real speed and step its anticipation, contact, transition and hold at native cadence. Faces and hands need separate evidence when they matter to the shot.

| Axis | What to inspect |
| --- | --- |
| Appearance · form | Recognizable silhouette, proportions, anatomy, construction details, and believable depth for the object. |
| Appearance · material | Values, texture, highlights, shadows, reflections, and how convincing the intended finish looks. |
| Appearance · staging | Readability at phone size, appropriate detail, scale and clearance, and clear emphasis relative to surrounding props. |
| Motion · mechanics | Pivots, trajectories, weight, easing, contacts, or expressive joints and eyes. |
| Motion · timing | What the action does on its spoken word, gesture or sound cue. Check emphasis and time to read the settled result. |
| Motion · continuity | Identity, pose, depth and lighting through occlusion, camera movement, handoffs and cuts. |

Rate each axis from 1 to 5 in half-point increments. Use **1** for a placeholder or hard-to-read action, **2** for a recognizable but simplified study, **3** for solid authored work, **4** for polished work with a visible area to improve, and **5** for exceptional clarity and craft at the intended viewing size. Calibrate to the object and style. A technical schematic can score highly by explaining its mechanism clearly. A photorealistic reference calls for convincing surface and depth even if the new assets use a different design.

### Detailed visual review for new films

Use the six legacy axes as a summary and independently rate the following detailed axes for each part and shot. **Every applicable detailed axis must reach 4.5/5.** Do not average categories to pass a weak axis. If the film aims for physical realism, a stylized but recognizable placeholder cannot receive 4.5 for silhouette, surface or depth. Mark an uninspected view or action open instead of filling a generic high score.

| Category | Independent axes | What a 4.5 requires |
| --- | --- | --- |
| Construction | silhouette, proportions, assembly | Recognizable from the required angles; subparts have credible size, attachment and clearance. |
| Surface | material, lighting, depth | Finish responds to light, has readable depth and belongs in the same physical scene. |
| Animation | kinematics, contact, timing | Correct pivot and rotation, no penetration or detached limb, and action lands on the spoken cue. Static parts omit this category only when declared static. |
| Shot | framing, continuity, context | The part is large enough when named, maintains identity through cuts and contributes to the teaching action. |
| Reaction | environment, atmosphere | Water, fire, smoke, shadow or other surrounding material responds to the action; the setting remains coherent. Require this category for reactive objects and scene actors. |

For code-built 3D objects, render an isolated orbit at front, back, left, right, above and below when those surfaces can appear in the film. Render rest, onset, contact, maximum travel and settled states through each independently moving part. Use a fixed camera first, then the authored camera. Record pivot, rotation direction, clearance, occlusion and collision observations. Capture a separate view of environmental response such as wake around a moving hull or disturbed water downstream of a rotor. Score the atmosphere as a scene actor, including spatial depth, light direction, background continuity and whether the reaction shares the object's clock. These proofs supplement the narrated master and must be rechecked there.

Set `require_detailed_reviews` in the inventory and add one `detailed_reviews` entry for each inventoried ID. Each entry names `id`, required `views` and `states`, plus `static` or `reactive` when applicable. Put `detail` category scores and `proof.views`/`proof.states` records with evidence and concrete rendered observations in the candidate ledger. The checkpoint lists every missing view, state and low axis under `open_detailed`. A new render invalidates old proof when geometry, lighting, motion or camera changes.

The `orbit-proof` method expects a project audit composition that accepts `objectId`, `seconds`, `angle`, `elevation`, `target` and `distance` as input props. Use a manifest containing `assets` with stable `id`, `quality_profile`, `target`, `distance` and at least five named states with distinct film times for **every** physical 3D part. A static part still needs five times because the camera, lighting, occlusion or an interacting part may change. Run `node scripts/render_orbit_proofs.mjs --project <project-root> --entry <draft/entry.tsx> --composition <audit-composition-id> --manifest <orbit-manifest.json> --out <new-proof-folder>`. It renders six directions per state and writes `proof-index.json` with a SHA-256 for each JPEG. It also writes `proof-review-template.json`: all 30 or more view/state cells have the rendered evidence path and hash, but visibility, observation, up to five applicable frame categories, up to 18 detailed subaxes, five profile facets and diagnostic checks start open. The reviewer must inspect and fill them; template generation is not a quality pass. These views show surfaces and assembly; inspect the action at native frame cadence separately. The project should expose each moving part on its own in the audit composition when the whole-scene view hides it.

For contact and collision checks, record a part pair and its expected relationship before rendering. Check world-space separation or intended intersection through the complete motion sweep and at intermediate times near impact, then inspect the same contact in the rendered frames. Bounding boxes are only a broad phase: a box overlap can be harmless, and a plausible silhouette can still conceal mesh penetration. An unexplained intersection, detached actuator, broken pivot or missing environmental reaction holds the object score regardless of the numerical average.

## Evidence and revision

For each object, record the time range, a crop or still, a motion trace or playback where applicable, and one concrete observation for each side. Fill the scores after review. For every deficit, name the exact change and the render state that verifies it. Retest the same actor against the same reference rating. Keep the appearance and motion totals separate and show any lower axis even when a total improves.

For an asset whose framing changed, use `python scripts/compare_actor.py --reference SOURCE --candidate CUT --map actors.json --out actor-review`. The manifest has an `actors` list with stable `id`, `reference`, and `candidate` fields. Each side declares `seconds` and a normalized `box` in left, top, right, bottom order. Choose moments with equivalent action states. The sheet shows the full composition with the actor outlined and a scaled crop in a separate panel. Occupancy measures the supplied box. Use the crop for form and material, the full frame for staging, and the timed sequence for motion.

For a retest, add `--previous EARLIER_CUT` and put a `previous` sample with its own `seconds` and `box` on each actor. The sheet reads source, previous and candidate. The evidence fingerprints every input. Use the middle column to verify the revision gained the intended quality and to spot changes to framing and contrast before changing the score. For movement, use the [three-lane frame trace](frame-tracing.md) to compare the complete action across the same cuts and check the actual onset, contact and result.

For a hardware enclosure, verify depth at the most oblique viewing angle and during the door, card, or tray movement. Check that a wide chassis surface does not cover its front details, the moving part remains seated when closed, and the part that carries the explanation has an independent cue. Inspect the shared asset on both sides of its cut when it persists across shots.

Use [paired detail crops](frame-tracing.md) when a hand covers a prop, a lid swings, or a tray slides into a rack. Compare the same contact before and after its cue. Use the full frame to score whether the small interaction reads during playback.

When several changes happen within the same shot, map their [landmarks](frame-tracing.md) by the visible action. Choose the arrival, contact or activation, and settled result. Jump to matching events in both lanes before judging timing, even when the word, pause, or camera cut differs between versions.

For a large number, status, or decision, use a paired hold interval after the entry settles. Time how long the result is legible in each cut, then check the full sheet and sequence for crowding, competing motion, or an early exit. Judge staging and timing from that evidence alongside the moment of first reveal.

For a recurring presenter, score the held face and hand form separately when both matter. Map a complete gesture from its first motion through the target, cue word and recovery. Check the visible hand at native cadence for finger separation, wrist attachment and overlap with the face or prop. For acting, compare the function of the gaze, expression and gesture to the matching teaching beat, even if the new narration uses different words. An isolated preview shows anatomy and motion. The full narrated frame shows whether the pose directs attention to the right object at the right time.

```text
python scripts/score_objects.py --ledger objects.json --out scores.json
python scripts/score_objects.py --ledger revised-objects.json --previous scores.json --out revised-scores.json --retests retests.md
```

The JSON has an `objects` list. Each row has a stable `id`, `reference` and `candidate` (or `null` for an absent candidate), and a `revision` with a retest for any deficit. Each complete side has `evidence`, `observation`, `appearance` with `form`, `material` and `staging`, and `motion` with `mechanics`, `timing` and `continuity`. Use `motion: null` on both sides for an intentionally static prop. Use `review_note` with a `revision` to keep a material open problem visible regardless of the scores. If the part is too obscured to score or has yet to be inspected, pair the note with `candidate: null`. The script summarizes reviewer-assigned scores. Reference-only comparisons stay relative. Both production checkpoints apply the 4.5/5 floor and report the below-floor axes separately.

For a production checkpoint, add the storyboard inventory as JSON, for example `{"ids":["cooler","cooler-bracket","cooler-fan","fan-spin"],"assemblies":[{"id":"cooler","parts":["cooler-bracket","cooler-fan"]}],"temporal_review_required":true}`. Record the reviewed render's SHA-256 in the ledger's top-level `render_sha256`. Run the scorer on each proof or master file. Set `temporal_review_required` for new authored films.

```text
python scripts/score_objects.py --checkpoint proof --inventory proof-parts.json --render proof.mp4 --ledger proof-objects.json --out proof-scores.json --retests proof-retests.md
python scripts/scan_temporal.py --render final.mp4 --out temporal.json
python scripts/score_objects.py --checkpoint master --inventory master-parts.json --render final.mp4 --temporal-audit temporal.json --ledger master-objects.json --previous proof-scores.json --out master-scores.json --retests master-retests.md
```

Use a new output path for each pass. The checkpoint rejects omitted inventory IDs and a mismatched render hash. A valid report with open parts or regressions exits with code `2` and still writes the report and checklist. Keep comparably reviewed axes stable across passes. The report carries an unresolved regression target into the next retry, even if the new score still meets the original benchmark. When a deliberate tradeoff requires human review, surface both versions and the open finding in the checkpoint evidence.

The optional Markdown checklist starts with missing actors, then sorts open retests by the sum of their lower axes. It also flags any axis that fell since the preceding review. Use it to choose the next cut to revise, taking into account how long the actor remains on screen and whether the deficit changes what the viewer understands. Regenerate the checklist from the new evidence-backed ledger after each pass.

For a new topic, the [real-world photo workflow](photo-reference.md) supports still-to-render comparisons and a separate motion basis. The report uses `review` when appearance meets its target and motion evidence remains open. If appearance also has a deficit, the result remains `improve` and names the pending motion basis in the checklist. A newly established motion basis starts its own baseline and preserves the existing appearance comparison.
