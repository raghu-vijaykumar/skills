"""Headless Blender integration. No production asset or approval is used."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


BLENDER = os.environ.get("BLENDER_EXE") or shutil.which("blender")
LIB = Path(__file__).resolve().parents[1]/"scripts"


@unittest.skipUnless(BLENDER, "Set BLENDER_EXE to run the isolated mesh test")
class PortraitTests(unittest.TestCase):
    def test_anatomy_and_negative_controls(self):
        code = f"""import sys, bpy, bmesh
sys.path.insert(0,{str(LIB)!r})
from portrait_mesh import Portrait, sample
from audit_portrait import audit
bpy.ops.wm.read_factory_settings(use_empty=True)
colors = 'skin ink white iris glint shade lip light'.split()
design = dict(palette={{k:['111122','bbbbcc','ffeedd'] for k in colors}},
    skull=[[0,.15,-.9,-.5],[.7,.91,-1,.6],[1.65,1,-1,1],[2.5,.92,-.85,.92],[3.04,.03,0,.1]],
    surface_ink=True, profile=[[0,0,.11],[.9,.24,.13],[1.8,0,.16]],
    eye=[.18,.78,1.4,.06,.14],brow=[[.16,1.65],[.3,1.68],[.5,1.7],[.7,1.72],[.88,1.65]])
portrait = Portrait(design).build()
for name in ("Brow.R", "Brow.L", "Upper lip", "Lower lip", "Lip seam"):
    for v in bpy.data.objects[name].data.vertices:
        x,y,z=v.co
        ok,surface,_,_=portrait.surface.ray_cast((x,-4,z),(0,1,0),distance=8)
        assert ok and 0 < surface.y-y < .007
assert portrait.depth(0,.9) < portrait.depth(.15,.9)
assert sample(design['profile'],.9)==[.24,.13]
bpy.ops.wm.save_as_mainfile(filepath=__import__('os').path.abspath('test.blend'))
r=audit(bpy,bmesh)
assert r['structural_sample'] and not r['approval'],r
head=portrait.surface
head.shape_key_add(name="Basis",from_mix=False)
bad=head.shape_key_add(name="Fold",from_mix=False)
bad.data[1].co=bad.data[0].co
bad.value=1
r=audit(bpy,bmesh)
assert not any(r["checks"].values()) and r["evaluated"]["checks"]["collapsed_edges"]>0
assert not r["structural_sample"]
bad.value=0
assert audit(bpy,bmesh)["structural_sample"]
head.shape_key_clear()
bpy.data.objects.remove(bpy.data.objects['Pupil.L'],do_unlink=True)
assert audit(bpy,bmesh)['missing']==['Pupil.L']
mesh=bpy.data.objects['Head.surface'].data
bm=bmesh.new()
bm.from_mesh(mesh)
bm.verts.new((0,0,9))
bm.to_mesh(mesh)
bm.free()
r=audit(bpy,bmesh)
assert r['checks']['disconnected']==1 and not r['structural_sample']
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([BLENDER, "-b", "--factory-startup", "--disable-autoexec",
                                     "--python-exit-code", "1", "--python-expr", code],
                                    cwd=directory, capture_output=True, timeout=90,
                                    env=dict(os.environ, BLENDER_USER_RESOURCES=directory),
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(result.returncode, 0, (result.stdout+result.stderr)[:600])
