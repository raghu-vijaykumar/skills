---
name: content-studio-video-style-evidence-lab
description: Use the Evidence Lab treatment for sourced video, carousel, or post work.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-style-evidence-lab

Run the mandatory `content-studio-workflow` precheck before production edits. Select the exact supported style, renderer and method scripts in the approved plan. Keep source assets and attribution next to each claim. Review source legibility, scene timing, and rendered output; read [Evidence Lab guidance](references/evidence-lab.md).
