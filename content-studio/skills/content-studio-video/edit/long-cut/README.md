# Long cut

The long cut planner assembles ordered camera originals after review of technical cut candidates. It does not choose a story, remove spans without a human decision, or approve the final render.

**Status:** `Supported` means the method has a runnable script. **Delivery timeline:** `Specialist only` means the planner prepares a reviewed timeline proposal; the native timeline handles the final picture encode after its own approval.

## Capability matrix

| Capability | Status | Input → Output | Delivery timeline | Evidence | Limits |
| --- | --- | --- | --- | --- | --- |
| `long-cut-propose` | Supported | Ordered originals and blur, pan, tilt reports → source-linked candidate proposal | Specialist only | [Workflow and review gates](SKILL.md) | No candidate is an approved removal. |
| `long-cut-build` | Supported | Complete human decisions and approved plan → versioned delivery timeline proposal | Specialist only | [Long cut tests](tests/test_long_cut.py) | SDR picture only; final render needs separate human timeline approval. |
| `day6-compatible-review` | Supported | Mixed HLG, rotated or VFR originals and reviewed cuts → SDR picture review render | Specialist only | [Compatibility workflow](#day-6-specialist-route) | Source-specific adapter. Requires human cut decisions and exact-output review. |

## Evidence note

The skill's tests use synthetic media and source-linked decisions. A passing planner test does not replace picture and audio review of a real long cut.

## Day 6 specialist route

`scripts/day6_compat.py` is a narrow picture-review adapter for the mixed iPhone Day 6 source set. It uses timestamped proposals for VFR clips and preserves the HLG/Dolby Vision originals while the existing clip editor tone maps the reviewed picture to BT.709 SDR. It handles display rotation, 1080p/30 normalization, original camera audio, and moving blurred sides for portrait sources. The 4-second HLG, rotated, and portrait pilots passed format and audio probes; subjective color and continuity still need editor review. The current native timeline remains unsupported for these source picture cuts.

The adapter also accepts `isolate --extension '*' --max-seconds 3` for later mixed-camera days. This leaves longer `.MP4` and `.MOV` clips available for review while isolating short captures of either type. Pass `build --cache-dir <task-specific Windows TEMP path>` to keep resumable render segments outside the draft. The default free-space floor is 5 GiB on both the output and segment-cache volumes. When a reviewed storage plan accounts for the expected output and cache sizes, `build --min-free-gib <floor>` sets a lower per-job floor (minimum 1 GiB). It checks free space before each segment and again before the packet join, reserving the estimated full output size plus that floor. The source and cut review gates remain the same.

| Action | Input → output | Gate |
| --- | --- | --- |
| `isolate` | Short captures in `original/` → hashed review folder and exclusion manifest | Reviewed plan; originals remain accessible in the review folder |
| `scan` | Remaining originals and source blur reports → sealed proposal and resumable scan reports | Every technical finding is advisory; editor decides source inclusion, cuts, and stabilization |
| `build` | Complete human review → 1080p SDR long cut, exact render record, and segment log | Refuses stale evidence, incomplete decisions, changed sources, output overwrite, or inadequate free space |

The adapter is deliberately not a replacement for the native long-cut planner on compatible SDR/CFR footage. Its normalized per-source picture files are temporary review-render segments; the reviewed source-time manifest is the picture record. Packet joining uses each segment's video duration so AAC padding does not create a frame gap or an incorrect frame-rate hint at source joins. Verify exact output and retain the picture review master before any later narrated delivery.
