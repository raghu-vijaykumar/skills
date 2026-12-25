---
name: content-studio-video-restoration
description: Apply diagnosis-first picture denoise, deflicker, lens correction, sharpening, or refinement.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-restoration

Before production edits, complete the mandatory `content-studio-workflow` precheck with the selected method, exact script, output, estimate, fallback, and review criterion. Choose one exact method script and compare it with untouched source. Available scripts are `denoise_light.py`, `denoise_medium.py`, `denoise_nlmeans.py`, `deflicker.py`, `lens.py`, `sharpen_light.py`, `sharpen_medium.py`, and `refine.py`. A deblur model is not implemented; conservative sharpening cannot recover missed focus. Review temporal side effects and the delivered output.
