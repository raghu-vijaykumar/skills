---
name: content-studio-social-instagram-analytics
description: Analyze supplied Instagram Reel insights and publication receipts without claiming a live collector.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# Instagram Analytics

The existing Instagram route publishes Reels and stores receipts, but the bundle has no Instagram Insights collector. Use an account export, user-supplied Insights capture, or an authorized connected source when available. Publishing credentials alone do not establish analytics access.

Record the account, Reel ID and URL, source and observation time, reporting period, Reel age, and metrics actually present. Treat unavailable metrics as `null`, not zero. Compare Reels with similar age and format; distinguish owned insights from public views, likes and comments. Cite the observed records for any proposed hook, pacing or visual experiment. Follow [the shared record structure](../../references/analytics.md) and keep exports outside this repository. This read-only review does not authorize publication.
