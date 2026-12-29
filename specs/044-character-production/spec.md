# 044 • From one illustration to a reusable animated character

**Draft for creator review** · [Architecture](../../architecture.md) · [Film context](../043-content-studio-film/spec.md) · [Plan](plan.md) · [Backlog](tasks.md)

## User Scenarios & Testing

### US1 • Build a character without a screenplay (P1)

As a creator I supply one authorized drawing and choose a story look. I want an editable character that survives a close-up, a turn and a physical action.

**Independent test.** Start with one original full-body view, no video or script. Inspect the saved character in a fresh session and change a pose, smile, hairstyle and garment independently.

1. Given a clear front view, the system shows which proportions, colors and details it observed, which it inferred and which stay unresolved. A back view is a design proposal.
2. Given a portrait, a hidden limb or an unsupported body type, produce a partial assessment with alternatives. Never report a complete faithful reconstruction.
3. Given an approved fit and permitted assets, deliver an editable body, bound skeleton, face controls, removable clothing, controllable hair, turntable and motion proof. A missing capability blocks the corresponding claim.

### US2 • Swap a tool without rebuilding the character (P1)

As a creator I can compare two lip-sync methods on one authorized line and carry forward the better performance.

**Independent test.** Switch the method selection with the same voice take and approved rig. Compare both playbacks at matched times. Verify body, costume, hair and voice hashes are unchanged. Switch back and recover the earlier result.

1. Missing language resources or incompatible versions produce a specific refusal before processing. No hidden cloud fallback.
2. A replacement with a different mouth vocabulary uses a declared mapping. If a required closure cannot be represented, report the gap.

### US3 • Improve weak stages autonomously (P1)

As a reviewer I want the system to identify a failing gesture, try a bounded correction, compare evidence and keep the better safe result.

**Independent test.** Inject a sleeve clipping through an elbow. A correction that improves the sleeve but breaks the wrist must lose. Exhaust retries and confirm the run stops for review with the previous asset intact.

### US4 • Verify reuse and reference performance (P2)

As a director I want a playable comparison and repeatable quality across episodes.

**Independent test.** Use an authorized short reference or an original movement brief. Reuse the same cast in two episode drafts, then start another story with the same character name. Check that only the first two share assets.

## Requirements

| ID | Required behavior |
|---|---|
| FR01 | Accept a single image, record permission, visible cues and uncertainty. Preserve the source. Support a standalone sandbox story. |
| FR02 | Present a local capability report, alternatives, costs and approval scope before production. No automatic downloads or new services. |
| FR03 | Fit a reusable humanoid, preserve identity and test unseen views as proposed designs. Keep face, hair and wardrobe editable. |
| FR04 | Provide a deforming rig, paired eye controls, independent brows, jaw, mouth shapes, layered expression and speech, secondary motion and reusable animation controls. |
| FR05 | Select each stage independently with versioned inputs, outputs, provider and review criteria. Preserve existing workflows when unconfigured. |
| FR06 | Score every stage, link actual evidence, record omissions, bound retries and allow rollback. Missing evidence cannot pass. |
| FR07 | Preserve creator decisions and story isolation. Version approvals, invalidate dependent artifacts and resume verified work after interruption. |
| FR08 | Compare playback to the authorized reference at matching beats and inspect the final packaged asset after reopening. |
| FR09 | Learn from reviewed outcomes using offline comparisons and held-out examples. Never silently change a default, grading rule or approved plan. |

## Success Criteria

- SC1. One authorized full-body input produces a reopened editable asset that passes every required trial in the [rubric](rubric.md). Report human interventions and starting template preparation separately.
- SC2. Two actual local speech methods complete the same English fixture. Swapping or rolling back changes zero unrelated asset hashes and requires zero changes to the caller.
- SC3. Every deliberately broken fixture is rejected by its intended gate. No candidate exceeds its attempt or resource budget. No unapproved plan runs.
- SC4. Two episodes resolve the same pinned asset. A separate story resolves none of its private references. A changed take invalidates only dependent work.
- SC5. The review packet links every applicable criterion to evidence and includes complete playback, cost and unresolved issues. These are targets awaiting experiments.

## Assumptions and limits

Start with one stylized biped in a readable standing pose, a licensed prepared base, one garment and one hairstyle. A single view cannot uniquely determine geometry, covered anatomy or materials. Bespoke creatures, arbitrary layered outfits, guaranteed likeness, finished episodes and unattended publication are outside this milestone. No first story is required.
