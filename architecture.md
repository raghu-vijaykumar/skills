# Content Studio architecture

## Visual asset sourcing

```mermaid
flowchart LR
  Need[Inventory and intended use] --> Local[Channel versions and indexes]
  Local -->|eligible| Verify[Rights, hashes and individual ratings]
  Local -->|no fit| Search[Free provider search]
  Search -->|candidate| Review[Inspect or adapt in isolation]
  Review -->|register version| Verify
  Search -->|all rejected with reasons| Miss[Generation request]
  Verify -->|each at least 4.5| Pin[Plan plus search receipt]
  Miss --> Pin
  Pin --> Replay[Recheck on approval and execution]
  Replay -->|stale| Local
  Replay -->|current| Stage[Normal production and quality gates]
```

The [asset library](content-studio/skills/content-studio-asset-library/README.md) runs during planning, ahead of creation. The channel owns immutable version directories. The draft owns decision receipts. Preflight checks authored inventory, design IDs, declared step assets and cloud generation. The runner gives consumers reviewed file paths and hashes. Independent render, identity, animation and delivery gates still apply. Direct tools outside these runners rely on skill instructions. Legacy approval records stay unchanged.

**Production review gates**   [Editable draw.io](content-studio/architecture.drawio) · [Open SVG](content-studio/architecture.svg) · [Character spec](specs/044-character-production/spec.md) · [Decision guide](specs/044-character-production/quickstart.md)

![Evidence, character and render gates](content-studio/architecture.svg)

The diagram follows the [executable stage order](content-studio/skills/content-studio-workflow/references/identity-review.md). An [isolated Blender head](content-studio/skills/content-studio-video/animation/blender/README.md#isolated-portrait-study) can supply editable geometry and an independent topology diagnostic for early comparison. The [neutral body study](content-studio/skills/content-studio-video/animation/blender/README.md#neutral-body-study) adds independent mesh and joint placement diagnostics at this same stage. Neither diagnostic can authorize rigging. The [FK engineering probe](content-studio/skills/content-studio-video/animation/blender/README.md#fk-engineering-probe) exercises the skeleton and bend checks on a synthetic fixture outside the production stages. It cannot accept a character or issue S02R evidence. The separate [FK candidate builder](content-studio/skills/content-studio-video/animation/blender/README.md#reviewed-fk-candidate) replays workflow prerequisites and matches the editable source before dispatch and again before promotion. It produces a body skeleton for further review only. Separate camera uncertainty from shape mismatch by holding the disputed landmarks out of the camera fit. Require both rest and evaluated mesh checks. A projection improvement can recommend a reversible study but cannot approve a character. Separate [model identity and action review](content-studio/skills/content-studio-workflow/references/identity-review.md#model-identity-and-action-review). S02A establishes stable character traits from matched or normalized evidence. S02R reuses that model to test deformation. Later action checks receive the performance alone. Only an explicit staging requirement constrains the pose. Drift checks receive the verified model and the new appearance. During repair, compare each calibrated identity error before and after the edit. Keep the baseline when an error increases within a grade band or a prior measurement cannot be matched. At I02 and S01I a registered design screen can block even a signed decision. Failed judgments route to correction and uncertain ones to evidence collection before detail review. Verify each character against an approved sheet at the first comparable redraw, 2.5D assembly or 3D blockout, before rigging. Test rig deformation, motion, shots and delivered identity independently. The first failed or unobserved prerequisite stops dependent work. Retry from the earliest affected step. Limit [anonymous eye insert](content-studio/skills/content-studio-workflow/references/identity-review.md#anonymous-eye-insert) review to one source-bound shot. Require the complete design for any recurring actor. At I02 share only identical background silhouette inspections and retain each identity decision separately. Resume partial inspections by drawing revision and panel. Bind inline decisions to the roster key, sheet and evaluator implementation. Draft scores cannot release a gate. Before starting or resuming any film repair, verify the exact command and target against the signed plan, enforce the active hold and check the target’s preview range. Replay candidate evidence before accepting a stored review result. At I02 and S01I follow the grouped reference checks in `resume.work.packets`. Resolve likeness across the drawing before detail work. Keep decisions separate for each character. At S02A compare matched facial contours across characters before rigging. Missing traces and identical geometry block progress until resolved. Distinct contours earn no likeness credit. Verify whole likeness, proportions, silhouette and style across the character's matched asset views before scheduling detail reviews or repairs. Redraw a mismatched design first.

[Render dispatch](content-studio/skills/content-studio-workflow/scripts/render_guard.py) replays prerequisite evidence before a proof, master or resumed worker starts. Every applicable score must reach 4.5/5. Limit diagnosis to the approved affected frames. The dispatcher counts the union against the plan’s frame budget, capped at half the timeline. Conflicting draft roots and stale holds block dispatch. Reuse unaffected inputs and split uncertain grouped judgments. Keep the baseline when a bounded repair regresses. Exact playback and encoding checks follow the corresponding render. Read-only excerpts require a pinned proof and ledger within the original diagnostic windows. They cannot launch a workflow command.

At blocking, a camera scan can exclude fully offscreen or undrawn ranges. The [identity evaluator](content-studio/skills/content-studio-video/review/critique/scripts/identity.py) checks source fingerprints and accounts for every frame of each declared occurrence. Every possible re-entry requires its own blocking, shot and delivery evidence. Render dispatch replays the scan prerequisites, including on worker resume.

Transfer reviewed artwork from design intake to production with a draft-local study folder. The same character design digest follows the sheet, its calibrated features and its editable source hashes. Source integrity and the human decision are separate checks. Changing a linked drawing blocks reuse even if the export was left untouched.

## Implemented review gates

When reference sheets are missing, the [design intake](content-studio/skills/content-studio-workflow/references/identity-review.md#first-reference-study) verifies source guides at I01 and separately scores each view and expression at I02. Identity packets identify the native sheet region and ordered pose guides for each moving subject. Background silhouette references and isolated redraws must pass registered head-to-torso connectivity in addition to visual review. A standalone abstract face requires source evidence for absent anatomy. Separate portrait and full-body panels feed independent judgments. Match body angle and lighting at intake, then match the pose at each comparison. The approved sheet feeds S01I. From S02A through S03P an instance map can bind separate comparison files. Proof and master each require one exact output. Intake alone grants no rendering permission.

The [authored review workflow](content-studio/skills/content-studio-workflow/references/authored-review.md) now expands the approved inventory and replays 15 rubric categories, structure and joint checks, existing critique scorers and temporal scans before completion. It accepts bounded project-specific repair commands and compares candidates without overwriting the baseline. The character-generation providers and general workflow services below remain proposals.

## Existing system

The [skill map](content-studio/PROPOSED_FOLDER_STRUCTURE.md) defines discovery. The [router](content-studio/skills/content-studio/SKILL.md) selects canonical skills. Method catalogs such as [animation](content-studio/skills/content-studio-video/animation/methods.json) describe scripts, status and review guidance.

[Preflight](content-studio/skills/content-studio-workflow/scripts/preflight.py) owns production plans and checklists. The [workflow runner](content-studio/skills/content-studio-workflow/scripts/workflow.py) handles dependencies, fingerprints, resume, command retries and human decisions. A successful process and present output files do not demonstrate visual quality. [Animation](content-studio/skills/content-studio-video/animation/SKILL.md) already supports Blender and composed video review. The existing native timeline and specialist renderers do not yet form a unified final renderer.

## Proposed extension to the whole studio

| Boundary | Owns | Must preserve |
|---|---|---|
| Canonical skill | User intent, domain rules, stage order, required outputs and rubric | Direct calls enter the same workflow gates |
| Workflow | Precheck, approved graph, capability matching, budgets, execution and evidence | One runner, one approval record per scope, no duplicated scheduler |
| Provider adapter | Translation between a typed request and one tool in its own environment | No approval, scoring or publication authority |
| Evaluator | Independent checks on actual outputs, visual comparisons and reasons for uncertainty | Evidence remains reviewable when providers change |
| Project store | Input hashes, immutable revisions, provenance, decisions, resume pointers | No implicit access across stories or channels |

Add optional provider references to participating method catalogs. Continue routing unmodified entries exactly as today. Do not promote every executable to a skill. A skill is independently useful to a creator. Its provider is replaceable implementation detail. Reuse these contracts for a second consumer such as narration timing before broader migration. Keep non-participating video, image, social and album flows unchanged, including their present approvals.

## Character workflow

The proposed film orchestrator in [043](specs/043-content-studio-film/plan.md) can eventually call **content-studio-video-character** directly. The latter also works independently on a sandbox story. The film orchestrator is not a dependency for this milestone.

1. Read the supplied illustration and rights. Derive visible traits, landmarks, silhouette and confidence. Mark unseen details as proposals.
2. Probe local providers, fit limits, licenses, memory and disk. Benchmark only bounded previews. Present exact methods, arguments, estimates, outputs, fallbacks, criteria and retry envelopes through the existing plan review.
3. Bind the human decision to the exact revision. Run an approved template fit and turntable. Feed the same fitted rest mesh to rig, face, garment and hair stages. Rebind attachments against the tested skeleton.
4. Convert a separate authorized voice take into neutral mouth cues. Apply those cues through the face mapping. Compose speech with body acting and secondary motion. Review the complete performance and isolated parts.
5. Reopen the editable package in a clean session. Promote a reviewed immutable revision into the story library. Episode drafts pin it explicitly. Verify again in composed playback. Package approval and publication remain distinct.

## What changes when a tool changes?

| Change | Rebuild and review | Preserve |
|---|---|---|
| Speech timing provider | Cues, mouth curves, affected playback, package proof | Source take, fitted body, face definitions, wardrobe and hair |
| Hair material | Hair appearance, affected renders and package | Skeleton, voice timing, garment |
| Body topology | Binding, face deltas, attachments, motion proof and package | Source, audio, compatible neutral cues |
| Rubric revision | Re-evaluate existing evidence and regenerate missing trials | Valid source assets and rendered samples where sufficient |

A changed provider outside the approved alternatives creates a new plan revision. Hold the prior playable revision until the replacement passes. A version mismatch fails before execution. Changing tools without changing callers is feasible only when both tools can satisfy the same contract.

## Feedback and ownership

A failed criterion identifies the stage, evidence and smallest allowed repair. Compare baseline and candidate on identical inputs. Invalidate only dependents of changed artifacts. A persistent defect, budget breach or ambiguous judgment stops the affected branch. An evaluator cannot award itself a human decision. See the [rubric](specs/044-character-production/rubric.md) and [provider contract](specs/044-character-production/contracts/provider.md).

The workflow owns run records and evidence in the draft. The story owns approved character revisions. Private assets never enter the skills repository. Use the existing task-scoped Windows temporary runner for disposable files. Reopen promoted packages without scratch dependencies before cleanup.

## Evolution

Introduce opt-in contracts, prove replacement with two tools, pilot the same framework in one existing skill, then consider wider adoption. Disable provider-backed routing to roll back. Retain existing method IDs, project readers and previous revision pins. No runtime changes ship with this design.

## Private multiview shape studies

After S01I, the [Windows cloud-render skill](content-studio/skills/content-studio-video/animation/cloud-render/SKILL.md) replays the S02A prerequisites and six-view scores. The T4 worker generates isolated geometry only. A private Drive receipt allows disconnect before download. Direct transfer retrieves the bundle before disconnect. Both paths verify artifacts, preserve the lease for recovery and leave S02A open for the actual comparison. See the [budget and failure contract](content-studio/skills/content-studio-video/animation/cloud-render/references/contract.md).

### Reference readiness and model promotion

An [isolated study](content-studio/skills/content-studio-video/animation/cloud-render/references/contract.md#isolated-shape-study) may run before production clearance. Its output is a candidate and a list of unresolved corrections. Source suitability and model geometry are separate judgments. The S02A gate reconstructs the model obligations, checks the bound revision, replays the individual findings and requires matched comparisons before S02R. Rig and performance reviews still judge each action independently.

## Reusable characters

Follow the [component workflow](content-studio/skills/content-studio-workflow/references/identity-review.md#editable-characters) for every character. Start from an existing version, template or one isolated reconstruction. Inspect the underlying body, separate movable pieces and test the assembled likeness and every applicable component at S02A before rigging. Keep diagnostic candidates out of the production library until reviewed.
