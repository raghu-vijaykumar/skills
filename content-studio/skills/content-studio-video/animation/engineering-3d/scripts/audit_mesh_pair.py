"""Audit two moving mesh-part sets at every authored Blender frame.

Proximity and triangle crossing are geometry diagnostics, not a visual score.
The exact narrated render must still show legible contact and believable motion.
"""

import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def world_mesh(ob, depsgraph):
    from mathutils.bvhtree import BVHTree
    evaluated = ob.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        verts = [evaluated.matrix_world @ v.co for v in mesh.vertices]
        polygons = [list(p.vertices) for p in mesh.polygons]
    finally:
        evaluated.to_mesh_clear()
    bvh = BVHTree.FromPolygons(verts, polygons)
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    return {"vertices": verts, "bvh": bvh, "lo": lo, "hi": hi}


def boxes_close(a, b, margin):
    return all(not (a["hi"][i] + margin < b["lo"][i] or
                    b["hi"][i] + margin < a["lo"][i]) for i in range(3))


def nearest_gap(a, b, penetration_m):
    distances = []
    normal_side = 0
    for source, target in ((a,b),(b,a)):
        for vertex in source["vertices"]:
            nearest, normal, _, distance = target["bvh"].find_nearest(vertex)
            if nearest is not None:
                distances.append(distance)
                # A deeply embedded closed mesh can have no intersecting
                # triangles; normal-side candidates keep that case open.
                if (vertex-nearest).dot(normal) < -penetration_m:
                    normal_side += 1
    return (min(distances) if distances else None), normal_side


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--builder", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--dependency", type=Path, action="append", default=[],
                        help="Fingerprint an imported mesh, texture or authored helper")
    parser.add_argument("--first-prefix", required=True)
    parser.add_argument("--second-prefix", required=True)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--near-mm", type=float, default=30)
    parser.add_argument("--penetration-mm", type=float, default=2)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    if (args.near_mm <= 0 or args.penetration_mm < 0 or
            not args.first_prefix.strip() or not args.second_prefix.strip()):
        parser.error("Use positive near-mm and nonempty distinct part prefixes")
    if args.first_prefix == args.second_prefix:
        parser.error("Part prefixes must be distinct")
    import bpy
    builder, config = args.builder.resolve(), args.input.resolve()
    dependencies = list(dict.fromkeys([builder, config, *(p.resolve() for p in args.dependency)]))
    if any(not path.is_file() for path in dependencies):
        raise ValueError("Builder, input JSON and dependencies must be existing files")
    sys.path.insert(0, str(builder.parent))
    scene = runpy.run_path(str(builder))["make_scene"](
        json.loads(config.read_text(encoding="utf-8-sig")), config.parent)
    if not scene.frame_start <= args.start <= args.end <= scene.frame_end:
        raise ValueError("Audit must lie within scene frame range")
    first = [ob for ob in scene.objects if ob.type == "MESH" and
             ob.name.startswith(args.first_prefix)]
    second = [ob for ob in scene.objects if ob.type == "MESH" and
              ob.name.startswith(args.second_prefix)]
    if not first or not second:
        raise ValueError("Both prefixes must match moving mesh parts")
    rows = []
    for frame in range(args.start, args.end+1):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        aa = [(ob.name, world_mesh(ob, depsgraph)) for ob in first]
        bb = [(ob.name, world_mesh(ob, depsgraph)) for ob in second]
        candidates = [(name_a, a, name_b, b) for name_a,a in aa for name_b,b in bb
                      if boxes_close(a,b,args.near_mm/1000)]
        gaps = []
        overlaps = []
        normal_side = 0
        for name_a,a,name_b,b in candidates:
            gap, candidates_inside = nearest_gap(a,b,args.penetration_mm/1000)
            normal_side += candidates_inside
            if gap is not None:
                gaps.append((gap,name_a,name_b))
            crossing = len(a["bvh"].overlap(b["bvh"]))
            if crossing:
                overlaps.append((name_a,name_b,crossing))
        closest = min(gaps) if gaps else None
        rows.append({"frame":frame,"candidate_pairs":len(candidates),
                     "nearest_gap_m":round(closest[0],6) if closest else None,
                     "nearest_parts":list(closest[1:]) if closest else None,
                     "triangle_intersections":overlaps,
                     "normal_side_candidate_count":normal_side})
    missing = [r["frame"] for r in rows if r["nearest_gap_m"] is None or
               r["nearest_gap_m"] > args.near_mm/1000]
    colliding = [r["frame"] for r in rows if r["triangle_intersections"]]
    normal_side_frames = [r["frame"] for r in rows if r["normal_side_candidate_count"]]
    report = {"status":"REVIEW" if missing or colliding or normal_side_frames else "GEOMETRY_CHECK_ONLY",
              "blender_version":bpy.app.version_string,
              "inputs_sha256":{str(path):sha(path) for path in dependencies},
              "first_prefix":args.first_prefix,"second_prefix":args.second_prefix,
              "frame_range":[args.start,args.end],"near_mm":args.near_mm,
              "missing_contact_frames":missing,"intersection_frames":colliding,
              "normal_side_candidate_frames":normal_side_frames,
              "limitations":"Vertex-to-surface nearest gaps approximate surface clearance. Normal-side signs are candidates only for closed, consistently oriented meshes; open or reversed normals need visual review. Triangle overlaps may be tangencies or crossings. The image and motion still need human-visible review.",
              "frames":rows}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"frames":len(rows),
                      "missing_contact_frames":len(missing),
                      "intersection_frames":len(colliding),
                      "normal_side_candidate_frames":len(normal_side_frames)}))
    return 0 if not missing and not colliding and not normal_side_frames else 2


if __name__ == "__main__":
    sys.exit(main())
