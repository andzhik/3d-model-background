"""Pack the evaluated flyover for Three.js. Run in background Blender, without saving."""
import gzip
import json
import struct
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


OUTPUT = Path(__file__).resolve().parents[2] / 'public' / 'valley.bin.gz'
WAVES = json.loads((Path(__file__).parent / 'valley' / 'water.json').read_text())['waves']
TREES = ('Fir ', 'Aspen ', 'Maple ')
EMISSION = {'Rose light | summit faces': 1.55, 'Hearth': 2.6, 'Sunlit mist': .88, 'Lamplight | mine': .5}


def triangles(mesh, output, water=False):
    # Positions in Blender metres, followed by a single sRGB tint and emission
    # per triangle. Repeated coordinates compress well and keep flat edges.
    count = len(mesh.loop_triangles)
    positions = np.empty((len(mesh.vertices), 3), '<f4')
    indices = np.empty((count, 3), np.int32)
    mesh.vertices.foreach_get('co', positions.ravel())
    mesh.loop_triangles.foreach_get('vertices', indices.ravel())
    if water:
        # One tint, indexed vertices and two signed bytes per wave per vertex.
        # Adjacent triangles share exactly the same motion at their common edge.
        if len(WAVES) != 4:
            raise ValueError('The two vec4 water attributes in Three.js require four waves.')
        output.extend(indices.tobytes())
        output.extend(positions.tobytes())
        output.extend(bytes(round(c * 255) for c in mesh.color_attributes['Tint'].data[0].color_srgb[:3]))
        output.append(0)
        for fn in ('sin', 'cos'):
            fields = []
            for i, wave in enumerate(WAVES, 1):
                key = mesh.shape_keys.key_blocks[f'Wave {i} | {fn}']
                key.data.foreach_get('co', positions.ravel())
                fields.append(positions[:, 2] / wave['amplitude'])
            output.extend(np.rint(np.column_stack(fields) * 127).astype(np.int8).tobytes())
        return count
    loops = np.empty_like(indices)
    mesh.loop_triangles.foreach_get('loops', loops.ravel())
    output.extend(positions[indices].tobytes())
    colors = np.empty((len(mesh.loops), 4), np.float32)
    mesh.color_attributes['Tint'].data.foreach_get('color_srgb', colors.ravel())
    rgba = np.rint(colors[loops[:, 0]] * 255).astype(np.uint8)
    materials = np.empty(count, np.int32)
    mesh.loop_triangles.foreach_get('material_index', materials)
    for i, mat in enumerate(mesh.materials):
        rgba[materials == i, 3] = round(80 * EMISSION.get(mat.name, 0))
    output.extend(rgba.tobytes())
    return count


def distant_tree(source, output):
    # Only edit a temporary object. Linked instances keep their original data.
    obj = source.copy()
    bpy.context.scene.collection.objects.link(obj)
    modifier = obj.modifiers.new('Distant canopy', 'DECIMATE')
    modifier.ratio = 36 / len(obj.data.loop_triangles)
    deps = bpy.context.evaluated_depsgraph_get()
    count = triangles(obj.evaluated_get(deps).data, output)
    bpy.data.objects.remove(obj, do_unlink=True)
    return count


def clearance(groups, output):
    """Half-metre grid. The camera climbs ahead of roofs, tree crowns and steep banks."""
    radius, step = 216, .5
    size = int(2 * radius / step) + 1
    points, faces, canopy = [], [], []
    for mesh, objects in groups.items():
        if mesh.name.startswith(('Cumulus ', 'Meadow ', 'Mirror Lake')):
            continue
        if len(objects) == 1:
            matrix = objects[0].matrix_world
            base = len(points)
            points.extend(matrix @ v.co for v in mesh.vertices)
            faces.extend(tuple(base + i for i in t.vertices) for t in mesh.loop_triangles)
        else:
            # Sample linked plants and rocks at their actual transformed vertices.
            xyz = np.array([(*v.co, 1) for v in mesh.vertices], dtype=np.float32)
            transforms = np.array([o.matrix_world for o in objects], dtype=np.float32)
            canopy.append((transforms[:, :3] @ xyz.T).transpose(0, 2, 1).reshape(-1, 3))

    bvh = BVHTree.FromPolygons(points, faces, all_triangles=True)
    axis = np.linspace(-radius, radius, size)
    floor = np.array([[bvh.ray_cast((x, y, 350), (0, 0, -1))[0].z
                       for x in axis] for y in axis], dtype=np.float32)
    np.maximum(floor, 0, out=floor)
    # Include narrow branches, rails and chimneys between vertical rays.
    vertices = np.vstack([np.array(points, dtype=np.float32), *canopy])
    x, y = np.rint((vertices[:, :2] + radius) / step).astype(int).T
    inside = (x >= 0) & (x < size) & (y >= 0) & (y < size)
    np.maximum.at(floor, (y[inside], x[inside]), vertices[inside, 2])
    for _ in range(24):
        padded = np.pad(floor, 1)
        for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2), (0, 0), (0, 2), (2, 0), (2, 2)):
            drop = step * (1.35 if dx == 1 or dy == 1 else 1.91)
            np.maximum(floor, padded[dy:dy+size, dx:dx+size] - drop, out=floor)
    heights = np.ceil((floor + 1.15) * 100).astype('<u2')
    output.extend(heights.tobytes())
    return dict(size=size, step=step)


def export():
    if not bpy.app.background:
        raise RuntimeError('Run in a separate background Blender process.')
    deps = bpy.context.evaluated_depsgraph_get()
    groups = defaultdict(list)
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH':
            if obj.find_armature():
                obj = obj.evaluated_get(deps)
            groups[obj.data].append(obj)

    data, meshes = bytearray(), []
    grid = clearance(groups, data)
    for mesh, objects in sorted(groups.items(), key=lambda item: item[0].name):
        water = mesh.name.startswith('Mirror Lake')
        count = triangles(mesh, data, water)
        distant = distant_tree(objects[0], data) if mesh.name.startswith(TREES) else 0
        for obj in objects:
            data.extend(np.asarray(obj.matrix_world.transposed(), dtype='<f4').tobytes())
        meshes.append(dict(name=mesh.name, count=count, distant=distant, instances=len(objects)))
        if water:
            meshes[-1]['waterVertices'] = len(mesh.vertices)
    header = json.dumps(dict(grid=grid, meshes=meshes), separators=(',', ':')).encode()
    # Align the float arrays following the uint16 height grid.
    header += b' ' * (-(len(header) + grid['size']**2 * 2) % 4)
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_bytes(gzip.compress(struct.pack('<I', len(header)) + header + data, mtime=0))
    print(f'{len(meshes)} meshes, {sum(m["instances"] for m in meshes)} objects, '
          f'{OUTPUT.stat().st_size:,} bytes written to {OUTPUT}')


if __name__ == '__main__':
    export()
