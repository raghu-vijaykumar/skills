# Vlog workflow form

Fill the brackets and change **No** to **Yes** for the options you want.

- **Footage** — [raw folder or manual export path]
- **Stage** — [source prep | AutoCut from raw folder | continue from manual edit | final review]
- **Channel or draft** — [optional]
- **Keep or avoid** — [shots, dialogue, HDR/Dolby Vision, other notes]
- **AutoCut mode, when selected** — [Long Cut: keep all usable footage in order | Story rough cut: select a shorter edit]
- **Clip order** — [capture order | supplied order with notes]
- **Protect** — [important shots, speech, ambience, intentional pans or camera angles]
- **Output** — [landscape or portrait, resolution, frame rate; recommend if unsure]
- **Watermark** — [exact text, logo file, or none]

## Workflow in order

1. **Precheck** — Hash and inspect footage, all streams, rotation, frame timing, color, machine capacity, and selected FFmpeg methods. Show the selected operations, exact commands, estimates, outputs, fallbacks, issue baselines, and review criteria. **Human review** — Approve the current plan before edits.
2. **Raw folder route** — Preserve originals. Confirm clip order and duplicates; deliver `.content-studio/_timeline.csv` plus `.content-studio/analysis/source-review/`. Inspect HDR/Dolby Vision, variable frame timing, rotation, and source compatibility before promising an export. For **source prep**, review findings and stop for my manual edit. For **AutoCut · Long Cut**, use the [Long Cut subskill](../skills/content-studio-video/edit/long-cut/SKILL.md): scan every ordered clip for blur, fast pans, and tilt. Show source-linked frames and bounded joins with sound; record a human `cut` or `keep` decision, reason, and exact source-frame bounds for every candidate. Keep every retained span in order with synchronized camera audio. For **AutoCut · Story rough cut**, use the [experimental AutoCut subskill](../skills/content-studio-video/edit/autocut/SKILL.md) to select a shorter reviewable edit from prepared clips. Long Cut never removes footage from detector scores alone; Story rough cut remains a proposal until I review its picture and sound. Recheck any raw-clip recorder sync estimate against the supplied edit before using it there.

3. **Create and approve the picture edit** — For a manual export, settle cuts, intro, and transition overlaps. For AutoCut, render the selected Story rough cut or the ordered Long Cut from step 2. Apply any requested picture correction or upscale before locking the picture. Preview within-clip cuts, clip joins, and audio boundaries; approve the exact timeline revision where required. Render a playable picture video with source sound and inspect the exact joins. **Human review · Video** — Watch and approve that video before narration work starts. A changed picture edit needs renewed video review and retimed narration.

   - **Trims or joins** — No. [Ranges or clip order]
   - **Remove blurry spans** — [Yes for Long Cut | No otherwise]. [Candidates to keep or inspect]
   - **Remove fast pans** — [Yes for Long Cut | No otherwise]. [Intentional follow shots or whip transitions to protect]
   - **Remove camera tilt** — [Yes for Long Cut | No otherwise]. [Intentional angles or slanted scenery to protect]
   - **Other basic removals** — No. [Exact issue and source range; add a supported reviewed method to the plan]
   - **Filler cuts · picture and audio** — No
   - **[Retime](../skills/content-studio-video/edit/retime/SKILL.md) · speed, freeze, reverse, or loop** — No. [Exact range, factor/hold/count, and source-audio treatment; review shifted later cues]
   - **[Smart-cut comparison](../skills/content-studio-video/edit/clip-edit/references/smart-cut.md)** — No. [Cuts-only compatible SDR H.264 source and ranges; compare with accurate cuts before deciding. Candidate evidence only, not a delivery-timeline operation.]
   - **Intro video** — No. [File path | channel intro | show me candidates]
   - **Intro audio if used** — [keep | mute]
   - **Transitions** — No. [Joins and preferred effect]
   - **Stabilization** — No
   - **Color correction** — No
   - **Output color** — Preserve source HDR and bit depth where a verified route exists. For mixed HLG/SDR Long Cuts, default to 10-bit HLG; convert to SDR only after an explicit reviewed choice. Edited Dolby Vision loses its dynamic metadata and must be labeled as its HLG base layer.
   - **Upscale** — No. [Target resolution]

4. **Prepare the complete narration audio** — After video approval, extract boundary and middle frames for each cue, set frame-reviewed visual bounds, and check spoken meaning against the picture. Try internet research for each named place, attraction and activity; record supporting direct sources and check the filmed version before using a fact. Draft and validate the words internally. Record the latest creator reactions, screen literal/repeated lines, compare each chapter with the strongest one, and complete the [default 4.5/5 narration story review](../skills/content-studio-video/review/critique/references/narration-scoring.md#default-narration-quality-standard) before a full voice batch. Pilot varied cues in the selected voice at natural speed, then assemble the full narration and audit raw/placed pauses, audible gaps and visual ends. Allow long picture beats to play with action, dialogue, ambience or music when narration adds nothing; do not enforce a default five-second maximum between cues. Listen through the whole track, checking pronunciation, repetition, story progress and each cue against its scene. Shorten and regenerate any line that runs past its visual end or sounds stalled; never speed or pad it to fit. Resolve preventable issues internally before **Human review · Narration audio** — Give me the full audio to listen to, with timecoded excerpts for subjective choices. I do not need to read or approve a written script. Resume only after I approve the heard narration.

   - **Original dialogue and ambience** — Keep. [Keep | duck under narration | mute specific ranges]
   - **[Separate recorder sync](../skills/content-studio-video/source/sync/SKILL.md)** — No. [Recorder path; audition early and late alignment against the supplied manual edit]
   - **Source audio cleanup** — No
   - **Mute fillers in audio** — No. [Ranges, with picture timing kept]
   - **Draft narration internally** — Yes. [Share text only if I ask]
   - **Provide voice context** — No. [If Yes, places, events, personal observations, facts to include or avoid]
   - **Specifics needed for narration** — [e.g. ticket_status: unknown; give confirmed values and their source]
   - **Record or generate narration audio** — Yes. [Recorded file | generated voice | consented clone]
   - **Language and tone** — [e.g. Kannada-English, conversational]
   - **Music** — No. [Track or mood]

   Keep an unconfirmed specific as `unknown` in the prompt. Ask for it or omit the dependent claim from the spoken script; do not infer ticket purchase, admission, or price from footage alone.

5. **Add approved narration to the video** — Place the approved audio on the locked picture timeline, keeping requested dialogue and ambience. Preview the voiced video and check cue boundaries, speech clarity, music balance, loudness, and true peak. Keep an acceptable mix as `SKIP`; preview a needed correction and verify the exact delivered audio before marking it `FIX`. **Human review · Voiced video** — Listen and watch before graphics are added.

6. **Add motion graphics and ASS overlays** — Show the [ten compact themes](../skills/content-studio-video/edit/motion-graphics/references/themes.md) and use my selection for this video before adding graphics. Use the voiced video's locked picture times. Add only requested, supported graphics or ASS overlays, then preview the moving composite with narration before final timeline approval.

   - **Scene overlays** — No. [Scenes and cues]
   - **Memes** — No
   - **ASS overlays** — No. [Words, placement, cue times, and font]
   - **[Requested captions](../skills/content-studio-video/edit/captions/SKILL.md)** — No. [Approved words, final-picture cue times, language, font, and safe-area treatment; review the bounded preview and exact master]

7. **Human review · Exact timeline** — Approve the revision, outputs, sound, and effect previews before final rendering.
8. **Render and review** — Render the approved revision. Inspect the exact output hash, format, color, loudness, black/freeze/flash/silence candidates, and portrait safe-zone guides where relevant. **Human review** — Check actual picture and sound before packaging. For every finding, record the baseline and acceptance criterion, try a bounded fix or reviewed `SKIP`, then inspect the newly approved and rendered master. Keep unresolved findings as `REVIEW` or `UNSUPPORTED`. Run archive independently. Publishing requires a separate explicit request.

   - **Thumbnail** — No
   - **Metadata** — No
   - **Archive** — No
