---
name: content-studio-video-style-tech-dispatch
description: Use the Tech Dispatch treatment for supported carousels and posts.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-style-tech-dispatch

Run the mandatory `content-studio-workflow` precheck before production edits. Select the exact supported style, renderer and method scripts in the approved plan. Tech Dispatch currently supports carousel and post, not video. Check the package's style registry before export, inspect each card at delivery size, and read [Tech Dispatch guidance](references/tech-dispatch.md).
