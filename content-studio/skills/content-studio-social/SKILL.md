---
name: content-studio-social
description: Route Content Studio social content to YouTube, LinkedIn or Instagram authoring, publishing and analytics skills.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# Content Studio Social

Choose the platform and operation before opening a specialist skill:

| Platform | Create or prepare | Publish | Analytics |
| --- | --- | --- | --- |
| YouTube | [Video](../content-studio-video/SKILL.md) and [ideagen](../content-studio-video/planning/ideagen/SKILL.md) | [YouTube Publish](youtube/publish/SKILL.md) | [YouTube Analytics](youtube/analytics/SKILL.md) |
| LinkedIn | [LinkedIn presence](linkedin/SKILL.md) or [LinkedIn Author](linkedin/author/SKILL.md) | [LinkedIn Publish](linkedin/publish/SKILL.md) | [LinkedIn Analytics](linkedin/analytics/SKILL.md) |
| Instagram | [Video](../content-studio-video/SKILL.md) for a Reel | [Instagram Publish](instagram/publish/SKILL.md) | [Instagram Analytics](instagram/analytics/SKILL.md) |

Production follows the [mandatory precheck](../content-studio-workflow/SKILL.md) and the selected platform's review stages. Publishing has its own explicit authorization. Analytics records the owned data source, observation time and unavailable metrics without changing platform content or conferring publishing permission. The YouTube collector already exists. LinkedIn presence supports permission-checked reads of known posts and a combined final review for private drafts. Instagram uses supplied data.

For platform-neutral measurement records, use [the analytics structure](references/analytics.md). Keep account data, drafts, receipts and credentials in their personal or channel content workspaces outside this bundle.
