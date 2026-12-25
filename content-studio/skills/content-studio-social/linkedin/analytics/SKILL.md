---
name: content-studio-social-linkedin-analytics
description: Analyze supplied personal LinkedIn post analytics and publication receipts without claiming a live collector.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# LinkedIn Analytics

Use the personal LinkedIn workspace and published post IDs from [LinkedIn Author](../author/SKILL.md). The current `content-studio linkedin` CLI records publication receipts but has no analytics-read command. The `w_member_social` publishing connection alone is not evidence that analytics access is available. Use an account export, a user-supplied Insights capture, or an authorized connected source when available; do not fabricate a live result.

For each post, record the source and observation time, reporting period, format, post URL, and only metrics actually present. Keep missing fields `null`. Compare posts by format and age, distinguish impressions from public reactions, and identify the uncertainty behind any recommendation. Use [the shared record structure](../../references/analytics.md). Store raw captures and derived reports in the personal content workspace, outside this repository. An analytics review never changes publication approval or triggers a new post.
