---
name: content-studio-video-delivery
description: Route approved video packages to publication or independent archive.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-delivery

Use [publish](publish/SKILL.md) only after package approval and a separate explicit publication request. Use [archive](archive/SKILL.md) independently for public-copy backup and verification. Do not infer publication authorization from a production plan.
