---
name: content-studio-video-audio
description: Route camera-source audio cleanup, consented voice, narration, music, and final mastering.
---

Every new reel, Short and long-form video includes music by default. For each new video or audio production, search the live [YouTube Studio Audio Library](https://www.youtube.com/audiolibrary) for music and relevant sound effects. Use only this library for added tracks and effects. Follow the creator’s explicit sound direction, including silence, and preserve existing approved mixes. Keep isolated stems clean. Follow the [music and SFX workflow](music/SKILL.md) at intake, on the timeline and during exact-master review.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-audio

Author one complete thought per natural take before assigning visual windows. Keep related sentences together across cuts. Give split cues the same contiguous `paragraph` ID. Start a new ID only for a completed topic. Never space sentences evenly over footage. Listen to the actual joins. Allow up to 0.9 s within a thought and at least 1 s between topics. Move cuts or revise the paragraph if it cannot fit at natural speed.

Use [source cleanup](source-cleanup/SKILL.md) to diagnose and compare bounded candidates. [Voice cloning](voice-cloning/SKILL.md) requires consent and listening review; its approved recording becomes a timeline asset. [Narration](narration/SKILL.md), [music](music/SKILL.md), and [mastering](mastering/SKILL.md) provide candidate choices and review methods. [SFX](sfx/SKILL.md) owns evidence-linked cue proposals. Legacy bank and extraction tools are for explicitly requested archival work only. [Reel SFX](reel-sfx/SKILL.md) looks for clean licensed effects before extracting reviewable candidates from a public user-supplied Instagram Reel for the private stock catalogue. Place every permanent voice cue, music cue, sound effect, cleanup, and mastering decision on the [delivery timeline](../timeline/SKILL.md) before separate human approval and one final render. Check adapter support first. Run the mandatory precheck before production changes.
