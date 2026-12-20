---
name: content-studio-video-render
description: Render bounded Remotion evidence and full delivery output.
---

# content-studio-video-render

Before production edits, complete the mandatory `content-studio-workflow` precheck with the exact method, script, outputs, estimate, and review criterion. Use `scripts/preview-range.mjs` with explicit `--from` and `--to` for bounded evidence; inspect hero elements and motion. For an authored film, use `scripts/full-review.mjs <id>` or `videogen render <id> --review` to produce the complete cut and SHA-256 in the draft’s `.content-studio/review/` folder. Use the intended ending and audio settings. Follow the [first full cut](../../../../content-studio-workflow/references/planning.md#first-full-cut) workflow before detailed fixes. Use `scripts/delivery.mjs` only after approved review. The scripts forward to the same maintained videogen CLI with different fixed routes.
