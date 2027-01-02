---
name: content-studio-video
description: Route Content Studio video work through source preparation, manual-edit continuation, animation, review, and delivery.
---

Every new reel, Short and long-form video includes music by default. For each new video or audio production, search the live [YouTube Studio Audio Library](https://www.youtube.com/audiolibrary) for music and relevant sound effects. Use only this library for added tracks and effects. Follow the creator’s explicit sound direction, including silence, and preserve existing approved mixes. Keep isolated stems clean. Follow the [music and SFX workflow](audio/music/SKILL.md) at intake, on the timeline and during exact-master review.

Shorts · [Gate](review/critique/references/artifact-scoring.md#shorts) narration, virality and video quality at ≥4.5 each before recording/rendering and on the exact master. For new 1080p HDR Shorts, target 12–15 Mbps average video bitrate and raise it if quality drops.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.


Author one complete thought per natural take before assigning visual windows. Keep related sentences together across cuts. Give split cues the same contiguous `paragraph` ID. Start a new ID only for a completed topic. Never space sentences evenly over footage. Listen to the actual joins. Allow up to 0.9 s within a thought and at least 1 s between topics. Move cuts or revise the paragraph if it cannot fit at natural speed.
# content-studio-video

During planning, use the [asset library](../content-studio-asset-library/SKILL.md) before creating visual assets. Search local versions first, then free sources. Reuse a verified fit or adapt it. Require 4.5/5 per applicable criterion and a documented search miss before any new generation.

Follow the [identity and render gates](../content-studio-workflow/references/identity-review.md). Approve every character design at intake and compare the first asset before rigging. Require 4.5/5 on every applicable prerequisite before full rendering or resume. Use only affected views and ranges for evaluation and repairs.

For **Topic to Film**, follow the [full production prompt](../../prompts/topic-to-film.md) from source research through a verified private animated master. The topic is the only required starting input.

Every video route inherits [HDR preservation](../content-studio-workflow/references/planning.md#hdr-preservation). Recover source framing and timing from an SDR edit while using the original HDR picture. Keep grading, temporary picture assets, review clips and final exports in the original HDR transfer and precision. Stop before an incompatible effect or renderer.

For creator-led vlogs, speak in first person from inside the visit. Use I for personal observations, we for shared experience and direct invitations to the viewer. Use the source conversation as evidence. Say what caught your eye or ask the actual question instead of reporting that you discussed it. Keep other people's opinions, offers and product claims attributed. Never invent a reaction or force a pronoun into every sentence. Review every line, including reused takes, in the original language. Apply a different perspective only on explicit direction.

A raw video folder defaults to [source preprocessing](source/preprocess/SKILL.md) for ordering and analysis, then stops for manual editing. On an explicit AutoCut request, the [vlog form](../../prompts/full-vlog.md) offers [Long Cut](edit/long-cut/SKILL.md) for all usable footage in source order after reviewed technical removals, or [Story rough cut](edit/autocut/SKILL.md) for shorter experimental selection. A supplied manual render can enter [understanding](review/understand/SKILL.md) and bounded picture, voice, sound, transition, or graphic previews when requested. Permanent decisions belong in the [delivery timeline](timeline/SKILL.md) before human approval and final render. Code-driven work routes to [animation](animation/SKILL.md); its delivery adapter is still pending.

For a configured channel, read [Video Insights](planning/video-insights/SKILL.md) from its published archive before planning a new video or improving an edit. Use the channel patterns and relevant per-video evidence as suggestions at outline, cut, narration, and package review. Keep the insight history outside drafts and retain the normal production approval gate.

For each new video, show the [compact theme gallery](edit/motion-graphics/references/themes.md) during intake. Let the creator select one of ten themes or skip graphics before any graphics are authored. Record the choice per video in the plan. Honor explicit choices and graphics-free work without another prompt. Theme selection can wait until the graphics stage for source-only work.

For a narrated vlog, review and approve the picture video first. Prepare and obtain listening approval of the complete narration audio, place that voice on the picture, review the voiced video, then add requested motion graphics or ASS overlays and review the final render. For narrated animation, approve the full audio by listening before visual authoring; animate and score on that cue clock, review the full render, apply requested edits, and review the revised master. Keep the written narration as internal evidence unless the editor asks for it.

For an explanatory video, make the picture cinematic while keeping the mechanism clear. Establish the subject in its environment, move the subject, camera, or surrounding elements when that motion shows a cause or result, and cut to a deliberate detail or side view when it makes the explanation easier to read. Keep the narrated action visible through the relevant words and end soon after the payoff. Inspect motion at normal speed in the delivered video; still frames alone cannot prove that a scene feels alive or that the action is understandable.

For authored films, review the [illustrated storyboard PDF](planning/styles/SKILL.md#illustrated-storyboard) before recording. Use [multi-panel sheets](planning/styles/SKILL.md#multi-panel-storyboard-sheets) by default for new storyboard images. Keep narration and individual frames together in the same file on every revision. Then [review the full cut](../content-studio-workflow/references/planning.md#first-full-cut) with its audio before detailed visual fixes. Gather timecoded creator decisions about narration, pacing and missing objects before refining the shots.

For every new narrated video, apply the [default narration quality standard](review/critique/references/narration-scoring.md#default-narration-quality-standard) internally before a full voice batch. Always try internet research for named places, attractions and activities, matching the source's version to the filmed visit. Check the creator's latest account, chapter progress, value beyond literal picture description, repetition, scene bounds, natural language and natural-speed delivery. Leave action or music uncovered when it tells the story better; there is no default five-second pause ceiling. The vlog route has a hash-bound script scorecard and cadence audit; code-driven routes use equivalent scored chapter/cue evidence. Present the creator a consolidated listening review after the internal fixes, not a sequence of avoidable wording and timing defects.

A request to make a hero-led portrait Reel or Short from one finished long-form passage routes to [clipping](edit/clipping/SKILL.md). It reviews the story range and crop, then hands pending edits to the timeline. Simple trims remain in [clip edit](edit/clip-edit/SKILL.md), finite speed/freeze/reverse/loop changes route to [retime](edit/retime/SKILL.md), and crop-only requests remain in [reframe](edit/reframe/SKILL.md).

Reusable authored clips, CTA variants, memes, GIFs, and stickers route to the [stock library](stock-library/SKILL.md). The [object blur skill](edit/object-blur/SKILL.md) finds a named target in a finished edit and requires full-frame coverage review before concealment export. The [SFX skill](audio/sfx/SKILL.md) supplies the pinned Earshot bank, creation, audition, and evidence-linked cue proposals for edited and code-driven video. Public Instagram Reel sound-effect sourcing routes to [reel SFX](audio/reel-sfx/SKILL.md), with unknown-rights audio kept reference-only in the stock catalogue. The [memes skill](memes/SKILL.md) remains the contextual reaction catalogue and insertion route.

Before production editing, run the top-level [workflow precheck](../content-studio-workflow/SKILL.md) and obtain approval of the current plan, including exact operation, method script, output, estimate, fallback, and review criterion. Every child skill can be invoked directly and must follow that gate. Preserve originals and verify the exact output.

## Video watermark

During intake for every video, ask what watermark the creator wants, including the exact text or logo file. Use the answer already supplied for that video and record it in the plan. For Revise Labs, suggest `Revise Labs` in small type at the bottom-left edge margin. Apply the chosen watermark throughout the video unless the creator requests a different treatment. Check its legibility and overlap with on-screen content and destination controls in the exact delivery render.

## Default portrait video layout

Use the same layout for every portrait video authored in Content Studio, including 9:16 Shorts and Reels. Pin one short title at the top of the safe area. The title may change at chapter boundaries while its anchor stays fixed. Put timed captions immediately below it in a fixed band. On a 1080×1920 canvas the default top anchors are 96 px for the title and about 202 px for the captions. Scale the anchors with the canvas and check destination overlays at phone size.

Frame the rest of the view around the animation or filmed action. Keep the important objects and detail shots clear of both text bands throughout camera moves. Use short, readable caption groups and allow room for two lines without shifting the picture or heading.

Give each extra word on screen a job. Keep a term, value, unit, object label, or scale caveat only where it changes how the viewer reads the shot. Omit generic labels such as “illustration,” “illustrative,” format badges, and state headings that repeat the picture or narration. “Not to scale” belongs on a shot only when the depicted proportions could materially mislead. Put routine sources in the description or source notes and show any required credit as agreed for the asset.

Check the actual portrait render at the opening, chapter changes, longest captions, closest camera moves, and any measurement or qualification. Verify the fixed anchors, readable captions, clear focal action, and purpose of every extra label.

## Timeline-first delivery pilot

The [delivery timeline](timeline/SKILL.md) is the new approved plan -> timeline
-> human approval -> final render route. It currently supports source cuts,
range-targeted FFmpeg denoise/deflicker, finite retiming, Lanczos scale, basic color/sharpening,
a subset of transitions, titles, source audio, timed voice/music/SFX, and basic
audio filters. It does not yet support every specialist method, AI upscale,
HDR/Dolby Vision picture processing, or every motion-graphics preset. Source-aware preservation is the default: an audio-only supplied HDR/Dolby Vision edit copies verified picture packets, and the specialist Long Cut can render mixed HLG/SDR sources as 10-bit HLG. Edited Dolby Vision retains the HLG base layer only; its dynamic metadata does not survive picture changes. Validate a proposed timeline
before approval; an unsupported method must stop before export. The specialist
scripts remain available for diagnosis and bounded previews while their
delivery adapters are added. A revision repeats the same approval/render path.

For a Windows Colab T4 character study route to [cloud render](animation/cloud-render/SKILL.md).
