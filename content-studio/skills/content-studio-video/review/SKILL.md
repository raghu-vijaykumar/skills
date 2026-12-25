---
name: content-studio-video-review
description: Route frame and audio understanding, objective quality checks, comparison, and exact-master review.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-review

Use [understand](understand/SKILL.md) for evidence linked to a supplied render, [quality](quality/SKILL.md) for applicable metrics, [benchmark](benchmark/SKILL.md) for synchronized candidates, and [final render](final-render/SKILL.md) for delivered picture and audio. Read-only diagnosis can inform the plan. Any correction follows the mandatory precheck and is rechecked in the exact output.

Use [critique](critique/SKILL.md) for creative reference matching, including partial reconstructions and cuts with different timing. It produces timecoded findings and retests for the next revision.

For authored videos, [review the whole cut](../../content-studio-workflow/references/planning.md#first-full-cut) with its audio and resolve structural feedback before detailed visual critique.

Use the [3D checkpoints](../animation/engineering-3d/references/code-first-explainer.md#workflow-in-order) to review assembly and mechanism proofs, then check the same action in the narrated cut and exact master.
