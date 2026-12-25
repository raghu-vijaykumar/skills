---
name: content-studio-video-narration-timing
description: Generate and verify narration cues for code-driven videos.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-narration-timing

Author one complete thought per natural take before assigning visual windows. Keep related sentences together across cuts. Give split cues the same contiguous `paragraph` ID. Start a new ID only for a completed topic. Never space sentences evenly over footage. Listen to the actual joins. Allow up to 0.9 s within a thought and at least 1 s between topics. Move cuts or revise the paragraph if it cannot fit at natural speed.

Before production edits, complete the mandatory `content-studio-workflow` precheck with the exact method, script, outputs, estimate, and review criterion. Use `scripts/narration.mjs` to build timed cues and `scripts/verify-narration.mjs` to check the exact authored phrases and audio. A changed script or recorded voice invalidates the cue cache. Review synchronization in rendered motion.

Plan spoken paragraphs before scheduling visual beats. Keep related phrases together through shot changes. Listen for a natural breath between setup and explanation. Reserve longer pauses for a completed idea or a deliberate demonstration. Never space lines evenly to fill a scene.

Current Edge TTS generation captures provider `WordBoundary` events and MP3 bytes in the same response. `narration.ts` carries absolute `words` under each phrase; time chart states, labels, object actions, and caption highlights from those onsets. The verifier rejects out-of-bounds or disordered words. Multi-phrase caches require paragraph IDs and decoded join checks. Regenerate older ungrouped tracks. A new voice or changed narration requires a new word clock, visual retiming, rerender, and exact-master review.

The current narration cache assembles decoded phrases into one encoded MP3 so per-phrase encoder padding does not accumulate across the word clock. Verify the assembled audio duration against the final cue; a mismatched cache must be regenerated before any authored motion is timed to it.

Before synthesis, verify the [single narration goal](../../../review/critique/references/narration-scoring.md#one-goal-from-hook-to-ending). Check that the hook, all teaching beats, and the ending serve that goal.

Before synthesis, run `node content-studio/skills/content-studio-video/animation/videogen/narration-timing/scripts/narration.mjs <draft-folder> --rhythm-only`. It validates authored phrases and writes `assets/generated/audio/narration-rhythm.json` without producing speech. The same advisory report refreshes during normal narration generation. Review runs of similarly long phrases and repeated openings in context; a short phrase should carry a real question, turn, or payoff. For long-form work, review chapter progress as well as individual phrase length. Rhythm suggestions never approve or reject the script.

Record needed but unconfirmed story specifics in the authoring prompt as `unknown` (for example, `ticket_status: unknown`). Do not turn those placeholders into narrated facts. Ask the creator or remove the claim before synthesis; the rhythm report does not verify factual claims.

For narrated animation, assemble and listen to the complete generated or recorded audio before scene authoring, and obtain human approval of that audio. Build scene durations on the approved cue clock. Use `paragraph` on each YAML phrase. The align command checks picture overlap against the measured speech clock. Adjust pictures or regenerate an overlong thought. See [the idea-to-explainer route](../references/idea-to-explainer.md).

Use the [narration review loop](../../../review/critique/references/narration-scoring.md) to compare script beats and performed takes. After a correction, verify the revised word or phrase cues on the rendered picture.
