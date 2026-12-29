# Implementation design

Propose one independently callable skill, **content-studio-film**, beside the video skill. Start with a text-only development mode. The new skill owns dramatic structure, casting, shot direction and continuity. Keep those as internal steps until an independent caller needs them. The current repository has no such film entrypoint.

## Reuse boundaries

| Existing owner | Delegate | Film-specific gap |
| --- | --- | --- |
| [Workflow](../../content-studio/skills/content-studio-workflow/SKILL.md) | Channel, draft, source, system checks, benchmarks, plan approval and checklist | Supply story revision, cast rights, proposed shots and alternatives |
| [Audio](../../content-studio/skills/content-studio-video/audio/SKILL.md) | Narration, timing, effects and mix | Cast per line, overlapping dialogue, intentional gaps and reaction cues |
| [Animation](../../content-studio/skills/content-studio-video/animation/SKILL.md) | Blender previews, scene authoring and Remotion composition | Character sheets, acting keys, contact poses, shot matching and toon look |
| [Timeline](../../content-studio/skills/content-studio-video/timeline/SKILL.md) | Versioned edit and operation validation where supported | Translate approved shot ranges and stems, reject unsupported mappings |
| [Review](../../content-studio/skills/content-studio-video/review/SKILL.md) | Rendered evidence and critique | Evaluate performance, story comprehension and continuity across cuts |

The current specialist and native timeline renderers do not provide a unified final render. Prove one supported path end to end before promising delivery. Retain editable sources and a full review proxy. Never drop an unsupported operation or silently flatten a film to bypass validation.

## Story and episode boundaries

Use three levels of ownership. The studio shares production tools. A story owns the style guide, cast, world rules, story arc and ordered episode list. Each episode owns a draft with its own script, takes, shot list, timeline, approvals and master. A standalone film uses one episode.

Proposed channel layout, with shared assets stored once and referenced by immutable revision and hash from each draft.

```text
stories/<story-id>/
  story.json
  style/<revision>/
  cast/
  world/
  continuity/<episode-id>/<revision>.json
drafts/<story-id>-<episode-id>/
  .content-studio/film/episode.json
  .content-studio/timeline/
```

An episode manifest pins the story ID, style revision, cast and world revisions, and opening continuity snapshot. Resolve the story look first, then explicit episode or shot exceptions. Expire exceptions at their declared boundary. Missing references block dependent work. Never fall back to the last project opened.

For episode one, start from the story's initial state. For later episodes, propose the preceding episode's approved closing state. Record changes as events with story time, source scene and the characters who witnessed them. Resolve flashbacks against story time and track audience revelations separately. Provisional endings can support planning but cannot silently become approved history.

If an earlier event changes, flag dependent later scenes and snapshots for review. Keep released masters and their manifests pinned. A deliberate mid-series redesign takes effect at a chosen episode boundary. Starting a new story creates an empty creative scope even in the same channel. Imports require explicit asset versions and a rights check.

## Proposed records

Keep private projects in the chosen channel draft, outside the skills repository. Preserve supplied writing as original source. Store versioned film records under .content-studio/film/ and reference the existing .content-studio/timeline/ edit by revision. Keep one authority for final cut positions.

| Record | Minimum information |
| --- | --- |
| Story | Source hash, creator constraints, open questions, proposed changes, accepted revision, scene order |
| Cast and world | Project-local IDs, approved reference versions, voice permissions, location map, time of day, rules of magic and exceptions |
| Performance | Speaker, take hash, language, pronunciation, sample rate, start and end sample, cue IDs including silent actions |
| Shot | Scene and beat IDs, framing, intent, cue anchors, pose keys, asset versions, entry and exit state, render method |
| Review | Input hashes, output hash, evidence path, reviewer, verdict, scope and revision |

Use integer samples for audio and rational frame rates for picture. Resolve anchors to the nearest frame from absolute time once. Use inclusive starts and exclusive ends. Allow dialogue to cross a cut. Check that each required cue exists and each resolved shot has positive duration.

For the bus test at 24 fps and 48 kHz, the voice starts at sample 240000, frame 120. A thumb stop three frames later lands at 123. If the voice moves half a second later, recompute those anchors as 132 and 135. Recheck room for the reaction before the mirror cut. Flag a collision for direction instead of speeding up the performance.

Track the ticket from unpunched in her hand through punched to lodged in the seat. Compare state on adjacent shots, including handedness, gaze, screen direction and whether a character knows something. A mirror reverses the view without changing the physical hand. Record intentional magic as a scoped exception.

## Local production experiment

The reference machine has an RTX 2070 Super with 8 GiB VRAM. Throughput is unmeasured. Start with authored 2D acting keys over painted backgrounds and a simple Blender set for perspective and reflections. Compare a cel-shaded rig for recurring characters if redrawing angles becomes costly. Keep generated video optional. Do not depend on a model download or remote service.

Before production, run the workflow precheck and present the actual editable plan with method IDs, commands, arguments, estimates, outputs, fallbacks and review criteria. Require explicit approval of that revision and renew it after scope changes. Track checklist evidence. Use only authorized voices and assets.

1. Benchmark the hardest 3 seconds at 960 x 540 and 24 fps. Compare the same hand contact and expression at the same timing. Record cold startup, seconds per frame, peak VRAM, free disk, failed frames and artist correction time. Review real playback for flicker, sliding fingers and identity drift.
2. If memory is tight, simplify background geometry and lighting first. If the hand fails, draw the contact poses explicitly. If both fail, keep the animatic for review. Estimate the remaining work by shot complexity using measured costs and separate human revision time.
3. After full audio approval, assemble a complete 20-30 second test from the creator's chosen scene. Review it before detailed fixes. Score applicable parts and actions at least 4.5/5 in context and again in the exact master. Keep subjective decisions human.
4. Scale to a self-contained short only after the creator likes the result and knows the cost. For a series, test a second episode against the first episode’s approved look and closing state before scaling up.

Cache by input and tool versions. Resume only verified outputs. On edits, invalidate dependent shots, downstream timing, mix and review as applicable. Preserve unaffected local animation when only its timeline position shifts. Use the repository task runner for disposable work. Keep selected evidence with the draft. Package approval and publication remain separate decisions.
