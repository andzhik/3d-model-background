"""Pack the evaluated flyover for Three.js. Run in background Blender, without saving."""
import gzip
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from valley.gaze import GAZE
from valley.fish import released
from valley.geometry import alone


OUTPUT = Path(__file__).resolve().parents[2] / 'public' / 'valley.bin.gz'
WAVES = json.loads((Path(__file__).parent / 'valley' / 'water.json').read_text())['waves']
EMISSION = {'Rose light | summit faces': 1.55, 'Hearth': 2.6, 'Campfire': 2.6, 'Sunlit mist': .88,
            'Lamplight | mine': .5, 'Whitewater': .36}


def tints(objects):
    """One multiplier per copy, in display RGB with 128 for no change. None if they are all plain."""
    linear = np.array([o.color[:3] for o in objects])
    if np.allclose(linear, 1):
        return None
    srgb = np.where(linear <= .0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - .055)
    packed = np.zeros((len(objects), 4), np.uint8)
    packed[:, :3] = np.rint(np.clip(srgb * 128, 0, 255))
    return packed.tobytes()


def prop_occlusion(groups):
    """Bake short-range ambient obstruction per face corner for the web shader."""
    sites = defaultdict(list)
    for mesh, objects in groups.items():
        if len(objects) != 1 or mesh.shape_keys:
            continue
        obj = objects[0]
        group = obj.users_collection[0]
        if group.name.startswith('Chalet |') or mesh.name.startswith((
                "Woodcutter's Bend |", 'Lakeview Bench |', 'Lakeview Landing |',
                'Juniper crossing |', 'Well |', 'East jetty |', 'Honey Hill |',
                'Bell Meadow |', 'Ember Cove |', 'Rowboat &')):
            sites[group].append(obj)

    # A fixed cosine-weighted disk keeps neighboring coplanar faces consistent.
    rays = []
    for i in range(16):
        r2 = (i + .5) / 16
        a = i * 2.39996323
        rays.append(Vector((np.cos(a) * r2**.5, np.sin(a) * r2**.5, (1 - r2)**.5)))
    radius = .24
    baked = {}
    for objects in sites.values():
        # The chalet is split into walls, roof, porch, etc. Trace them together.
        points, faces = [], []
        for obj in objects:
            offset = len(points)
            faces.extend([offset + i for i in f.vertices] for f in obj.data.polygons)
            points.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        tree = BVHTree.FromPolygons(points, faces)
        for obj in objects:
            mesh = obj.data
            values = np.zeros(len(mesh.loops), np.uint8)
            normals = obj.matrix_world.to_3x3().inverted().transposed()
            for face in mesh.polygons:
                normal = (normals @ face.normal).normalized()
                rotation = normal.to_track_quat('Z', 'Y')
                directions = [rotation @ ray for ray in rays]
                center = obj.matrix_world @ face.center
                for loop in face.loop_indices:
                    p = obj.matrix_world @ mesh.vertices[mesh.loops[loop].vertex_index].co
                    # Avoid sampling the wrong side of a joint. Limit corner
                    # shading on long boards where interpolation spans metres.
                    span = (center - p).length
                    origin = p.lerp(center, min(.2, .006 / max(span, .001))) + normal * .002
                    blocked = 0
                    for direction in directions:
                        distance = tree.ray_cast(origin, direction, radius)[3]
                        if distance is not None:
                            blocked += 1 - distance / radius
                    values[loop] = round(255 * blocked / len(rays) * min(1, radius / max(span, .001)))
            baked[mesh] = values
    return baked


def triangles(mesh, output, water=False, tinted=False, occlusion=None):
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
        return count, 0, 0
    loops = np.empty_like(indices)
    mesh.loop_triangles.foreach_get('loops', loops.ravel())
    output.extend(positions[indices].tobytes())
    colors = np.empty((len(mesh.loops), 4), np.float32)
    mesh.color_attributes['Tint'].data.foreach_get('color_srgb', colors.ravel())
    rgba = np.rint(colors[loops[:, 0]] * 255).astype(np.uint8)
    materials = np.empty(count, np.int32)
    mesh.loop_triangles.foreach_get('material_index', materials)
    for i, mat in enumerate(mesh.materials):
        strength = 80 * EMISSION.get(mat.name, 0)
        mask = materials == i
        if mat.name == 'Rose light | summit faces':
            strength *= colors[loops[mask, 0], 3]
        rgba[mask, 3] = np.rint(strength)
    if tinted:
        # Nothing here glows, so the strength marks bark and berries that
        # keep their own color when the copy is tinted.
        assert not rgba[:, 3].any(), mesh.name
        plain = mesh.attributes.get('Untinted')
        if plain is not None:
            faces, keep = np.empty(count, np.int32), np.empty(len(mesh.polygons), np.float32)
            mesh.loop_triangles.foreach_get('polygon_index', faces)
            plain.data.foreach_get('value', keep)
            rgba[:, 3] = np.rint(keep[faces] * 255)
    output.extend(rgba.tobytes())
    if occlusion is not None:
        output.extend(occlusion[loops].tobytes())
        output.extend(bytes(-loops.size % 4))
    if 'Rim weight' in mesh.attributes:
        # XYZ carries smooth normals independently of the flat face colors.
        # Signed W selects the source, positive for sky and negative for fire.
        rim = np.empty((len(positions),4),np.float32)
        normals = np.empty_like(positions)
        mesh.vertices.foreach_get('normal',normals.ravel())
        rim[:,:3] = normals
        weights = np.empty(len(positions),np.float32)
        mesh.attributes['Rim weight'].data.foreach_get('value',weights)
        rim[:,3] = -weights if mesh.materials[0].name=='Ember | fire ring' else weights
        rim[weights==0] = 0
        output.extend(np.rint(rim[indices]*127).astype(np.int8).tobytes())
    if 'Distant vertex' not in mesh.attributes:
        return count, 0, 0

    # Retain the original face order and pigments through both transitions.
    # A face removed at one level must never reappear at the next.
    def level(name, previous=None):
        remap = np.empty(len(positions), np.int32)
        mesh.attributes[name + ' vertex'].data.foreach_get('value', remap)
        collapsed = remap[indices]
        a, b, c = collapsed.T
        keep = (a != b) & (a != c) & (b != c)
        assert 0 < keep.sum() < count, mesh.name
        if previous is not None:
            assert keep.sum() < previous.sum() and previous[keep].all(), mesh.name
        if name == 'Middle':
            output.extend(positions[collapsed].tobytes())
        else:
            mesh.attributes['Distant position'].data.foreach_get('vector', positions.ravel())
            output.extend(positions[indices].tobytes())
        output.extend(np.arange(count * 3, dtype='<u4').reshape(-1, 3)[keep].tobytes())
        return keep

    middle = level('Middle') if 'Middle vertex' in mesh.attributes else None
    distant = level('Distant', middle)
    return count, int(distant.sum()), int(middle.sum()) if middle is not None else 0


def gaze(skin):
    """Keep the mobile parts of the face in the same vertex order as the skin."""
    groups = {skin.vertex_groups[name].index for name in ('Head','Ear.L','Ear.R')}
    keys = skin.data.shape_keys.key_blocks
    head, eyes = [], []
    for v in skin.data.vertices:
        if not any(g.group in groups for g in v.groups):
            continue
        head.append(v.index)
        dx = keys['Look sideways'].data[v.index].co.x-v.co.x
        dz = keys['Look up'].data[v.index].co.z-v.co.z
        if dx or dz:
            eyes.append([v.index,round(dx,6),round(dz,6)])
    return dict(**GAZE,head=head,eyes=eyes,frames=[])


def ears(skin):
    """Each ear's vertices, its root and its turn on every frame, in the space of the Head pose bone.
    Leave the ears at rest in the rig, so they can keep their own time during held poses."""
    rig = skin.parent
    track = rig.animation_data.nla_tracks['Ears']
    curves = track.strips[0].action.layers[0].strips[0].channelbags[0].fcurves
    track.mute = True
    head = rig.data.bones['Head pose'].matrix_local.inverted()
    result = []
    for side in ('.L','.R'):
        bone = rig.pose.bones['Ear'+side]
        group = skin.vertex_groups[bone.name].index
        rest = head @ bone.bone.matrix_local
        axes = rest.to_quaternion()
        channels = [curves.find(bone.path_from_id('rotation_euler'), index=i) for i in range(3)]
        bone.rotation_euler = 0, 0, 0
        turns = []
        for f in range(1, int(track.strips[0].action_frame_end)):
            q = axes @ Euler([c.evaluate(f) for c in channels]).to_quaternion() @ axes.inverted()
            turns.append([round(v, 5) + 0. for v in (q.x, q.y, q.z, q.w)])
        result.append(dict(root=[round(v, 6) for v in rest.translation], turns=turns,
                           vertices=[v.index for v in skin.data.vertices if any(g.group==group for g in v.groups)]))
    return result


def packed_motion(mesh, samples, scale):
    """Store each moving vertex once per frame, shared by its flat-shaded faces."""
    assert np.abs(samples).max()*scale < 32767
    triangles = np.empty((len(mesh.loop_triangles), 3), np.int32)
    mesh.loop_triangles.foreach_get('vertices', triangles.ravel())
    output = triangles.tobytes() + np.rint(samples*scale).astype('<i2').tobytes()
    return output + bytes(-len(output) % 4)


def cascade(obj):
    mesh = obj.data
    # Absolute keys, evenly spaced in frames. The final key matches the basis,
    # though each bee may have taken the place of another. Export both ends.
    keys = mesh.shape_keys.key_blocks
    period, count, scale = len(keys)-1, len(mesh.vertices), 1024
    samples = np.empty((period+1, count, 3), np.float32)
    for i, points in enumerate(samples):
        keys[i].data.foreach_get('co', points.ravel())
    # About a millimetre, or four for the length of the river.
    while np.abs(samples).max()*scale >= 32767:
        scale //= 2
    matrix = np.array(obj.matrix_world)
    bounds = samples.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
    info = dict(fps=bpy.context.scene.render.fps/mesh['Frames per key'], period=period, vertices=count, scale=scale)
    # Steps from one key to the next compress far better than positions.
    samples = np.diff(np.rint(samples*scale), axis=0, prepend=0)/scale
    return info, packed_motion(mesh, samples, scale), bounds


def yoga(skin):
    """Sample Blender's volume-preserving skin once per rig key. Keep the ears and the
    two shape-key offsets separate so they still play during held poses."""
    scene = bpy.context.scene
    flow = skin.parent.animation_data.action
    poses = {m.name: m.frame-1 for m in flow.pose_markers}
    period = int(flow.frame_range[1]-flow.frame_range[0])
    step, scale = 3, 8192
    assert period % step == 0
    keys = skin.data.shape_keys
    curves = keys.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
    weights = [[round(curves.find(f'key_blocks["{name}"].value').evaluate(f), 5)
                for f in range(1, period+1)] for name in ('Inhale','Blink')]
    keys.animation_data.action = None
    inhale, blink = keys.key_blocks['Inhale'], keys.key_blocks['Blink']
    # Sample without a nearby viewer. Only the live web camera drives gaze.
    scene.camera = scene.objects['Atlas | orthographic']
    tracking, listening = gaze(skin), ears(skin)
    assert all(len(ear['turns']) == period for ear in listening)
    deps = bpy.context.evaluated_depsgraph_get()
    count = len(skin.data.vertices)
    samples = []
    for frame in range(1, period+1, step):
        for i, (inhale.value, blink.value) in enumerate([(0,0), (1,0), (0,1)]):
            scene.frame_set(frame)
            points = np.empty((count, 3), np.float32)
            skin.evaluated_get(deps).data.vertices.foreach_get('co', points.ravel())
            if i == 0:
                base = points
                head = skin.parent.pose.bones['Head pose'].matrix
                q = head.to_quaternion()
                tracking['frames'].append([round(v,7) for v in (*head.translation,q.x,q.y,q.z,q.w)])
            samples.append(points-base if i else base)
    inhale.value = blink.value = 0
    scene.frame_set(1)
    samples = np.array(samples)
    # Store the change since the previous sample. Breath and blink each follow their own.
    steps = np.rint(samples*scale)
    steps[3:] -= steps[:-3].copy()
    output = packed_motion(skin.data, steps/scale, scale)
    # Include the full reach of the stretches when building the clearance grid.
    bounds = np.vstack([samples[::3], samples[::3]+samples[1::3]]).reshape(-1, 3)
    bounds += np.array(skin.matrix_world.translation)
    info = dict(poses=poses, fps=scene.render.fps, period=period, step=step, scale=scale,
                vertices=count, inhale=weights[0], blink=weights[1], gaze=tracking, ears=listening)
    return info, output, bounds


RADIUS, CELL, REACH = 216, .5, 24  # Metres, metres per cell and cells
SLOPES = 1.35, 1.91  # Climb per cell width along an axis and a diagonal


def obstacles(groups):
    """Solid faces to cast rays at, and named vertices for thin branches and rails."""
    points, faces, names, canopy = [], [], [], []
    for mesh, objects in groups.items():
        if mesh.name.startswith(('Cumulus ', 'Meadow ', 'Mirror Lake')):
            continue
        if len(objects) == 1:
            matrix = objects[0].matrix_world
            base = len(points)
            points.extend(matrix @ v.co for v in mesh.vertices)
            faces.extend(tuple(base + i for i in t.vertices) for t in mesh.loop_triangles)
            names.append((mesh.name, len(mesh.vertices)))
        else:
            # Sample linked plants and rocks at their actual transformed vertices.
            xyz = np.array([(*v.co, 1) for v in mesh.vertices], dtype=np.float32)
            transforms = np.array([o.matrix_world for o in objects], dtype=np.float32)
            canopy.append((mesh.name, (transforms[:, :3] @ xyz.T).transpose(0, 2, 1).reshape(-1, 3)))
    bvh = BVHTree.FromPolygons(points, faces, all_triangles=True)
    solid = np.split(np.array(points, dtype=np.float32), np.cumsum([n for _, n in names])[:-1])
    return bvh, [*zip((name for name, _ in names), solid), *canopy]


def heights(bvh, vertices, columns, rows):
    """Flight floor in centimetres for a range of grid columns and rows. Cells
    closer than REACH to the edge of a smaller range may be too low."""
    axis = np.linspace(-RADIUS, RADIUS, int(2 * RADIUS / CELL) + 1)
    floor = np.array([[bvh.ray_cast((x, y, 350), (0, 0, -1))[0].z
                       for x in axis[columns.start:columns.stop]]
                      for y in axis[rows.start:rows.stop]], dtype=np.float32)
    np.maximum(floor, 0, out=floor)
    # Include narrow branches, rails and chimneys between vertical rays.
    x, y = np.rint((vertices[:, :2] + RADIUS) / CELL).astype(int).T
    x, y = x - columns.start, y - rows.start
    inside = (x >= 0) & (x < len(columns)) & (y >= 0) & (y < len(rows))
    np.maximum.at(floor, (y[inside], x[inside]), vertices[inside, 2])
    for _ in range(REACH):
        padded = np.pad(floor, 1)
        for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2), (0, 0), (0, 2), (2, 0), (2, 2)):
            drop = CELL * SLOPES[dx != 1 and dy != 1]
            np.maximum(floor, padded[dy:dy+len(rows), dx:dx+len(columns)] - drop, out=floor)
    return np.ceil((floor + 1.15) * 100).astype('<u2')


def clearance(groups, output, motion):
    """Half-metre grid. The camera climbs ahead of roofs, tree crowns and steep banks."""
    size = int(2 * RADIUS / CELL) + 1
    bvh, parts = obstacles(groups)
    vertices = np.vstack([motion, *(points for _, points in parts)])
    output.extend(heights(bvh, vertices, range(size), range(size)).tobytes())
    return dict(size=size, step=CELL)


def moving(scene):
    """One object for each animated mesh. Fish of a kind share theirs."""
    return list({obj.data: obj for obj in scene.objects if obj.type == 'MESH' and
                 obj.name.startswith(('Waterfall |', 'River |', 'Campfire | flames', 'Bees |', 'Highland |', 'Woodlot |', 'Lakeview |', 'Cottage |', 'Fish |'))}.values())


def swimming(scene):
    """Closed routes with the room at each point, and the fish on them in the order of their mesh's instances."""
    routes, swims = {}, defaultdict(list)
    for obj, route, (line, room, period), fish in released(scene):
        if route.name not in routes:
            routes[route.name] = dict(index=len(routes), period=period, points=[[round(v, 3) for v in (*p, share)] for p, share in zip(line, room)])
        swims[obj.data].append([routes[route.name]['index'], *(round(v, 5) for v in fish[1:])])
    return [dict(period=r['period'], points=r['points']) for r in routes.values()], swims


def linked(scene):
    """Objects grouped by the mesh they share."""
    deps = bpy.context.evaluated_depsgraph_get()
    groups = defaultdict(list)
    for obj in scene.objects:
        if obj.type == 'MESH' and obj.data.polygons:  # Omit the single-vertex gaze controls.
            if obj.find_armature():
                obj = obj.evaluated_get(deps)
            groups[obj.data].append(obj)
    return groups


def export():
    if not bpy.app.background:
        raise RuntimeError('Run in a separate background Blender process.')
    skin, = (obj for obj in bpy.context.scene.objects if obj.type=='MESH' and obj.find_armature())
    with alone(skin):
        info, samples, bounds = yoga(skin)
    loops = {obj.data: cascade(obj) for obj in moving(bpy.context.scene)}
    groups = linked(bpy.context.scene)

    routes, swims = swimming(bpy.context.scene)

    data, meshes = bytearray(), []
    grid = clearance(groups, data, np.vstack([bounds, *(reach for _, _, reach in loops.values())]))
    occlusion = prop_occlusion(groups)
    for mesh, objects in sorted(groups.items(), key=lambda item: item[0].name):
        water = mesh.name.startswith('Mirror Lake')
        colors = tints(objects)
        count, distant, middle = triangles(mesh, data, water, colors is not None, occlusion.get(mesh))
        for obj in objects:
            data.extend(np.asarray(obj.matrix_world.transposed(), dtype='<f4').tobytes())
        meshes.append(dict(name=mesh.name, count=count, distant=distant, instances=len(objects)))
        if mesh in occlusion:
            meshes[-1]['occlusion'] = True
        if 'Rim weight' in mesh.attributes:
            meshes[-1]['rim'] = True
        if middle:
            meshes[-1]['middle'] = middle
        if colors:
            meshes[-1]['tinted'] = True
            data.extend(colors)
        if 'Lamps' in mesh:
            meshes[-1]['lamps'] = np.array(mesh['Lamps']).reshape(-1,8).round(4).tolist()
        if mesh in swims:
            meshes[-1]['swim'] = swims[mesh]
        if water:
            meshes[-1]['waterVertices'] = len(mesh.vertices)
        if mesh.name == skin.data.name:
            meshes[-1]['yoga'] = info
            data.extend(samples)
        if mesh in loops:
            meshes[-1]['cascade'], motion, _ = loops[mesh]
            data.extend(motion)
    header = json.dumps(dict(grid=grid, routes=routes, meshes=meshes), separators=(',', ':')).encode()
    # Align the float arrays following the uint16 height grid.
    header += b' ' * (-(len(header) + grid['size']**2 * 2) % 4)
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_bytes(gzip.compress(struct.pack('<I', len(header)) + header + data, mtime=0))
    print(f'{len(meshes)} meshes, {sum(m["instances"] for m in meshes)} objects, '
          f'{OUTPUT.stat().st_size:,} bytes written to {OUTPUT}')


if __name__ == '__main__':
    export()
