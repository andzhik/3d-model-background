"""Check the saved flyover workspace in a separate Blender process."""
from collections import Counter
from math import isfinite
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from valley.yoga import PERIOD, POSES, BLINKS


def check_lemur(scene):
    rig, = (o for o in scene.objects if o.type=='ARMATURE')
    skin, = rig.children
    assert skin.find_armature()==rig and rig.data.pose_position=='POSE'
    for v in skin.data.vertices:
        assert abs(sum(g.weight for g in v.groups)-1)<1e-5, v.index
    flow = rig.animation_data.action
    assert flow.name=='Yoga | Flow'
    for label,frame in POSES.items():
        scene.frame_set(frame)
        expected = [b.tail.copy() for b in rig.pose.bones]
        rig.animation_data.action = bpy.data.actions['Yoga | '+label]
        scene.frame_set(frame+51)
        assert all((v-b.tail).length<.0001 for v,b in zip(expected,rig.pose.bones)), label
        rig.animation_data.action = flow
    scene.frame_set(scene.timeline_markers['Lotus Point'].frame)
    leg_faces = {}
    for side in ('.L','.R'):
        arm = rig.data.bones['Arm'+side]
        direction = (arm.tail_local-arm.head_local).normalized()
        shin = rig.data.bones['Shin'+side]
        assert abs(direction.x)>.9999
        assert (shin.tail_local-shin.head_local).normalized().z<-.9999
        assert rig.pose.bones['Hand'+side].head.z < rig.pose.bones['Chest'].head.z
        assert rig.pose.bones['Foot'+side].head.x*direction.x < 0
        for pair in [('Arm','Forearm'),('Forearm','Hand')]:
            groups = {skin.vertex_groups[n+side].index for n in pair}
            assert sum({g.group for g in v.groups}==groups for v in skin.data.vertices)==8
        leg = {skin.vertex_groups[n+side].index for n in ('Thigh','Shin')}
        shared = [v for v in skin.data.vertices if {g.group for g in v.groups}==leg]
        assert sum(all(g.weight==.5 for g in v.groups) for v in shared)==8, side
        indices = {v.index for v in skin.data.vertices if all(g.group in leg for g in v.groups)}
        leg_faces[side] = [tuple(p.vertices) for p in skin.data.polygons
                           if indices.issuperset(p.vertices)]
    length = sum(b.length for b in rig.data.bones if b.name.startswith('Tail.'))
    assert 3<length<3.2 and -1.15<rig.pose.bones['Tail.21'].tail.y<-1
    deps = bpy.context.evaluated_depsgraph_get()
    posed = skin.evaluated_get(deps)
    for mesh in (skin.data,posed.data):
        assert all(isfinite(x) for v in mesh.vertices for x in v.co)
        assert abs(min(v.co.z for v in mesh.vertices))<.002
        assert all(p.area>1e-10 for p in mesh.polygons)
    print(f'Rest and {len(POSES)} holds checked, {len(rig.data.bones)} bones, '
          f'{len(skin.data.polygons)} triangles, normalized weights and shared wrist/elbow/knee rings.')
    keys = skin.data.shape_keys.key_blocks
    radius = 0
    for f in range(1,PERIOD+2):
        scene.frame_set(f)
        bones = rig.pose.bones
        if f in BLINKS:
            assert keys['Blink'].value>.99
        if f==1:
            assert keys['Inhale'].value<.01 and bones['Head'].head.z>2.5
            assert bones['Hand.L'].head.z<bones['Chest'].head.z
        if f==49:
            assert keys['Inhale'].value>.99 and keys['Blink'].value<.01
        if f==POSES['Upward salute']:
            assert all(bones['Hand'+s].head.z>bones['Head'].tail.z for s in ('.L','.R'))
        if f==POSES['Bend left']:
            assert bones['Head'].head.x>.2
        if f==POSES['Bend right']:
            assert bones['Head'].head.x<-.2
        verts = [v.co.copy() for v in skin.evaluated_get(deps).data.vertices]
        # Check each bent leg separately. The two legs cross in Lotus.
        for side,faces in leg_faces.items():
            tree = BVHTree.FromPolygons(verts,faces,all_triangles=True)
            for i,j in tree.overlap(tree):
                assert set(faces[i]).intersection(faces[j]), ('Leg folds through itself',side,f,i,j)
        assert -.002<min(v.z for v in verts)<.01, f
        radius = max(radius,max(v.length for v in verts))
        if f==1:
            first = verts
        else:
            assert max((p-q).length for p,q in zip(previous,verts))<.4, f
        previous = verts
    assert max((p-q).length for p,q in zip(first,verts))<.0001
    print(f'{PERIOD} frames of grounded, looping motion with blinks and breathing. '
          'No leg self-intersections.')
    return skin,radius


def check_framing(scene,skin,eyes,channels):
    # Test the actual skin against all four image edges for the whole hold.
    frame = scene.camera.data.view_frame(scene=scene)
    right,top = max(v.x/-v.z for v in frame),max(v.y/-v.z for v in frame)
    angles = [channels.find('rotation_euler',index=i) for i in range(3)]
    deps = bpy.context.evaluated_depsgraph_get()
    first = scene.timeline_markers['Lotus Point'].frame
    for f in range(first,first+5*scene.render.fps+1):
        scene.frame_set(f)
        posed = skin.evaluated_get(deps)
        eye = eyes[f-scene.frame_start]
        view = Euler(tuple(c.evaluate(f) for c in angles)).to_matrix().transposed()
        for vert in posed.data.vertices:
            v = posed.matrix_world @ vert.co
            x,y,z = view @ (v-eye)
            assert abs(x)<-z*right and abs(y)<-z*top, (f,v)
    print(f'Entire lemur inside the flight camera for five seconds from {first}.')


def check_water(scene):
    lake, = (o for o in scene.objects if o.name.startswith('Mirror Lake'))
    mesh = lake.data
    assert all(p.normal.z>0 and .05<p.area<.8 for p in mesh.polygons)
    assert len({tuple(c.color_srgb) for c in mesh.color_attributes['Tint'].data})==1
    shader = next(n for n in lake.active_material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    opacity = shader.inputs['Alpha'].links[0].from_node
    assert 0<opacity.inputs['To Min'].default_value<1
    assert opacity.inputs['Value'].links[0].from_node.type=='FRESNEL'
    def heights(frame):
        scene.frame_set(frame)
        obj = lake.evaluated_get(bpy.context.evaluated_depsgraph_get())
        result = []
        for base,v in zip(mesh.vertices,obj.data.vertices,strict=True):
            assert base.co.z==0 and base.co.xy==v.co.xy and abs(v.co.z)<.04
            result.append(v.co.z)
        return result
    original = scene.frame_current
    start = heights(scene.frame_start)
    next_frame = heights(scene.frame_start+1)
    later = heights(scene.frame_start+2*scene.render.fps)
    end = heights(scene.frame_end)
    scene.frame_set(original)
    assert max(abs(a-b) for a,b in zip(start,next_frame))<.002
    assert max(abs(a-b) for a,b in zip(start,later))>.01
    assert max(abs(a-b) for a,b in zip(start,end))<1e-5
    print(f'{len(mesh.polygons)} consistent, translucent water facets. Slow vertical waves loop.')


def check_shallows(scene,terrain):
    group = scene.collection.children['12  |  Riverbed & lake shallows']
    counts = Counter()
    for obj in group.objects:
        x,y,z = obj.location
        hit,p,*_ = terrain.ray_cast((x,y,350),(0,0,-1))
        assert hit and abs(p.z-z)<.002, (obj.name,p.z,z)
        points = [obj.matrix_world @ v.co for v in obj.data.vertices]
        assert max(v.z for v in points)<-.04, obj.name
        region = 'tarn' if y<-110 else 'river' if y<55 else 'lake'
        counts[region,obj.data.name.split()[0]] += 1
    for region in ('river','lake','tarn'):
        for kind in ('Granite','Driftwood','Pondweed'):
            assert counts[region,kind]>0, (region,kind)
        print(region, {k:n for (area,k),n in counts.items() if area==region})
    print(f'{len(group.objects)} riverbed objects grounded and below the lowest trough.')


def check_mine(scene,terrain,objects):
    frame = next(o for o in objects if o.name.startswith('Mine | timber'))
    glass = next(o for o in objects if o.name.startswith('Mine | lantern'))
    place = frame.matrix_world
    def cast(a,b):
        """First surface between two points, in the local axes of the mine."""
        a,b = place@Vector(a),place@Vector(b)
        hit,p,_,_,obj,_ = scene.ray_cast(bpy.context.evaluated_depsgraph_get(),
                                         a,(b-a).normalized(),distance=(b-a).length)
        return (place.inverted()@p,obj) if hit else (None,None)
    # Walk in from the lane at head height, clear past the second timber set.
    for y in (-.7,0,.7):
        p,_ = cast((6,y,1.2),(-9,y,1.2))
        assert p and p.x<-4, p
    # The lane meets the floor. Solid rock or timber on every other side.
    for x in (2.8,1.2,0,-1,-3):
        p,_ = cast((x,0,1.2),(x,0,-1))
        assert p and abs(p.z)<.13, (x,p)
    for x in (1.2,0,-1,-3):
        for side in ((x,-4,1.2),(x,4,1.2),(x,0,5)):
            assert cast((x,0,1.2),side)[0], (x,side)
    lamp = sum((v.co for v in glass.data.vertices),Vector())/len(glass.data.vertices)
    assert 0<lamp.x<1.5 and abs(lamp.y)<1 and 1.5<lamp.z<2.4, lamp
    # Seen past the lintel from the edge of the flying area, 190 x 205 m.
    seen = 0
    for y in range(-125,-79,5):
        eye = Vector((-190*(1-(y/205)**2)**.5,y,0))
        eye.z = terrain.ray_cast((eye.x,y,350),(0,0,-1))[1].z+5
        seen += cast(place.inverted()@eye,lamp)[1]==glass
    assert seen>=4, seen
    print(f'Mine is open past the second timber set. Lantern seen from {seen} of 10 boundary points.')


def check(scene):
    check_water(scene)
    skin,reach = check_lemur(scene)
    objects = [o for o in scene.objects if o.type=='MESH']
    terrain = next(o for o in objects if o.name.startswith('Watershed'))
    check_shallows(scene,terrain)
    check_mine(scene,terrain,objects)
    uses = Counter(o.data for o in objects)
    for mesh in uses:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        if mesh.name.startswith('Mirror Lake'):
            # The surface is open only where its perimeter runs under dry land.
            assert all(v.link_faces for v in bm.verts)
            assert all(e.is_contiguous or e.is_boundary for e in bm.edges)
            for v in bm.verts:
                if v.is_boundary:
                    hit,p,*_ = terrain.ray_cast((*v.co.xy,350),(0,0,-1))
                    assert hit and p.z>.04, v.co
        else:
            assert all(edge.is_contiguous for edge in bm.edges), mesh.name
        assert all(face.calc_area()>1e-10 for face in bm.faces), mesh.name
        bm.free()
    print(f'{len(objects)} meshes from {len(uses)} unique data blocks')
    tree_names = ('Fir ','Aspen ','Maple ')
    for prefix in [tree_names,('Granite ',),('Cumulus ',),('Driftwood ',),('Pondweed ',)]:
        counts = [n for mesh,n in uses.items() if mesh.name.startswith(prefix)]
        assert len(counts)>1 and min(counts)>1
        print(f'{prefix}: {sum(counts)} instances, {len(counts)} variants')

    for o in objects:
        if o.data.name.startswith(tree_names):
            x,y,z = o.location
            hit,p,*_ = terrain.ray_cast((x,y,350),(0,0,-1))
            assert hit and abs(p.z-z)<.002, (o.name,p.z,z)

    # Unparented camera. Evaluate the actual Blender curves
    # without changing frames or recomputing the full dependency graph.
    cam = scene.camera
    assert not cam.parent and not cam.constraints
    channels = cam.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
    frames = range(scene.frame_start,scene.frame_end+1)
    locations = [channels.find('location',index=i) for i in range(3)]
    eyes = [Vector(tuple(c.evaluate(f) for c in locations)) for f in frames]
    check_framing(scene,skin,eyes,channels)
    line = KDTree(len(eyes))
    for f,p in zip(frames,eyes):
        line.insert(p,f)
    line.balance()
    # The entire moving character fits inside this sphere for the whole cycle.
    distance,at = min(((eye-skin.matrix_world.translation).length-reach,f)
                      for eye,f in zip(eyes,frames))
    # Only static meshes within 10 m of the camera need exact tests.
    vertices,faces = [],[]
    for obj in objects:
        if obj==skin:
            continue
        matrix = obj.matrix_world
        radius = max((matrix.to_3x3()@Vector(p)).length for p in obj.bound_box)
        if line.find(matrix.translation)[2] > radius + 10:
            continue
        start = len(vertices)
        vertices.extend(matrix@v.co for v in obj.data.vertices)
        faces.extend(tuple(start+i for i in poly.vertices) for poly in obj.data.polygons)
    world = BVHTree.FromPolygons(vertices,faces)
    closest,frame = min((world.find_nearest(p)[3],f) for p,f in zip(eyes,frames))
    print(f'{len(eyes)} frames. Scenery clearance {closest:.2f} m at {frame}. '
          f'Lemur clearance at least {distance:.2f} m at {at}.')
    step = max((b-a).length for a,b in zip(eyes,eyes[1:]))
    # The BVH includes the flat water basis. Allow for the highest crest.
    assert closest>step+cam.data.clip_start+.04, (closest,step)
    assert distance>step+cam.data.clip_start, (distance,step)
    print('All tree roots grounded. Camera path clear.')


if __name__=='__main__':
    check(bpy.context.scene)
