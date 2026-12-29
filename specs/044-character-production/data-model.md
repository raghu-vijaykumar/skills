# Records and dependency rules

Keep [043 story ownership](../043-content-studio-film/plan.md). All records carry schema version, stable ID, revision and content hash. Use project-relative paths. Source media and approved derivatives are immutable.

| Record | Key fields and owner |
|---|---|
| Character brief | Story ID, character ID, source hashes, permission scope, visible marks, inferred regions, story style pin and approved exceptions. Creator-owned. |
| Provider descriptor | Capability, version, compatible contract majors, executable adapter reference, dependencies, resource profile, languages and license records. Skill-owned. |
| Run plan | Draft, graph, exact approved options and arguments, frozen rubric, budgets, probes, checklist and decision fingerprint. Workflow-owned. |
| Artifact | Kind, relative URI, hash, producer version, parameters, upstream hashes, rights, units, coordinate frame, timebase and revision. |
| Rig profile | Stable bone semantics, rest transforms, body units, deform groups, joint limits, face controls, neutral deltas, mouth mappings, garment sockets, hair anchors and allowed ranges. |
| Evaluation | Subject and baseline hashes, stage, criterion, test fixture, measurement, units, visual score, observations, evaluator, evidence links, verdict and approval scope. |
| Repair attempt | Prior issue, one change, budgets consumed, candidate hash, regression comparison, decision and rollback pointer. |
| Character revision | Story-local ID, base license, editable scene, linked dependencies, rig profile, tested actions, review references and optional interchange losses. |
| Episode binding | Story, episode, shot, character revision, action take, audio sample anchors and appearance overrides. |

Store durable run evidence in drafts/<id>/.content-studio/film/characters/<id>/runs/<run-id>/, using existing workflow approval and checklist records by reference. Store promoted assets in stories/<story-id>/cast/<character-id>/<revision>/. A voice take or shot belongs to its episode. The reusable rig contains a mouth map and test evidence, never an implicit episode voice.

## Lifecycle

A draft advances through assessed, planned, approved, running, evaluated, reviewed and promoted. A failed stage enters repair, review or unsupported. A stopped worker resumes from verified complete artifacts. An approval binds the relevant plan or artifact fingerprint. Superseding a plan leaves previous outputs readable but ineligible for new promotion without matching approval.

Use digest of stage contract, normalized parameters, provider build and model, input artifact hashes and relevant scope pins for computation. Keep evaluation keys separate by adding fixture, rubric and evaluator hashes. Scope caches by story. Verify output hashes on resume. Write candidates to separate paths and switch the active pointer atomically after validation. Invalidate descendants by consumed hashes, never by file name alone.
