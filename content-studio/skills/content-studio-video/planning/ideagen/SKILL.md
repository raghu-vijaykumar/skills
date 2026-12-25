---
name: content-studio-video-ideagen
description: Find and research a short or long video idea using a channel's own analytics, curated digest, and public comparison videos. Use before creating a draft or when reviewing which style experiment to try next.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# Content Studio Ideas

Choose a channel from `content-studio-video/edit/clip-edit/config.json` and its ignored local override. Use [Social YouTube Analytics](../../../content-studio-social/youtube/analytics/SKILL.md) to refresh and interpret the channel's owned measurements before planning an idea. Read its `analysis/analytics/insights.json`, dataset and retention report; note unavailable CTR, VTR, or retention explicitly. Use [measurement guidance](references/measurement.md) to turn the data into reviewable recommendations.

Read [Video Insights](../video-insights/SKILL.md) at channel scope and relevant published-video scope. These are agent-written, evidence-linked findings from the archive. Cite the supporting published IDs in a new idea proposal; the new draft does not own the insight history.

Run the bundled [digest](references/digest.md) for dated leads, and use agentic web research to check primary sources. Find public comparison videos relevant to this topic, then collect their observable statistics with `python <bundle>/skills/content-studio-video/edit/clip-edit/scripts/content.py competitors --channel <slug> --topic "<topic>"`. Public views, likes, comments, publication dates, and titles are comparison signals; do not infer private CTR, VTR, or retention. Record source URLs and collection time.

For a general-audience slate, score how readily people can recognize the question before hearing technical terms. Check dated signals and comparable YouTube videos for interest among general viewers. Include the relatable opening question, what the first shot shows, the plain-language takeaway, and the evidence of potential reach.

Score candidate topics against this channel's audience, format, packaging, mechanism, evidence, and production effort. Propose one idea with the runner-up and the observed reason for the choice. Treat a small channel or small style cohort as uncertain. Do not promise virality.

For Revise Labs, present a ballot for every new video and wait for the creator's explicit topic and format choice. Each option needs a working title and hook, takeaway, tone or genre, visual style and mechanism, format and runtime, dated relevance with sources, observable YouTube comparisons, owned audience fit and the main downside. Rank reach potential and explain the criteria and uncertainty. Google Trends and other discovery signals are optional evidence when verified. Identify date-driven and evergreen ideas accurately. Keep rejected and pending options out of production drafts. A topic or format change requires another vote.

Use `python <this-skill>/scripts/plan.py --channel <slug> --name "<idea>" --kind short|long --digest-json <channel-root>/analysis/digest/latest.json` after topic selection. The planner creates one editable draft and marks digest leads unverified. Use `content-studio-video-styles` to inspect available treatments, then record theme, style, and the published insights informing the choice in its brief. Measured results belong to published video IDs, not the draft. Changes to shared style presets require human review. For production, invoke `content-studio-video-videogen` or `content-studio-video-preprocess`; publishing and archive are separate skills.

For a new Revise Labs draft, add `--idea-vote <json>` to the planner after the creator replies. Record `approved: true`, the voted title in `idea`, `short` or `long` in `kind`, and the creator's actual approval in `user_decision`. The planner checks the selected title and format and copies the record into the draft. An editorial ranking or silence is not a vote.

For a channel-neutral original explainer, use `--project-root <videogen-project> --name "<idea>" --kind long --promise "<concrete viewer outcome>"` instead of `--channel`. This creates a Core Explainer draft without channel analytics or invented performance figures. Research and scene authoring still follow the [idea-to-explainer route](../../animation/videogen/references/idea-to-explainer.md).
