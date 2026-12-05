"""Audit an authored Blender part's contact with a target mesh at every frame.

Run inside Blender after the project builder has constructed the scene. Signed
normal distance is a collision *candidate*, so the exact rendered contact must
still be inspected before approving an object score.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import sys


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def closed_surface(mesh):
    """A signed normal check is meaningful only for a closed target surface."""
    edges = Counter()
    for polygon in mesh.polygons:
        vertices = list(polygon.vertices)
        for index, a in enumerate(vertices):
            b = vertices[(index + 1) % len(vertices)]
            edges[tuple(sorted((a, b)))] += 1
    return bool(edges) and all(count == 2 for count in edges.values())


def summarize_frames(rows, contact_required):
    normal_side = [row['frame'] for row in rows if row['normal_side_candidate_count']]
    intersecting = [row['frame'] for row in rows if row['mesh_intersection_pairs']]
    missing_contact = ([row['frame'] for row in rows if row['closest_m'] is None or
                        row['closest_m'] > row['contact_gap_m']] if contact_required else [])
    deepest = min((row['deepest_normal_side_m'] for row in rows), default=0)
    return {'frames': len(rows), 'normal_side_frames': normal_side,
            'mesh_intersection_frames': intersecting,
            'missing_contact_frames': missing_contact,
            'deepest_normal_side_m': deepest,
            'ready': bool(rows) and not normal_side and not intersecting and not missing_contact}


def run_blender(args):
    import bpy
    from mathutils.bvhtree import BVHTree

    builder = args.builder.resolve()
    config = args.input.resolve()
    dependencies = list(dict.fromkeys([builder, config, *(path.resolve() for path in args.dependency)]))
    for path in dependencies:
        if not path.is_file():
            raise ValueError(f'Missing input dependency: {path}')
    sys.path.insert(0, str(builder.parent))
    make_scene = runpy.run_path(str(builder)).get('make_scene')
    if not callable(make_scene):
        raise ValueError('Builder must define make_scene(spec, spec_dir)')
    scene = make_scene(json.loads(config.read_text(encoding='utf-8-sig')), config.parent)
    actor = scene.objects.get(args.actor)
    target = scene.objects.get(args.target)
    if actor is None or actor.type != 'MESH' or target is None or target.type != 'MESH':
        raise ValueError('Actor and target must name mesh objects in the built scene')
    group = actor.vertex_groups.get(args.vertex_group)
    if group is None:
        raise ValueError(f'{args.actor}: missing vertex group {args.vertex_group}')
    selected = [vertex.index for vertex in actor.data.vertices if any(
        item.group == group.index and item.weight >= args.minimum_weight for item in vertex.groups)]
    if not selected:
        raise ValueError(f'{args.actor}: no vertices meet the group weight threshold')
    selected_set = set(selected)
    hand_faces = [list(polygon.vertices) for polygon in actor.data.polygons
                  if any(index in selected_set for index in polygon.vertices)]
    if args.start < scene.frame_start or args.end > scene.frame_end or args.start > args.end:
        raise ValueError('Requested frame range must be inside the authored scene')

    rows = []
    manifold = True
    for frame in range(args.start, args.end + 1):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        actor_eval = actor.evaluated_get(depsgraph)
        target_eval = target.evaluated_get(depsgraph)
        actor_mesh = actor_eval.to_mesh()
        target_mesh = target_eval.to_mesh()
        try:
            if len(actor_mesh.vertices) != len(actor.data.vertices):
                raise ValueError('Actor modifier changed vertex topology; group mapping is unverified')
            manifold = manifold and closed_surface(target_mesh)
            bvh = BVHTree.FromPolygons(
                [vertex.co for vertex in target_mesh.vertices],
                [list(polygon.vertices) for polygon in target_mesh.polygons],
            )
            target_matrix = target_eval.matrix_world
            normal_matrix = target_matrix.inverted().transposed().to_3x3()
            actor_matrix = actor_eval.matrix_world
            world_to_target = target_matrix.inverted()
            nearby = []
            penetrating = []
            for index in selected:
                world_point = actor_matrix @ actor_mesh.vertices[index].co
                local_point = world_to_target @ world_point
                closest, normal, _, _ = bvh.find_nearest(local_point)
                if closest is None:
                    continue
                world_closest = target_matrix @ closest
                distance = (world_point - world_closest).length
                if distance > args.search_radius_m:
                    continue
                nearby.append(distance)
                world_normal = normal_matrix @ normal
                world_normal.normalize()
                signed = (world_point - world_closest).dot(world_normal)
                if signed < -args.penetration_mm / 1000:
                    penetrating.append(signed)
            # Triangle overlap detects direct surface interaction even if the
            # target is open; inspect whether it is crossing or tangent contact.
            actor_world_vertices = [actor_matrix @ vertex.co for vertex in actor_mesh.vertices]
            target_world_vertices = [target_matrix @ vertex.co for vertex in target_mesh.vertices]
            hand_bvh = BVHTree.FromPolygons(actor_world_vertices, hand_faces)
            world_target_bvh = BVHTree.FromPolygons(
                target_world_vertices, [list(polygon.vertices) for polygon in target_mesh.polygons])
            mesh_intersections = hand_bvh.overlap(world_target_bvh)
            rows.append({'frame': frame, 'near_vertex_count': len(nearby),
                         'closest_m': round(min(nearby), 6) if nearby else None,
                         'normal_side_candidate_count': len(penetrating),
                         'deepest_normal_side_m': round(min(penetrating), 6) if penetrating else 0,
                         'mesh_intersection_pairs': len(mesh_intersections),
                         'contact_gap_m': args.contact_gap_mm / 1000})
        finally:
            actor_eval.to_mesh_clear()
            target_eval.to_mesh_clear()

    summary = summarize_frames(rows, args.contact_required)
    if not manifold:
        # Open or broken target geometry cannot support an inside/outside claim.
        summary['ready'] = False
    report = {'method': 'evaluated vertex proximity plus triangle BVH overlap',
              'limitation': 'Normal-side signs nominate penetration; triangle overlaps can be crossings or tangent contact. Inspect rendered frames, mesh topology and actual action.',
              'blender_version': bpy.app.version_string,
              'inputs_sha256': {str(path): sha256(path) for path in dependencies},
              'actor': args.actor, 'vertex_group': args.vertex_group,
              'target': args.target, 'selected_vertices': len(selected),
              'target_closed_surface': manifold,
              'contact_required': args.contact_required,
              'penetration_tolerance_mm': args.penetration_mm,
              'contact_gap_mm': args.contact_gap_mm,
              'summary': summary, 'frames': rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print('CONTACT_AUDIT', json.dumps({'ready': summary['ready'],
                                      'frames': len(rows),
                                      'normal_side_frames': len(summary['normal_side_frames']),
                                      'mesh_intersection_frames': len(summary['mesh_intersection_frames']),
                                      'missing_contact_frames': len(summary['missing_contact_frames']),
                                      'deepest_normal_side_m': summary['deepest_normal_side_m']}))
    return 0 if summary['ready'] else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--builder', required=True, type=Path)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--dependency', action='append', type=Path, default=[])
    parser.add_argument('--actor', required=True)
    parser.add_argument('--vertex-group', required=True)
    parser.add_argument('--target', required=True)
    parser.add_argument('--start', type=int, required=True)
    parser.add_argument('--end', type=int, required=True)
    parser.add_argument('--minimum-weight', type=float, default=.5)
    parser.add_argument('--search-radius-m', type=float, default=.15)
    parser.add_argument('--penetration-mm', type=float, default=2)
    parser.add_argument('--contact-gap-mm', type=float, default=5)
    parser.add_argument('--contact-required', action='store_true')
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else None)
    if not 0 < args.minimum_weight <= 1 or args.penetration_mm < 0 or args.contact_gap_mm < 0 or args.search_radius_m <= 0:
        parser.error('Use positive tolerances and a vertex weight in (0, 1]')
    return run_blender(args)


if __name__ == '__main__':
    sys.exit(main())
