---
name: content-studio-video-ingest
description: Order and deduplicate camera clips before manual editing.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-ingest

Before production edits, complete the mandatory `content-studio-workflow` precheck with the selected method, exact script, output, estimate, fallback, and review criterion. Use `scripts/order.py` for capture-time ordering in a draft. The source preprocessor also performs exact-duplicate quarantine and near-duplicate review; use it for a raw folder until the standalone dedupe entrypoint is extracted. Number originals in their existing folder for direct Kdenlive import without duplicating or linking media. Review renames and quarantined duplicates. Run the workflow precheck before mutations.
