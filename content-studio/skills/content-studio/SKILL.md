---
name: content-studio
description: Route a Content Studio idea or supplied media through approved production, review, publication, and archive.
---

Every new reel, Short and long-form video includes music by default. For each new video or audio production, search the live [YouTube Studio Audio Library](https://www.youtube.com/audiolibrary) for music and relevant sound effects. Use only this library for added tracks and effects. Follow the creator’s explicit sound direction, including silence, and preserve existing approved mixes. Keep isolated stems clean. Follow the [music and SFX workflow](../content-studio-video/audio/music/SKILL.md) at intake, on the timeline and during exact-master review.

For every video, load channel defaults and run [preflight](../content-studio-workflow/SKILL.md) first. [Shorts](../content-studio-video/review/critique/references/artifact-scoring.md#shorts) require all three gates. For new 1080p HDR Shorts, target 12–15 Mbps average video bitrate and raise it if quality drops.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# Content Studio

During planning, use the [asset library](../content-studio-asset-library/SKILL.md) before creating visual assets. Search local versions first, then free sources. Reuse a verified fit or adapt it. Require 4.5/5 per applicable criterion and a documented search miss before any new generation.

Follow the [identity and render gates](../content-studio-workflow/references/identity-review.md). Approve every character design at intake and compare the first asset before rigging. Require 4.5/5 on every applicable prerequisite before full rendering or resume. Use only affected views and ranges for evaluation and repairs.

When the creator invokes **Topic to Film**, read and follow the [saved production prompt](../../prompts/topic-to-film.md) with their idea as the brief. Use the same route for a topic-only request for a complete researched animated film. Resume the matching draft after each review.

For new storyboard art, generate [multi-panel storyboard sheets](../content-studio-video/planning/styles/SKILL.md#multi-panel-storyboard-sheets) by default. Group related scenes in one draft image and pair the individual frames with dialogue and sound in the review PDF.

On Windows, keep background processing hidden. Apply this to every worker and nested tool launch, including draft-specific scripts, FFmpeg and FFprobe. See [background processes](../content-studio-workflow/SKILL.md#background-processes).

Keep HDR footage in HDR throughout source preparation, editing, effects, previews and delivery. Check camera originals and the editing project even when a supplied export is SDR. Follow the [HDR workflow](../content-studio-workflow/references/planning.md#hdr-preservation) before selecting any video route.

For a photo dump, travel book or occasion album, use [Photo Album](../content-studio-photo-album/SKILL.md) to curate the story and design the pages.

For creator-led vlogs, speak in first person from inside the visit. Use I for personal observations, we for shared experience and direct invitations to the viewer. Use the source conversation as evidence. Say what caught your eye or ask the actual question instead of reporting that you discussed it. Keep other people's opinions, offers and product claims attributed. Never invent a reaction or force a pronoun into every sentence. Review every line, including reused takes, in the original language. Apply a different perspective only on explicit direction.

Author one complete thought per natural take before assigning visual windows. Keep related sentences together across cuts. Give split cues the same contiguous `paragraph` ID. Start a new ID only for a completed topic. Never space sentences evenly over footage. Listen to the actual joins. Allow up to 0.9 s within a thought and at least 1 s between topics. Move cuts or revise the paragraph if it cannot fit at natural speed.

For YouTube, LinkedIn or Instagram authoring, publishing or analytics, start with [Content Studio Social](../content-studio-social/SKILL.md). It separates platform operations while routing to the existing video and LinkedIn implementations. A personal LinkedIn idea goes to [Social LinkedIn Author](../content-studio-social/linkedin/author/SKILL.md).

For a standalone image or character illustration, use [Content Studio Image](../content-studio-image/SKILL.md). Its UI themes and character styles are listed in the skill README.

Start every production request, including a direct specialist request, with the mandatory [workflow precheck](../content-studio-workflow/SKILL.md). Inspect the channel, draft, source media, and system; present an editable plan with exact skill, method script, inputs, outputs, estimate, fallback, and review criterion. Obtain explicit approval of the current revision before editing, then record checklist evidence. Changed plans require reapproval.

For a raw camera folder, route to [video source preprocessing](../content-studio-video/source/preprocess/SKILL.md) and use the existing camera folder directly for Kdenlive import, with no second set of files or links. Stop after handing off the numbered originals and capture order for the user's manual edit. [AutoCut](../content-studio-video/edit/autocut/SKILL.md) is experimental and runs only on explicit request. Do not automatically join clips or remove blur spans.

When the user supplies a rendered manual edit, record its path and hash. Run only requested post-edit stages: [understand](../content-studio-video/review/understand/SKILL.md) for an evidence-linked voice script, [narration](../content-studio-video/audio/narration/SKILL.md) for approved voice and mix, [upscale](../content-studio-video/edit/upscale/SKILL.md) on the completed edit if justified, then [motion graphics](../content-studio-video/edit/motion-graphics/SKILL.md) on named scenes at delivery resolution. Review the exact master before a package can be approved.

For code-driven video, route through [styles](../content-studio-video/planning/styles/SKILL.md) and [videogen](../content-studio-video/animation/videogen/SKILL.md). Use the [cinematic documentary](../content-studio-video/animation/cinematic-documentary/SKILL.md) route for a sourced story that benefits from one continuous camera world. In every narrated animation, make meaningful visual actions, chart values, labels, and state changes follow the corresponding spoken word or teaching beat. A changed narration requires new timing, affected visual retiming, a new render, and exact-master review. [Ideagen](../content-studio-video/planning/ideagen/SKILL.md), [music](../content-studio-video/audio/music/SKILL.md), [memory](../content-studio-video/memory/SKILL.md), and other nested operation skills are independently callable when relevant.

Every narration has [one clear goal](../content-studio-video/review/critique/references/narration-scoring.md#one-goal-from-hook-to-ending). The hook sets up the actual subject, each beat advances the story, and the ending answers the opening question. Check this in the script and the delivered cut.

For general-audience explainers, research a question people outside the specialty can recognize. Open with that question in plain language and show its subject immediately. Introduce technical terms after the viewer sees the object or effect they describe. Use the measured narration to drive meaningful visual actions.

In every narrated explainer, [frame the part being explained](../content-studio-video/animation/videogen/scene-authoring/SKILL.md#setting-detail-and-camera). Establish context, then move or cut to the named part when its detail matters. Keep the action and its result visible through the spoken beat. Apply the same check in proofs and on the exact master.

For authored videos, [render and review the full cut](../content-studio-workflow/references/planning.md#first-full-cut) before detailed visual fixes. Share one playable MP4 with the complete narration and picture. Wait for creator feedback unless explicitly delegated. Resolve narration, pacing and changes to the object list first.

Apply the [object quality minimum](../content-studio-video/review/critique/references/object-scoring.md#production-minimum) to authored visual objects and actions in every production. Require at least 4.5/5 per applicable appearance and motion axis at proof and master review. New authored films also need [detailed part and shot scores](../content-studio-video/review/critique/references/object-scoring.md#detailed-visual-review-for-new-films), six-direction action proofs and a temporal scan of the exact master. Keep weak construction, motion, camera, environmental reaction or atmosphere findings open and improve them before rescoring.

Use the [default portrait layout](../content-studio-video/SKILL.md#default-portrait-video-layout) for Shorts, Reels and other authored vertical videos. Keep chapter titles and timed captions at fixed top anchors, reserve the view below for the action, and use only meaningful on-screen labels.

For repeatable autonomous Revise Labs runs, use the [saved channel goal prompt](../../prompts/revise-labs-autonomous-youtube-channel-management.md). It preserves the separate authorization for platform upload.

For a Revise Labs 3D Short, start from the [3D Shorts production checklist](../../prompts/revise-labs-3d-shorts.md) and link it from the draft plan.

For a channel with a published archive, use [Video Insights](../content-studio-video/planning/video-insights/SKILL.md) to review channel and per-video findings before planning a new video or revising an edit. The insight history stays with published videos; the new production follows the normal precheck and review gates.

When asked to judge a new cut against a creative reference, use [video critique](../content-studio-video/review/critique/SKILL.md). Map equivalent moments even when the cuts have different durations. Hand timecoded findings and rerender criteria to the relevant production skill.

Create or resume the lifecycle checklist with `python <this-skill>/scripts/checklist.py --channel <slug> --draft <id> --kind edited init` (use `remotion` for code-driven work). Record evidence per item, run `verify --phase pre_publish` before package approval and `verify --phase all` before closing. A direct specialist call follows the precheck but need not initialize the full lifecycle checklist. Read [the fixed lifecycle items](references/lifecycle-checklist.md).

[Social publication](../content-studio-social/SKILL.md) requires approved package hashes and a separate explicit user request. [Archive](../content-studio-video/delivery/archive/SKILL.md) is independent. Keep drafts, media, analytics, private voice assets, and credentials outside this skill bundle.
