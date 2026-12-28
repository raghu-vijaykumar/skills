---
name: content-studio-video-quality
description: Measure reference-based video quality when a comparable source exists.
---

[Shorts](../critique/references/artifact-scoring.md#shorts) · Run `scripts/scan_ranges.py` on all originals and the master. Review every flag in motion.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-quality

Before production edits, complete the mandatory `content-studio-workflow` precheck with the selected method, exact script, output, estimate, fallback, and review criterion. Use `scripts/measure.py` to report SSIM, PSNR, and VMAF against a suitable reference. These metrics cannot prove that a creative edit or enhancement looks better. Check representative motion and exact delivered output as well.
