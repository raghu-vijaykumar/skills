---
name: content-studio-video-cinematic-documentary
description: Build a sourced, narration-timed STEM documentary with a continuous camera world using the pinned cinematic-film renderer.
---

# Cinematic documentary

Use this route when an evidence-led or chronological STEM story benefits from a continuous camera through original diagrams, archival material, and spatial visual metaphors. This is the canonical Content Studio entrypoint. It vendors the MIT-licensed [cinematic-skill](https://github.com/Moh4696/cinematic-skill) at commit `bf435561c6203f90f971300efe952b68b5ec3417`; keep [LICENSE](LICENSE), [source notes](references/source.md), and upstream documentation with the code.

Read the [film](references/film.md), [story](references/story.md), [archive](references/archive.md), [voice](references/voice.md), [sound](references/sound.md), and [performance](references/performance.md) guides before choosing methods. Check setup with `python upstream/check_setup.py`; `skia-python`, NumPy, Pillow and FFmpeg are required. Scaffold with `python upstream/new_project.py <draft-documentary-dir> --title "..."`. The project lives in the channel draft, not this bundle.

Research every claim and record source links in `script.json`. For sourced images, maintain `photos.json` with source, license, credit, and crop, then use the preparation scripts. Code-generated diagrams need no downloaded source image. Avoid unlicensed clips or copying a competing film's edit.

Generate final narration and measured word boundaries with `python scripts/narrate.py --project <draft-documentary-dir> --voice <voice> --rate +0%`. This writes sample-counted `audio/narration.wav`, an MP3 listening copy, and `audio/timing.json` from the same synthesis responses. In `scene.py`, use `doc.L(line)`, `doc.E(line)`, and `doc.W(line, word)` for line and measured word timing. The vendored engine retains approximate letter-share `doc.W` only for legacy projects whose timing file has no word array. New Content Studio documentaries must use measured words. A narration edit requires new audio and timing, then scene review and rerender.

Render a bounded proof with `python upstream/render.py --project <dir> --probe <seconds> --size 1280x720` or `--t0 <seconds> --t1 <seconds> --size 1280x720 --out <path> --audio <dir>/audio/narration.wav`. Inspect actual frames and audible timing. Render the full film with `--size 1920x1080 --out <dir>/out/final.mp4 --audio <dir>/audio/narration.wav`, then review the exact video and package publishing metadata through Content Studio. Use the approved workflow plan and checklist where applicable; an explicit user instruction to proceed autonomously governs interim creative decisions. Upload remains a separate authorization.

Every meaningful chart value, label, diagram state, and reveal starts at the corresponding spoken word or teaching beat. Camera motion can anticipate a beat when that helps orientation, but the claimed result must not appear before its narration. If the voice changes, regenerate timings, rerender, and verify synchronization and final audio. Document actual rendered evidence, quality judgments, and unresolved limits.
