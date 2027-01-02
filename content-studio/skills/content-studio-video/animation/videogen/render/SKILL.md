---
name: content-studio-video-render
description: Render bounded Remotion evidence and full delivery output.
---

Shorts · [Gate](../../../review/critique/references/artifact-scoring.md#shorts) narration, virality and video quality at ≥4.5 each before recording/rendering and on the exact master. For new 1080p HDR Shorts, target 12–15 Mbps average video bitrate and raise it if quality drops.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-render

Follow the [identity and render gates](../../../../content-studio-workflow/references/identity-review.md). Approve every character design at intake and compare the first asset before rigging. Require 4.5/5 on every applicable prerequisite before full rendering or resume. Use only affected views and ranges for evaluation and repairs.

Before production edits, complete the mandatory `content-studio-workflow` precheck with the exact method, script, outputs, estimate, and review criterion. Use `scripts/preview-range.mjs` with explicit `--from` and `--to` for bounded evidence; inspect hero elements and motion. For an authored film, use `scripts/full-review.mjs <id>` or `videogen render <id> --review` to produce the complete cut and SHA-256 at the approved proof path. Use the intended ending and audio settings. Follow the [first full cut](../../../../content-studio-workflow/references/planning.md#first-full-cut) workflow before detailed fixes. Use `scripts/delivery.mjs` only after approved review. The scripts forward to the same maintained videogen CLI with different fixed routes.
