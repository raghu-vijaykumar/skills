---
name: content-studio-video-edit
description: Route optional edited-video operations, including AutoCut, clip editing, transitions, color, restoration, upscale, and motion graphics.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-edit

The reusable [rising text behind subject preset](motion-graphics/references/text-behind-subject.md) is a native timeline graphic for one or several reviewed shots. Route a request for the linked travel-title edit directly there after precheck.

For explicitly requested captions, route to the canonical [captions skill](captions/SKILL.md). It prepares a reviewed ASS sidecar and pending timeline operation; ordinary vlogs have no caption step.

The default story edit is performed by the user. The [vlog form](../../../prompts/full-vlog.md) offers two explicit AutoCut picture modes: [Long Cut](long-cut/SKILL.md) preserves source order and all usable footage after reviewed blur, pan, and tilt removals; [Story rough cut](autocut/SKILL.md) selects a shorter edit and is experimental. They use separate backends and remain independently callable. Use [fast pan cuts](fastpan-cuts/SKILL.md) to find and review rapid camera sweeps for removal, [tilt cuts](tilt-cuts/SKILL.md) for confirmed slanted-camera intervals, [clip edit](clip-edit/SKILL.md) for requested manual trims, [retime](retime/SKILL.md) for finite speed, freeze, reverse, and loop proposals, [object blur](object-blur/SKILL.md) for named-object concealment in a finished edit, and [transitions](transitions/SKILL.md), [reframe](reframe/SKILL.md), [color](color/SKILL.md), [restoration](restoration/SKILL.md), [upscale](upscale/SKILL.md), [reflection](reflection/SKILL.md), and [motion graphics](motion-graphics/SKILL.md) for diagnosis and bounded review candidates after the mandatory precheck. Permanent decisions enter the [delivery timeline](../timeline/SKILL.md) before separate human approval and one final render. Check its method registry before promising an effect; an unsupported adapter blocks final export. Each leaf skill is directly callable after its own approved precheck.

Use [clipping](clipping/SKILL.md) when one hero-led moment from a finished long-form video needs an editorial range, portrait framing, and source-audio handoff. Its source discovery and bounded crop proposals can inform precheck; emitting delivery changes requires the approved plan.
