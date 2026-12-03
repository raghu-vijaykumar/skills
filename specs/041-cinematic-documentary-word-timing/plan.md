# Implementation Plan: Cinematic Documentary and Narration-Led Motion

**Branch**: `main` | **Date**: 2026-12-03 | **Spec**: [spec.md](spec.md)

## Design

1. Vendor the MIT cinematic-film engine and its executable project templates from upstream commit `bf435561c6203f90f971300efe952b68b5ec3417` under one nested Content Studio skill. Rename the upstream entrypoint to reference material and retain its license. Add a thin project-root wrapper and capability record; keep channel-specific choices in drafts.
2. Extend the narration generator to capture Edge TTS `WordBoundary` events in the same synthesis pass as audio. Store absolute word times on each cached phrase. Keep the v4 source-hash contract compatible so existing consumer checks accept the enriched cues. Verify word order, bounds, and cache identity.
3. Use word events for caption highlighting when present. Keep phrase-proportional highlighting only for legacy cues, labelled as fallback in documentation.
4. Revise the 00078 scene clock to derive scene cuts, mechanism state changes, chart labels, and final payoff from cue IDs and word onsets. Render bounded proofs, then the full master; repeat package hashes and exact-file inspection.
5. Create a sourced STEM documentary using the cinematic route. Prefer a story with primary documentation and rights-cleared archive imagery; choose from owned analytics and public research without promising virality.

## Validation

- `npm run check:docs` and relevant `node --test` suites.
- Narration verification with synthetic valid and invalid word cues; actual Edge TTS boundary pilot.
- Cinematic setup check, scaffold, bounded render, frame inspection, and exact-output inspection.
- Channel `videogen check`, word-to-frame trace, final master inspection, and publication dry run.

## Constitution check

The renderer remains a portable optional route; channel-specific prompts and media stay in the channel workspace. Word metadata shares the exact narration cache and does not weaken legacy verification. Rendered evidence, rights, and package authorization stay separate from source-level checks.
