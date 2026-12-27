---
name: content-studio-video-render
description: Render bounded Remotion evidence and full delivery output.
---

All Shorts require [paired critique](../../../review/critique/references/artifact-scoring.md#shorts) before recording or rendering and again on the exact master. Require **4.5/5 each for narration and virality potential**. Add both checks to the plan and checklist. Revise weak beats and rescore before proceeding. Keep existing narration and listening checks.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-render

Before production edits, complete the mandatory `content-studio-workflow` precheck with the exact method, script, outputs, estimate, and review criterion. Use `scripts/preview-range.mjs` with explicit `--from` and `--to` for bounded evidence; inspect hero elements and motion. For an authored film, use `scripts/full-review.mjs <id>` or `videogen render <id> --review` to produce the complete cut and SHA-256 in the draft’s `.content-studio/review/` folder. Use the intended ending and audio settings. Follow the [first full cut](../../../../content-studio-workflow/references/planning.md#first-full-cut) workflow before detailed fixes. Use `scripts/delivery.mjs` only after approved review. The scripts forward to the same maintained videogen CLI with different fixed routes.
