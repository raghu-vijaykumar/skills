# Feature Specification: Cinematic Documentary and Narration-Led Motion

**Branch**: `main`
**Created**: 2026-12-03
**Status**: In progress
**Input**: Incorporate Moh4696/cinematic-skill into Content Studio, save the Revise Labs autonomous channel prompt, and make visual events follow narration words, including a revision of video 00078.

## User scenarios

### 1. Create a sourced cinematic STEM documentary

An editor can choose the cinematic documentary route, build an original film in a channel draft, render it on Windows, and review a complete master with source and license records. The renderer is optional; existing Remotion routes keep working.

**Acceptance**: A small project scaffolds and renders from the bundled, pinned engine. The skill gives exact setup, source, narration, review, and delivery methods. Upstream MIT notice and commit are retained. No external installer runs during normal routing.

### 2. Bind motion to actual spoken words

Narration synthesis records the provider's word-boundary metadata with the generated audio. Captions and scene actions use those timestamps rather than an even division of phrase duration. If narration changes, the source-bound cue cache changes and a re-render is required.

**Acceptance**: Every word event has text and valid start/end times within its phrase. Cache validation rejects changed narration or malformed word ranges; legacy phrase-only caches still verify. A sampled rendered action lands at its intended spoken word.

### 3. Reuse the Revise Labs autonomous goal

The owner can reference one prompt file to start another end-to-end Revise Labs video. It records analytics limits, independent idea choice, visual review, narration-driven animation, and separate upload authorization.

**Acceptance**: The prompt is linked from the Content Studio README and contains the complete production and learning cycle without claiming viral outcomes.

## Constraints

- Keep one canonical Content Studio documentary skill. Do not install an alias or modify user-owned skill folders.
- Reuse Content Studio's current channel, style, review, music, and publication contracts. The bundled renderer has no implicit upload path.
- Do not use an archive image without a source and compatible license. Label code-drawn recreations and illustrative diagrams.
- A word cue is tied to the exact synthesized narration. Approximate timing must be identified as such and must not be presented as an aligned word boundary.
- Preserve existing approved media and unrelated work. No paid service or publication is authorized.

## Success criteria

1. Focused narration, renderer, docs, and skill checks pass; a bounded cinematic proof is visually reviewed.
2. Video 00078's chart and major mechanism events are derived from word cues, rerendered, and reviewed on the new exact master.
3. One original STEM documentary reaches a complete rendered, reviewed publication package, with analytics-based rationale and no upload.
