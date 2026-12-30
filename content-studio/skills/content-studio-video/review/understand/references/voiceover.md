# Evidence-linked voiceover drafting

## Before drafting and before synthesis

Follow the [sentence review](../../critique/references/narration-scoring.md#what-does-the-viewer-gain-from-this-line).
For a confirmed multi-stop itinerary, put `opening_stops` in creator context.
Use a list of objects like `{"name":"Talakad","purpose":"riverbank"}` with
the words as spoken in the script language. Introduce each name with its
specific purpose in the opening. The screen checks spoken text only.

Complete each prepared `cue_value` row in script order. Keep its `id`, select
a `kind` from `fact`, `folklore`, `experience`, `story`, `humour`, `explanation`
or `advice`, and use `adds` to state what would be lost without the words.
For example, “The delay threatens the last stop” adds stakes to a traffic shot.
Link every external claim to its chapter source and cue ID. Signal folklore in
the spoken words. Confirm personal experiences with the creator.
Replace or cut any sentence with no contribution, regenerate the affected
evidence, and listen through the revised audio. Language-specific patterns
only surface examples. Review every line manually in every language.

## Facts and evidence

- Read the contact sheets and the individual frames before writing a line.
- Cite the frame IDs that support each segment. `voiceover.py` rejects unknown IDs.
- Use the creator's context for names, dates, prices, travel times, and personal
  reactions. Footage alone does not prove them.
- Mark uncertain claims `needs_review: true`. If exhibit text, a sign, or a
  landmark is unreadable at the sampled resolution, describe only what is
  visible or ask the creator.
- For exhibit-heavy footage, inspect full-resolution frames or source clips
  around each sustained object shot. Record timecode, visible features, label
  text if readable, proposed object identity, confidence, and the exact
  catalogue or official installation page used to check the match. Research
  the depicted item before giving its period, maker, origin, meaning or title.
  A museum overview establishes the venue, not the identity of a visible item.
- Do not invent history, statistics, dialogue, or an event that happened between
  two samples.
- Always try internet research for each named place, attraction, performance,
  activity or product before scripting its chapter. Prefer the venue/operator,
  programme, public authority or another primary source. Record the attempted
  search, direct URL, supported claim, and season/edition/date in the chapter
  scorecard; put a source URL in each factual segment's `notes`. Distinguish a
  general fact from something the travelers personally saw, bought or did.
- A promotional overview may establish the show's premise and advertised acts,
  but it is not a transcript or a scene-by-scene script. Match its edition to
  the filmed sign and visit. Listen to original show audio for any narrative
  detail; do not borrow a sequel's plot or invent a link between filmed stunts.
  If the source adds no reliable story detail, record that result and leave the
  action or natural sound uncovered instead of narrating the visible moves.

## Script-generation prompt inputs

- Separate confirmed specifics from missing ones before writing narration.
  Put each needed but unconfirmed detail in the creator context as the literal
  value `"unknown"`; for example, `"ticket_status": "unknown"`. Arrival at a
  venue does not establish ticket purchase, booking, admission, or price.
- In the prompt, tell the script author to use only confirmed footage, creator
  context, or sourced facts. If a line needs an unknown specific, omit the
  claim or set `needs_review: true` and name the missing field in `notes`.
  Resolve it with the creator or remove the claim before voice generation.
- Keep `unknown` in the prompt and review notes, not in spoken narration,
  unless the creator specifically wants to say that they did not know.

## Scene variety pass

Use this as the default for every new narrated vlog. State the viewer's question for each location, what the visit revealed, how the creator actually experienced it, and what changed by the end. Compare a weak chapter with the strongest chapter in that same video; carry over its curiosity and payoff, not its exact wording. A line must advance the visit, add a verified insight or offer a genuine creator reaction. A shot being visible does not by itself earn a literal description. Do not narrate routine walking, holding, looking, repeated stall changes or generic morals such as an unsupported lesson about money or time. Do not say "in this video," "in this footage," or "now you see" in an immersive vlog. Keep a visible object unnamed when the frames cannot identify it; find a relevant sourced fact only if it adds value. Otherwise let the scene's original sound or music breathe.

In a museum chapter, do not use repeated lines such as "the display changes,"
"we move to sculptures," or "there are objects from many cultures" while
distinct, identifiable items are on screen. Explain one relevant fact about
each meaningful verified subject and vary its role in the visit. If an item
cannot be identified reliably, state that in the research notes rather than
guessing in narration.

- Map the edited master into locations and meaningful beats before drafting.
  Inspect closer frames or audio when a long stretch has too little evidence.
- For each multi-cue location, read adjacent cues together. Keep one clear
  visual anchor, then vary the remaining beats with the creator's experience,
  a verified place/craft/history/transport fact, or a useful visit detail.
  Remove repeated descriptions of colours, crowds, walking, or displays.
- Pick facts because they illuminate the footage or the trip, not to fill a
  quota. Avoid two facts that make the same point. Do not claim that a general
  market product or service appears in a particular shot unless the evidence
  supports it.
- If another relevant fact would feel forced, use a shorter line and give the
  original ambience, action, or dialogue space. Record intentional open time
  in the cue `direction` or `notes` so the later voice mix preserves it.
- Make a final read-through across scene boundaries for repeated ideas,
  invented first-person reactions, source accuracy, natural language, and
  conversational timing. Record replaced cues and remaining review flags in
  the internal evidence; resolve factual flags before synthesis.
- Record explicit likes/dislikes as a dated stance ledger in oldest-to-newest
  order; the latest entry for a subject supersedes older context. For a vlog, run
  `python scripts/narrative_gate.py --script <voiceover.json> --creator-context <context.json> --out <narrative-gate.json>`
  before voice synthesis. In `creator-context`, list `creator_stances` with a
  subject, aliases, `liked`/`disliked` stance and creator evidence, plus
  `allowed_repeated_terms` for venue names. Resolve every flagged contradiction,
  footage-meta phrase and overused chapter term. The gate is a screening aid:
  read neighboring cues and inspect the frames because keywords cannot prove
  whether a line is interesting, true or scene-matched.
- Before a full voice batch, complete the internal `script_review.py` scorecard
  tied to the exact script, cue-scene review and narrative screen. Cover every
  cue in a chapter, cite representative cue evidence on each axis, resolve all
  findings, and reach at least 4.5/5 overall with each axis at least 4.5/5.
  The editor hears the polished audio; do not make them discover preventable
  story or timing problems in a series of pilot reviews.
- Compare the revised chapter with the strongest chapter in the same video.
  Write its viewer question, discovery and payoff in the review. Reject lines
  that only restate a visible action or repeat a shopping/time choice without
  changing the viewer's understanding of the visit.

## Spoken rhythm pass

- For a short Reel, alternate information with a brief question, decision,
  complication, or payoff when the footage supports it. A five-word line can
  create a useful turn; a strict long-short alternation is not required.
- For a vlog, identify what the creator sought in each location, what happened,
  and what changed. Use a short spoken pivot at a real turn, and let dialogue,
  action, or place ambience carry parts of the story without narration.
- For a long explainer, vary sentence length within a teaching beat, then check
  the larger chapter rhythm: question, evidence, answer, and the next question.
  Give a mechanism enough uninterrupted explanation to remain clear.
- Read adjacent cues aloud. Revise runs of similarly long lines or repeated
  openings when they sound flat. Do not invent a setback, personal reaction,
  or fact just to make a short line. A necessary long explanation may stay.
- `voiceover-report.json` records rhythm observations under `rhythm`. These are
  editorial suggestions, separate from timing/evidence errors and approval.
  Check the performed take at normal speed; pauses and emphasis must carry the
  intended turn against the picture and natural sound.

## Context file

`--context` accepts a JSON object. Use it for creator-supplied facts that the
frames cannot prove:

```json
{
  "title": "Dubai Day 3",
  "language": "Kannada-English",
  "tone": "warm, excited, conversational",
  "itinerary": ["Cab from the hotel", "Dubai Frame", "Desert safari"],
  "specifics": {"ticket_status": "unknown"},
  "facts_to_verify": ["Exact timestamps", "Museum exhibit names"],
  "pronunciation": {"Al Jaddaf": "al jad-daf"},
  "notes": "Silent master; voiceover can cover the full timeline."
}
```

## Language mix

- Choose language and code-switching from the creator's current brief and
  natural speech. A stated percentage is a project target, not a universal
  default. Review representative sentences aloud; do not force a translation
  or switch languages merely to meet a word count.

- Write Kannada in Latin script by default (`namaskara`, `naavu`, `hogtiddvi`)
  unless the creator asks for Kannada script. It is easier to read on a
  teleprompter and avoids font problems in editing tools.
- Keep English for proper nouns and technical terms: Dubai Frame, Burj Khalifa,
  dune bashing, Sky View Observatory, desert safari.
- Mix at phrase level, not word level. A natural sentence sounds like:
  `Namaskara guys, ivattu namma Dubai trip day three. Premier Inn Al Jaddaf
  inda cab hattidvi, and the Dubai Frame is just nearby.`
- Avoid literary or formal Kannada in a casual vlog. Prefer the way the creator
  actually speaks. Keep sentences short enough to read in one breath.
- Use source dialogue as context for a direct observation. Instead of “we were talking about how the spots look like stars”, say “ಈ ಹಸುವಿನ ಮೈ ಮೇಲಿರೋ ಬಿಳಿ ಚುಕ್ಕೆಗಳನ್ನ ನೋಡಿ. ನನಗಂತೂ ನಕ್ಷತ್ರಗಳ ಥರ ಕಾಣಿಸ್ತಿವೆ.” Keep price signs and vendor assurances attributed. Review every line for perspective even when the wording screen passes. Set `narration_perspective` to `first_person` for vlogs, or `third_person` for an explicitly requested outside narrator.
- Use first-person plural (`naavu`, `namma`) for a shared trip. Use present tense
  for what is on screen and past tense for what just happened.
- Do not translate the same idea twice. One Kannada phrase plus one English
  phrase is enough.

## Timing

- Calibrate the desired natural pace from the creator's brief and a voiced
  pilot. The validator's 3.4 words/second is only a hard screen for crowded
  writing, not a target or permission to speed up a take.
- Allow a short natural breath within a paragraph. Do not fill every
  second; music and ambient sound need space.
- Start a line about half a second before the relevant visual, then let the
  scene land.
- If a line does not fit, split it across two segments or cut detail. Do not
  speed up the read.
- Write one complete thought as a spoken paragraph. Keep a question with its answer, a claim with its explanation and a setup with its payoff, even across cuts. Prefer a single natural take. When splitting, give all related cues the same nonempty `paragraph` string and carry it from script to cadence manifest. Start a fresh ID only for a new thought. Never spread sentences evenly over footage. Shorten the paragraph or move it intact if it cannot fit. Leave space after it for the scene. Use confirmed experience and relevant facts. Omit invented frustration, memory asides, visible-action commentary and generic advice. Preserve meaningful uncertainty about claims.
- Keep audible joins within a paragraph at or below 0.9 seconds. There is no default maximum between completed paragraphs. Choose a gap that lets
  the scene, dialogue, show sound or music carry the intended beat; record that
  choice in the cue notes and listen to it in the picture mix. Apply a maximum
  only when the creator's current brief sets one. Measure raw and placed takes;
  do not insert silence before a final word or fill picture with generic lines.
- Treat frame-reviewed visual start/end as hard cue bounds. The approved
  speaking speed is 1.0x; a generated take that overruns those bounds needs
  shorter wording and a fresh take, not `atempo`.
- When the current creator allows a line to finish over adjacent same-topic
  shots, review that entire visual span as one cue. Begin on the subject,
  confirm the rest of the line still fits the picture, and retain natural
  delivery instead of rushing it to end at a cut.
- Keep a segment within one scene or one clear visual idea. A 60-second segment
  is usually too broad; 8–25 seconds is easier to review and retime.
- For a silent master, the voiceover can cover the whole timeline. For a master
  with dialogue, leave those ranges uncovered or explicitly mark them.

## Script schema

```json
{
  "title": "Dubai Day 3",
  "language": "Kannada-English",
  "source_sha256": "<copy from evidence.json>",
  "duration_seconds": 663.0,
  "approval": "pending",
  "segments": [
    {
      "id": "v01",
      "paragraph": "arrival",
      "start": 0.0,
      "end": 18.0,
      "text": "Namaskara guys, ivattu namma Dubai trip day three...",
      "evidence_frame_ids": ["f0000", "f0001", "f0003"],
      "needs_review": false,
      "direction": "warm, excited, slightly fast",
      "notes": ""
    }
  ]
}
```

- `id` is stable across revisions.
- `start` and `end` are seconds in the approved master.
- `evidence_frame_ids` must exist in `evidence.json`.
- `needs_review` defaults to `true` when omitted, which prevents a clean pass.
- `direction` and `notes` are optional and are shown in `voiceover.md` but not
  in the teleprompter text.

## Validate and review

```bash
python content-studio/skills/content-studio-video/review/understand/scripts/voiceover.py \
  --input <workspace>/voiceover.json \
  --evidence <workspace>/evidence.json \
  --scene-review <workspace>/cue-scene-review/scene-review.json \
  --out <workspace> \
  --title "Dubai Day 3"
```

The report status is:

- `pass`: no schema, timing, or evidence errors and no review flags.
- `review`: no hard errors, but at least one warning or `needs_review` flag.
- `fail`: overlapping or out-of-range segments, unknown evidence frames, empty
  text, speech over the pace limit, an unreviewed scene, a changed source/script,
  or a cue outside its frame-reviewed visual bounds.

The command exits non-zero on `fail`. Use `--allow-errors` only when you
deliberately want review files for a draft that still has errors.

Keep `voiceover.md` and the report as internal evidence, and share them when
the creator asks. After factual, picture, and timing validation under the
approved plan, synthesize or record a candidate and assemble the complete
narration track. Present playable audio for the creator's listening approval
before adding it to the video. If the approved picture changes, regenerate
the evidence, retime the affected cues, and repeat listening review.
