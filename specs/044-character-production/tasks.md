# Implementation tasks • 044

All tasks are pending. Paths are relative to the repository. P marks work that can run in parallel once its inputs exist. Run the tests for each phase before proceeding.

## Phase 1 • Setup

- [ ] T001 Record current discovery, direct invocation and legacy method results as regression fixtures in `content-studio/skills/content-studio-workflow/tests/test_legacy_methods.py`.
- [ ] T002 [P] Define asset permission, fixture separation, local inventory and test-data rules in `content-studio/skills/content-studio-video/animation/character/references/fixtures.md`.
- [ ] T003 [P] Define versioned provider, request, result, evaluation and artifact schemas in `content-studio/skills/content-studio-workflow/contracts/provider-v1.schema.json`.

## Phase 2 • Shared prerequisites for all stories

- [ ] T004 Write failing tests for incompatible majors, missing dependencies, duplicate IDs, invalid paths, hash mismatch, timeout and rollback in `content-studio/skills/content-studio-workflow/tests/test_providers.py`.
- [ ] T005 Resolve opt-in catalog entries and probe pinned local tools without changing legacy methods in `content-studio/skills/content-studio-workflow/scripts/providers.py`.
- [ ] T006 Validate selected builds, allowed alternatives, limits, review scope and changed-plan decisions in `content-studio/skills/content-studio-workflow/scripts/preflight.py`.
- [ ] T007 Extend existing execution with typed manifests, atomic resume, hidden local workers, bounded resources and separate evaluation status in `content-studio/skills/content-studio-workflow/scripts/workflow.py`.
- [ ] T008 Implement hard gates, score evidence checks and REVIEW on unresolved subjective decisions in `content-studio/skills/content-studio-workflow/scripts/evaluation.py`.
- [ ] T009 Demonstrate two deterministic fixture providers, corruption recovery and zero unapproved launches in `content-studio/skills/content-studio-workflow/tests/test_providers.py`.

## Phase 3 • US2 • Replaceable speech providers (P1)

- [ ] T010 [US2] Test normalized cue bounds, silence, vocabulary, unsupported language and provider rollback in `content-studio/skills/content-studio-video/animation/character/tests/test_cues.py`.
- [ ] T011 [US2] Define the common cue mapper and portable clock, including exact rounding in `content-studio/skills/content-studio-video/animation/character/scripts/cues.py`.
- [ ] T012 [P] [US2] Probe and normalize Rhubarb output with pinned binary and source labels in `content-studio/skills/content-studio-video/animation/character/providers/rhubarb.py`.
- [ ] T013 [P] [US2] Probe MFA environment, transcript, model and dictionary and map aligned phones in `content-studio/skills/content-studio-video/animation/character/providers/mfa.py`.
- [ ] T014 [US2] Register candidate IDs, requirements and review tests with experimental status in `content-studio/skills/content-studio-video/animation/character/providers/catalog.json`.
- [ ] T015 [US2] Run the real paired take and compare closure anchors, unsupported phones and timing drift in `content-studio/skills/content-studio-video/animation/character/tests/test_speech_integration.py`.

## Phase 4 • US1 • Editable character (P1)

- [ ] T016 [US1] Write fail-first tests for partial inputs, unsuitable bases, missing controls and unavailable back views in `content-studio/skills/content-studio-video/animation/character/tests/test_character.py`.
- [ ] T017 [US1] Define direct and routed usage, mandatory precheck and review sequence in `content-studio/skills/content-studio-video/animation/character/SKILL.md`.
- [ ] T018 [US1] Add stable method IDs and truthful availability in `content-studio/skills/content-studio-video/animation/character/methods.json`.
- [ ] T019 [US1] Implement the common dispatch entry and reject undeclared overrides in `content-studio/skills/content-studio-video/animation/character/scripts/dispatch.py`.
- [ ] T020 [US1] Route character requests through the existing animation owner in `content-studio/skills/content-studio-video/animation/SKILL.md`.
- [ ] T021 [US1] Assess image rights, visibility, pose, palette and inferred regions in `content-studio/skills/content-studio-video/animation/character/providers/assessment.py`.
- [ ] T022 [US1] Select a compatible cleared base, fit camera and morphs and emit matched views in `content-studio/skills/content-studio-video/animation/character/providers/fit.py`.
- [ ] T023 [US1] Bind skeleton and weights and test reach, bend and foot contact in `content-studio/skills/content-studio-video/animation/character/providers/body.py`.
- [ ] T024 [P] [US1] Implement and stress-test independent eye, brow, jaw, expression and neutral controls in `content-studio/skills/content-studio-video/animation/character/providers/face.py`.
- [ ] T025 [P] [US1] Fit separate garment shells and check deforming poses in `content-studio/skills/content-studio-video/animation/character/providers/clothing.py`.
- [ ] T026 [P] [US1] Attach hair controls and measure scalp drift and settling in `content-studio/skills/content-studio-video/animation/character/providers/hair.py`.
- [ ] T027 [US1] Layer speech and expressions and test unmapped controls with both providers in `content-studio/skills/content-studio-video/animation/character/providers/performance.py`.
- [ ] T028 [US1] Reopen an editable package in a fresh process and verify dependencies and optional export loss in `content-studio/skills/content-studio-video/animation/character/providers/package.py`.
- [ ] T029 [US1] Run the full-body and cropped trials and verify the actual paired speech playback and unchanged asset hashes in `content-studio/skills/content-studio-video/animation/character/tests/test_character_integration.py`.

## Phase 5 • US3 • Evaluation and bounded repair (P1)

- [ ] T030 [US3] Inject bad sleeves, wrist regression, missing labels, evaluator disagreement and stale approvals in `content-studio/skills/content-studio-video/animation/character/tests/test_rubric.py`.
- [ ] T031 [US3] Encode all twelve gates, evidence requirements and failure responses in `content-studio/skills/content-studio-video/animation/character/references/rubric.json`.
- [ ] T032 [US3] Implement measurements and matched evidence sampling independently of producing adapters in `content-studio/skills/content-studio-video/animation/character/scripts/evaluate.py`.
- [ ] T033 [US3] Enforce retry accounting, candidate comparisons, rollback and stop conditions in `content-studio/skills/content-studio-workflow/scripts/repair.py`.
- [ ] T034 [US3] Run held-out comparisons and emit reviewable preset recommendations with no automatic defaults in `content-studio/skills/content-studio-workflow/scripts/improvement.py`.
- [ ] T035 [US3] Verify no regression, hidden retries, private data reuse or autonomous promotion in `content-studio/skills/content-studio-workflow/tests/test_repair.py`.

## Phase 6 • US4 • Reference and story reuse (P2)

- [ ] T036 [US4] Create failing episode isolation, same-name collision and stale pin tests in `content-studio/skills/content-studio-video/animation/character/tests/test_story.py`.
- [ ] T037 [US4] Write immutable story revisions and explicit episode pins with selective invalidation in `content-studio/skills/content-studio-video/animation/character/scripts/story.py`.
- [ ] T038 [US4] Implement the approved reference comparison, annotated beats, muted and voiced playback in `content-studio/skills/content-studio-video/animation/character/scripts/compare_motion.py`.
- [ ] T039 [US4] Verify two episodes, a fresh story and an exact composed proof with traceable review records in `content-studio/skills/content-studio-video/animation/character/tests/test_story_integration.py`.

## Phase 7 • Compatibility and rollout

- [ ] T040 Pilot optional provider routing without changing defaults in `content-studio/skills/content-studio-video/animation/videogen/narration-timing/scripts/provider_bridge.py`.
- [ ] T041 Compare legacy and opted-in timing outputs and verify rollback in `content-studio/skills/content-studio-video/animation/videogen/narration-timing/tests/test_provider_bridge.py`.
- [ ] T042 Verify discovery in a clean consumer install, documentation, old workflow compatibility and all negative fixtures in `content-studio/tests/character-discovery.test.mjs`.
- [ ] T043 Record measured limitations, actual adapters and status of each rollout gate in `architecture.md`.

## Dependencies and acceptance

T001–T009 precede provider work. US2 can validate speech intervals independently of geometry. US1 can exercise the fit with fixture cues, then T027–T029 require US2 for real performance. T024–T026 can proceed together after T023. US3 fault injection can start with fixture reports after T009. Complete US1–US3 together before the US4 production proof. T040–T043 gate wider adoption.

FR01–04 map to T016–T029, FR05 to T001–T015 and T040–T042, FR06 and FR09 to T030–T035, FR07–08 to T036–T039 and the shared gates. Use the [acceptance walkthrough](quickstart.md) and [rubric](rubric.md). A skipped real integration test leaves its milestone open.
