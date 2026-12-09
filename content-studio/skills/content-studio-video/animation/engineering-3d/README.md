# Engineering 3D capability matrix

Render approved engineering assets and authored Blender event timelines. The
gallery GIF is an actual Blender 4.5.15 render of the skill's synthetic CPU
assembly JSON. It is illustrative geometry, not a faithful device cutaway.

**Status:** `Supported` means the skill manifest provides a runnable script. `Unsupported` means the manifest declares no script and this document makes no capability claim. **Delivery timeline:** `Yes` means the single-render delivery timeline consumes an equivalent operation; `Specialist only` means use this skill with a bounded preview and carry the approved result forward; `No` means unsupported or intentionally outside the one-render route. Examples are illustrative evidence, not delivery masters.

## Capability matrix

| Capability | Status | Input → Output | Delivery timeline | Evidence | Limits |
| --- | --- | --- | --- | --- | --- |
| `blender-cutaway` | Supported | Authored scene JSON + optional approved assets → rendered MP4 | Specialist only | ![Actual Blender assembly preview](previews/illustrative-cpu.gif) [Source and rebuild](previews/example-scene.md) | Blender 4.2 or later. The JSON renderer assembles supplied parts and has no arbitrary mesh sectioning. |
| `blender-preview` | Supported | Project Python scene builder, JSON inputs, and frame selection → PNGs and a benchmark manifest | Specialist only | [Preview contract tests](tests/test_headless_preview.py) · [Commands](references/headless-preview.md) | The project owns geometry, custom motion, and scene assembly. Sample timings estimate workload. |
| `mesh-contact-audit` | Supported | Authored builder + rigged mesh, vertex group and target + frame range → per-frame contact JSON | Specialist only | [Contact audit tests](tests/test_audit_mesh_contact.py) · [Commands](references/headless-preview.md#mesh-contact-audit) | Contact candidates need inspection in the rendered motion. |
| `moving-mesh-pair-audit` | Supported | Authored Blender builder + two moving part prefixes + frame range → per-frame JSON proximity and triangle intersections | Specialist only | [Pair audit tests](tests/test_audit_mesh_pair.py) · [Commands](references/headless-preview.md#moving-mesh-pair-audit) | Geometry diagnostic only. Vertex-to-surface distance is approximate; a nonintersecting mesh does not earn a visual score. |
| `camera-framing-audit` | Supported | Authored Blender builder + exact mesh names + full shot range and optional pixel insets → worst clearances and flagged frames | Specialist only | [Blender framing tests](tests/test_audit_camera_framing.py) · [Commands](references/headless-preview.md#camera-framing-audit) | Perspective and orthographic full-frame output. Inspect render visibility, occlusion and composed text separately. |

## Evidence note

The six-second GIF uses the checked-in synthetic cuboid assembly at 640×360,
12 fps, then scales to 480 pixels wide at 8 fps for the catalogue. It shows
authored component separation, material state, and camera motion from the
actual renderer. No private assets or production master are included. The
source and exact rebuild route are in [the evidence note](previews/example-scene.md).
