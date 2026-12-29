# Local options and trade-offs

The workstation inventory showed Windows, an RTX 2070 Super with 8192 MiB VRAM, 32 GiB RAM, Blender under Blender Foundation/Blender 5.3 and FFmpeg on PATH. These are inventory findings. No provider, add-on, model, speed or output quality has been certified. Probe the actual Blender binary, embedded Python, driver, available memory and asset rights on every target machine.

| Stage | First experiment | Alternative and limit |
|---|---|---|
| Image analysis | Local silhouette mask, user-correctable landmarks and palette samples. Use a known camera or estimate with low confidence. | Test a learned detector only against labeled stylized faces. Occluded details remain unknown. |
| Base identity | Prepare an original or licensed, already rigged Blender base with named morphs. Fit proportions and silhouette from the visible camera. | [VRoid Studio](https://vroid.com/en/studio) is a Windows option for assisted base authoring. Export VRM and evaluate the [VRM Add-on for Blender](https://vrm-addon-for-blender.info/) for scripted imports. No assumption of unattended VRoid authoring. |
| Shape reference | Prefer stable topology and known expression controls. | [TripoSR](https://github.com/VAST-AI-Research/TripoSR) reports about 6 GB for one default inference. Treat output as optional static reference. No guarantee of usable topology, separated clothes, rig or unseen likeness. Run separately from Blender and verify [weights terms](https://huggingface.co/stabilityai/TripoSR/blob/main/README.md), build dependencies and actual memory. |
| Skeleton | Retain template weights, reposition joints and validate bends and foot contact. | [Rigify](https://docs.blender.org/manual/en/4.4/addons/rigging/rigify/basics.html) needs a fitted metarig and suitable geometry. Verify installed extension and exact version before use. |
| Face | [Relative shape keys](https://docs.blender.org/manual/en/5.3/animation/shape_keys/introduction.html) for blink, brow, jaw, smile and speech. Correctives for overlapping controls. | Imported VRM expressions require an explicit map and a round-trip test. |
| Wardrobe | Separate garment shells fitted to the rest mesh with weight transfer, corrective shapes and collision checks. | [Pinned cloth](https://docs.blender.org/manual/en/latest/physics/cloth/examples.html) only where secondary motion matters. Budget cache and verify determinism. |
| Hair | Stylized mesh locks with scalp anchors and short bone chains. | [Scalp-attached curves](https://docs.blender.org/manual/en/5.3/modeling/geometry_nodes/hair/utility/attach_hair_curves_to_surface.html) for other looks. Test root stability. |
| Speech A | [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync) Windows CLI emits timed mouth labels. Map to rig controls. Start with English. | Phonetic recognition for other languages needs separate evaluation. Mouth labels alone do not generate facial acting. |
| Speech B | [Montreal Forced Aligner](https://montreal-forced-aligner.readthedocs.io/en/latest/user_guide/workflows/alignment.html) produces phone intervals from a transcript, audio, dictionary and acoustic model. | [Isolated environment](https://montreal-forced-aligner.readthedocs.io/en/stable/installation.html). Probe Windows support, model availability, pronunciation coverage and licenses. Map phones into the same mouth vocabulary. |
| Review | Blender preview lighting, fixed cameras and FFmpeg playback. Preserve the editable Blender source. | VRM or GLB is optional after loss testing. Custom rigs, shaders and simulations may require baking or remain source-only. |

## Decision

Start with template fitting. A single image constrains the projected silhouette but leaves body depth, back, seams and hidden anatomy underdetermined. A prepared base trades one-time art work for predictable controls. Report that preparation separately from per-character automation. If no compatible cleared base exists, stop at the assessment and specify the missing asset. Never fabricate an installed capability.

Measure cold startup, peak device and host memory, scratch usage, elapsed time per stage, manual minutes, intervention count and score by fixture. Process one GPU-heavy stage at a time initially. Select tools only after matched local trials. A dependency failure keeps the adapter experimental.
