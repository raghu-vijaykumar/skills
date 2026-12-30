"""Inspect a neutral Humanoid study without crediting identity or motion."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_portrait import topology


def inspect_body(bpy, bmesh, anchors):
    # Derive required coverage from the design contract, never from found meshes.
    required = {"Body.torso": "pelvis lumbar chest thorax neck skull".split()}
    parents = {}
    for side in [".L", ".R"]:
        for part, keys, parent in [
                ("arm", "shoulder elbow wrist palm", "torso"),
                ("leg", "hip knee ankle", "torso"), ("foot", "ball", "leg")]:
            name = "Body."+part+side
            required[name] = [key+side for key in keys.split()]
            parents[name] = "Body."+parent+("" if parent == "torso" else side)
        for finger in ["thumb", "index", "middle", "ring", "little"]:
            key = finger+side
            joints = "CMC MCP IP tip" if finger == "thumb" else "MCP PIP DIP tip"
            required["Digit."+key] = [key+"."+joint for joint in joints.split()]
            parents["Digit."+key] = "Body.arm"+side
        for i in range(1, 6):
            name = "Toe."+str(i)+side
            required[name] = [name+".base", name+".tip"]
            parents[name] = "Body.foot"+side

    rows, trees = {}, {}
    bpy.context.view_layer.update()
    for name, keys in required.items():
        obj = bpy.context.scene.objects.get(name)
        if not obj or obj.type != "MESH" or obj.hide_render or not obj.data.polygons:
            rows[name] = dict(valid=False, issue="missing or hidden geometry")
            continue
        # Modified or posed surfaces need a distinct evaluated-mesh audit.
        if obj.modifiers or obj.data.shape_keys or obj.matrix_world.determinant() <= 0:
            rows[name] = dict(valid=False, issue="unsupported surface or transform")
            continue
        mesh = obj.data
        record = rows[name] = topology(bpy, bmesh, mesh)
        vertices = [obj.matrix_world @ v.co for v in mesh.vertices]
        trees[name] = BVHTree.FromPolygons(vertices, [p.vertices[:] for p in mesh.polygons])
        record["chain"] = list(obj.get("anatomy", [])) == keys
        # Reject detached or collapsed anchors. This bounds placement only.
        bounds = [(min(axis)-.001, max(axis)+.001) for axis in zip(*vertices)]
        record["landmarks"] = {
            key: key in anchors and len(anchors[key]) == 3 and all(
                lo <= value <= hi for value,(lo,hi) in zip(anchors[key], bounds))
            for key in keys}
        if record["chain"] and all(record["landmarks"].values()):
            record["lengths"] = [(Vector(anchors[b])-Vector(anchors[a])).length
                                 for a,b in zip(keys, keys[1:])]
            record["valid"] &= all(length > .01 for length in record["lengths"])
        else:
            record["valid"] = False
    # Separate sockets should meet before welding. Overlap alone gives
    # no credit for seam appearance, weighting or joint articulation.
    for child, parent in parents.items():
        contact = child in trees and parent in trees and bool(trees[child].overlap(trees[parent]))
        rows[child]["socket"] = dict(parent=parent, intersects=contact)
        rows[child]["valid"] &= contact
    extras = [obj.name for obj in bpy.context.scene.objects if
              obj.name.startswith(("Body.", "Digit.", "Toe.")) and obj.name not in required]
    return dict(parts=rows, unexpected=extras, structural_sample=not extras and
                all(row["valid"] for row in rows.values()))


if __name__ == "__main__":
    import bpy
    import bmesh
    import hashlib
    import json

    path = Path(bpy.data.filepath)
    report = inspect_body(bpy, bmesh, json.loads(bpy.context.scene["anchor_map"]))
    report["model"] = hashlib.sha256(path.read_bytes()).hexdigest()
    report["evaluator"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in [Path(__file__), Path(__file__).with_name("audit_portrait.py")]}
    with Path(sys.argv[sys.argv.index("--")+1]).open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
    if not report["structural_sample"]:
        raise ValueError("Neutral body inspection incomplete or failed")
