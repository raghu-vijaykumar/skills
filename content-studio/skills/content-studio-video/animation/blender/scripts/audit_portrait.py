"""Inspect an isolated portrait in a reopened Blender file without rendering it.

Run in background mode with auto-execution disabled. A clean mesh cannot
approve character identity, deformation, or the rest of a production model.
"""
import hashlib
import json
from pathlib import Path
import sys


def topology(bpy, bmesh, mesh):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        verts = list(bm.verts)
        if not verts:
            raise ValueError("Empty head")
        visited = {verts[0]}
        pending = list(visited)
        while pending:
            point = pending.pop()
            for edge in point.link_edges:
                neighbor = edge.other_vert(point)
                if neighbor not in visited:
                    visited.add(neighbor)
                    pending.append(neighbor)
        checks = dict(disconnected=len(verts)-len(visited),
                      nonmanifold=sum(not e.is_manifold for e in bm.edges),
                      inconsistent_winding=sum(not e.is_contiguous for e in bm.edges),
                      collapsed_edges=sum(e.calc_length() < 1e-6 for e in bm.edges),
                      collapsed_faces=sum(f.calc_area() < 1e-10 for f in bm.faces))
        signed_volume = bm.calc_volume(signed=True)
        counts = dict(vertices=len(verts), faces=len(bm.faces),
                      quads=sum(len(f.verts)==4 for f in bm.faces),
                      objects=len(bpy.data.objects))
    finally:
        bm.free()
    return dict(checks=checks, counts=counts, signed_volume=signed_volume,
                valid=not any(checks.values()) and signed_volume > 0)


def audit(bpy, bmesh):
    obj = bpy.data.objects.get("Head.surface")
    if not obj or obj.type != 'MESH':
        raise ValueError("Require the editable Head.surface mesh")
    # Shape keys, constraints and modifiers are evaluated independently of
    # the rest mesh. Neither may conceal a broken surface in the other.
    basis = topology(bpy, bmesh, obj.data)
    bpy.context.view_layer.update()
    active = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = active.to_mesh()
    try:
        current = topology(bpy, bmesh, mesh)
    finally:
        active.to_mesh_clear()
    required = ["Lip seam", "Upper lip", "Lower lip", "Chin plane"]
    required.extend(name+"."+side for side in "LR" for name in (
        "Sclera", "Limbus", "Iris", "Pupil", "Upper lid", "Lower lid", "Brow", "Ear", "Nostril"))
    missing = [key for key in required if bpy.data.objects.get(key) is None]
    return dict(source=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
                checks=basis["checks"], counts=basis["counts"], signed_volume=basis["signed_volume"],
                frame=bpy.context.scene.frame_current, evaluated=current, missing=missing,
                structural_sample=basis["valid"] and current["valid"] and not missing,
                approval=False, scope="Head surface topology and named object presence only")


if __name__ == "__main__":
    import bpy
    import bmesh
    report = audit(bpy, bmesh)
    with Path(sys.argv[sys.argv.index("--")+1]).open("x",encoding="utf8") as output:
        json.dump(report, output, indent=2)
    if not report["structural_sample"]:
        raise ValueError("Inspect the isolated head topology report")
