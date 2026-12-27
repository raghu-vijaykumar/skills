# LinkedIn presence command contract

Run `node content-studio/scripts/cli.mjs linkedin history` in the repository. Each operation accepts the same optional `--workspace <path>`. Store each durable source record under `presence/inputs/<run>.json`. Use UTF-8 JSON with an items array and an optional summary string. Keep the summary concise and include source limitations. Record only relevant public professional details and minimal excerpts. Never save credentials, confidential material or raw personal profiles in reports.

Use `linkedin <scan|week|analytics|note> --run <lowercase-slug> --input <absolute-file>` after the CLI path. The same operation and ID replay the saved result. Use a new ID for new evidence. On a busy history lock retry once the writer finishes. Never delete an active lock. Read previous decisions before regenerating a slot. Keep planned dates and draft IDs in the week summary and save later changes as notes.

- **scan** Each item needs url (direct HTTPS LinkedIn link), source, context, reason, action (comment, reply, react, follow, connect or message), publishedAt (ISO timestamp of post or comment), and integer scores relevance, value and discussion from 0 to 5. A four means a specific fit or useful contribution and five means unusually strong. Both relevance and value must reach four. Add author, reaction, lastActivityAt and stable commentId when available. Include draft for any written action. For a reply use the parent post link and comment ID. Only record lastActivityAt with evidence. Do not estimate timestamps from vague search snippets.
- **week** Each candidate needs topic, angle, source and 0–5 scores for depth, evidence, discussion and growth. Require credible support (evidence at least three), weight discussion twice and use growth to break ties. Include a proposed date. Supply at least three distinct supported candidates. If short, research more before retrying. The resulting IDs become private draft IDs.
- **analytics** Each item needs topic, source, observedAt, period, format and url. Include available nonnegative integer impressions, followers gained, reactions, profile views and substantive exchange count (substantive). Provide discussionEvidence for that count. Use separate run IDs for different comparison windows or formats. Keep unavailable fields null. A zero needs a measured observation. State sample size and uncertainty in summary.
- **note** Store a dated decision with draft ID or URL, user feedback and next action. Retain user preferences and confirmed interactions only. A note does not approve a post.

## Authorized reads

For a known post use `linkedin observe --urn urn:li:share:123` or a ugcPost URN. Use own posts for metrics. This reads the first page of comments and available lifetime totals. Treat feedback as partial. Inspect gaps and fall back to supplied evidence. Never request write access for reads or display tokens.

An authorized app may supply a local ignored `secrets/linkedin-read-token.json` with accessToken, ISO expiresAt and space-separated scope. Otherwise the existing token is checked. The ordinary publisher connection alone does not grant [comment reads](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/comments-api) or [member post analytics](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/members/post-statistics). These need r_member_social_feed and r_member_postAnalytics respectively. The API version follows CONTENT_STUDIO_LINKEDIN_API_VERSION. Never assume access or treat a failed read as an empty discussion.

## Public discussion dates

Prefer explicit timestamps. For an original post without one, the CLI can infer the activity creation time from a 19-digit activity ID. Omit publishedAt, set dateSource to `activity-id` and record independent dateEvidence from the public post and indexed snapshot. Treat this as an inference. Reject inconsistencies, reshares with ambiguous dates and undated leads. Never use a parent ID to date a reply.

For a post from the past seven days, describe a visible comment in commentEvidence when its exact timestamp is unavailable. Leave lastActivityAt absent. The comment cannot predate the post. For older posts require a verified lastActivityAt. A crawl date alone never establishes engagement.

## Ranking English discussions

Record language as English only after reading the original post. English UI, hashtags, translated extracts or an English draft do not establish language. Exclude uncertain and non-English originals.

For each eligible post collect visible reactions and comments as separate integer counts with source link and observation time. When possible include up to four other recent original English posts from the same author in authorPosts, newest first, each with url, reactions, comments and observedAt. Use a comparable period and report the sample size. Never infer counts from a snippet or a partial list of comments.

Rank by median reactions plus comments per distinct sampled post, then relevance to the target topics, then contribution and discussion scores. Label a single observation as a one-post estimate. If either count is missing, skip that sample. Rank unknowns last and show unavailable. Follower totals and impression estimates do not count. Keep the existing quality, freshness and duplicate filters before final ranking.

## Highest interactions in 24 hours

Use scan with mode set to top24, topics listing actual searches and items containing the usual scan fields plus topic, author, reactions, comments, observation time and an editable comment. Sample 20-30 distinct queries across secure AI, ML infrastructure and distributed systems. Rotate queries using history. Record coverage and missing counts in summary. Count each original English post once. Check the actual text and age, exclude translated posts, and require both visible numbers. Never treat an absent count as zero.

Pool the full eligible sample across topics, then keep the ten highest reaction plus comment totals. Ignore reposts, followers and author medians. Retain the relevance and value floor, skip prior recommendations and break ties by relevance. Never expand beyond 24 hours. Show both components and link each post. Label the maximum as observed within the sample. Report fewer when evidence is insufficient.
