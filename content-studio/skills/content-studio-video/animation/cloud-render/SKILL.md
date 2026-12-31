---
name: content-studio-video-cloud-render
description: Run a bounded, approved multiview character shape study on a Colab T4 from native Windows, verify downloads and disconnect.
---

# Cloud character study

During planning, use the [asset library](../../../content-studio-asset-library/SKILL.md) before creating visual assets. Search local versions first, then free sources. Reuse a verified fit or adapt it. Require 4.5/5 per applicable criterion and a documented search miss before any new generation.

Use [Content Studio preflight](../../../content-studio-workflow/SKILL.md) and the [identity workflow](../../../content-studio-workflow/references/identity-review.md). This skill covers one isolated shape candidate or an S02A diagnostic asset. Never dispatch a movie, rig, paid top-up or substitute GPU. Keep paused local builds paused.

1. Inspect native Windows with `uv tool install google-colab-cli==0.8.1` if missing. Run `python -B scripts/colab_render.py inspect`. Sign in separately with `colab usage` if required. Never paste tokens or authorization codes. Verify usage, zero other assignments, access rights and source eligibility. Do not infer available hardware or credit origin from a positive balance.
2. Prepare the editable [plan fields](references/contract.md). Compare all six views to the approved design. Check each readiness rating at 4.5. For an [isolated study](references/contract.md#isolated-shape-study) only, preserve correctable drawing findings for model review. Block unknown readiness or untracked issues. Require every applicable model check at 4.5 before rigging. Hidden facial details at the rear still need visible-view evidence. Separate pose instructions from identity.
3. Use `check --folder DRAFT` before `run --folder DRAFT`. Prefer private Drive staging when authorized. Use the [included balance mode](references/contract.md#before-spending) when explicitly authorized. Monitor real progress separately from billing. Otherwise require sufficient verified included balance for the complete operation. Stop before allocation on unknown cost, insufficient time, account ambiguity or missing approval.
4. Verify the owned lease ends before reviewing assets. For an interrupted job run `release --folder DRAFT --plan SHA256` using the original plan digest. Never stop a default session or all sessions. Repeating run verifies the saved archive without requesting another VM.
5. Compare the downloaded GLB and six body and face projections against the approved design, including both held-out views. Check camera orientation and scale first. Route specific defects through bounded correction, dependency retest and rollback. No automatic approval or promotion. Require independent rig, action and final output checks downstream.

Keep disposable files in a unique run under Windows `%TEMP%\content-studio`. In `finally`, release owned compute and clean only that run after consumers exit. Preserve the durable lease and results. Run temporary work via [task_temp.py](../../shared/task_temp.py). See [limitations and evidence](references/contract.md) before claiming cloud success.

## Reusable characters

Follow the [component workflow](../../../content-studio-workflow/references/identity-review.md#editable-characters) for every character. Start from an existing version, template or one isolated reconstruction. Inspect the underlying body, separate movable pieces and test the assembled likeness and every applicable component at S02A before rigging. Keep diagnostic candidates out of the production library until reviewed.

## Existing mesh

For a requested geometry-guided trial use [Omni point control](references/contract.md#omni-point-control) in a separate isolated study. Explicitly review the source model and point cloud for upload. Compare the entire output to the frozen baseline and stop on regressions. This method never modifies the input mesh.
