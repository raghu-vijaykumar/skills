---
name: content-studio-video-stabilize
description: Apply reviewed two-pass camera stabilization to a diagnosed clip.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-stabilize

Before production edits, complete the mandatory `content-studio-workflow` precheck with the selected method, exact script, output, estimate, fallback, and review criterion. Use `scripts/vidstab.py` after diagnosing unstable motion and checking crop risk. Compare a bounded preview with the original; preserve source and review the exact output. This wrapper uses the maintained polish engine.
