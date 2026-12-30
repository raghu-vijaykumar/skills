---
name: content-studio-video-planning
description: Route video ideas and visual treatments to independently callable planning skills.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-planning

Use [video insights](video-insights/SKILL.md) to read the channel and relevant published-video findings before proposing a new video or edit. Use [ideagen](ideagen/SKILL.md) for researched ideas and [styles](styles/SKILL.md) for the current catalogue, treatment, and storyboard. Default to [multi-panel sheets](styles/SKILL.md#multi-panel-storyboard-sheets) for new storyboard images. Identify the available style and format before promising an output. Planning may inform the precheck; production changes follow its approved plan.
