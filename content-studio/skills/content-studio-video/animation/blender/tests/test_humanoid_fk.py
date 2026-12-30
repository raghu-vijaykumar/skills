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
class RigTests(unittest.TestCase):
    def test_independent_fk(self):
        code = f"""import bpy, sys
sys.path.insert(0,{str(LIB)!r})
from humanoid_fk import fixture, probe, _measure
bpy.ops.wm.read_factory_settings(use_empty=True)
body, arm, zones = fixture()
rows = _measure(body, arm, zones)
assert sum(r['socket'] is True for r in rows.values())==26
bad = [name for name,row in rows.items() if not row['ok']]
assert len(rows)==57 and not bad, (len(rows),bad)
assert sum(r['sibling'] is not None for r in rows.values())==30
assert 'thumb.L.IP' in rows and 'thumb.R.DIP' not in rows
# Invert one flex axis. The magnitude remains positive but the digit
# now bends in the wrong direction. Unrelated joints still pass.
bpy.ops.object.mode_set(mode='EDIT')
arm.data.edit_bones['index.R.PIP'].roll += 3.14159265
bpy.ops.object.mode_set(mode='OBJECT')
body.parts['Digit.thumb.L'].modifiers.clear()
damaged = _measure(body, arm, zones)
row = damaged['index.R.PIP']
assert row['peak'] > .001 and row['flex'] < 0 and not row['ok']
assert not damaged['thumb.L.MCP']['ok'] and damaged['knee.L']['ok']
try:
    probe()
except ValueError as exc:
    assert 'unsaved' in str(exc)
else:
    raise AssertionError('modified existing scene')
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([BLENDER, "-b", "--factory-startup", "--disable-autoexec",
                                     "--python-exit-code", "1", "--python-expr", code],
                                    cwd=directory, capture_output=True, timeout=90,
                                    env=dict(os.environ, BLENDER_USER_RESOURCES=directory),
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(result.returncode, 0, (result.stdout+result.stderr)[:600])
