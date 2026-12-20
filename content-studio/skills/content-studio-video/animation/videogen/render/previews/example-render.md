# Review and delivery examples

Run these commands from the configured project using the installed scripts.
Use seconds for a bounded range. For whole-cut feedback use the middle command.

```powershell
node content-studio/skills/content-studio-video/animation/videogen/render/scripts/preview-range.mjs <project> --from 0 --to 90
node content-studio/skills/content-studio-video/animation/videogen/render/scripts/full-review.mjs <project>
node content-studio/skills/content-studio-video/animation/videogen/render/scripts/delivery.mjs <project>
```

In a synthetic test, `full-review.mjs sample --scale 1` rendered both halves of
a one-second composition with a 440 Hz tone. The output contained 24 H.264 frames
at 320×180 and an AAC track. The SHA-256 beside the MP4 in
`.content-studio/review/` matched the file. The prior delivery file stayed unchanged.
Reserve the last command for approved delivery and review the exact output.
