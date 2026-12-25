---
name: content-studio-social-youtube-analytics
description: Refresh and interpret owned YouTube channel analytics for Content Studio videos and ideas.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# YouTube Analytics

Use the existing owned-channel collector; this skill does not create a parallel analytics store. For a configured channel, run `python <bundle>/skills/content-studio-video/edit/clip-edit/scripts/content.py insights --channel <slug> --refresh --vtr-count 20`. For a bounded video report, run `python <bundle>/skills/content-studio-video/edit/clip-edit/scripts/content.py analytics --channel <slug> --last 5` or select `--video <id>`. Read the resulting channel `analytics/` records and `analysis/analytics/insights.json` when present. If authorization or a Studio measurement is unavailable, report that field as unavailable.

The API report can use a draft's YouTube upload receipt ahead of archive backup. It verifies the ID, ownership and public status through the YouTube Data API before collecting metrics. For an age-matched comparison, add `--first-days 7` to request the first seven Pacific calendar dates including publication day. Check the date basis and requested window in `metrics.json`. These reports default to their own `analytics/first-7-days/` tree. Record missing or partially processed dates. Python installations without IANA timezone data need `tzdata` for Pacific dates.

Apply [YouTube measurement guidance](../../../content-studio-video/planning/ideagen/references/measurement.md) and [the shared record structure](../../references/analytics.md). Keep owned Analytics and Studio numbers distinct from [public competitor observations](../../../content-studio-video/planning/ideagen/SKILL.md). Compare like formats and similar ages, include collection time and sample size, and frame creative recommendations as evidence-linked candidates for review. For new ideas, hand the result to [video ideagen](../../../content-studio-video/planning/ideagen/SKILL.md).

For agent-written findings attached to the published archive, hand these owned reports to [Video Insights](../../../content-studio-video/planning/video-insights/SKILL.md). It preserves one channel note and one note per verified published video; no insight history is attached to a draft.
