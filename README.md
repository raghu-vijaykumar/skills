# Content Studio

Follow the [identity and render gates](content-studio/skills/content-studio-workflow/references/identity-review.md). Approve every character design at intake and compare the first asset before rigging. Require 4.5/5 on every applicable prerequisite before full rendering or resume. Use only affected views and ranges for evaluation and repairs.

Editable source for the Content Studio skill bundle and `@raghu-vijaykumar/videogen` runtime. Nested skills are independently callable; the [structure map](content-studio/PROPOSED_FOLDER_STRUCTURE.md) lists their folders and methods. The [architecture](architecture.md) separates current behavior from the proposed pluggable workflow.

## Choose a skill

| Work | Start here |
| --- | --- |
| Find, adapt or create a visual asset | [Asset library](content-studio/skills/content-studio-asset-library/SKILL.md) before generation, including direct image and 3D requests |
| Video from idea or supplied media | [Video](content-studio/skills/content-studio-video/SKILL.md) and [production workflow](content-studio/skills/content-studio-workflow/SKILL.md) |
| Code-driven video and 3D | [Animation](content-studio/skills/content-studio-video/animation/SKILL.md), [Blender gallery](content-studio/skills/content-studio-video/animation/blender/README.md), and [videogen](content-studio/skills/content-studio-video/animation/videogen/SKILL.md) |
| Post images | [Image styles and examples](content-studio/skills/content-studio-image/README.md) |
| Photo dump, trip or celebration | [Photo Album](content-studio/skills/content-studio-photo-album/SKILL.md) for curated, captioned PDF books and individual pages |
| Personal LinkedIn presence | [LinkedIn agent](content-studio/skills/content-studio-social/linkedin/SKILL.md) for weekly drafts, daily discussion suggestions and analytics |
| YouTube, LinkedIn, or Instagram | [Social](content-studio/skills/content-studio-social/SKILL.md) |
| Owned video and sound assets | [Stock library](content-studio/skills/content-studio-video/stock-library/README.md) |

## Get started

```powershell
node content-studio/scripts/cli.mjs install-skills --global
npx videogen init <directory>
```

The installer discovers canonical nested skills. A project can pin a tested package tag and run `npx videogen sync-skill` to refresh its videogen skill.

## Temporary work for every skill

Run disposable work under a unique Windows Temp directory. For example,
this command prints the temporary directory for one run.

```powershell
$runner = 'content-studio/skills/content-studio-video/shared/task_temp.py'
python $runner inspect -- python -c "import tempfile; print(tempfile.gettempdir())"
```

The runner sets TEMP, TMP and TMPDIR for the child, disables Python bytecode
writes, and substitutes `{temp}` in command arguments. The working directory
stays unchanged, so explicitly pass `--out "{temp}\trace"` for a disposable
trace. Run all steps that consume it in the same synchronous child script.
Keep final deliverables and approved evidence at explicit durable paths.
The runner removes its own run on return, including a nonzero exit.
For detached work run the wrapper **inside** the worker after launch.
Keep resume checkpoints until verification and assign cleanup to the last
consumer. A forced process kill can interrupt cleanup. Check ownership and
dependencies before removing a stranded run.

## Production workflow

For all narrated videos, [review each sentence for what it adds](content-studio/skills/content-studio-video/review/critique/references/narration-scoring.md#what-does-the-viewer-gain-from-this-line). Give viewers context, knowledge or a human story. Leave self-explanatory shots room to breathe.

For private LinkedIn agent drafts, follow the [combined final review](AGENTS.md#mandatory-precheck-before-content-studio-editing). Otherwise, before any production edit, run the [workflow precheck](content-studio/skills/content-studio-workflow/SKILL.md). Review its exact methods, commands, estimates, outputs, fallbacks, and criteria, then approve the current plan. Record checklist evidence and review the delivered result. A changed plan needs fresh approval; publication needs separate authorization.

| Starting point | Next step |
| --- | --- |
| Raw camera folder | Number and diagnose originals in place. Import that same folder directly into Kdenlive without a second set of clips. On explicit AutoCut request, choose [Long Cut](content-studio/skills/content-studio-video/edit/long-cut/SKILL.md) for all usable footage in order or [Story rough cut](content-studio/skills/content-studio-video/edit/autocut/SKILL.md) for shorter selection. Preserve source media. |
| Supplied edited render | Inspect the actual edit, plan requested audio, picture, or graphics work, and review the final output. |
| Code-driven idea | Review the [illustrated storyboard PDF](content-studio/skills/content-studio-video/planning/styles/SKILL.md#illustrated-storyboard) with exact narration and draft frames from [multi-panel sheets](content-studio/skills/content-studio-video/planning/styles/SKILL.md#multi-panel-storyboard-sheets) by default. Show changes as [timed frames with sound cues](content-studio/skills/content-studio-video/planning/styles/SKILL.md#show-the-change-between-frames). Update the same PDF after every revision. Build all scenes, then [review the full cut](content-studio/skills/content-studio-workflow/references/planning.md#first-full-cut) with narration before detailed visual fixes. Recheck the revised master. |

Both AutoCut picture modes run only on explicit request; Story rough cut is experimental. Enhancements require source diagnosis, bounded comparison, and exact-output verification. Vlog transcripts and captions are not generated by default.

For a narrated vlog, approve the rendered picture edit first, then listen to and approve the complete narration audio. Add the approved voice to the video, review the voiced cut, add requested motion graphics or ASS overlays, and review the final render. For narrated animation, approve the complete audio first, build and iteratively score the visuals on its cue clock, review the full render, then apply edits and review the revised master. Written narration scripts remain internal unless requested.

Preview the [ten compact motion themes](content-studio/skills/content-studio-video/edit/motion-graphics/references/themes.md) and record the creator’s selection for each new video before adding graphics.

Copy the [full vlog form](content-studio/prompts/full-vlog.md) and choose **AutoCut · Long Cut** for an ordered assembly or **AutoCut · Story rough cut** for a shorter selected edit.

For production voice cloning, review each Short separately. Require at least 4.5/5 for the opening hook and overall script before synthesis. Supply the current `script_review.py check` report using `--script-review-report`. See the [narration rubric](content-studio/skills/content-studio-video/review/critique/references/narration-scoring.md) for independent listening and delivery checks.

## Timeline and render support

The [HDR preflight](content-studio/skills/content-studio-workflow/references/planning.md#hdr-preservation) checks camera originals and Kdenlive media alongside supplied edits. Preserve HLG or PQ in previews and masters. The completion and package gates check the actual output colour metadata and precision.

The target for edited video is one versioned timeline containing approved cuts, enhancements, graphics, transitions, and audio, followed by one final render. Source-aware HDR preservation is the default: the [delivery-timeline pilot](content-studio/skills/content-studio-video/timeline/SKILL.md) copies an uncut HDR/Dolby Vision picture for audio-only edits, while the mixed-camera [Long Cut specialist](content-studio/skills/content-studio-video/edit/long-cut/SKILL.md) can render reviewed HLG and SDR footage as 10-bit HLG. Native timeline picture processing remains SDR only; it stops on HDR sources rather than silently converting them. AI upscale, other HDR picture operations, and several specialist effects still use separate paths. Validate method coverage before approval; unsupported operations must stop before export.

## Repository checks and detailed guides

Run `npm run check:docs` to check links and skill registries; run `npm test` for the full package suite. The [repository instructions](AGENTS.md) cover draft layout, review gates, and contribution rules. Keep drafts, production renders, private voice samples, model weights, analytics, and secrets outside this repository. The [Blender README](content-studio/skills/content-studio-video/animation/blender/README.md) contains its gallery, capability evidence, and rebuild commands.
