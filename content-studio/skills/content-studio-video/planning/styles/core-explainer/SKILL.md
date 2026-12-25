---
name: content-studio-video-style-core-explainer
description: Use the Core Explainer treatment for supported video, carousel, or post explanations.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies. For synchronous commands use [the task runner](../../../../content-studio-video/shared/task_temp.py) with `python <runner> <task> -- <command> ...` and `{temp}` in scratch arguments.

# content-studio-video-style-core-explainer

Run the mandatory `content-studio-workflow` precheck before production edits. Select the exact supported style, renderer and method scripts in the approved plan. Use the current built-in style registry and shared videogen design tokens. Choose a teaching representation for each beat, keep source evidence attached, and review the rendered scene and final export. Read [Core Explainer guidance](references/core-explainer.md).

For video, pace the visuals around the mechanism and hold meaningful states long enough to inspect. Use real-world asset references and score the rendered heroes and their motion. Change the look with the [shared rig and art preset workflow](../../../animation/videogen/scene-authoring/references/word-choreography.md). Route dense word-driven video with rapid visual changes to `content-studio-video-style-rapid-take`.
