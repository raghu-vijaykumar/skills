---
name: content-studio-video-source-cleanup
description: Compare camera-source speech cleanup methods before manual editing.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-source-cleanup

Before production edits, complete the mandatory `content-studio-workflow` precheck with the selected method, exact script, output, estimate, fallback, and review criterion. After diagnosing an audible issue, choose `deepfilter.py`, `afftdn.py`, or `keep_source.py`; each is a distinct entrypoint to the maintained source-preparation engine. These scripts prepare a clip and may also write its blur review report. Compare candidate WAVs and verify the exact processed clip; skip denoise when the source is already clean.
