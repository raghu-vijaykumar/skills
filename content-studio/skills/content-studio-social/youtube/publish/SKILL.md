---
name: content-studio-social-youtube-publish
description: Publish or schedule an approved Content Studio video to YouTube after its separate publication authorization.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# YouTube Publish

Use the existing [video publishing skill](../../../content-studio-video/delivery/publish/SKILL.md) and [publishing contract](../../../content-studio-video/animation/videogen/references/publishing.md). This leaf selects the YouTube route; it does not implement a second uploader.

Review the approved full master, title, description, thumbnail, credits and package hashes. New thumbnails follow the [reference-led AI thumbnail workflow](../../../content-studio-video/edit/clip-edit/references/thumbnail.md), with the creator's supplied photo included when provided. Run `node <bundle>/scripts/cli.mjs publish --channel <slug> --draft <id>` for a dry run. For an independently configured Remotion project, the compatible route is `videogen publish <id>`. Only after an explicit request for that package use the confirmed YouTube command; `--at <ISO timestamp with offset>` selects native scheduling. Keep the returned video ID and receipt, and reconcile uncertain responses before retrying. Public backup and archive remain a separate [delivery operation](../../../content-studio-video/delivery/archive/SKILL.md).
