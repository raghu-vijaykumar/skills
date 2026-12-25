---
name: content-studio-video-style-hairline
description: Use the Hairline animation style for a focused visual mechanism in video.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-style-hairline

Run the mandatory `content-studio-workflow` precheck before production edits. Select the exact supported style, renderer and method scripts in the approved plan. Hairline is video-only. Read [its detailed reference](references/hairline.md) and preserve the [upstream license](upstream/LICENSE). Review resting, intermediate, and answer states plus a motion range in the narrated scene.
