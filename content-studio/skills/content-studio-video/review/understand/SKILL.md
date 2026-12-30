---
name: content-studio-video-understand
description: Analyze sparse frames from an approved vlog edit, combine verified visual evidence with human context, and prepare timestamped narration for listening review.
---

Travel · Verify one specific fact per landmark, cite it by cue and replace obvious visual descriptions with useful context.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.
# Content Studio Understand

Apply [incremental review](../../../content-studio-workflow/references/incremental-review.md) to every rubric, including direct calls. Bind each check to its inputs and dependencies before approval. Reuse only verified observations at the same scope and revision. Keep each applicable score at least 4.5/5. Escalate unresolved checks.

For creator-led vlogs, speak in first person from inside the visit. Use I for personal observations, we for shared experience and direct invitations to the viewer. Use the source conversation as evidence. Say what caught your eye or ask the actual question instead of reporting that you discussed it. Keep other people's opinions, offers and product claims attributed. Never invent a reaction or force a pronoun into every sentence. Review every line, including reused takes, in the original language. Apply a different perspective only on explicit direction.

Author one complete thought per natural take before assigning visual windows. Keep related sentences together across cuts. Give split cues the same contiguous `paragraph` ID. Start a new ID only for a completed topic. Never space sentences evenly over footage. Listen to the actual joins. Allow up to 0.9 s within a thought and at least 1 s between topics. Move cuts or revise the paragraph if it cannot fit at natural speed.

Apply the [per-sentence and opening checks](references/voiceover.md#before-drafting-and-before-synthesis) to every script and revision. Record confirmed destinations and visit purposes in `opening_stops` for multi-stop trips. Review every `cue_value` before synthesis. Remove any sentence that only describes a visible action, even when the chapter score passes.

Before changing production material, complete the mandatory human-reviewed precheck in `content-studio-workflow` and follow its approved step checklist. Read-only evidence extraction may inform the plan.
Run only against the **approved edit** or a review candidate explicitly supplied by the user. Do not infer landmarks, identities, speech, or events from filenames. Sparse frames cannot establish everything happening between samples. Use the generated contact sheets and timestamped evidence to ask the user about ambiguous scenes.

## 1. Extract review evidence

```bash
python content-studio/skills/content-studio-video/review/understand/scripts/understand.py \
  --video /path/to/approved-final.mp4 \
  --out /path/to/draft/.content-studio/understanding \
  --interval 5 \
  --grid-cols 5 --grid-rows 4 --frame-width 480 \
  --context /path/to/context.json
```

Writes:

- `frames/frame-*.jpg`: low-resolution frames sampled about every `--interval` seconds.
- `sheets/sheet-*.jpg`: timestamped contact sheets for quick visual review.
- `evidence.json`: source SHA-256, duration, frame times, sheet ranges, and supplied context.
- Bounded `--start`/`--end` evidence retains absolute source timestamps; check the sheet labels before aligning narration, especially near the range end.
- `voiceover-template.json` and `observations-template.json`: empty scaffolds.

Use `--start`/`--end` for a range, `--no-grid` to skip sheets, and `--frame-width` to change thumbnail size. Timestamps come from the PTS of the frames FFmpeg selected and are approximate within one sample interval. These frames are review evidence, not delivery media. Contact sheets need Pillow.

Open the contact sheets first, then individual frames for ambiguous moments. Write `observations.json` as an array of `{start,end,description,confidence,frame_ids}` using only observed evidence. Cite frame IDs, not guessed timestamps. Mark uncertainty. Never infer a landmark, identity, exhibit text, or event from a filename.

For museum, heritage, collection or installation footage, make an object-level inventory before narration. Inspect each sustained exhibit shot at full resolution and any readable label or sign. Record its timecode, distinguishing features, proposed identity, confidence and direct catalogue or official artwork match. Seek a nearby frame or original clip if sparse sheets miss the label. Do not convert a venue-level source into a claim about a particular sculpture, coin, plate, manuscript or digital installation. Leave the identity unresolved when the image and source cannot be matched.

Use `context.json` for human-supplied names, itinerary, language, tone, pronunciation, and personal experiences. Treat it as the source of truth for facts the footage cannot prove.

Before drafting the script prompt, list any needed specifics that neither the footage nor creator context establishes as literal `unknown` values, for example `specifics.ticket_status: unknown`. Do not infer a booking or admission outcome from arrival footage. If a proposed line depends on an unknown, omit that claim or mark the draft cue `needs_review: true` with the missing field in `notes`; resolve or remove it before voice generation. Always try internet research for each named place, attraction, performance or activity in the edit. Prefer official sources; identify the filmed season or version before using show details. Record attempted searches, exact source claims and direct URLs. An official summary is not a full show script, and current attraction details may differ from the visit. If the story remains unverified, do not invent it from sparse frames; plan an open beat for original sound or music.

When the picture lingers on identified objects, narrate a concise, verified fact or a genuine creator reaction anchored to that object. Reject a chapter that mostly says the setting, color, scale or category changed while its exhibits go unexplained. Score factual integrity and added value from the actual frame-to-source match; the script checker cannot make that editorial judgment.

## 2. Draft and validate every cue against picture

Write `voiceover.json` with `{id,start,end,text,evidence_frame_ids,needs_review,direction,notes}` segments. Keep the text in the requested language mix; read [voiceover guidance](references/voiceover.md) before writing.

For **every new narrated video**, apply the [narration quality standard](../critique/references/narration-scoring.md#default-narration-quality-standard) internally before asking the editor to listen. For a personal vlog, the latest creator account overrides older reactions or assumptions from frames. Make each chapter advance a viewer question through a discovery and the creator's actual experience to a payoff. A visible action alone is rarely a useful line: remove repetitive descriptions, generic morals and invented first-person reactions. Compare weaker chapters with the strongest chapter of the same video. Keep the creator's requested language mix natural at phrase level; a numerical ratio or words-per-second target applies only when the creator requests it.

After the first draft, map each scene's question, progress, turn, and payoff. Read adjacent cues aloud and vary sentence length where the meaning benefits. A line of five words or fewer can sharpen a real question or setback, but do not insert one merely to alternate lengths. For long vlogs, review the change in story across locations as well as cadence within a cue; leave meaningful dialogue and natural sound uncovered.

After a first draft, sample the **exact locked picture** around both boundaries and the middle of every cue:

```bash
python content-studio/skills/content-studio-video/review/understand/scripts/scene_review.py prepare \
  --video /path/to/approved-final.mp4 \
  --script /path/to/understanding/voiceover.json \
  --out /path/to/understanding/cue-scene-review
```

Open **every** cue sheet, inspect individual frames around ambiguous transitions, and set `visual_start`, `visual_end`, `visual_description`, and `scene_match` in `scene-review.json`. These bounds come from the picture, not an evenly spaced narration grid. A line may start up to 0.5 seconds before its visual beat, but its spoken end must stay inside the reviewed visual end. Mark mismatches `rewrite` or `pending`, then rewrite/shorten the cue or move it to the correct scene. Regenerate the review after any script timing/text change; exact script and picture hashes prevent stale approval. The tool extracts evidence automatically but cannot infer whether Kannada-English wording describes the scene. A vision-capable reviewer must make that judgment for each cue.

If the current creator explicitly permits a thought to finish over adjacent shots on the same subject, set and review a truthful visual span that covers those shots. The spoken line must begin when its subject first appears and remain meaningful across the complete span; do not force rushed delivery to fit a single cut.

Before rendering listening proof, audit each location across adjacent cues. Replace repeated descriptions of the same movement, displays, or shopping with a distinct creator moment or a useful, verified fact about the place, craft, history, transport, or visit. Source facts outside the footage and creator context from a reliable primary source; record the URL in the cue's `notes`. A place fact must not imply the travelers saw, bought, or did something unsupported by the edit. When no relevant fact improves a long shot, shorten the narration and leave room for its original sound. Record changed cues and any open fact checks in the internal review notes; resolve factual flags before synthesis.

For personal vlogs, record corrected creator reactions in a stance ledger and run `scripts/narrative_gate.py --script <voiceover.json> --creator-context <context.json> --out <narrative-gate.json>` before synthesis. The gate flags direct stance conflicts, literal footage narration and overused chapter terms. Resolve those flags and score the chapter against the strongest section of the same video for curiosity, distinct discoveries, experience and payoff. A clean keyword report still needs an editor's scene and story judgment.

After the exact cue-scene review and narrative screen pass, create the internal story scorecard with `scripts/script_review.py prepare --script <voiceover.json> --scene-review <scene-review.json> --narrative-screen <narrative-gate.json> --creator-context <context.json> --out <script-review.json>`. Inspect every chapter and fill its question, new information, creator experience or explanation, payoff, evidence and comparison with the strongest chapter. Record `research_attempt`, `research_outcome`, and direct `research_sources` with each supported claim, matched edition/date, and cue IDs; if no useful source exists, explain why and leave unsupported story claims out. Review each Short separately. Score opening_hook at least 4.5/5 with the first and last cue IDs and explain how the opening earns attention and delivers its promise. Score creator truth, story progress, added value, variety, scene fit and natural language with cue-linked evidence. Run `scripts/script_review.py check` with the same four inputs plus `--review <script-review.json> --out <script-review-report.json>`. It stops a missing research record, stale or incomplete review, any unresolved issue, an axis below 4.5/5, or an overall score below **4.5/5**. A creator correction changes the context hash and invalidates the older scorecard. Revise and rescore internally until it passes before a full voice batch. The tool validates review completeness and score thresholds; it cannot verify that a URL supports the written claim or award an honest creative score on its own. For code-driven narration, use the same chapter/rating contract in its authored cue workflow even if the vlog-specific scene-review CLI is inapplicable.

```bash
python content-studio/skills/content-studio-video/review/understand/scripts/voiceover.py \
  --input /path/to/understanding/voiceover.json \
  --evidence /path/to/understanding/evidence.json \
  --scene-review /path/to/understanding/cue-scene-review/scene-review.json \
  --out /path/to/understanding \
  --title "Dubai Day 3"
```

Writes `voiceover.md`, `voiceover-teleprompter.txt`, `voiceover.csv`, and `voiceover-report.json`. The report includes advisory rhythm suggestions for runs of long lines, repeated openings, and cues with little speaking room. They do not change the validation status or rewrite text. The validator fails on overlapping segments, out-of-range times, unknown evidence frames, speech over the pace limit, missing scene reviews, or cue windows outside reviewed picture bounds. Fix the errors and use the text and reports as internal production evidence; share them if the editor asks.

Voiceover must fit the **approved picture**; use scene times in its rendered video, not raw source timestamps. Leave room for original dialogue where requested. Under the approved production plan, synthesize or record candidate takes after internal factual, scene, and timing validation. Assemble the full playable narration track, listen to it, and obtain explicit human **audio** approval before placing it on the video. The editor need not read the script. A changed picture or narration take invalidates the listening approval and requires rechecking the affected cues.

After synthesis, measure each actual cue WAV at **1.0×** against its visual end. If it runs long, shorten the text and regenerate that cue; do not speed up, overlap another scene, or let the assembler shift the next cue. Recheck the resulting picture and audio together in the encoded mix.

`content-studio-video-voice-cloning` enrolls a consented voice profile and synthesizes speech; it does not write scripts. Script authoring stays here. Use the voice-cloning skill for candidate audio after internal validation, then obtain listening approval of the complete track before the production mix.
