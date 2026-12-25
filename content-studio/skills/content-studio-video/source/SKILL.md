---
name: content-studio-video-source
description: Route raw camera footage inspection, ingest, preprocessing, blur review, and stabilization.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-source

Use [ingest](ingest/SKILL.md) for capture order and duplicates; [preprocess](preprocess/SKILL.md) for coordinated individual clip preparation; [sync](sync/SKILL.md) for separate-recorder offset, drift, and bounded audition; [blur review](blur-review/SKILL.md) for candidate spans and approved cuts; and [stabilize](stabilize/SKILL.md) for approved motion correction. Start with the mandatory workflow precheck before changing source or draft files. Originals remain available; a raw folder stops at the manual-edit handoff by default. An explicit full-footage assembly request routes to [long cut](../edit/long-cut/SKILL.md).
