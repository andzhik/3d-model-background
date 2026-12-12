"""Check the saved flyover workspace in a separate Blender process."""
from collections import Counter

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def check(scene):
    objects = [o for o in scene.objects if o.type=='MESH']
    uses = Counter(o.data for o in objects)
    for mesh in uses:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        if not mesh.name.startswith(('Mirror Lake','Sun flecks')):
            assert all(edge.is_contiguous for edge in bm.edges), mesh.name
        assert all(face.calc_area()>1e-10 for face in bm.faces), mesh.name
        bm.free()
    print(f'{len(objects)} meshes from {len(uses)} unique data blocks')
    tree_names = ('Fir ','Aspen ','Maple ')
    for prefix in [tree_names,('Granite ',),('Cumulus ',)]:
        counts = [n for mesh,n in uses.items() if mesh.name.startswith(prefix)]
        assert len(counts)>1 and min(counts)>1
        print(f'{prefix}: {sum(counts)} instances, {len(counts)} variants')

    terrain = next(o for o in objects if o.name.startswith('Watershed'))
    for o in objects:
        if o.data.name.startswith(tree_names):
            x,y,z = o.location
            hit,p,*_ = terrain.ray_cast((x,y,350),(0,0,-1))
            assert hit and abs(p.z-z)<.002, (o.name,p.z,z)

    # Static landscape, unparented camera. Evaluate the actual Blender curves
    # without changing frames or recomputing the full dependency graph.
    cam = scene.camera
    assert not cam.parent and not cam.constraints
    channels = cam.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
    frames = range(scene.frame_start,scene.frame_end+1)
    locations = [channels.find('location',index=i) for i in range(3)]
    eyes = [Vector(tuple(c.evaluate(f) for c in locations)) for f in frames]
    line = KDTree(len(eyes))
    for f,p in zip(frames,eyes):
        line.insert(p,f)
    line.balance()
    # Only meshes that can get within 10 m of the camera need exact tests.
    vertices,faces = [],[]
    for obj in objects:
        matrix = obj.matrix_world
        radius = max((matrix.to_3x3()@Vector(p)).length for p in obj.bound_box)
        if line.find(matrix.translation)[2] > radius + 10:
            continue
        start = len(vertices)
        vertices.extend(matrix@v.co for v in obj.data.vertices)
        faces.extend(tuple(start+i for i in poly.vertices) for poly in obj.data.polygons)
    world = BVHTree.FromPolygons(vertices,faces)
    closest,frame = min((world.find_nearest(p)[3],f) for p,f in zip(eyes,frames))
    print(f'{len(eyes)} frames. Minimum clearance {closest:.2f} m at {frame}.')
    step = max((b-a).length for a,b in zip(eyes,eyes[1:]))
    assert closest>step+cam.data.clip_start, (closest,step)
    print('All tree roots grounded. Camera path clear.')


if __name__=='__main__':
    check(bpy.context.scene)
