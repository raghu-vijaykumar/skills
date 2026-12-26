# AGENTS.md

## Repository

Editable source for the `content-studio` video lifecycle bundle. The npm
package name remains `@raghu-vijaykumar/videogen`.

## Branch policy

Make changes on `main` by default. Create or use another branch only when the
user explicitly requests it. Consolidate previously branched work into `main`
before treating it as complete.

## Temporary work

Create disposable scripts, experiments, candidate downloads, render
intermediates, logs, contact sheets, and caches in a unique directory under
Windows `$env:TEMP\content-studio\<task-id>\<run-id>`. Pass that absolute path
as the tool's output or temporary directory instead of relying on the current
working directory. Do not create ad hoc `.tmp-*`, `.revise-*`, or hidden scratch
folders in a Git worktree, the Content Studio skill repository, or a channel or
content root. Untracked scratch still dirties the workspace.

Keep source media, licensed assets selected for use, editable project files,
review evidence, and final renders in their established draft or asset-library
locations. Promote only the files worth retaining from Windows temp, with
their provenance and hashes. Before deleting a task's temporary directory,
verify that no active process, draft, or review record still references it;
never clear the whole Windows temp directory or disturb existing scratch whose
dependencies have not been checked. Document any tool whose cache location
cannot be redirected and clean that cache when it is safe.

Apply this to every skill, including future skills and ad hoc validation.
Use the synchronous task runner described in README.md or an equivalent
scoped temporary directory. Wait for all consumers, then clean the owned
run in a finally block on success and failure. For detached or resumable
work, give the final worker cleanup responsibility. Report any retained
path, its owner and the condition for removing it. Never sweep other runs.

## Before changing code

1. Read the owning `SKILL.md`, its `references/`, and `methods.json` when present. Nested skills under `content-studio-video/` are individually callable.
2. Read `README.md` for the end-to-end draft lifecycle and current draft layout.
3. Inspect existing tests before adding parallel systems.

## Skill entrypoints

Expose only canonical, independently callable skills. Put each workflow in its
owning nested skill and update callers to that name; do not add compatibility or
alias `SKILL.md` entrypoints for old names. When retiring an entrypoint, have
the installer unlink only managed links to it. Preserve colocated working
scripts and references, and leave user-owned skill folders untouched.

## Mandatory precheck before Content Studio editing

For the [LinkedIn presence agent](content-studio/skills/content-studio-social/linkedin/SKILL.md)
only, a new private LinkedIn draft may combine plan, copy and package review
at the final human decision. Preserve the precheck, automated validation and
checklist. Never substitute an automated check for a user decision. Standalone
video production and publication permissions remain separate.

For all other work, before any production edit, including a direct specialist skill call, use the
precheck in `content-studio-workflow`. Inspect the channel, draft, source media,
system capacity, and bounded benchmarks; show the user a detailed, editable
plan with recommended routes, selected method IDs, exact script commands and
arguments, time estimates, outputs, fallbacks, and review criteria.
Incorporate requested changes and obtain explicit human approval of the current
plan revision before editing. This gate is mandatory and cannot be skipped.
Follow the checklist generated from the approved plan, record evidence for each
step, and complete it before package approval. A changed plan requires another
human review. Read-only diagnosis and short comparison previews may inform the
plan; publishing still needs its separate explicit authorization.

## Draft layout

```text
drafts/<id>/
  original/                         # if already nested, otherwise use the draft root
  .content-studio/
    _timeline.csv
    processed-clips/
    autocut-input/
    analysis/
    rough-cut/                       # AutoCut only when explicitly requested
    audio/
    understanding/
    upscale/
    motion-graphics/
    preflight/
    timeline/                        # versioned edit, approval, and render records
    tmp/                             # legacy runtime cache; no new agent scratch
  <id>-manual-edit.mp4                # or the user's supplied render path
  <id>-final.mp4
  <id>-audio-only.mp3
  title.txt
  description.txt
  creative.json
  lifecycle-checklist.json
  draft.json
```

For a raw video folder, number and diagnose originals in their existing folder.
Use that folder directly for Kdenlive import without creating a second media
folder, copies or links. Preserve existing project paths and stop for the user's
manual edit. Permanent source changes remain proposed timeline decisions;
source-prep does not export enhanced full-length clips. AutoCut is experimental
and explicit-request-only. After the user supplies a rendered edit, plan voice,
upscale, and overlays on one delivery timeline before final rendering. Vlog drafts do not
generate transcripts or captions by default. Metadata must be derived from
sampled frames and audio context, never placeholders.

## Timeline-first final rendering

The target for new edited-video features is an editable, versioned timeline as
the source of truth. Record approved cuts and every timed enhancement, audio
operation, graphic, and transition there before final rendering. Resolve times
against the final picture edit, including shifts caused by cuts and transition
overlaps. The final renderer must consume and validate every approved operation
and encode each delivered video frame and audio sample only once. Bounded
comparison previews and temporary caches are allowed; do not require a full
intermediate video or audio master for each enhancement. Reject an unsupported
timeline operation before rendering rather than silently ignoring it or
substituting a separate full-master pass.

This is a development requirement, not a claim about the current runtime.
The existing specialist renderers and native timeline renderer do not yet
provide a unified final render. Keep that limitation explicit in plans and
user-facing descriptions until end-to-end tests demonstrate the new path.

## Commands

```powershell
npm run check:docs
python -m unittest discover -s content-studio/skills/content-studio-video/edit/clip-edit/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/edit/autocut/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/edit/reflection/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/edit/transitions/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/source/preprocess/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/edit/reflection/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/audio/music/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/audio/mastering/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/audio/narration/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/memory/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-workflow/tests -p "test_*.py"
python -m unittest discover -s content-studio/skills/content-studio-video/review/understand/tests -p "test_*.py"
node --test content-studio/tests/*.test.mjs content-studio/skills/content-studio-video/animation/videogen/tests/*.test.mjs
```

## Enhancement rules

- Every video or audio enhancement follows a closed loop: identify a specific
  issue in the source, record its baseline evidence and acceptance criterion,
  compare bounded candidate fixes (including leaving the source alone), and
  verify the exact delivered output against that criterion and side-effect gates.
- Diagnosis before correction. Never enhance because a feature is enabled.
  If the source has no measurable issue, record `SKIP` and preserve it.
- Record the selected candidate, rejected alternatives, source hash, parameters,
  before/after measurements, and links to playable or viewable evidence.
- A preview decision is provisional. Recheck representative affected ranges in
  the final render; a small change or a successful encode alone is not proof the
  issue improved. If verification fails, try a bounded alternative or mark the
  result `REVIEW`/`SKIP` instead of claiming success.
- Human review is required for subjective changes (including creative grading)
  and defects that objective metrics cannot establish. Label explicit overrides
  as unverified until their final output is reviewed.
- Selective upscaling is diagnosis-first: analyze the clip, render a short
  Lanczos/AI preview, gate on detail/noise/flicker, and refuse HDR/DV without an
  explicit tone-map decision.
- Record every issue independently as `SKIP`, `FIX`, `REVIEW`, or `UNSUPPORTED`.
- Color corrections are temporal, quality-gated, and non-destructive.
- Strong reflections are review/unsupported until a licensed backend is
  benchmarked. Do not treat inpainting as faithful reconstruction. The bundled
  DSRNet pass attenuates a predicted reflection layer; it never reconstructs
  occluded content and always returns a review result.
- Preserve originals, audio, and project edits.
- Cache analyses by source hash and analysis version; make renders idempotent.
- Update tests and documentation with each enhancement phase.

## Commits

Use the existing conventional style:

```text
feat: ...
fix: ...
docs: ...
change: ...
```

Commit at coherent intervals. Do not include generated media, secrets, or
machine-specific config.
