---
name: content-studio-video-preprocess
description: Order and diagnose camera originals for manual editing; carry proposed changes into the delivery timeline.
---

Shorts · [Scan](../../review/quality/SKILL.md) every original before shortlisting. Rank usable ranges and exclude defects.

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# Camera source preprocessing

Complete the mandatory `content-studio-workflow` precheck and its approved step checklist before changing the draft. Diagnose each source issue, select the exact method script, and preserve the original video.

For a raw folder, run `python <this-skill>/scripts/prepare_clips.py --folder <folder>`; for a channel draft use `--channel <slug> --draft <id>`. Use the existing camera folder itself as the Kdenlive import folder. Number retained originals in place, preserving the original filename after the sequence number. Do not create a separate `Kdenlive-Import` folder, copies, hard links or symlinks by default. Leave existing import folders untouched. Review relinking before renaming media already used by a project. Loose clips stay at the supplied root. Clips already in `original/` stay there. Review mixed locations before ordering. It records capture order in `.content-studio/_timeline.csv`, quarantines byte-identical copies while retaining them, and writes per-clip source reports and blur review files under `.content-studio/analysis/source-review/<clip>/`. This entrypoint forces analysis-only mode: it creates no processed clip video and applies no audio cleanup or blur cut.

The entrypoint rejects `--final`, `--apply-review`, `--dv-proof`, and `--dv-approved`. Review blur candidates, audio needs, stabilization crop, and HDR/Dolby Vision handling. Record selected permanent changes as proposed timeline operations, linked to source hashes and reviewed ranges. Map those ranges into the final edited sequence before timeline approval. A separate bounded preview may inform the decision but does not become a delivery source. Read [the current backend guide](../../edit/clip-edit/references/channel-helper.md) for legacy flags and output details.

Stop for the user's manual edit by default. When the editor explicitly requests an ordered long assembly with reviewed technical cuts, route to [long cut](../../edit/long-cut/SKILL.md) under an approved `edited-render` plan. A supplied manual export enters a new plan, a reviewed delivery timeline, separate human timeline approval, and one final render. AutoCut remains explicit-request-only; publication requires separate authorization.
