# Skill and provider boundary • proposed v1

Canonical skill discovery continues through SKILL.md. A participating methods.json entry keeps its existing id, script, status and review fields. Its script is a stable dispatcher. An optional provider catalog references trusted adapters owned by that skill. A project selects an installed ID and pinned version. It cannot supply a command executable. Never execute arbitrary paths or code from a project descriptor.

## Minimal descriptor example

```json
{
  "schema_version": 1,
  "id": "rhubarb.local",
  "capability": "speech.cues",
  "contract_major": 1,
  "adapter": "providers/rhubarb.py",
  "inputs": ["audio.pcm.v1", "language.v1"],
  "optional": ["transcript.v1"],
  "outputs": ["mouth.cues.v1"],
  "execution": "local",
  "status": "experimental"
}
```

Probe returns installed tool version, adapter digest, model or dictionary hashes, supported languages, resource needs, license references, availability and reasons. Advertised support is insufficient without a passing probe and fixture. Resolve the exact build during planning. Reject ambiguous IDs, unknown required fields, unsupported majors, untrusted adapters, path traversal, missing models or capability mismatches. Version 1 minor additions must be optional.

## Protocol

Use argument arrays, isolated worker environments and UTF-8 JSON files for the control plane. Large artifacts travel by verified path. A local adapter supports probe, plan and run. The separate evaluator supports evaluate. Probe is read-only. Plan emits exact underlying arguments, required inputs, outputs, estimates, review tests and caps. Run receives the approved request, writes only its attempt directory and returns a result manifest. The workflow checks paths, hashes, types and budget before invoking evaluation. No runtime installation, network access or silent downgrade.

| Stage capability | Required inputs | Portable output boundary |
|---|---|---|
| image.assess | Authorized drawing and scope | Visible landmarks, mask, palette, uncertainty |
| body.fit | Assessment, compatible base and camera | Rest mesh, topology ID, units and correspondence |
| body.bind | Rest mesh and skeleton profile | Bind pose, weights and bone semantics |
| face.build | Topology, neutral head and eye anchors | Named shape controls, ranges, mouth profile |
| clothing.fit | Bound body and garment asset | Separate geometry, bindings, corrective controls |
| hair.fit | Scalp anchors and hairstyle | Separate geometry, roots, secondary controls |
| speech.cues | PCM take and language, provider-specific transcript when required | Neutral sample intervals |
| face.animate | Neutral intervals, expression track and rig map | Editable rig curves |
| motion.test | Assembly and action brief | Editable action, frame clock and comparison views |
| package.verify | Editable scene and dependencies | Reopen proof, loss report and file inventory |

A method may use a Blender-native payload only when the receiving adapter declares compatible version, units, axes, topology and controls. Otherwise require a separately approved converter with fidelity tests or stop. No universal mesh interchange is assumed.

## Substitution fixture

```json
{
  "stage": "speech.cues",
  "contract_major": 1,
  "provider": "rhubarb.local",
  "take": "take-01",
  "language": "en",
  "transcript": "line-01",
  "sample_rate": 48000,
  "sample_count": 9600
}
```

The fragment references a run envelope containing run ID, plan hash, pinned build, verified asset table, parameters, limits and output root. Select mfa.local on the same envelope inputs for a second approved trial. The resulting intervals need not match exactly.

```json
{
  "kind": "mouth.cues.v1",
  "take": "take-01",
  "sample_rate": 48000,
  "sample_count": 9600,
  "cues": [[0,2400,"rest"],[2400,4800,"closed"],[4800,8400,"open"],[8400,9600,"rest"]]
}
```

Use half-open integer intervals covering the take with explicit rest. Convert seconds to nearest absolute sample, ties up. Reject overlaps, inverted spans, out-of-bounds indices, unknown labels and unrepresentable required controls. Base vocabulary is rest, closed, teeth, open, wide, round, pucker, lipTeeth and tongue. Map Rhubarb X/A/B/C/D/E/F/G/H to rest/closed/teeth/wide/open/round/pucker/lipTeeth/tongue respectively as a starting hypothesis. For aligned phones, map P/B/M to closed and F/V to lipTeeth, with a reviewed per-language table for remaining phones. Record model-specific silence labels and any explicit approximation. Test at normal speed before accepting mappings.

Result fields include status, typed artifacts with hashes, metrics, diagnostics, time, memory, disk, attempt index and reproducibility metadata. Distinguish unavailable, invalid input, incompatible, resource exhausted, transient failure and completed. Only a transient failure may automatically repeat identical arguments within budget. A completed result still needs evaluation.

## Contract test for any new adapter

Run healthy, missing-resource, wrong-major, malformed-output, timeout, stale-cache and rollback fixtures. Confirm required semantics survive round trip. Prove the caller and unrelated artifacts are unchanged across providers. An adapter that needs new semantics requires a new contract version or separate capability.
