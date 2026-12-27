---
name: content-studio-video-final-render
description: Verify the exact delivered video and audio before package approval.
---

All Shorts require [paired critique](../critique/references/artifact-scoring.md#shorts) before recording or rendering and again on the exact master. Require **4.5/5 each for narration and virality potential**. Add both checks to the plan and checklist. Revise weak beats and rescore before proceeding. Keep existing narration and listening checks.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-final-render

Before production edits, complete the mandatory `content-studio-workflow` precheck with the selected method, exact script, output, estimate, fallback, and review criterion. Inspect representative affected ranges, transitions, overlay timing, color, audio, and the complete master. Confirm that the file hash matches the reviewed candidate and that the approved plan checklist is complete. Use objective quality tools only where a valid reference exists; record human decisions for subjective issues. This review skill does not auto-approve publication.

Run `inspect-exact-master` on the **exact delivered bytes**, using the output SHA-256 from the render record:

```powershell
python content-studio/skills/content-studio-video/review/final-render/scripts/inspect.py `
  --master <draft>/<id>-final.mp4 --sha256 <render-record-output-sha256> `
  --evidence-dir <draft>/.content-studio/timeline/final-review/safe-zones `
  --report <draft>/.content-studio/timeline/final-review/master-inspection.json
```

The inspector records container, video/audio codec, dimensions, frame-rate and color metadata, integrated loudness, true peak, timecoded black/frozen/one-frame-flash and audio-silence candidates, and 5%/10% guide frames. A duration of black, stillness, or silence may be intentional; every detector finding is `REVIEW`, not an automatic defect or correction. The guide frames are separate evidence files; assess typography, face/subject placement and destination overlays at phone size. The source master is never rewritten. A missing or changed hash fails before inspection and a changed master during inspection fails afterward.

`timeline.py verify` invokes the same inspector after checking its approved revision and exact output hash. It writes the technical report into `review-manifest.json` when an evidence directory is supplied. Compare format and color metadata with the approved delivery intent; inspect the exact output visually and listen to it before package approval. Detector thresholds are candidate finders, not quality scores. A content decision, including an intentional black or silent beat, must be recorded by a human.

For authored portrait masters, review the [default portrait layout](../../SKILL.md#default-portrait-video-layout) at phone size. Sample chapter boundaries, long captions, close-ups and labels. Confirm the title and captions stay at their top anchors and each additional label contributes information.

For a picture-only revision with approved audio, retain the soundtrack and cue clock. Compare decoded audio against the prior master for sample identity when the mix is intended to match exactly. Review the revised picture against the same cues and check playback through affected joins on the new encode.

When providing a review player, confirm it opens the complete exact master. Test pause and seeking, and verify that Stop returns to the first frame when the player offers that control. If the review surface fails, record which viewing or listening checks remain open and retain independently verified evidence for the checks that were possible.

Close each finding as an issue-specific feedback loop: record the affected
time, baseline signal and acceptance criterion; mark intentional content
`SKIP`, or make one bounded timeline fix and preview it. Review side effects,
create a newly approved timeline revision, rerender once, and rerun this
inspector on the **new exact master hash**. A remaining or subjective defect
stays `REVIEW`; successful encoding alone never changes it to `FIX`. Keep the
old report as evidence of the rejected or superseded candidate.

## Authored package evidence

For a new authored video, write approval evidence to the canonical draft paths while reviewing the exact master. Use the [critique scripts](../critique/SKILL.md) with that same file.

Verify the manifest in the checkout used for handoff after a rebase or worktree transfer. If line-ending conversion changes a hash, compare the files and preserve the reviewed bytes where possible. When handing off different bytes, rerun the affected checks and follow the existing approval workflow for any changed approval inputs.

- `frame_trace.py --master <master> --out <draft>/.content-studio/critique/master` writes the hash-bound `frame-trace.json`.
- `scan_temporal.py --render <master> --out <draft>/research/temporal-audit.json` records frame candidates. Inspect flagged frames with their encoded neighbors. Record observed defects and explain intentional holds, cuts, or false positives in separate review findings while retaining the raw audit.
- Score the [full object inventory](../critique/references/object-scoring.md#production-checkpoints) against that master with `--checkpoint master`. Write `research/master-object-scores.json` and use the temporal audit above. Keep proofs and superseded review outputs in revision-specific paths.
- For authored physical 3D, score the [scene inventory](../critique/references/3d-scene-scoring.md) with `score_artifacts.py --render <master>`. Set `"checkpoint": "master"` in the ledger and write `research/scene-master-report.json`. New package approvals fingerprint this report and check its master hash, required IDs, and resolved 4.5/5 scores.
