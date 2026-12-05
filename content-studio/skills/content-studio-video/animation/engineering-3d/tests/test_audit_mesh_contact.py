"""Verify full-stroke contact decisions against a real Blender mesh collision."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_mesh_contact import summarize_frames


def blender_executable():
    override = os.environ.get('BLENDER_EXE')
    if override:
        return override
    local = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
    return str(local) if local.is_file() else shutil.which('blender')


class MeshContactTests(unittest.TestCase):
    def test_one_bad_frame_keeps_the_stroke_open(self):
        rows = [
            {'frame': 1, 'closest_m': .002, 'contact_gap_m': .005,
             'normal_side_candidate_count': 0, 'mesh_intersection_pairs': 0, 'deepest_normal_side_m': 0},
            {'frame': 2, 'closest_m': 0, 'contact_gap_m': .005,
             'normal_side_candidate_count': 2, 'mesh_intersection_pairs': 3, 'deepest_normal_side_m': -.01},
        ]
        summary = summarize_frames(rows, True)
        self.assertFalse(summary['ready'])
        self.assertEqual(summary['mesh_intersection_frames'], [2])
        self.assertEqual(summary['normal_side_frames'], [2])
        self.assertEqual(summary['deepest_normal_side_m'], -.01)

    @unittest.skipUnless(blender_executable(), 'Blender is not installed')
    def test_evaluated_sphere_crosses_cube_only_at_middle_frame(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            builder = root / 'builder.py'
            builder.write_text('''import bpy
def make_scene(spec, spec_dir):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.mesh.primitive_cube_add(size=.2)
    bpy.context.object.name="Stone"
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=.05)
    hand=bpy.context.object
    hand.name="Hand"
    group=hand.vertex_groups.new(name="Fingers")
    group.add(list(range(len(hand.data.vertices))), 1, "REPLACE")
    for frame,z in ((1,.20),(2,.12),(3,.152)):
        hand.location.z=z
        hand.keyframe_insert(data_path="location",frame=frame)
    scene=bpy.context.scene
    scene.frame_start,scene.frame_end=1,3
    return scene
''', encoding='utf-8')
            spec = root / 'spec.json'
            spec.write_text('{}', encoding='utf-8')
            script = Path(__file__).resolve().parents[1] / 'scripts' / 'audit_mesh_contact.py'
            output = root / 'contact.json'
            base = [blender_executable(), '-b', '--factory-startup', '--python-exit-code', '1',
                    '-P', str(script), '--', '--builder', str(builder), '--input', str(spec),
                    '--actor', 'Hand', '--vertex-group', 'Fingers', '--target', 'Stone',
                    '--contact-required', '--out', str(output)]
            first = subprocess.run(base + ['--start', '1', '--end', '3'], capture_output=True, text=True)
            self.assertEqual(first.returncode, 2, first.stdout[-500:] + first.stderr[-500:])
            report = json.loads(output.read_text(encoding='utf-8'))
            self.assertTrue(report['target_closed_surface'])
            self.assertIn(2, report['summary']['mesh_intersection_frames'])
            self.assertIn(1, report['summary']['missing_contact_frames'])
            self.assertFalse(report['summary']['ready'])
            passing = subprocess.run(base + ['--start', '3', '--end', '3'], capture_output=True, text=True)
            self.assertEqual(passing.returncode, 0, passing.stdout[-500:] + passing.stderr[-500:])
            self.assertTrue(json.loads(output.read_text(encoding='utf-8'))['summary']['ready'])


if __name__ == '__main__':
    unittest.main()
