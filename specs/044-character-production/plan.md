# Implementation plan • 044

**Status** Proposed for review on design/indian-fantasy-animation. No runtime, asset, installation or production authorization is included.

## Summary

Deliver an opt-in local workflow for a single illustrated biped. Prove the tool boundary with speech first, then fit a reusable character, test action and compare real playback. Connect to [043](../043-content-studio-film/spec.md) by reference. See [studio architecture](../../architecture.md), [research](research.md), [records](data-model.md), [contract](contracts/provider.md), [rubric](rubric.md) and [acceptance walkthrough](quickstart.md).

## Technical context

Windows host, Python workflow scripts, existing method catalogs and approval/checklist storage. Use separate processes for Blender and tool environments. JSON manifests refer to hashed native assets. Use the existing unittest and Node documentation checks. Fixture media stays outside Git. Target one GPU worker on the inventoried 8 GiB card. Collect actual runtime and memory before promising feasibility.

## Constitution check

| Principle | Design and implementation exit test |
|---|---|
| Canonical implementation | One independently discoverable character skill, adapters internal. Verify clean install and direct invocation. |
| Rendered evidence | Test isolated parts and full motion against the rubric, repeat in the exact composed result. |
| Portable interfaces | No fixed channel, brand, actor, model install or absolute path in shared files. Test two stories. |
| Real validation | Fail missing references and unreviewed steps. Negative fixtures must trip the intended gates. |
| Reproducible release | Pin compatible dependencies and tool builds. Preserve existing Remotion family and consumer tests. No release in this proposal. |

Design review finds no requested exception. Repeat checks after implementation.

## Project structure

- Extend content-studio/skills/content-studio-workflow/scripts/ with optional provider resolution, result checks and review integration. Keep the existing workflow.py runner and preflight.py plan authority.
- Add content-studio/skills/content-studio-video/animation/character/ for the proposed character skill. Keep domain mappings, templates, fixtures and scoring definitions with the owner. Local binaries and private models live outside the repository.
- Pilot the common provider interface with content-studio/skills/content-studio-video/animation/videogen/narration-timing/ using an opt-in bridge and parity tests. Do not change its default behavior.
- Keep story assets and run records in the locations defined by the [data model](data-model.md).

## Execution strategy

1. **Prove substitution cheaply.** Build two deterministic fixture adapters, then real speech adapters. Test precheck, failure, retry accounting, cache invalidation and independent evaluator behavior on one authorized line. An unavailable second tool leaves the substitution milestone open.
2. **Prove editable geometry.** Start with a cleared template with supported topology, control semantics, outfit and hair. Compare the unchanged base to the fitted candidate under identical cameras. Show only visible measurements as reconstruction evidence.
3. **Prove movement.** Validate body extremes, emotion overlays, garment deformation, hair motion, neutral return and combined speech. Reopen assets without scratch dependencies.
4. **Prove repeatability.** Test held-out examples and an authorized short clip. Report intervention counts, median and worst stage time, peak memory and review failures. Require two-episode isolation and compatibility with existing methods before wider rollout.

## Complexity tracking

Use a file-backed catalog and per-run manifests first. No new scheduler, persistent daemon, model download service or database. Tool isolation costs extra startup time but allows incompatible Python versions. Treat a fallback as a different candidate with explicit provenance. A provider that cannot satisfy the contract must report why.

## Exit decision

Review US1 through US3 as the minimum character workflow. US4 gates adoption by the story pipeline. No production starts from this engineering plan. A real run needs an input-specific precheck, commands, estimates, review criteria and exact human approval under repository policy.
