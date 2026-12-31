# Visual asset library

Use Python 3.11+ from the repository root. Point `$draft` at an existing draft. Supply only public search terms. The CLI does no generation.

```powershell
$lib = 'content-studio/skills/content-studio-asset-library/scripts/assets.py'
$plan = Join-Path $draft '.content-studio/preflight/plan.json'
python -B $lib --folder $draft subjects $plan
$need = @('--subject','cup','--kind','prop','--query','cup','--style','anime','--use','film')
python -B $lib --folder $draft search @need
python -B $lib --folder $draft template prop
```

The catalog lives under the channel's `assets/reuse/<id>/<version>` for drafts below `drafts/`. A standalone folder uses its own `assets/reuse`. Search matches all query words against indexed metadata. Try short names, tags and synonyms. Only an exact kind, style and use match with current evidence is eligible. Legacy channel models, stock and studio indexes remain leads for inspection. A search miss describes this query and provider coverage only.

- Use `--local-only` for private discovery. On a miss or with `--broaden`, the CLI filters the [Poly Haven catalog](https://polyhaven.com/our-api) locally for models, textures or HDRIs. For materials it also sends the public query to [ambientCG](https://docs.ambientcg.com/api/v2/full_json/). No draft media is uploaded. Cite Poly Haven in interfaces using its data.
- For image, rig and motion needs, external model hits are potential starting points only. Manually check other appropriate sources and record the results in the decision. Inspect license and provenance per file, including [Poly Haven terms](https://polyhaven.com/license) and [ambientCG terms](https://docs.ambientcg.com/license/).
- `fetch mountainside gltf/1k/gltf <new-folder>` after `--folder $draft` stages an explicit Poly Haven variant, dependencies and unreviewed `source.json`. Choose a variant from the provider's files API. The default total is capped at 128 MiB. Check sizes, provider checksums and local hashes. Other providers use manual staging.
- Use [the scoped runner](../content-studio-video/shared/task_temp.py) for disposable downloads. Keep all review consumers in the same run before cleanup. Never open untrusted scripts.

## Review and register

Fill the template beside the candidate package. Use a stable ID, a fresh version, creator, source URL or owned source, reviewer, intended style and use. Supply relative file and evidence paths with lowercase SHA-256. List every texture, external buffer and editable dependency as `"dependencies": {"relative/path": "sha256"}`. Copy the provider manifest fields as appropriate. Check the actual grant, save rights evidence, set `rights` to `owned`, `CC0`, `CC-BY` or `licensed` and set `cleared` only after review. Include required attribution in `credit` and the delivered credits.

Each rating needs its own numeric score, `defect: false`, observation, precise location, evidence path and hash. Cover provenance, integrity, appearance, style, fitness and every kind-specific criterion in the template. Add granular checks such as `handle/attachment` where applicable. Missing required ratings, any defect, or a single score below 4.5/5 blocks registration. The validator checks submitted evidence and grades. Reviewers determine actual visual quality, license scope, completeness of dependencies and extra criteria. Keep the approved version while correcting a candidate.

```powershell
python -B $lib --folder $draft register $report
python -B $lib --folder $draft search @need
python -B $lib --folder $draft lock @need --decision $decision
python -B $lib --folder $draft resolve $pin
```

## Bind a choice

Pass the path to a JSON file as `$decision`. A reuse example follows.

```json
{"select":"library/clay-cup/1.0","reviewer":"art lead","reason":"The rim profile and scale match the storyboard."}
```

Before generating, inspect `search @need --broaden` and give a specific rejection for every returned key. An empty rejection map is valid only with zero hits. A missing provider response blocks the decision.

```json
{"select":"generate","reviewer":"art lead","reason":"The shot needs a transparent vessel with a hollow handle.","reject":{"polyhaven/example":"Solid opaque handle"},"why_not_adapt":"The interior profile would have to be rebuilt for the macro shot."}
```

Lock repeats discovery and writes a content-addressed receipt under `.content-studio/assets/`. Copy the returned pin into `plan.asset_library` using the subject as key. For example, use `"asset_library":{"cup":"<pin>"}` and put `"reuse_assets":["cup"]` on the consuming step. Use `generate_assets` for creation. A design's character-prompt step defaults to generating all designs. Set its generated subset explicitly for mixed plans or use an empty list and no generator command when all sheets are reused. A separately sourced part gets its own ID even if its parent is already listed.

Search for design sheets as `image` and for cloud geometry as `character` or `model`. The workflow runner supplies `CONTENT_STUDIO_ASSETS` as a JSON object keyed by subject. Load the resolved `path` for reuse. Carry `sha256` and `credit` into source records. For generation the decision is source-only. Existing authored and human gates apply to the resulting work. Resolve rechecks local matches, version files, dependencies, evidence and decisions offline. Repeat discovery for changed requirements or a new sourcing decision. Adding a matching version invalidates earlier search results, so promote generated assets after completing the plan or replan with a reuse pin. Receipts detect changes and rely on trusted local review records.

Run the offline suite through the temporary runner.

```powershell
python -B content-studio/skills/content-studio-video/shared/task_temp.py asset-tests -- python -B -m unittest discover -s content-studio/skills/content-studio-asset-library/tests
```
