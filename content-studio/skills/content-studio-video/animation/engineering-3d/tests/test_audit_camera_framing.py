"""Exercise camera framing with authored motion and a real Blender camera."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_audit_mesh_pair import blender_executable


BUILDER = """import bpy

def make_scene(spec, spec_dir):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 7
    scene.render.resolution_x = scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 50
    scene.render.fps = 30
    bpy.ops.object.camera_add(location=(0, 0, 8))
    camera = bpy.context.object
    camera.name = "Inspection"
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 4
    scene.camera = camera
    bpy.ops.object.camera_add(location=(0.25, 0, 8))
    alternate = bpy.context.object
    alternate.name = "Alternate"
    alternate.data.type = "PERSP"
    scene.timeline_markers.new("Initial", frame=1).camera = camera
    scene.timeline_markers.new("Alternate", frame=3).camera = alternate
    scene.timeline_markers.new("Return", frame=4).camera = camera
    bpy.ops.mesh.primitive_cube_add(size=1)
    actor = bpy.context.object
    actor.name = "Moving part"
    for frame, x, z in ((1, 0, 0), (2, 2, 0), (3, 0, 0), (4, 0, 0), (5, 0, 9), (6, 1.3, 0), (7, 0, 0)):
        actor.location = (x, 0, z)
        actor.keyframe_insert(data_path="location", frame=frame)
    if spec.get("extend"):
        array = actor.modifiers.new("Extended part", "ARRAY")
        array.count = 2
        array.use_relative_offset = False
        array.use_constant_offset = True
        array.constant_offset_displace = (2.2, 0, 0)
    bpy.ops.mesh.primitive_cube_add(size=.6, location=(0, -.9, 0))
    bpy.context.object.name = "Mount"
    return scene
"""


@unittest.skipUnless(blender_executable(), "Blender is not installed")
class CameraFramingTests(unittest.TestCase):
    def audit(self, span, expected_status, *options, extend=False):
        script = Path(__file__).resolve().parents[1] / "scripts" / "audit_camera_framing.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            builder = root / "builder.py"
            config = root / "config.json"
            report = root / "framing.json"
            builder.write_text(BUILDER, encoding="utf-8")
            config.write_text(json.dumps({"extend": extend}), encoding="utf-8")
            result = subprocess.run(
                [blender_executable(), "-b", "--factory-startup", "--python-exit-code", "1",
                 "-P", str(script), "--", "--builder", str(builder), "--input", str(config),
                 "--target", "Moving part", "--target", "Mount", "--out", str(report),
                 "--range", *map(str, span), *options],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, expected_status, result.stdout[-1500:] + result.stderr[-1500:])
            return json.loads(report.read_text(encoding="utf-8"))

    def test_reports_intermediate_crop_camera_change_and_clipping_plane(self):
        report = self.audit((1, 7), 2)
        self.assertEqual(report["flagged_frames"], [2, 5])
        self.assertEqual(report["resolution"], [600, 600])
        self.assertEqual(report["frame_count"], 7)
        self.assertEqual(report["frames"][2]["camera"], "Alternate")
        self.assertEqual(report["frames"][1]["targets"]["Moving part"]["issues"], ["right"])
        self.assertEqual(report["frames"][4]["targets"]["Moving part"]["issues"], ["camera_clip_planes"])
        self.assertTrue(all(not frame["targets"]["Mount"]["issues"] for frame in report["frames"]))
        self.assertEqual(report["worst_clearance_px"]["Moving part"]["right"], {"frame": 2, "clearance_px": -75.0})
        self.assertEqual(len(report["inputs_sha256"]), 2)

    def test_inset_detects_interference_inside_the_render_frame(self):
        self.assertEqual(self.audit((6, 6), 0)["status"], "GEOMETRY_CHECK_ONLY")
        report = self.audit((6, 6), 2, "--inset-px", "0", "0", "60", "0")
        self.assertEqual(report["frames"][0]["targets"]["Moving part"]["clearance_px"]["right"], -30.0)
        self.assertEqual(report["flagged_frames"], [6])

    def test_mesh_mode_includes_evaluated_modifiers(self):
        report = self.audit((1, 1), 2, "--geometry", "mesh", extend=True)
        self.assertEqual(report["frames"][0]["targets"]["Moving part"]["issues"], ["right"])
        self.assertAlmostEqual(report["worst_clearance_px"]["Moving part"]["right"]["clearance_px"], -105, places=2)


if __name__ == "__main__":
    unittest.main()
