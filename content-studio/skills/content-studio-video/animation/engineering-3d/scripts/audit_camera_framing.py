"""Check selected Blender mesh parts against the camera framing on every shot frame."""

import argparse
import json
from math import isfinite
from pathlib import Path
import runpy
import sys

# Blender's --python route does not put the script directory on its import path.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from headless_preview import fingerprint, select_frames


EDGES = ("left", "top", "right", "bottom")


def measure(points, world, view, projection, camera, size, insets):
    """Project local-space points through the active camera into delivery pixels."""
    view_from_local = view @ world
    clip_from_local = projection @ view_from_local
    width, height = size
    left, top, right, bottom = insets
    minimum = [float("inf")] * 4
    has_points = False
    depth_invalid = False
    for point in points:
        has_points = True
        local = point.to_4d()
        depth = -(view_from_local @ local).z
        # A point beyond a clip plane cannot be used to claim full visibility.
        if not camera.clip_start <= depth <= camera.clip_end:
            depth_invalid = True
            continue
        clip = clip_from_local @ local
        x = width * (1 + clip.x / clip.w) / 2
        y = height * (1 - clip.y / clip.w) / 2
        if not isfinite(x) or not isfinite(y):
            return None, ["invalid_projection"]
        for index, gap in enumerate((x - left, y - top, width - right - x, height - bottom - y)):
            minimum[index] = min(minimum[index], gap)
    if not has_points:
        return None, ["no_evaluated_geometry"]
    if depth_invalid:
        return None, ["camera_clip_planes"]
    return dict(zip(EDGES, minimum)), [
        edge for edge, gap in zip(EDGES, minimum) if gap < -0.001
    ]


def target_frame(target, depsgraph, geometry, view, projection, camera, size, insets):
    from mathutils import Vector

    evaluated = target.evaluated_get(depsgraph)
    if evaluated.hide_render:
        return None, ["hidden_in_render"]
    if geometry == "bounds":
        # Blender returns eight (-1, -1, -1) corners when bounds are unavailable.
        corners = evaluated.bound_box
        if not corners or all(tuple(point) == (-1, -1, -1) for point in corners):
            return None, ["no_evaluated_geometry"]
        points = (Vector(corner) for corner in corners)
        return measure(points, evaluated.matrix_world, view, projection, camera, size, insets)
    mesh = evaluated.to_mesh()
    if mesh is None:
        return None, ["no_evaluated_geometry"]
    try:
        return measure((vertex.co for vertex in mesh.vertices), evaluated.matrix_world,
                       view, projection, camera, size, insets)
    finally:
        evaluated.to_mesh_clear()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--builder", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--dependency", action="append", type=Path, default=[],
                        help="Fingerprint an additional authored scene input")
    parser.add_argument("--target", action="append", required=True,
                        help="Exact Blender mesh name. Repeat for parts that should share the shot.")
    parser.add_argument("--range", required=True, nargs=2, type=int, metavar=("FIRST", "LAST"))
    parser.add_argument("--inset-px", nargs=4, type=int, default=(0, 0, 0, 0),
                        metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
    parser.add_argument("--geometry", choices=("bounds", "mesh"), default="bounds")
    parser.add_argument("--out", required=True, type=Path, help="A new JSON report")
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    if len(set(args.target)) != len(args.target):
        parser.error("Use unique target names")
    if min(args.inset_px) < 0:
        parser.error("Insets must be nonnegative")
    if args.out.exists():
        parser.error("Choose a new output path")

    import bpy

    builder, config = args.builder.resolve(), args.input.resolve()
    inputs = dict.fromkeys([builder, config, *(item.resolve() for item in args.dependency)])
    digests = {str(item): fingerprint(item) for item in inputs}
    sys.path.insert(0, str(builder.parent))
    make_scene = runpy.run_path(str(builder)).get("make_scene")
    if not callable(make_scene):
        parser.error("The builder must define make_scene(spec, spec_dir)")
    scene = make_scene(json.loads(config.read_text(encoding="utf-8-sig")), config.parent)
    bpy.context.window.scene = scene
    frames = select_frames([], args.range, scene.frame_start, scene.frame_end)
    targets = {name: scene.objects.get(name) for name in args.target}
    missing = [name for name, obj in targets.items() if obj is None or obj.type != "MESH"]
    if missing:
        parser.error(f"Targets must be existing named meshes: {', '.join(missing)}")
    render = scene.render
    if render.use_border:
        parser.error("Camera framing audit requires the uncropped full render frame")
    size = (render.resolution_x * render.resolution_percentage // 100,
            render.resolution_y * render.resolution_percentage // 100)
    left, top, right, bottom = args.inset_px
    if left + right >= size[0] or top + bottom >= size[1]:
        parser.error("Insets must leave a positive area at the effective render resolution")
    fps = render.fps / render.fps_base
    snapshots, flagged = [], []
    worst = {name: {} for name in targets}
    for frame in frames:
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        if scene.camera is None or scene.camera.data.type not in ("PERSP", "ORTHO"):
            raise ValueError(f"Frame {frame} needs a perspective or orthographic camera")
        camera = scene.camera.evaluated_get(depsgraph)
        view = camera.matrix_world.normalized().inverted()
        projection = camera.calc_matrix_camera(
            depsgraph, x=size[0], y=size[1], scale_x=render.pixel_aspect_x,
            scale_y=render.pixel_aspect_y)
        sample = {"frame": frame, "seconds": round((frame - scene.frame_start) / fps, 6),
                  "camera": scene.camera.name, "targets": {}}
        for name, target in targets.items():
            clearance, issues = target_frame(target, depsgraph, args.geometry, view,
                                             projection, camera.data, size, args.inset_px)
            if clearance is not None:
                for edge, gap in clearance.items():
                    entry = worst[name].get(edge)
                    if entry is None or gap < entry["clearance_px"]:
                        worst[name][edge] = {"frame": frame, "clearance_px": gap}
            sample["targets"][name] = {
                "clearance_px": {edge: round(gap, 3) for edge, gap in clearance.items()}
                if clearance is not None else None,
                "issues": issues,
            }
        if any(target["issues"] for target in sample["targets"].values()):
            flagged.append(frame)
        snapshots.append(sample)
    for edges in worst.values():
        for entry in edges.values():
            entry["clearance_px"] = round(entry["clearance_px"], 3)
    report = {
        "schema_version": 1,
        "status": "REVIEW" if flagged else "GEOMETRY_CHECK_ONLY",
        "blender_version": bpy.app.version_string,
        "inputs_sha256": digests,
        "frame_range": list(args.range),
        "frame_count": len(snapshots),
        "fps": fps,
        "resolution": size,
        "insets_px": dict(zip(EDGES, args.inset_px)),
        "geometry": args.geometry,
        "worst_clearance_px": worst,
        "flagged_frames": flagged,
        "limitations": ("Projects viewport-evaluated geometry through the Blender camera. "
                        "Review render-only geometry, occlusion, visibility, focus, overlays "
                        "and post-production framing in playable output."),
        "frames": snapshots,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f'{report["status"]}: {len(flagged)} of {len(snapshots)} frames flagged')
    return 2 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
