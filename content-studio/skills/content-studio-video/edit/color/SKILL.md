---
name: content-studio-video-color
description: Diagnose and apply reviewed looks or shot matching to edited footage.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-color

Before production edits, complete the mandatory `content-studio-workflow` precheck with the selected method, exact script, output, estimate, fallback, and review criterion. Use `scripts/preset.py` for a selected existing look and `scripts/shot_match.py` for a reference-matched correction. Compare the untouched edit, check temporal consistency, and review affected ranges. A standalone LUT method is not yet a supported script.
