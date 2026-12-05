"""The moving-pair audit must catch one-frame gaps and collisions."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


def blender_executable():
    override = os.environ.get("BLENDER_EXE")
    if override:
        return override
    local = Path("C:/Program Files/Blender Foundation/Blender 5.3/blender.exe")
    return str(local) if local.is_file() else shutil.which("blender")


@unittest.skipUnless(blender_executable(), "Blender is not installed")
class MovingMeshPairTests(unittest.TestCase):
    def test_reports_collision_and_missing_contact_frames(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            builder = root / "builder.py"
            builder.write_text('''import bpy
def make_scene(spec, spec_dir):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.mesh.primitive_cube_add(size=.2)
    bpy.context.object.name="pit cog 00"
    bpy.ops.mesh.primitive_cube_add(size=.16)
    stave=bpy.context.object
    stave.name="wallower stave 00"
    for frame,z,x in ((1,.205,.04),(2,.15,.04),(3,.40,.04),(4,0,0)):
        stave.location.z=z
        stave.location.x=x
        stave.keyframe_insert(data_path="location",frame=frame)
    scene=bpy.context.scene
    scene.frame_start,scene.frame_end=1,4
    return scene
''', encoding="utf-8")
            spec = root / "spec.json"
            spec.write_text("{}", encoding="utf-8")
            script = Path(__file__).resolve().parents[1] / "scripts" / "audit_mesh_pair.py"
            output = root / "pair.json"
            base = [blender_executable(), "-b", "--factory-startup", "--python-exit-code", "1",
                    "-P", str(script), "--", "--builder", str(builder), "--input", str(spec),
                    "--first-prefix", "pit cog", "--second-prefix", "wallower stave",
                    "--near-mm", "30", "--out", str(output)]
            result = subprocess.run(base + ["--start", "1", "--end", "4"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stdout[-500:] + result.stderr[-500:])
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "REVIEW")
            self.assertIn(2, report["intersection_frames"])
            self.assertIn(3, report["missing_contact_frames"])
            self.assertIn(4, report["normal_side_candidate_frames"])
            self.assertNotIn(4, report["intersection_frames"])
            self.assertNotIn(1, report["intersection_frames"])
            self.assertNotIn(1, report["missing_contact_frames"])
            self.assertIn("inputs_sha256", report)

            # The clear, nearby state may pass only the geometry diagnostic.
            passing = subprocess.run(base + ["--start", "1", "--end", "1"],
                                     capture_output=True, text=True)
            self.assertEqual(passing.returncode, 0, passing.stdout[-500:] + passing.stderr[-500:])
            self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["status"],
                             "GEOMETRY_CHECK_ONLY")


if __name__ == "__main__":
    unittest.main()
