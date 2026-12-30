# Required animation reviews

Follow the [identity and render gates](identity-review.md). Approve every character design at intake and compare the first asset before rigging. Require 4.5/5 on every applicable prerequisite before full rendering or resume. Use only affected views and ranges for evaluation and repairs.

Apply [incremental review](incremental-review.md) to every rubric, including direct calls. Bind each check to its inputs and dependencies before approval. Reuse only verified observations at the same scope and revision. Keep each applicable score at least 4.5/5. Escalate unresolved checks.

For authored videos, run the [mandatory scene review](scene-review.md) before recording or production. Use separate writing and image passes. Run `storyboard-review --prepare`, fill in evidence and run `storyboard-review`. Require 4.5/5 per applicable rating on the current illustrated PDF, then obtain the creator decision. Repeat after changes. Playback and first-viewer evidence are separate proof and master requirements.

Preflight owns this gate. Use the same entry for a direct animation skill, a film and a project-authored Blender shot. It applies to remotion plans, blender-shot and blender-handoff steps and plans with authored_review. Existing approved plans lacking the inventory need revision and human approval. Do not patch their previous approvals or try to replace a missing review with a note. Unrelated edited footage and social, album and source preparation flows keep their existing gates.

## Before approval

1. Run the usual profile and init. During storyboarding, inventory every actor, prop and visible component. List the whole assembly and its children. Include independently moving pieces and every action, contact, transition, occlusion and hold. Give a different action its own ID or state. Declare the shots and scenes by ID. Keep a visible duplicate, missing hand or incomplete inventory open. No program can infer a complete inventory from names alone. Review it against the boards with the creator.
2. Complete the generated authored_review block in plan.json. Use draft-relative filenames. Include both render paths in deliverables. The two required review steps must be in order. Default S06 follows full-cut feedback, S09 reviews the exact master. A first proof can still be shared for feedback with open findings. Do not call that a completed production.
3. Run the rubric command below before human approval. Inspect the generated required-observations.json beside the plan. Refine exclusions and rerun as needed. Pin the plan through the normal approval command only after human approval. A change to applicability, renderer or repair commands requires a new decision.

Minimal single-object planning example for the authored_review field. In a real shot add all parts and their connections.

```json
{
  "proof": {"step":"S06","render":"proof.mp4","ledger":"proof-ledger.json"},
  "master": {"step":"S09","render":"master.mp4","ledger":"master-ledger.json"},
  "inventory": {
    "inventory_complete":true,"require_detailed_reviews":true,"temporal_review_required":true,
    "style":"anime","audio":"silent","teaching":false,
    "scenes":["garden"],"shots":["close"],"ids":["petal"],"assemblies":[],
    "detailed_reviews":[{"id":"petal","structure":"object","representation":"2d",
      "views":["camera","detail"],"states":["release","drift","land"]}],
    "omissions":{"shot/close/vfx.rain":"Dry scene with no rain"}
  }
}
```

Use assemblies such as `{"id":"character","parts":["face","arm","hand"]}`. Repeat for nested groups. Each listed node needs its own ID and detailed review. The assembly receives an additional independent link check per child at each view and state. For shared moving joints use a separate joint row plus its connection to each adjacent component. Use the correct structural profile for each scope.

| Profile | Independent observations |
| --- | --- |
| face | Overall contour, one readable nose, bridge, tip, nostril region, mouth, jaw, both eyes and brows. Inspect conflicting lines at silhouette and interior. |
| arm and body | Shoulder to wrist, skeletal chain, torso, hips, knees, feet. Use arm for a cropped limb. |
| hand | Palm, wrist, thumb base, MCP, IP and tip, plus base, MCP, PIP, DIP and tip of each other digit. Inspect opposition, handedness, webbing, joint arcs, contact and grip. |
| joint | Parent and child anchors, pivot, limits and deformation during motion. |
| speech | Jaw, closures, visemes, expression and measured sync. Declare a separate speech action for each line and sample each key closure against the actual audio. |
| object | Whole or individual piece, attachment, clearance, contact and silhouette. Include moving parts and the assembled object. |

Use 2d or 2.5d camera and detail evidence. For physical3d, maintain the [six-direction, five-state grid and quality profiles](../../content-studio-video/review/critique/references/object-scoring.md). Inspect hidden details in an isolated proof. If an expected part cannot be inspected, keep the check open. Mark static only for genuinely stationary items. Each moving item needs at least three distinct states. Use a scoped inventory for cropped actions. Unknown visibility is not a reason to certify missing anatomy.

## Evidence contract

Use the [15-category catalogue](../../content-studio-video/review/critique/references/authored-axes.json). Axes apply per part per state, per shot, per scene or once per film. Mandatory axes cannot be omitted. Conditional axes are included unless the plan names the exact scope and axis with a reason. The anime consistency axis is mandatory for anime. Motion on static assets may be excluded with reasons. Joint anatomy, speech and voice have additional required checks. Each applicable score must reach 4.5 out of 5. Missing records, unverified visibility, an unresolved defect or a failed contact remain open irrespective of averages.

For each stage, write a separate raw ledger. Use stage proof or master, actual render_sha256, native_playback_reviewed and playback_observation. Inspect the full performance at native speed before recording that decision. Supply the following sections together.

- **objects** follows the [existing object score ledger](../../content-studio-video/review/critique/references/object-scoring.md). Supply all detailed construction, surface, movement, shot and reaction evidence. Include temporal_reviews for flagged events after inspecting adjacent frames. The scan uses zero-based frame indices.
- **structure** maps generated keys such as `hand/reach/detail/thumb-base` to individual observations. Use one-based frames in this section and in axes. The evidence locator render#79 refers to frame 79 in the digest-bound render. Example failure below. Use count for human features, connected for anatomy and assembly links, offset_frames for speech sync (maximum two frames in either direction). Count perceptual features, not individual strokes. Record a nostril region as one feature.
- **axes** maps keys such as `part/hand/geometry.attachment/reach` to the same observation shape with score, frame, evidence, observation and defect. Give a specific correction for each failure. Record the view or diagnostic artifact in the observation when needed.
- **artifacts** uses the [artifact ledger](../../content-studio-video/review/critique/references/artifact-scoring.md) with video_quality for all, narration for narration or dialogue and sfx for effects. Use silent for a streamless video. For physical 3D supply every [scene rubric](../../content-studio-video/review/critique/references/3d-scene-scoring.md). Supply teaching beats when teaching is true. Shorts retain all independent existing gates.

```json
{"frame":79,"evidence":"render#79","visibility":"clear","score":2.5,
 "count":1,"connected":false,"defect":true,
 "observation":"Thumb floats above the palm during the reach.",
 "correction":"Move the base pivot inside the thenar mound and recheck the grip."}
```

## Execution and bounded repair

Run from the workflow skill directory. The normal checklist still applies.

```powershell
python scripts/preflight.py --folder $draft rubric
python scripts/preflight.py --folder $draft set --id S06 --status done --evidence proof-ledger.json
python scripts/preflight.py --folder $draft repair --stage proof
python scripts/preflight.py --folder $draft set --id S09 --status done --evidence master-ledger.json
python scripts/preflight.py --folder $draft verify --phase complete
```

Use repair only for an open review with approved remedies. A failed set leaves that step open. Reopen .content-studio/preflight/reviews/proof.json or master.json. The gate decodes the actual media and replays the scoring functions. A temporal scan cannot detect a static doubled nose. The supplied observations require real inspection. A missing score must never be filled with a guessed pass.

A proof or master may declare up to two **repairs**. Each contains target (failed structure or axis key), change (one local correction), command (exact argv for a trusted project worker), timeout in seconds up to 3600, and fresh render and ledger paths. Workers must leave the baseline immutable and write separate candidates. The runner claims each attempt once per approved plan, invokes only matching commands, reruns all gates and retains the baseline on error, missing evidence, equal render hash, regression or budget exhaustion. It does not invent corrective artwork or certify subjective judgments. Without a worker or when human inspection is necessary, stop for review. Preserve logs and candidate output. Only a stronger, passing candidate with no observed regression advances to human review. Changing the approved selection requires a new plan.

For automatic feedback, propose `"auto_repair": true` on the stage with exact remedies in the reviewed plan. Submitting that stage with set then runs matching remedies if scoring fails. Keep the stage open for the human decision even after a successful repair. Without this flag, use the explicit repair command. Verification and DAG resume recompute verdicts and verify sign-off against render and ledger digests without launching repairs. Reports are diagnostic files. A saved ready flag cannot certify a different file.

### Resuming incremental repairs

A replacement must change bytes in the failing requirement's dependency chain. Renaming a copy or changing an unrelated input cannot establish a fix. On resume, replay the candidate observations against the live files and compare the baseline and candidate digests to the attempt record. A stale or legacy unsigned result remains under review. Preserve both versions and never rerun an already claimed command.
