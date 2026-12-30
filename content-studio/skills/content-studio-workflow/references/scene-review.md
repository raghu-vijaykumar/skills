# Review every authored scene before production

Use the same illustrated PDF for each revision. Keep earlier bytes, findings and scores in versioned history. Put the required storyboard step after source review and before production. Legacy plans missing this step need a revised plan and creator review.

Run these from the workflow skill on the folder containing the preflight plan.

```powershell
python scripts/preflight.py --folder <draft> storyboard
python scripts/preflight.py --folder <draft> storyboard-review --prepare
python scripts/preflight.py --folder <draft> storyboard-review
```

The middle command creates a blank `.scores.json` next to the PDF. Move prior scores to the revision history before preparing a new one. The adjacent `.review.json` checks artifact identity only. A scorecard can be prepared and assessed during planning. Only a subsequent human decision on this version can complete the checklist step. The workflow rechecks the scores and the hashes of the script, images and PDF on resume and before downstream work.

## Two passes

1. Read the story once without the pictures. Write a one-sentence newcomer retell for each scene. Identify what each line adds, check the speaker, quote an exact line, flag every weak line and compare it to the source notes. Mark invented dialogue, interpretation and limits of analogies. Score the weakest example for each axis on the page.
2. Inspect the actual rendered pages with words covered, then read them with the frames. Identify the visible change, page and panel evidence for each group. Test the timing against intended speech and sound. Check neighbouring cuts and read the opening beside the last answer. Identify the reviewer. Record `separate-passes` for the same reviewer. Reserve `blind` for a fresh read without prior grades.

| Scope | Score individually |
| --- | --- |
| Film | Opening hook, answer to the central promise, emotional payoff, earned next question |
| Every scene, including wordless scenes | Source fidelity, progression, added value, variety, newcomer clarity, cognitive load, depth, concrete example, re-hook, emotion and risk of losing attention |
| Each voiced scene | Natural language, fit to the scene, whether the question gets an answer or a deliberate deferral, speakability |
| Picture | Composition, continuity of characters and setting, visible anatomy, storytelling, camera and transition, light and colour, metaphor, understanding from images alone, acting |
| Timing | Pacing including breathing room, planned sound design including starts, tails, bridges, silence and conflicts |

Use the five-point scale. **Every applicable score must be at least 4.5**. A 4 needs a correction, 4.5 is clear on a first editorial read with only minor production risks, 5 is exemplary. Record concrete evidence per group, including the weakest moment. For an absent example, question/answer, closing question, metaphor, anatomy or acting use `{"omission":"Specific reason grounded in this scene"}` in place of a score only when genuinely absent. Use the board’s explicit silent_reason for unvoiced scenes. Unavailable evidence stays open.

## Revisions and playback

Save the failed report and the original. Identify the exact weak line, image or cue, compare a bounded change with leaving it alone and rebuild the same PDF. Recheck the full scorecard, joins and promise. Roll back regressions. After two unsuccessful revisions escalate the outstanding evidence or decision. The validator reports weak or missing entries. Reviewers supply judgments, corrections and comparisons. It cannot verify honesty, artistic merit or audience response.

Before production match the ordered inventory scene IDs to the PDF and list `spoken_scenes` in order for mixed voiced and wordless work. Include timed shots, transitions and sound cues. Generate the proof and master observation lists with `rubric`. On each exact render, score the scene playback rows for comprehension, emotion, attention, visible action, applicable sound effectiveness and spoken delivery. For each `playback.first_viewer_retell` row include `first_viewing: true`, a pseudonymous `viewer` and the viewer’s actual `retell` alongside the frame evidence. Use a fresh viewer who has not seen the reviewed cut. Keep missing evidence open. Continue the existing detailed assembly, joint, movement and artifact reviews in [authored review](authored-review.md).
