# Incremental review

Start at the [workflow](../SKILL.md), including direct specialist calls. Keep the floor at **4.5/5 on each applicable rating**. The lowest score governs. A reasoned exclusion, an observed failure and an unknown have different meanings. Only the first removes work. A clean scan cannot rate acting, storytelling or listening quality.

## Scope before rating

Run preflight's `rubric` command on the proposed authored plan. Review the new matrix before approval. Version 2 is the default for new approvals. Keep existing approved inventories, scorecards and renders intact. Regenerate under the new policy only on a new reviewed plan. Never edit an approval to migrate it.

| Evidence | Unit of work | Recheck when |
| --- | --- | --- |
| Construction or rig source | One property of one part at one revision | Its source, inputs, evaluator, role, style or representation changes |
| Material appearance, lighting, shadows, environment, atmosphere, effects | Relevant state, view, shot or scene | The camera, pose, light, grade, occlusion or surrounding action changes |
| Anatomy, joints, acting, physics, procedural motion, anime timing | Each visible state, gesture, interaction and connected part | The action, timing, involved parts or viewing conditions change |
| Dialogue and narration | Each written cue, heard take and visible mouth event separately | Text, research, voice, timing, expression or the relevant mix changes |
| Story and sound | Each beat, adjacent transition, listener context, cue and full arc | The order, edit, sound or surrounding meaning changes |
| Technical, temporal and delivery | Exact output plus relevant tool versions | Bytes or evaluator change. Recheck human and final decisions on the exact deliverable |

Speech events have no independent surface or skeleton. Keep the actor's face, every jaw, closure, viseme, sync, expression, reaction and assembly link. Keep uncertain features open. Explicit exclusions in the approved plan need reasons. Silence still requires a stream check. Static nonreactive assets retain contact, appearance and staging obligations. Never reuse a source pass for a rendered defect.

### Invariant properties of authored assets

Supply `property_evaluator` and `property_inputs` on the inventory. Each named input has a draft-local path and optional `depends` list of other inputs. Store the render and source folder together for this route. An individual detailed review can declare `"invariants": {"rigging.skeleton": ["armRig"]}`. Only the allowlist in [incremental.py](../../content-studio-video/review/critique/scripts/incremental.py) qualifies. Declare only proven invariants. Do not group transforms, posed deformations, contacts or view-dependent quality.

Read `source_review.results` in the expanded matrix. Put the observation under the representative key in the proof ledger's `properties` map. Each covered requirement keeps its own identifier and maps to that observation. Set inventory `property_proof` to the local proof report for the master to replay unchanged source evidence. The ordinary axes and structural cells still require exact render evidence.

### Any required workflow step

Attach an `evaluation` object to the required step before plan approval. Use the same specification file to prepare a direct review. Include every relevant input, including source context and dependencies. Give each distinct subject, state, angle, contact, time window and criterion a separate key. Use a new path for each revision.

```json
{
  "rubric": "voice-2",
  "evaluator": "listening-3",
  "observations": "review/voice-r2.json",
  "inputs": {
    "line": {"path": "dialogue/turn-07.txt"},
    "take": {"path": "dialogue/turn-07.wav", "depends": ["line"]}
  },
  "requirements": {
    "turn-07/emphasis": {
      "scope": "narration", "subject": "turn-07", "role": "speaker",
      "criterion": "emphasis", "style": "dialogue", "representation": "audio",
      "context": "take 2, 00:07 to 00:10", "inputs": ["take"], "applicable": true
    }
  }
}
```

From the critique skill directory run the following commands. The first returns exit 2 for open work.

```powershell
python scripts/incremental.py --root DRAFT --spec voice.json --out request.json
python scripts/incremental.py --root DRAFT --spec voice.json --observations DRAFT/review/voice-r2.json --previous previous-report.json --out review-r2.json
```

Use the actual `token` from the request for that input revision. Supply a named `reviewer`, precise `location`, concrete `observation`, numeric `score`, boolean `defect` and a specific `correction` for a failure. Only enter new observations after inspecting the evidence. The token binds inputs and versions. It cannot prove the reviewer's judgment. With no previous report, omit `--previous`. In preflight put its draft-local path in `previous`. Keep that report separate from the new output. Unchanged inputs alone cannot supply missing evidence.

Set `applicable` to null for unknown scope. Only conditional exclusions with `conditional: true`, `applicable: false` and a reason can be skipped. For temporal, technical, delivery or master checks name the exact `output` input and include it in each relevant dependency list. Use `human: true` for a fresh judgment. Human, delivery and master rows require new observations. Never carry a decision or a failed rating forward as a pass.

The workflow writes a report under `.content-studio/preflight/reviews` and checks the evidence again on resume. Read `unique_required`, `unique`, `reused`, `excluded`, `open`, `failing`, `weakest` and the per-key mapping together. An authored temporal scan can be reused from an already completed stage only after matching its recorded digest, media, scanner and decoder. The playback and anomaly verdicts remain separate.

### Corrections

Keep the original files. Compare a bounded alternate using `--previous` and `--target`. A changed dependency invalidates downstream interactions. An unchanged or missing target, an incomplete candidate or any regression retains the baseline. A successful comparison still requires human review.

For edited and authored films, bind every repair to a `preview` object with integer `start` and exclusive `stop`. The range must fit inside one `render_policy.previews` entry for the same `target`. This includes identity, specialist, proof and master repairs. A hold forbids new repair jobs. Before an attempt or replay, the runtime checks the plan hash, step, route, attempt index, exact repair record and current preview permission. The approved command must use the same range and invoke the guarded renderer. Arbitrary external programs are not sandboxed by the dispatcher.

A pending proof or master candidate requires replay against the current baseline and candidate render and ledger hashes. Missing old receipt fields require review. Preserve the incumbent and the exhausted attempt journal.

For automatic retries on a step, preapprove `auto_repair: true` with one or two `repairs`. Each has a `target`, `change`, exact `command` argument array, `timeout` in seconds, new `observations` path and `paths` mapping changed input names to new output paths. The approved worker must write only those alternate files. Only explicit step submission can launch a repair. A failed claim consumes its attempt. Inspect the journal on exhaustion. Hold unresolved checks for review. [Authored proof and master repairs](authored-review.md) keep their separate render and ledger commands.

Use this graph alongside the specialist's native validator. It verifies submitted evidence and dependencies. It does not generate subjective ratings, replace the storyboard decision or authorize delivery.

## Group compatible observations

Use [grouped.py](../../content-studio-video/review/critique/scripts/grouped.py) with the same specification. Mark model-eligible rows with `"method": "ai"` and explicit `modality`, `view`, `context` and `location`. Use `human`, `specialist` or `deterministic` for the other routes. Unspecified routes remain manual. Keep exact delivery, master decisions and first-viewer checks human. An image cannot establish a movement. Keep different poses, views, camera crops, time ranges, modality, dependencies and evaluators separate.

```powershell
python scripts/grouped.py --root DRAFT --spec hand.json --results new-observations.json --out packets.json --limit 8
```

Without an adapter this prepares packets and records zero calls. Supply an approved local process using `--adapter PROGRAM ARGUMENTS` last. Each invocation receives one JSON request on stdin with evidence paths relative to the draft, hashes, shared context, a prompt and keyed questions. The adapter must inspect the named evidence and return a JSON array on stdout. Limit the run with `--max-calls`. Do not send private evidence to external services without authorization.

Each answer needs its own key, token, location, observation, status, numeric score and defect flag. An unresolved answer can give a reason in the observation and omit the score. Return an explicit correction for each defect. Keep supported results, split ambiguous items into smaller packets and escalate after two retries. Reduce `--limit` for crowded detail. A low score triggers a repair, never another vote on the same picture. Use the resulting records as the step's observations.

For an authored subset, supply `--matrix required-observations.json`. In this mode the spec declares `inputs`, `output`, `render_sha256`, `stage`, `evaluator` and an `evidence` array. Each entry supplies `keys` from the matrix, `modality`, `view`, `context`, `location` and `inputs` including the exact output. Pass the exact prior gate report with `--review` to select only missing cells. Carry located observations into the corresponding native ledger rows. Check counts, connections, offsets and temporal records with their native validators. A subset cannot close the full matrix.

Report independent criteria, initial packets, dispatched adapter calls, retry calls, verified reuse, unresolved checks and specialist routes separately. Routing a deterministic check does not establish execution. Compare grouped and single-item results on representative evidence before relying on a new evaluator. If detail or consistency suffers, split the group. Never infer model calls from the number of rows.
