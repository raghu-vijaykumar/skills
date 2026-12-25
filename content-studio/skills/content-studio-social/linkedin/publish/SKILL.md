---
name: content-studio-social-linkedin-publish
description: Publish an exact approved personal LinkedIn package through the Content Studio dry run and explicit confirmation gates.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# LinkedIn Publish

Use the reviewed draft created by [LinkedIn Author](../author/SKILL.md). The existing `content-studio linkedin` CLI owns OAuth, media upload, the versioned Posts API and receipts; this leaf adds no second publisher.

Run `content-studio linkedin resume --draft <id>` and require `approved: final`. Show `content-studio linkedin publish --draft <id>` to record the dry run with exact copy and file hashes. Only after a separate explicit instruction to publish that specific package call `content-studio linkedin publish --draft <id> --confirm --authorization-note "<user authorization>"`. A changed package requires renewed review and dry run. If access is unavailable or a post response is uncertain, leave the package intact and reconcile before any retry. Read [the author workflow](../author/references/workflow.md) for workspace and connection details.
