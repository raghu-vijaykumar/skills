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
class HumanoidTests(unittest.TestCase):
    def test_neutral_study(self):
        code = f"""import sys, bpy, bmesh
sys.path.insert(0,{str(LIB)!r})
from humanoid import Humanoid, loft
from audit_humanoid import inspect_body
bpy.ops.wm.read_factory_settings(use_empty=True)
skin = bpy.data.materials.new('skin')
body = Humanoid(skin).build()
check = lambda: inspect_body(bpy,bmesh,body.anchors)
report = check()
assert report['structural_sample'] and len(report['parts']) == 27
assert len(body.anchors) == 82
assert 'thumb.L.IP' in body.anchors and 'thumb.L.DIP' not in body.anchors
thumb = body.parts['Digit.thumb.L']
thumb.location.x += 1.7
row = check()['parts'][thumb.name]
assert not row['valid'] and not row['socket']['intersects']
thumb.location.x -= 1.7
extra = thumb.copy()
bpy.context.collection.objects.link(extra)
assert check()['unexpected'] == [extra.name]
bpy.data.objects.remove(extra,do_unlink=True)
body.anchors['index.R.DIP'] = body.anchors['index.R.PIP']
assert not check()['parts']['Digit.index.R']['valid']
del body.anchors['wrist.L']
assert not check()['parts']['Body.arm.L']['valid']
bpy.data.objects.remove(thumb,do_unlink=True)
assert not check()['parts']['Digit.thumb.L']['valid']
try:
    loft('bad', [(1,0,0,1,1,0)]*2, skin)
except ValueError:
    pass
else:
    raise AssertionError('duplicate ring')
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([BLENDER, "-b", "--factory-startup", "--disable-autoexec",
                                     "--python-exit-code", "1", "--python-expr", code],
                                    cwd=directory, capture_output=True, timeout=90,
                                    env=dict(os.environ, BLENDER_USER_RESOURCES=directory),
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(result.returncode, 0, (result.stdout+result.stderr)[:600])
