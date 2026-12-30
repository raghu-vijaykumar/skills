"""Build an S02R FK candidate only from an S02A-reviewed standalone asset."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[3]/"content-studio-workflow/scripts"),
                str(HERE.parents[2]/"shared")]
from preflight import AUTHORED, approved, check_storyboard, write_json
from task_temp import scratch


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def clearance(root, character):
    plan, approval, checklist = approved(root)
    phases = plan.get("phase_steps", {})
    target = phases.get("S02R", "S02R")
    gates = {item["id"]: item.get("gates", {}) for item in checklist["items"]}
    for phase, stage in [("S01I","design"), ("S02A","asset"), ("S02R","rig")]:
        if gates.get(phases.get(phase, phase), {}).get("identity") != stage:
            raise ValueError("Requires live design, model and rig gates")
    if checklist.get("gate_version") != 1 or "rigging" not in gates[target]["families"]:
        raise ValueError("Missing rigging review")
    check_storyboard(root, plan, checklist)
    AUTHORED["prerequisites"](root, plan, checklist, write_json, target)
    step = next(s for s in plan["steps"] if s["id"] == target)
    cfg = step.get("fk_candidates", {}).get(character)
    if not cfg:
        raise ValueError("No approved FK candidate for this character")
    if (root/cfg["output"]).is_symlink():
        raise ValueError("Output cannot be a link")
    source, output = [(root/cfg[k]).resolve() for k in ("source","output")]
    if any(not p.is_relative_to(root) or p.suffix.lower() != ".blend" for p in (source,output)):
        raise ValueError("Use local Blender paths")
    if output.exists() or output.is_symlink():
        raise ValueError("Preserve the previous revision")
    pin = digest(source)
    cast = plan["authored_review"]["inventory"]["cast"]
    views = [row for row in cast["instances"]
             if row["character"] == character and row["stage"] == "asset"]
    if not views or any(row["representation"] != "3d" or
                        row.get("model_sources", {}).get(cfg["source"]) != pin for row in views):
        raise ValueError("Each 3D asset view must pin this editable model")
    return source, output, pin, approval["plan_sha256"]


# Blender receives a frozen copy only from the checked host. No separately
# callable worker, saved authorization token or template-only bypass.
BIND = """
import sys, bpy, json
from types import SimpleNamespace
from pathlib import Path
scripts, source, dest, pin = sys.argv[sys.argv.index('--')+1:]
sys.path.insert(0,scripts)
from humanoid_fk import _bind, _measure
bpy.ops.wm.open_mainfile(filepath=source, load_ui=False, use_scripts=False)
scene = bpy.context.scene
if any(image.source == 'FILE' and not image.packed_file for image in bpy.data.images):
    raise ValueError('Pack external textures before model approval')
if bpy.data.libraries or bpy.data.armatures or bpy.data.actions:
    raise ValueError('Require isolated, local, unrigged asset')
parts = {obj.name:obj for obj in scene.objects if obj.name.startswith(('Digit.', 'Toe.', 'Body.'))}
if any(obj.vertex_groups or obj.parent or obj.matrix_world != type(obj.matrix_world).Identity(4)
       for obj in parts.values()):
    raise ValueError('Require unbound parts in model coordinates')
body = SimpleNamespace(parts=parts, anchors=json.loads(scene['anchor_map']))
arm, zones = _bind(body)
rows = _measure(body, arm, zones)
if len(rows)!=57 or not all(row['ok'] for row in rows.values()):
    raise ValueError('Failed FK controls '+str([n for n,r in rows.items() if not r['ok']]))
arm['source_sha256'] = pin
arm['review_status'] = 'S02R candidate only'
arm['probe'] = json.dumps(rows)
bpy.ops.wm.save_as_mainfile(filepath=dest, compress=True)
bpy.ops.wm.open_mainfile(filepath=dest, load_ui=False, use_scripts=False)
arm = bpy.data.objects['Controls.FK']
if arm['source_sha256'] != pin or len(arm.pose.bones)!=57:
    raise ValueError('Saved skeleton differs')
body.parts = {name:bpy.context.scene.objects[name] for name in zones}
verified = _measure(body, arm, zones)
if not all(row['ok'] for row in verified.values()):
    raise ValueError('Saved FK controls failed')
"""


def _build(blender, source, target, pin):
    run = target.parent
    copy = run/"source.blend"
    shutil.copyfile(source, copy)
    if digest(copy) != pin:
        raise ValueError("Source changed before binding")
    cmd = [blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
           "--python-expr", BIND, "--", str(HERE), str(copy), str(target), pin]
    result = subprocess.run(cmd, capture_output=True, cwd=run, timeout=240,
                            env=dict(os.environ, BLENDER_USER_RESOURCES=str(run), TEMP=str(run), TMP=str(run)),
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode or not target.is_file():
        raise ValueError((result.stdout+result.stderr).decode(errors="replace")[-800:])


def build(root, character, blender, inspect_only=False):
    root = root.resolve(strict=True)
    stamp = clearance(root, character)
    source, output, pin, plan = stamp
    if inspect_only:
        return dict(eligible=True, source=pin, plan=plan)
    with scratch("fk-candidate") as run:
        candidate = Path(run)/"candidate.blend"
        _build(blender, source, candidate, pin)
        if clearance(root, character) != stamp:
            raise ValueError("Rig prerequisites changed during binding")
        output.parent.mkdir(parents=True, exist_ok=True)
        # Atomic no-clobber promotion. Do not leave a partial revision on
        # interruption. Cross-volume runs must use a same-volume task root.
        if os.name == "nt":
            os.rename(candidate, output)
        else:
            os.link(candidate, output)
    return dict(status="S02R review required", source=pin, model=digest(output), plan=plan)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--character", required=True)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--inspect-only", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.folder, args.character, args.blender, args.inspect_only)))
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
