# Headless Blender previews

Use a working Blender executable and a new output folder. The assembly renderer supports Blender 4.2 or later. Pick initial, moving, and settled frames at the eventual delivery resolution. Use several warm frames to estimate cost. Record fragile GPU settings and benchmark the most complex scene before projecting a full render.

The project Python builder exposes `make_scene(spec, spec_dir)` and returns a `bpy.types.Scene` with a camera, frame range, and media settings. Generate or import geometry and author the animation in that function. Resolve paths relative to `spec_dir`. Use only trusted scene code and its authored dependencies.

```powershell
# Run from the engineering-3d skill directory. Use an absolute executable if needed.
blender --background --factory-startup --python-exit-code 1 --python scripts/headless_preview.py -- --builder scripts/engineering_blender.py --input examples/illustrative-cpu-assembly.json --out review/assembly-frames --frame 1 --frame 36 --frame 72 --size 1280 720
```

- Point `--builder` at a project file for scripted joints, pivots, motion paths, labels, and cameras. Use `--required-object` for each part ID that must exist and `--dependency` to fingerprint imported meshes, textures, or helper files.
- Repeat `--frame` for representative states. Use `--range 20 49` for a short continuous segment when reviewing the action at the scene’s frame rate with FFmpeg. The range includes both endpoints.
- Inspect `preview.json` for Blender version, engine, frame rate, dimensions, input and rendered file hashes, first-frame time, later-frame median, and sample sizes. Budget working storage for one shot or batch at a time when a whole film’s decoded image sequence would take too much space.
- Review the generated pictures for contact, clearance, readability, and accurate motion. Compare equivalent states using [video critique](../../../review/critique/SKILL.md), then check the narrated master.

## Mesh contact audit

For a rigged mesh part that should touch a separate mesh, use the same `make_scene(spec, spec_dir)` builder and inspect **every frame** of the expected contact range. The actor mesh needs a named vertex group for the relevant part. The target must be a mesh. Add `--dependency` for every imported GLB, texture and helper Python file so the report fingerprints the proof inputs.

```powershell
blender --background --factory-startup --python-exit-code 1 --python scripts/audit_mesh_contact.py -- --builder <project-builder.py> --input <scene.json> --dependency <part.glb> --actor <rigged-mesh> --vertex-group <hand-or-foot-group> --target <target-mesh> --start 133 --end 194 --contact-required --out <new-contact-audit.json>
```

The JSON reports each frame's nearest vertex gap, normal-side penetration *candidates*, mesh triangle overlaps and whether the target is a closed surface. A triangle overlap can be a crossing or intentional tangent contact, even when the target is open. A normal-side distance alone is not proof of penetration on an open or inconsistently oriented mesh. A `--contact-required` range is open if any frame loses contact beyond `--contact-gap-mm` (default 5 mm), has a suspected overlap beyond `--penetration-mm` (default 2 mm), or the target is not closed. Exit code `2` means the audit remains open. Use `--minimum-weight` to restrict the vertex group when needed. This is a geometry diagnostic, not a realism score: check the native-speed render for finger anatomy, pressure, believable deformation and environmental response, then repeat on the exact delivered master.

When the target itself moves, verify the intended palm/finger patch against the target's working face through the stroke, not just the nearest vertex from a broad hand group. Keep the shoulder, elbow, wrist, hand and prop paths together in the frame trace. A rig can have a sub-5 mm nearest-vertex gap in every frame yet show a hovering palm or edge-skimming fingers; that remains a failed visual action proof.
