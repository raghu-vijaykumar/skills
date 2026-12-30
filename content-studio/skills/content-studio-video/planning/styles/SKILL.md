---
name: content-studio-video-styles
description: List built-in and project-enabled Content Studio styles, then plan scene-aware visual treatments, validate renderers, and generate reviewable style and look manifests.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# Content Studio Styles

For authored videos, run the [mandatory scene review](../../../content-studio-workflow/references/scene-review.md) before recording or production. Use separate writing and image passes. Run `storyboard-review --prepare`, fill in evidence and run `storyboard-review`. Require 4.5/5 per applicable rating on the current illustrated PDF, then obtain the creator decision. Repeat after changes. Playback and first-viewer evidence are separate proof and master requirements.

Use this skill to inspect the editorial style registry and to plan a visual storytelling treatment. It combines the style catalog with the style engine; it extends `content-studio-video-motion-graphics` (vlog cue presets) and does not replace it.

## List built-in styles

Run `node <this-skill>/scripts/list.mjs` to list the built-in styles available in the installed bundle. The script reads the runtime registry; `--json` gives structured output. Run `--themes` separately to list built-in channel identities. A theme supplies brand, color, and typography; a style supplies the editorial treatment and supported formats.

For a specific videogen project, run `npx --no-install videogen styles` from its root and read `videogen.config.ts`. Show which built-in styles are enabled by that project and include any custom styles registered in its config. A project may enable only part of the built-in catalog. If it has not installed its pinned package yet, use that project's normal install workflow before listing its enabled styles.

Present the result as style ID, name, use, formats, and whether it is enabled in the selected project. Evidence Lab requires firsthand evidence. Rapid Take is video-only and uses vivid, narration-timed object motion. Core Explainer suits deliberate mechanism walkthroughs. Hairline is a video-only line-art animation style. Tech Dispatch is carousel and post only. Read [themes and styles](../../animation/videogen/references/themes.md) for registration, [Rapid Take](../../animation/videogen/references/rapid-take.md) for the fast video treatment, and [Hairline](../../animation/videogen/references/hairline.md) when that style is being considered. Record the chosen theme and style in the draft's creative metadata.

## Plan a treatment

1. Follow the human-reviewed precheck in `content-studio-workflow`. Read channel rules, project configuration, and source evidence.
2. Run `python scripts/style_engine.py list` to inspect supported treatments and renderer dependencies.
3. Prepare a JSON input containing `topic`, `format`, and `scenes` with `id`, `narration`, `duration_seconds`, optional `style`, `visual_intent`, and `evidence`. For a Blender scene, optional `blender_style`, `blender_subject`, and `blender_world` IDs override the inferred visual treatment, subject, and world direction. An upstream Blender style or world ID may also be supplied as `style`; it selects the `cinematic-3d` editorial route. A rendered world example still requires a matching subject, compatible visual style, and demonstrated scene cue. Set `CONTENT_STUDIO_BLENDER_EXE` when Blender is installed outside PATH or the standard Windows program directory.
4. Run `python scripts/style_engine.py plan input.json --output style-plan.json [--style auto]`. The plan selects treatments per scene, maps techniques to renderer requirements, and emits warnings for uninstalled renderers. Carry each Blender scene's proposed subject, style, method ID, builder, and evidence into the editable workflow precheck; present `needs_builder` as an unsupported request before approval or rendering. The [synthetic Blender planning example](previews/blender-treatment-plan.json) shows three matched demos and one unsupported creature request.
5. Generate the [illustrated storyboard PDF](#illustrated-storyboard) and review the paired narration and pictures with the creator. Existing Remotion/Manim/Blender or motion-graphics pipelines must render the approved plan. A Blender scene includes a `blender` selection with a builder only for a matching rendered example; other subjects or styles are marked `needs_builder`. Missing executables remain `needs_renderer`.
6. Produce short representative review clips, inspect first/middle/last frames and transitions, gather approvals, then create the editable timeline. Keep originals unchanged.

## Illustrated storyboard

For every authored film or Short, show one stable PDF before recording. Pair a readable, low-resolution image with the exact narration, speaker changes, unspoken action or sound cues and estimated time on each page. Show the intended style, setting, pose, important details and what changes. Split a dense scene into beats. Mark silence explicitly. Keep the complete listening review and full cut review.

1. Reuse cleared references. For new storyboard art, default to [multi-panel storyboard sheets](#multi-panel-storyboard-sheets). Use the lowest draft quality and smallest size that keeps each panel readable. If the provider lacks a quality setting, disclose that and request rough sketches. Keep originals intact. Compressing PDF previews does not reduce prior generation costs.
2. Keep `storyboard.json` in the draft with a `topic`, optional `timing_note` and ordered `scenes`. Each scene takes a unique string `id`, `title`, positive `duration_seconds`, local `image` relative to the JSON, optional `source`, and `narration` as text or ordered rows like `[{"speaker":"Shakti","text":"Did you feel it?"},{"cue":"A drop lands."}]`. For deliberately silent scenes supply `silent_reason` instead. Make this the review text source. Include style or staging changes in the image or cues.
3. With Pillow and PyMuPDF 1.24+ available, run `python scripts/storyboard.py <draft>/storyboard.json`. Use `--output <existing.pdf>` for established filenames. New authored plans can run `python <workflow>/scripts/preflight.py --folder <draft> storyboard` to use the configured paths. Explicit HTML output is a layout diagnostic only.
4. Run the [narration review](../../review/critique/references/narration-scoring.md), inspect every rendered PDF page, and share the same PDF link. After **every** story, visual, timing or narration edit, update the JSON and affected references, rerun the command, inspect and resubmit the same PDF. Replace estimated timings with measured voice cues after listening approval. Preserve prior review evidence privately.
5. Record the creator’s explicit decision only after review. For a new authored plan use `preflight.py --folder <draft> set --id S02 --status done --evidence storyboard.pdf --reason "<creator decision>"` with the configured relative path. The adjacent `.review.json` binds the PDF to the JSON and image bytes. Changed inputs block later checklist completion until renewed review. The command does not judge artistic quality or grant approval.

### Multi-panel storyboard sheets

Generate **one image containing several successive frames** per group of related scenes. Use this default for new film and Short previews, including storyboard-only requests. Keep the visual style specific to the story.

1. Plan each row before generating. Use three columns for the starting view, the decisive change and the result. Read left to right, then top to bottom. Put up to four adjacent scenes on a sheet, one scene per row. Use fewer rows for a short sequence. Keep the last panel of each row and the first of the next readable as a cut.
2. Supply the current character, environment and style references with one prompt per sheet. Match the intended frame aspect ratio in every panel. For twelve 16:9 frames in a 3-column, 4-row grid, request a 4:3 canvas. Reduce the grid for fine details or portrait compositions. Split an intricate action across rows. Keep separate approved hero references or an individual insert where needed.
3. Inspect the whole sheet and each panel at PDF size. Check panel count, order, boundaries, character identity, screen direction, contact, light and the change that each shot shows. A repeated pose with a different crop cannot explain a moving joint. If the sheet drifts, retry just the affected row or panel in a smaller grid. Retain the other accepted cells.
4. Keep the sheet, prompt, references and shot mapping in the draft. Set the same relative `image` on each scene that shares the sheet. Give each shot a `cell` using the **actual** column count, row count and one-based panel number. On a 3 × 4 sheet, scene one uses cells 1–3, scene two 4–6, scene three 7–9 and scene four 10–12. Use an individual shot's `image` and updated cell coordinates for a replacement. Omit `cell` for a standalone image.
5. Show each selected panel beside its own [timed action, dialogue and sound](#show-the-change-between-frames) in the same PDF. Reuse the artwork for text-only edits. When the picture changes, generate only the affected beats and recheck both adjoining cuts. The image provider creates the sheet. The PDF tool reads the existing file and selects the cells.

Use this prompt with concrete shot descriptions in place of the brackets. Repeat the row instruction once per planned scene.

> Draw one rough, low-detail storyboard sheet with exactly three equal columns and [row count] rows, edge to edge. Each panel is an independent [aspect ratio] frame. Use [story style and references]. Keep [character features, costume, props and lighting] consistent. Leave out text, numbering, margins and gutters.
>
> Row [number] — Left shows [starting position and framing]. Centre shows [specific action or camera change]. Right shows [visible result and connection to the next scene].

### Show the change between frames

For narrated animation and other moving explanations, use the same PDF with a sequence of low-resolution frames. Show the cause, movement and result of each change. Start a new page when four frames cannot explain it. Use a single reference page only for a static study. Mark rough studies, timing estimates, sound proposals and any intentional quiet. Tie the camera direction and sound to the dialogue in the same row. Check the incoming and outgoing cuts together.

In each scene, add a `transition` describing the handoff and one to four `shots`. Use seconds relative to the scene for both shot and sound timing. The PDF displays absolute film times. Each shot has an `at` offset, a one-based starting narration `line` (including directions), an `action` and an ordered `sound` list. Start at zero and line 1. Repeat a line number to hold without dialogue before that line, or use the line count plus one for a final silent hold. Sound tails may cross a shot cut within the scene. Split cues at page boundaries. The image defaults to the scene image. Reference another file for a new angle or select a row-major tile using `cell` as [columns, rows, one-based index].

```json
{
  "id": "lake", "title": "The last sound", "duration_seconds": 9,
  "image": "images/valley-sheet.jpg",
  "narration": [{"speaker":"Guide","text":"Listen."},{"speaker":"Visitor","text":"The bell across the lake."}],
  "shots": [
    {"at":0,"line":1,"cell":[3,4,4],"action":"She turns toward the lake.",
     "sound":[{"at":1.5,"end":7,"detail":"A distant bell rings before the cut."}]},
    {"at":3,"line":2,"cell":[3,4,5],"action":"Reveal the bell across the water.",
     "sound":[{"at":3,"end":6,"detail":"Carry the same ringing under the reply."}]},
    {"at":6,"line":3,"cell":[3,4,6],"action":"Tilt down to the reflection.",
     "sound":[{"at":7,"end":9,"detail":"Hold in quiet."}]}
  ],
  "transition":"Follow the bell's reflection into the next scene."
}
```

Inspect the picture, staging, sound onset and tail at each transition. Replace estimates after voice approval. A cue in the PDF records intent only. Source, audition and verify actual audio separately.

## Engineering cutaway preset

Use `branch-education` or `engineering-cutaway` for component-level 3D technical explanations. Plan Blender scenes with exploded assemblies, selective transparency, isolated components, cross sections, and camera dollies. Require a physically meaningful component hierarchy and approved source references or modeled assets. Preserve spatial relationships and scale; never imply that a generic box or invented interior is a faithful engineering model. The optional Blender 4 renderer can now animate explicitly authored cuboid assemblies (exploded or assembled), transparency, highlights, and a dolly camera. It does not automatically infer accurate hardware geometry or implement arbitrary mesh cross-sections. Example:

```bash
blender -b --python content-studio/skills/content-studio-video/animation/engineering-3d/scripts/engineering_blender.py -- content-studio/skills/content-studio-video/animation/engineering-3d/examples/illustrative-cpu-assembly.json preview.mp4
```

For imported geometry, supply a component with `asset` (relative to the scene JSON), `name`, `position`, and `explode_offset`; GLB, glTF, and FBX are supported. Each imported asset is parented to a transform controller, enabling assembly/explosion while preserving the mesh hierarchy. Timeline-driven imported material opacity and highlighting are supported through `timeline` events (subject to the imported mesh's Principled BSDF materials). The imported asset's own scale and coordinate origin determine its appearance. Review the rendered video before publication. Do not describe the sample geometry as a real CPU interior.

## Rules

- A creator name is shorthand for general techniques, not a request to copy proprietary character designs, distinctive branding, narration, or original artwork.
- Style and theme are separate: theme controls channel identity, style controls editorial treatment, renderer controls implementation.
- Avoid generic floating boxes when an actual spatial, mathematical, geographical, or physical visual can explain the concept.
- Match factual overlays to narration or visual evidence. Do not invent geographic locations, figures, or claims.
- Hybrid videos may vary style by scene but must preserve consistent typography, contrast, safe areas, and audio loudness.
- For Revise Labs, preserve existing channel character and 2.5D guidelines unless explicitly overridden.
- Missing tools must result in an explicit warning, not a fabricated rendered output.

## Commands

```bash
python content-studio/skills/content-studio-video/planning/styles/scripts/style_engine.py list
python content-studio/skills/content-studio-video/planning/styles/scripts/style_engine.py plan scenes.json --style auto --output style-plan.json
python content-studio/skills/content-studio-video/planning/styles/scripts/storyboard.py style-plan.json
python -m unittest discover -s content-studio/skills/content-studio-video/planning/styles/tests
```

### Timeline events

Supply a `timeline` array in the Blender scene JSON. Component events use `{"time_seconds":2,"component":"Logic die (illustrative)","highlight":true,"opacity":0.5}`; camera events use `{"type":"camera","time_seconds":3,"position":[6,-9,6],"target":[0,0,0.5],"scale":8}`. Times are seconds from the scene start. For narration alignment, use externally generated cue timestamps; automatic speech alignment is not implemented. The example CPU assembly demonstrates these events. Blender renders and visual fidelity still require local verification.

## Selective video filter presets

This skill owns the look **choice**: the profile `look` value and the range files that decide which preset or LUT applies to which time. The preset catalog and all filter **application** — graph construction, HDR safety, and the FFmpeg render — live in `content-studio-video/edit/clip-edit/` (`scripts/filters.py`). Available presets: `warm-golden`, `cool-cinematic`, `vintage-fade`, `vibrant-travel`, `soft-portrait`, `mono-noir`, `clean-natural`. These are approximate FFmpeg color grades, not copies of proprietary Instagram filters. Example:

```bash
python content-studio/skills/content-studio-video/edit/clip-edit/scripts/content.py filters list
python content-studio/skills/content-studio-video/edit/clip-edit/scripts/content.py filters render --input input.mp4 --ranges content-studio/skills/content-studio-video/planning/styles/examples/video-filter-ranges.json --output filtered.mp4
```

The ranges file uses `{"ranges":[{"start":3.5,"end":8.2,"preset":"warm-golden"}]}` with seconds relative to the input video's timeline. Ranges cannot overlap. Unselected video portions retain their original color values through the filter graph, although the entire video is re-encoded to H.264 SDR and may have minor compression differences. Audio is stream-copied when compatible with MP4. No automatic HDR/Dolby Vision handling, color-space conversion, crossfade between looks, or LUT import yet. Preview before accepting a grade; don't automatically apply filters to all scenes. This filter step should run after correction/shot matching, not as a replacement for them.

### Review a short color-filter preview

Use `--preview-start 3 --preview-duration 5` with `content.py filters render` to export only a 5-second segment. The filter ranges remain referenced to the original input timeline. The renderer rejects detected PQ/HLG or BT.2020 sources rather than silently treating HDR as SDR. Compare the preview with the source before approving a full-length export. The filter stage currently operates on a finished MP4, not the editable Content Studio timeline.

## Editable looks, LUTs and before/after previews

The `scripts/looks.py` CLI supports three modes: `timeline` annotates a **copy** of an existing Content Studio timeline JSON with `creative_look` enhancements and source/timeline timestamps; `render` applies graded looks to a finished SDR video; `compare` renders a short side-by-side original-versus-graded MP4.

```bash
python content-studio/skills/content-studio-video/planning/styles/scripts/looks.py --mode timeline --input edit-timeline.json --looks looks.json --output edit-timeline-with-looks.json
python content-studio/skills/content-studio-video/planning/styles/scripts/looks.py --mode render --input master.mp4 --looks looks.json --output graded.mp4
python content-studio/skills/content-studio-video/planning/styles/scripts/looks.py --mode compare --input master.mp4 --looks looks.json --output comparison.mp4 --start 4 --duration 5
```

The looks file uses `{"ranges":[{"start":3,"end":8,"preset":"warm-golden","fade":0.5},{"start":12,"end":18,"lut":"my-look.cube","fade":0.7}]}`. Times are in the final video timeline. LUT paths resolve relative to the looks JSON. Each range uses exactly one `preset` or `lut`, and non-overlapping ranges are required. Fade is applied at the beginning and end of each range. `compare` previews are limited to 30 seconds. Preserve the original input and require human review before using the output. The `timeline` mode stays in this skill; `render` and `compare` delegate graph construction and encoding to `content-studio-video/edit/clip-edit/scripts/filters.py`.

**Integration boundary:** The timeline command writes editable annotations but the existing Content Studio timeline renderer has **not yet been taught to consume** the new `creative_look` enhancement entries. For now, `render` is the supported path for applying looks to an exported master. Do not claim that editing the annotated timeline automatically changes the final render. Blender, FFmpeg and timeline integration have not been executed end-to-end.

## Style consistency engine

Use `scripts/style_consistency.py` to preserve channel identity across hybrid scenes while allowing purposeful per-scene editorial variations. Profiles: `travel-vlog`, `daily-vlog`, `technical-explainer`. Each specifies palette, font family, caption position, safe margins, transition, motion intensity, default look, loudness target, and maximum visual styles per video. Override only deliberate channel-level preferences with a JSON object.

```bash
python content-studio/skills/content-studio-video/planning/styles/scripts/style_consistency.py --profile travel-vlog --kind scenes --input style-plan.json --output consistent-plan.json --report consistency-report.json
python content-studio/skills/content-studio-video/planning/styles/scripts/style_consistency.py --profile travel-vlog --kind timeline --input edit-timeline.json --output styled-timeline.json
```

This stage audits explicit scene-level differences, adds `presentation` metadata to scenes and `style` metadata to video clips, and retains original files. The report flags identity drift and excessive style variety for review. **The existing video renderer does not yet consume these annotations automatically**; this is a planning and metadata consistency layer, not a claim of pixel-level or audio-level enforcement. Actual typography, grading, motion, and loudness still require downstream renderer integration and human review.

## Applying an approved profile to the exported video

`scripts/style_render.py` applies the profile's built-in color look to an SDR master; optionally burns in SRT/ASS captions with the profile's font, placement, and safe margin, and performs one-pass EBU R128 loudness normalization. The input master is never overwritten. The color graph and HDR safety check come from `content-studio-video/edit/clip-edit/scripts/filters.py`; caption styling and audio normalization stay here because they come from the style profile.

```bash
python content-studio/skills/content-studio-video/planning/styles/scripts/style_render.py --input master.mp4 --output styled.mp4 --profile travel-vlog
python content-studio/skills/content-studio-video/planning/styles/scripts/style_render.py --input master.mp4 --output styled-captioned.mp4 --profile technical-explainer --captions captions.srt --master-audio
```

The profile's **color, caption placement/font and loudness** now have a concrete post-export FFmpeg rendering path. Transition and motion intensity preferences still require native timeline/motion-graphics renderer adapters, and this does not yet integrate into the default `edit join` command. This is a single-pass color look, not per-shot color matching. Captions are optional and should not be generated for vlogs unless requested. The audio target is a one-pass approximation and requires listening/measurement review. Runtime testing is deferred.

## Native timeline rendering adapter

The canonical `content-studio-video/edit/autocut/scripts/timeline.py` renderer now reads `timeline.style_profile.look` and optional `clip.style.look` to apply a built-in grade during per-clip FFmpeg rendering. Approved `clip.enhancements[]` entries with `stage: "creative_look"`, `preset`, `source_start`, and `source_end` are also consumed; unapproved looks are ignored. Explicit approved looks take precedence over the clip's default profile grade. The renderer includes style data in its cache hash.

**Scope:** Native renderer currently supports built-in EQ looks only. Imported LUTs, feathered per-section transitions, profile-based typography, transition effects, and motion graphics are not yet consumed by this native renderer. Use `looks.py render` for LUTs and feathered looks, or `style_render.py` for post-export subtitle styling and optional audio normalization. Rendering behavior and timestamp alignment are untested and require local validation before production use.

## Native creative-look adapter (additional support)

`content-studio-video/edit/autocut/scripts/native_looks.py` is now imported by the canonical timeline renderer. Approved `creative_look` enhancements can specify either `preset` or a root-relative `.cube` LUT path plus `fade` in seconds; the renderer constructs per-clip FFmpeg blend graphs with fade-in/fade-out. Original footage is unchanged. The renderer keeps existing non-look enhancements in the graph.

This integration has **not been run against real media**. The native timeline still does not apply profile-based transitions, motion graphics, or caption styling. For caption placement and loudness, use the separate `style_render.py` post-export command. Review the final video and source-time alignment before production use.

## Native title motion and transitions

The canonical `content-studio-video/edit/autocut/scripts/timeline.py` renderer now imports `style_motion.py`. The `style_profile` and optional per-clip `style` select `motion_intensity`, `font_family`, `palette`, `caption_position`, `safe_margin_percent`, and `transition`.

An explicit, approved clip-relative motion cue can be attached to a video clip:

```json
{"motion_graphics":[{"type":"title","text":"Dubai Day 3","start":1,"end":4,"review_status":"approved"}]}
```

The renderer draws a fading title overlay with the profile typography and placement. It does not invent titles or auto-generate overlays. `soft-cut` uses a brief fade-to-black at clip boundaries; `straight-cut` and `match-cut` remain hard cuts. This is **not** optical match-cut detection or a cross-dissolve between neighboring clips. The title renderer uses FFmpeg's `drawtext` filter and requires a build with drawtext/font support. Source audio is unaffected by video fades. Real-media tests and visual review are deferred.
