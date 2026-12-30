"""Internal Blender FK binding for the neutral Humanoid template.

No character loader, file output or production entry point. The public
probe creates an empty-scene fixture only. Production requires S02A replay.
"""
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import bpy
import bmesh
if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_humanoid import inspect_body
from humanoid import Humanoid


def _layout(points):
    # The controlling bone starts at its named pivot. A chain is weighted
    # along its dominant axis to avoid leakage into neighboring digits.
    segments, zones = {}, {}

    def chain(part, names, parent, axis, widths):
        names = names.split()
        for start, end in zip(names, names[1:]):
            segments[start] = (parent, points[start], points[end])
            parent = start
        zones[part] = (names[:-1], axis, widths)

    chain("Body.torso", "pelvis lumbar chest thorax neck skull", None, 2, [.72, .73, .65, .38])
    for s in (".L", ".R"):
        shoulder, elbow, wrist, palm = [k+s for k in ("shoulder","elbow","wrist","palm")]
        chain("Body.arm"+s, " ".join([shoulder, elbow, wrist, palm]), "thorax", 2, [.55, .34])
        chain("Body.leg"+s, f"hip{s} knee{s} ankle{s}", "pelvis", 2, [.69])
        chain("Body.foot"+s, f"ankle{s} ball{s}", "knee"+s, 1, [])
        for i in range(1,6):
            toe = "Toe."+str(i)+s
            chain(toe, toe+".base "+toe+".tip", "ankle"+s, 1, [])
        for label in ("index", "middle", "ring", "little", "thumb"):
            name = label+s
            joints = "CMC MCP IP tip" if label == "thumb" else "MCP PIP DIP tip"
            chain("Digit."+name, " ".join(name+"."+key for key in joints.split()),
                  wrist, 2, [.105, .093])
    return segments, zones


def _weights(position, centers, widths):
    # Complementary smoothstep weights sum to one across each bend.
    for index, (center, radius) in enumerate(zip(centers, widths, strict=True)):
        if position < center-radius:
            return [(index, 1.)]
        if position < center+radius:
            t = (position-center+radius)/(2*radius)
            f = t*t*(3-2*t)
            return [(index, 1-f), (index+1, f)]
    return [(len(widths), 1.)]


def _flex(name):
    # Local +X rotation bends the longitudinal Y axis towards local Z.
    if name.startswith(("index.", "middle.", "ring.", "little.", "thumb.")):
        side = 1 if ".L." in name else -1
        if name.startswith("thumb."):
            return Vector((side*.846, .533, 0))
        return Vector((side*.533, -.846, 0))
    if name.startswith(("ankle.", "Toe.")):
        return Vector((0,0,-1))
    return Vector((0,1 if name.startswith("knee.") else -1,0))


def _bind(body):
    check = inspect_body(bpy, bmesh, body.anchors)
    if not check["structural_sample"]:
        raise ValueError("Neutral geometry incomplete")
    bones, zones = _layout(body.anchors)
    data = bpy.data.armatures.new("Humanoid.FK")
    arm = bpy.data.objects.new("Controls.FK", data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.show_in_front = True
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        for name, (parent, head, tail) in bones.items():
            bone = data.edit_bones.new(name)
            bone.head, bone.tail = head, tail
            bone.align_roll(_flex(name))
            if parent:
                bone.parent = data.edit_bones[parent]
                bone.use_connect = (bone.parent.tail-Vector(head)).length < 1e-5
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    for part, (names, axis, widths) in zones.items():
        obj = body.parts[part]
        groups = [obj.vertex_groups.new(name=name) for name in names]
        direction = 1 if part == "Body.torso" else -1
        centers = [direction*body.anchors[name][axis] for name in names[1:]]
        for vertex in obj.data.vertices:
            for idx, value in _weights(direction*vertex.co[axis], centers, widths):
                groups[idx].add([vertex.index], value, "REPLACE")
        mod = obj.modifiers.new("Deform.FK", "ARMATURE")
        mod.object = arm
        mod.use_deform_preserve_volume = True
    bpy.context.view_layer.update()
    return arm, zones


def fixture():
    if bpy.data.filepath or bpy.data.objects or bpy.context.scene.objects:
        raise ValueError("Requires an empty unsaved test scene")
    body = Humanoid(bpy.data.materials.new("Fixture")).build()
    arm, zones = _bind(body)
    return body, arm, zones


def probe():
    """Perturb controls one at a time. Never promote the result as a score."""
    body, arm, zones = fixture()
    return _measure(body, arm, zones)


def _measure(body, arm, zones):
    result = {}
    graph = bpy.context.evaluated_depsgraph_get()

    def delta(obj):
        graph.update()
        current = obj.evaluated_get(graph).data.vertices
        return max((a.co-b.co).length for a,b in zip(obj.data.vertices,current,strict=True))

    def surface(part):
        return BVHTree.FromObject(body.parts[part], graph)

    def displacement(obj, bone):
        # Sample the ring nearest the distal endpoint, separately from
        # peak motion, so reversed bends cannot pass on magnitude alone.
        at = bone.bone.tail_local
        indices = sorted(range(len(obj.data.vertices)),
                         key=lambda i: (obj.data.vertices[i].co-at).length_squared)[:8]
        current = obj.evaluated_get(graph).data.vertices
        return sum((current[i].co-obj.data.vertices[i].co for i in indices),Vector())/len(indices)

    owner = {name:part for part,(names,_,_) in zones.items() for name in names}
    for part, (names, axis, widths) in zones.items():
        obj = body.parts[part]
        error = max(abs(sum(g.weight for g in v.groups)-1) for v in obj.data.vertices)
        for name in names:
            bone = arm.pose.bones[name]
            # An independent bend, not an authored pose or a joint limit.
            bone.rotation_mode = 'XYZ'
            bone.rotation_euler.x = .23
            try:
                movement = delta(obj)
                forward = displacement(obj, bone).dot(_flex(name))
                socket = None
                if name == names[0] and bone.parent:
                    socket = bool(surface(part).overlap(surface(owner[bone.parent.name])))
                sibling = None
                if part.startswith("Digit."):
                    other = "ring" if part.startswith("Digit.index") else "index"
                    sibling = delta(body.parts["Digit."+other+part[-2:]])
            finally:
                bone.rotation_euler.x = 0
            rest = delta(obj)
            result[name] = dict(part=part, peak=movement, rest=rest, weight_error=error,
                                sibling=sibling, socket=socket, flex=forward,
                                ok=socket is not False and forward>.001 and movement>.001 and rest<1e-5 and
                                error<1e-6 and (sibling is None or sibling<1e-5))
    return result


if __name__ == "__main__":
    import json

    if bpy.data.filepath or not bpy.app.background:
        raise ValueError("Requires background mode without a loaded character")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    measurements = probe()
    with Path(sys.argv[sys.argv.index("--")+1]).open("x", encoding="utf8") as stream:
        json.dump(dict(fixture=True, radians=.23, blender=bpy.app.version_string,
                       controls=measurements), stream, indent=2)
    if len(measurements) != 57 or not all(row["ok"] for row in measurements.values()):
        raise ValueError("FK fixture check failed")
