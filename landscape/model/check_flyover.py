"""Check the saved flyover workspace in a separate Blender process."""
from collections import Counter
from math import atan2, ceil, cos, degrees, hypot, isfinite, radians, sin, tau
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from valley import apiary, cottage, fish, lakeview, meadow, river, well, woodlot
from valley.daylight import SUN
from valley.geometry import alone
from valley.lemur import DIGITS
from valley.library import TREES
from valley.terrain import BELL, BENCH, BEND, CART, EMBER, FOOT, FORK, HONEY, LANDING, SITES, WEST, samples
from valley.yoga import EARS, PERIOD, POSES, BLINKS


def check_sunlight(scene):
    light, = (o for o in scene.objects if o.type=='LIGHT' and o.data.type=='SUN')
    disc, = (n for n in scene.world.node_tree.nodes if getattr(n,'operation',None)=='DISTANCE')
    # World texture normals point back toward the viewer. Local -Z emits light.
    sky = -Vector(disc.inputs[1].default_value)
    source = light.matrix_world.to_quaternion() @ Vector((0,0,1))
    assert sky.z>0 and (sky-SUN).length<1e-6, sky
    x,z,negative_y = scene.display.light_direction
    assert (Vector((x,-negative_y,z))-sky).length<1e-6
    assert light.data.use_shadow and light.data.energy>0
    assert source.z>0
    # Project a metre-high post onto level ground along the actual cast ray.
    expected = -sky.xy/sky.z
    shadow = -source.xy/source.z
    assert (shadow-expected).length<.001, (shadow,expected)
    print(f'Sun and shadow agree. A 1 m post casts a {shadow.length:.2f} m shadow on level ground.')


def lotus_border(scene,skin):
    """Test the planted border in the same local coordinates as the moving skin."""
    vertices,faces = [],[]
    local = skin.matrix_world.inverted()
    for obj in scene.collection.children['10  |  Lotus Point'].objects:
        if obj.name=='Lotus Point | rose granite':
            continue  # The feet and tail rest on this surface.
        matrix = local @ obj.matrix_world
        start = len(vertices)
        vertices.extend(matrix @ v.co for v in obj.data.vertices)
        faces.extend(tuple(start+i for i in tri.vertices) for tri in obj.data.loop_triangles)
    return BVHTree.FromPolygons(vertices,faces,all_triangles=True)


def center_of_mass(points,triangles):
    """Weigh the closed skin as a solid of even density."""
    a,b,c = (points[triangles[:,i]] for i in range(3))
    volume = np.einsum('ij,ij->i',a,np.cross(b,c))
    return ((a+b+c)/4*volume[:,None]).sum(0)/volume.sum()


def facing(rig,name):
    """The way a joint faces. The viewer is at -y."""
    turn = rig.pose.bones[name].matrix @ rig.data.bones[name].matrix_local.inverted()
    return turn.to_quaternion() @ Vector((0,-1,0))


def check_new_holds(scene,rig):
    """The shapes that tell the standing poses apart."""
    bones = rig.pose.bones
    def pose(label):
        scene.frame_set(POSES[label])
        return {n:bones[n].head.copy() for n in
                [j+s for s in ('.L','.R') for j in ('Arm','Hand','Thigh','Shin','Foot')]+['Head']}
    def flex(p,side):
        return degrees((p['Shin'+side]-p['Thigh'+side]).angle(p['Foot'+side]-p['Shin'+side]))

    mountain = pose('Mountain')
    tree = pose('Tree')
    assert tree['Foot.R'].z>.7 and tree['Foot.L'].z<.08
    assert tree['Shin.R'].x<tree['Thigh.R'].x-.45, 'The raised knee opens to the side'
    assert flex(tree,'.L')<20<100<flex(tree,'.R')
    assert min(tree['Hand.L'].z,tree['Hand.R'].z)>tree['Head'].z+.3
    chair = pose('Chair')
    assert .35<mountain['Head'].z-chair['Head'].z
    assert all(70<flex(chair,s)<110 for s in ('.L','.R'))
    first = pose('Warrior I')
    ahead = facing(rig,'Chest')
    assert ahead.x<-.85 and min(first['Hand.L'].z,first['Hand.R'].z)>first['Head'].z+.3
    second = pose('Warrior II')
    assert facing(rig,'Chest').y<-.95 and facing(rig,'Head pose').x<-.9
    for p in (first,second):
        assert abs(p['Shin.R'].x-p['Foot.R'].x)<.12, 'The front knee stacks over the ankle'
        assert flex(p,'.L')<25<50<flex(p,'.R')
    for side in ('.L','.R'):
        assert (first['Foot'+side]-second['Foot'+side]).length<.001, 'Both feet stay down between the warriors'
        assert abs(second['Hand'+side].z-second['Arm'+side].z)<.1
    assert second['Hand.L'].x-second['Hand.R'].x>1.9
    print('Tree, Chair, Warrior I and Warrior II hold their shapes.')


def check_steps(steps):
    """Follow the weight through the flow. Each step has the height of the hips above the
    seat, the center of mass, the flex of both knees, three turns and the points of both feet."""
    for side in ('.L','.R'):
        flex = np.array([s['flex'][side] for s in steps])
        rate = np.diff(flex)
        assert flex.min()>8, ('Knee locks straight',side,flex.argmin()+1)
        assert np.abs(rate).max()<6, ('Knee bends too fast',side,np.abs(rate).argmax()+1)
        assert np.abs(np.diff(rate)).max()<4.5, ('Knee pops',side,np.abs(np.diff(rate)).argmax()+1)
    for name in steps[0]['turns']:
        speed = [degrees(a['turns'][name].rotation_difference(b['turns'][name]).angle)
                 for a,b in zip(steps,steps[1:])]
        assert max(speed)<2.5, ('Turns abruptly',name,speed.index(max(speed))+1,max(speed))
    slip,sway = 0,0
    for f,(a,b) in enumerate(zip(steps,steps[1:]),1):
        if min(a['hips'],b['hips'])<.15:
            continue  # Seated. The feet are free to cross.
        planted = []
        for side in ('.L','.R'):
            p,q = a['feet'][side],b['feet'][side]
            contact = (p[:,2]<.003)&(q[:,2]<.003)
            if contact.any():
                planted.append(side)
                slide = np.linalg.norm((q-p)[contact,:2],axis=1).max()
                assert slide<.003, ('Supporting foot slides',side,f,slide)
                slip = max(slip,slide)
        assert planted, ('Both feet leave the ground',f)
        if len(planted)==1:
            sole = a['feet'][planted[0]][:,:2]
            center = a['mass'][:2]
            over = float(np.linalg.norm(np.maximum(0,np.maximum(sole.min(0)-center,center-sole.max(0)))))
            # The Tree balances over its foot. A walking step can lean towards its landing.
            tree = POSES['Bend right']+60<f<POSES['Chair']-40
            assert over<(.01 if tree else .3), ('Off balance',f,over)
            sway = max(sway,over)
    print(f'Planted feet slide less than {slip*1000:.1f} mm. The Tree balances over its standing foot '
          f'and steps lean up to {sway:.2f} m. Knees and torso move without a jolt.')


def finger_parts(rig,skin):
    """Check how each finger is jointed and skinned. Return the faces of the palms and fingers."""
    names = {g.index:g.name for g in skin.vertex_groups}
    weights = [{names[g.group]:g.weight for g in v.groups} for v in skin.data.vertices]
    def faces_for(vertices):
        return [tuple(p.vertices) for p in skin.data.polygons if vertices.issuperset(p.vertices)]

    palms,digits = {},{}
    for side in ('.L','.R'):
        hand = rig.data.bones['Hand'+side]
        volar = hand.matrix_local.to_3x3().col[2]
        digits[side],inside = {},set()
        for name in DIGITS:
            chain = [f'{name} {j}{side}' for j in (1,2,3)]
            for parent,joint in zip([hand.name,*chain],chain):
                bone = rig.data.bones[joint]
                assert bone.parent.name==parent and bone.use_deform
                assert sum(w=={parent:.5,joint:.5} for w in weights)==6, ('Knuckle is not shared evenly',joint)
                # Local Z faces out of the palm, so a positive turn about X curls the finger in.
                assert bone.matrix_local.to_3x3().col[2].dot(volar)>.4, ('Bone roll',joint)
            own = {i for i,w in enumerate(weights) if not w.keys().isdisjoint(chain)}
            # The cap behind the base moves with the palm.
            closed = own.union(*(p.vertices for p in skin.data.polygons if not own.isdisjoint(p.vertices)))
            inside |= closed
            digits[side][name] = dict(faces=faces_for(closed),tip=max(own),
                                      outer=faces_for({i for i in own if chain[0] not in weights[i]}))
        assert len(hand.children_recursive)==3*len(DIGITS)
        palms[side] = faces_for({i for i,w in enumerate(weights) if w.keys()<={hand.name,'Forearm'+side}}-inside)
    return palms,digits


def volume(points,faces):
    a,b,c = (points[np.array(faces)[:,i]] for i in range(3))
    return abs(np.einsum('ij,ij->i',a,np.cross(b,c)).sum())/6


def check_fingers(verts,palms,digits,sizes,f):
    """Fingers stay apart, whole and rooted in the palm. Return the gap from thumb to index."""
    points,gaps = np.array(verts),{}
    for side,fingers in digits.items():
        trees = {name:BVHTree.FromPolygons(verts,d['faces'],all_triangles=True) for name,d in fingers.items()}
        palm = BVHTree.FromPolygons(verts,palms[side],all_triangles=True)
        for name,d in fingers.items():
            faces = d['faces']
            for other in trees:
                assert other==name or not trees[name].overlap(trees[other]), ('Fingers intersect',name,other,side,f)
            for i,j in trees[name].overlap(trees[name]):
                assert set(faces[i]).intersection(faces[j]), ('Finger folds through itself',name,side,f)
            assert palm.overlap(trees[name]), ('Finger leaves the palm',name,side,f)
            outer = BVHTree.FromPolygons(verts,d['outer'],all_triangles=True)
            assert not palm.overlap(outer), ('Finger through palm',name,side,f)
            size = volume(points,faces)/sizes[side][name]
            assert .8<size<1.1, ('Finger collapses',name,side,f,size)
        gaps[side] = min(trees[a].find_nearest(verts[i])[3] for a,b in [('Thumb','Index'),('Index','Thumb')]
                         for face in fingers[b]['faces'] for i in face)
    return gaps


def check_gestures(scene,rig,skin,digits):
    """Open hands in Mountain, a loop in Lotus and joints that turn one at a time."""
    bones = rig.pose.bones
    deps = bpy.context.evaluated_depsgraph_get()
    def points():
        return [v.co.copy() for v in skin.evaluated_get(deps).data.vertices]
    def curl(name,side):
        chain = [bones['Hand'+side],*(bones[f'{name} {j}{side}'] for j in (1,2,3))]
        return sum(degrees(a.vector.angle(b.vector)) for a,b in zip(chain,chain[1:]))

    for label in ('Mountain','Lotus'):
        scene.frame_set(POSES[label])
        verts = points()
        for side,fingers in digits.items():
            curls = [curl(name,side) for name in DIGITS if name!='Thumb']
            apart = (verts[fingers['Thumb']['tip']]-verts[fingers['Index']['tip']]).length
            if label=='Mountain':
                assert all(30<c<85 for c in curls) and apart>.1, ('Hand is not relaxed',side,curls,apart)
                # The palms open towards the viewer.
                assert bones['Hand'+side].matrix.col[2].y<-.9, side
                continue
            assert curls[0]>140 and max(curls[1:])<125 and apart<.04, ('No loop',side,curls,apart)
            faces = fingers['Thumb']['faces']+fingers['Index']['faces']
            center = sum((bones[n+side].head for n in ('Thumb 2','Thumb 3','Index 2','Index 3')),Vector())/4
            hole = BVHTree.FromPolygons(verts,faces,all_triangles=True).find_nearest(center)[3]
            assert hole>.02, ('The loop is too small to see through',side,hole)

    # Turn each joint of the open hand by itself, as an animator would.
    scene.frame_set(POSES['Mountain'])
    before = points()
    for side,fingers in digits.items():
        for name,d in fingers.items():
            own = {i for face in d['faces'] for i in face}
            for j in (1,2,3):
                bone = bones[f'{name} {j}{side}']
                kept,volar = bone.rotation_quaternion.copy(),bone.matrix.col[2].to_3d()
                bone.rotation_quaternion = kept @ Quaternion((1,0,0),radians(25))
                bpy.context.view_layer.update()
                shift = [q-p for p,q in zip(before,points())]
                bone.rotation_quaternion = kept
                assert all(v.length<1e-5 for i,v in enumerate(shift) if i not in own), ('Moves its neighbors',bone.name)
                assert shift[d['tip']].dot(volar)>.01, ('Curls away from the palm',bone.name)
    scene.frame_set(POSES['Mountain'])
    print(f'{sum(map(len,digits.values()))} digits with three joints each. Every joint turns on its own and curls into the palm. '
          'The hands are open in Mountain and make a loop in Lotus.')


def check_lemur(scene):
    rig, = (o for o in scene.objects if o.type=='ARMATURE')
    skin, = rig.children
    assert skin.find_armature()==rig and rig.data.pose_position=='POSE'
    for v in skin.data.vertices:
        assert abs(sum(g.weight for g in v.groups)-1)<1e-5, v.index
    flow = rig.animation_data.action
    assert flow.name=='Yoga | Flow'
    # Flight loops with the flow and arrives in Lotus.
    assert (scene.frame_end-scene.frame_start)%PERIOD==0
    assert (scene.timeline_markers['Lotus Point'].frame-1)%PERIOD+1==POSES['Lotus']
    # The ears keep moving in a hold. See check_ears.
    held = [b for b in rig.pose.bones if not b.name.startswith('Ear')]
    for label,frame in POSES.items():
        scene.frame_set(frame)
        expected = [b.tail.copy() for b in held]
        rig.animation_data.action = bpy.data.actions['Yoga | '+label]
        scene.frame_set(frame+51)
        assert all((v-b.tail).length<.0001 for v,b in zip(expected,held)), label
        rig.animation_data.action = flow
    scene.frame_set(scene.timeline_markers['Lotus Point'].frame)
    def faces_for(groups):
        indices = {v.index for v in skin.data.vertices if all(g.group in groups for g in v.groups)}
        return [tuple(p.vertices) for p in skin.data.polygons if indices.issuperset(p.vertices)]

    limbs,feet,hands = {},{},{}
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
        limbs['Leg'+side] = faces_for(leg)
        limbs['Arm'+side] = faces_for({skin.vertex_groups[n+side].index
                                       for n in ('Arm','Forearm','Hand')})
        feet[side] = faces_for({skin.vertex_groups['Foot'+side].index})
    palms,digits = finger_parts(rig,skin)
    for side,fingers in digits.items():
        hands[side] = palms[side]+[face for d in fingers.values() for face in d['faces']]
    body = {'Torso':('Pelvis','Spine','Chest','Neck'),'Head':('Head','Ear.L','Ear.R'),
            # The first links leave the pelvis between the thighs.
            'Tail':[f'Tail.{i:02}' for i in range(5,22)]}
    body = {name:faces_for({skin.vertex_groups[n].index for n in joints}) for name,joints in body.items()}
    sole = {side:sorted({i for face in faces for i in face}) for side,faces in feet.items()}
    triangles = np.array([p.vertices for p in skin.data.polygons])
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
    check_new_holds(scene,rig)
    check_gestures(scene,rig,skin,digits)
    flat = np.array([v.co for v in skin.data.vertices])
    sizes = {side:{name:volume(flat,d['faces']) for name,d in fingers.items()} for side,fingers in digits.items()}
    gaps = []
    border = lotus_border(scene,skin)
    radius,steps = 0,[]
    seat = rig.data.bones['Pelvis'].head_local.z-1.2444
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
        assert not border.overlap(BVHTree.FromObject(skin,deps)), ('Lotus Point border intersects lemur',f)
        # Test the continuous skin at the elbows, wrists and knees, then
        # check the long toes against the other foot and leg as they cross.
        trees = {}
        for name,faces in limbs.items():
            tree = BVHTree.FromPolygons(verts,faces,all_triangles=True)
            trees[name] = tree
            for i,j in tree.overlap(tree):
                assert set(faces[i]).intersection(faces[j]), ('Skin folds through itself',name,f,i,j)
        for side,other in [('.L','.R'),('.R','.L')]:
            foot = BVHTree.FromPolygons(verts,feet[side],all_triangles=True)
            trees['Foot'+side] = foot
            assert not foot.overlap(trees['Leg'+other]), ('Toes through leg',side,f)
            low = min(verts[i].z for i in sole[side])
            assert -.002<low, ('Sole clearance',side,f,low)
        assert not trees['Foot.L'].overlap(trees['Foot.R']), ('Feet intersect',f)
        for name,faces in body.items():
            trees[name] = BVHTree.FromPolygons(verts,faces,all_triangles=True)
        hips = bones['Pelvis'].head.z-seat
        gaps.append(check_fingers(verts,palms,digits,sizes,f))
        both = [BVHTree.FromPolygons(verts,hands[side],all_triangles=True) for side in ('.L','.R')]
        assert not both[0].overlap(both[1]), ('Hands meet',f)
        for side,hand in zip(('.L','.R'),both):
            fingers = [face for d in digits[side].values() for face in d['faces']]
            fingers = BVHTree.FromPolygons(verts,fingers,all_triangles=True)
            for name in ('Leg.L','Leg.R','Foot.L','Foot.R','Tail'):
                assert not fingers.overlap(trees[name]), ('Fingers through body',side,name,f)
            # The right palm rests on the thigh in Lotus.
            for name in ['Torso','Head']+(['Leg.L','Leg.R'] if hips>.05 else []):
                assert not hand.overlap(trees[name]), ('Hand through body',side,name,f)
            for name in ('Leg','Foot'):
                assert not trees['Tail'].overlap(trees[name+side]), ('Tail through leg',name+side,f)
            assert not trees['Foot'+side].overlap(trees['Torso']), ('Foot through body',side,f)
        if f==POSES['Tree']:
            gap = min(trees['Leg.L'].find_nearest(verts[i])[3] for i in sole['.R'])
            assert gap<.02, ('The raised foot rests on the calf',gap)
        points = np.array(verts)
        steps.append(dict(hips=hips,mass=center_of_mass(points,triangles),
                          flex={s:degrees((bones['Shin'+s].head-bones['Thigh'+s].head).angle(
                              bones['Foot'+s].head-bones['Shin'+s].head)) for s in ('.L','.R')},
                          turns={n:bones[n].matrix.to_quaternion() for n in ('Pelvis','Chest','Head pose')},
                          feet={s:points[i] for s,i in sole.items()}))
        assert -.002<min(v.z for v in verts)<.01, f
        radius = max(radius,max(v.length for v in verts))
        if f==1:
            first = verts
        else:
            assert max((p-q).length for p,q in zip(previous,verts))<.4, f
        previous = verts
    assert max((p-q).length for p,q in zip(first,verts))<.0001
    check_steps(steps)
    # The fingertips touch while Flight stays at Lotus Point, up to the rise.
    for side in ('.L','.R'):
        closed = [f for f,gap in enumerate(gaps,1) if gap[side]<.001]
        hold = range(POSES['Lotus'],POSES['Lotus']+31)
        assert set(hold)<=set(closed), ('Thumb and index do not touch in Lotus',side,max(gaps[f-1][side] for f in hold))
        assert len(closed)==closed[-1]-closed[0]+1, ('The loop reopens',side,closed)
    print(f'Thumb and index touch over frames {closed[0]}-{closed[-1]}, at most 1 mm apart. '
          'Fingers never cross, fold, thin out or come away from the palm.')
    print(f'{PERIOD} frames of grounded, looping motion with blinks and breathing. '
          'Lemur clears the Lotus Point planting and stones. '
          'No limb passes through itself, the body or the tail. The feet cross cleanly.')
    return skin,radius


def check_gaze(scene,skin):
    rig = skin.parent
    flight = scene.camera
    scout = scene.objects['Scout | free flight']
    start = scout.location.copy()
    scene.camera = scout
    keys = skin.data.shape_keys.key_blocks
    eyes = [i for i,p in enumerate(keys['Blink'].data)
            if p.co.y-keys['Basis'].data[i].co.y > .03]
    head = rig.pose.bones['Head']
    def eye_points():
        verts = skin.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices
        local = head.matrix.inverted()
        return [local @ verts[i].co for i in eyes]

    for label,frame in [*POSES.items(),('Blink',BLINKS[0])]:
        scene.frame_set(frame)
        base = head.matrix.copy()
        rest = eye_points()
        hands = [rig.pose.bones['Hand'+s].tail.copy() for s in ('.L','.R')]
        for side in (-1,1):
            scout.location = rig.matrix_world @ base @ Vector((side*5,.16,4))
            scene.frame_set(frame)
            turn = base.inverted() @ head.matrix
            assert .42 < side*turn.col[2].x <= .5, (label,side,turn)
            assert turn.to_quaternion().angle <= radians(30.01)
            assert (head.head-base.translation).length < 1e-5
            shifts = [p-q for p,q in zip(eye_points(),rest)]
            if label=='Blink':
                assert max(v.length for v in shifts)<1e-5
            else:
                assert all(.001 < side*v.x < .01 for v in shifts), label
            for s,hand in zip(('.L','.R'),hands):
                assert (rig.pose.bones['Hand'+s].tail-hand).length < 1e-5
        scout.location = start
    # Move Scout during playback. The eyes should acquire a new target
    # before the head, including when the target crosses to the other side.
    scene.frame_set(1)
    base = rig.matrix_world @ rig.pose.bones['Head pose'].matrix
    for d in (20.1,19):
        scout.location = base @ Vector((.6*d,.156,.8*d))
        scene.frame_set(1)
        if d>20:
            assert abs(head.rotation_euler.y)<1e-5 and abs(keys['Look sideways'].value)<1e-5
        else:
            assert radians(.2)<head.rotation_euler.y<radians(1) and keys['Look sideways'].value>.01
    previous = head.rotation_euler.y
    for frame in range(2,31):
        side = 1 if frame<16 else -1
        scout.location = base @ Vector((5*side,.156,4))
        if frame==16:
            # Mouse moves can update the view layer between playback frames.
            bpy.context.view_layer.update()
            assert abs(head.rotation_euler.y-previous)<1e-5, 'Head snapped between frames'
        scene.frame_set(frame)
        yaw = head.rotation_euler.y
        assert abs(yaw-previous)<=radians(55.01)/scene.render.fps, (frame,previous,yaw)
        if frame in (3,17):
            assert side*keys['Look sideways'].value>.4 and side*yaw<radians(6)
        if frame==15:
            assert yaw>radians(20)
        previous = yaw

    # Sweep across the entire moving figure, including entry to and exit
    # from Lotus. Measure the added turn independently of the underlying pose.
    for i in range(PERIOD+1):
        x = 4*sin(tau*i/PERIOD)
        scout.location = rig.location+Vector((x,-5,3.8))
        scene.frame_set(i+1)
        # The warriors look along the front leg, so measure from where the head points.
        aim = (rig.matrix_world @ rig.pose.bones['Head pose'].matrix).inverted() @ scout.location
        yaw = atan2(aim.x,aim.z)
        angles = Vector((head.rotation_euler.y,-head.rotation_euler.x))
        assert angles.length<=radians(30.01) and abs(angles.y)<=radians(11.01)
        if i:
            assert (angles-last).length<=radians(55.01)/scene.render.fps, i+1
        if abs(yaw)>radians(24) and aim.z>.5*aim.length:
            side = 1 if yaw>0 else -1
            assert side*angles.x>radians(6), i+1
            if keys['Blink'].value==0:
                assert side*keys['Look sideways'].value>.25, i+1
        if i+1==POSES['Lotus']:
            assert angles.y>radians(8) and keys['Look up'].value>.5
        last = angles
    scout.location = start
    scene.camera = flight
    scene.frame_set(1)
    print('Gaze fades in at 20 m. Eyes lead a turn limited to 30 degrees and 55 degrees/s through the flow. '
          f'Hands stay put in all {len(POSES)} poses and the eyelids close.')


def ear_turns(rig):
    """How far each ear has turned from rest, seen from the head."""
    turns = {}
    for side in ('.L','.R'):
        bone = rig.pose.bones['Ear'+side]
        rest = bone.parent.bone.matrix_local.inverted() @ bone.bone.matrix_local
        seen = bone.parent.matrix.inverted() @ bone.matrix
        assert bone.parent.name=='Head' and (seen.translation-rest.translation).length<1e-5, side
        turns[side] = rest.to_quaternion().rotation_difference(seen.to_quaternion())
    return turns


def inside(tree,p):
    """Count the closed surfaces between a point and the sky."""
    way,crossings = Vector((.123,.456,.8815)).normalized(),0
    while (hit := tree.ray_cast(p,way))[0]:
        p,crossings = hit[0]+way*1e-5,crossings+1
    return crossings%2==1


def check_ears(scene):
    """The ears flick and turn by themselves in the flow and every hold, rooted in the fur and clear of the arms."""
    rig, = (o for o in scene.objects if o.type=='ARMATURE')
    skin, = rig.children
    flow,flight = rig.animation_data.action,scene.camera
    scout = scene.objects['Scout | free flight']
    start = scout.location.copy()
    names = {g.index:g.name for g in skin.vertex_groups}
    joints = [[names[g.group] for g in v.groups] for v in skin.data.vertices]
    def part(*prefixes):
        own = {i for i,w in enumerate(joints) if all(n.startswith(prefixes) for n in w)}
        return sorted(own),[tuple(p.vertices) for p in skin.data.polygons if own.issuperset(p.vertices)]
    def watch(side):
        """Stand in front of the lemur, or far overhead where the head stays neutral."""
        scout.location = (0,0,400) if side is None else rig.matrix_world @ rig.pose.bones['Head pose'].matrix @ Vector((side,.156,4))
    ears = {side:part('Ear'+side) for side in ('.L','.R')}
    _,skull = part('Head')
    _,arms = part('Arm','Forearm','Hand',*DIGITS)
    def surfaces(faces,*where):
        """Return the posed vertices and the tree for these faces after checking the ears against the arms."""
        verts = [v.co.copy() for v in skin.evaluated_get(deps).data.vertices]
        arm = BVHTree.FromPolygons(verts,arms,all_triangles=True)
        for side,(_,own) in ears.items():
            assert not arm.overlap(BVHTree.FromPolygons(verts,own,all_triangles=True)), ('Ear through arm',side,*where)
        return verts,BVHTree.FromPolygons(verts,faces,all_triangles=True)

    scene.camera = scout
    with alone(rig,scout):
        deps = bpy.context.evaluated_depsgraph_get()
        turns,rooted,depth = [],None,1
        for view in (None,-5,5):
            for f in range(1,PERIOD+2):
                if view and all(turns[f-1][s].angle<radians(.1) for s in ears):
                    continue
                watch(view)
                scene.frame_set(f)
                now = ear_turns(rig)
                if view:
                    assert all(now[s].rotation_difference(turns[f-1][s]).angle<1e-3 for s in ears), ('Ears follow the gaze',f)
                    surfaces(skull,'flow',view,f)
                    continue
                turns.append(now)
                verts,head = surfaces(skull,'flow',view,f)
                buried = {i:inside(head,verts[i]) for own,_ in ears.values() for i in own}
                rooted = rooted or buried
                assert sum(rooted.values())==10 and buried==rooted, ('Ear through head',f)
                depth = min(depth,*(head.find_nearest(verts[i])[3] for i in buried))
        assert depth>.004, ('The root of an ear almost shows',depth)

        # Every movement can fall in any hold, wherever the viewer is. Look at the second cycle.
        peaks = sorted({f for keys in EARS.values() for f,pose in keys if any(pose)})
        for label in POSES:
            rig.animation_data.action = bpy.data.actions['Yoga | '+label]
            for view in (None,-5,-2,2,5):
                scene.frame_set(PERIOD)
                watch(view)
                for f in peaks:
                    scene.frame_set(PERIOD+f)
                    now = ear_turns(rig)
                    assert all(now[s].rotation_difference(turns[f-1][s]).angle<1e-3 for s in ears), ('Ears stop in a hold',label,f)
                    surfaces(skull,label,view,f)
    rig.animation_data.action = flow
    scene.camera,scout.location = flight,start
    scene.frame_set(1)

    angles = {side:np.degrees([t[side].angle for t in turns]) for side in ears}
    moving = {side:a>.1 for side,a in angles.items()}
    starts = {}
    for side,a in angles.items():
        assert max(a[0],a[-1])<.01, ('The loop snaps',side)
        speed = max(degrees(p[side].rotation_difference(q[side]).angle) for p,q in zip(turns,turns[1:]))
        assert speed<14 and 15<a.max()<28, ('Ears move too far or fast',side,speed,a.max())
        edges = np.flatnonzero(np.diff(moving[side].astype(int)))
        spans = edges[1::2]-edges[::2]
        assert len(spans)>5 and spans.min()<12 and spans.max()>40, ('Mix flicks and turns',side,spans)
        starts[side] = edges[::2]
        assert np.ptp(np.diff(starts[side]))>60, ('The ears keep a beat',side,starts[side])
    left,right = moving.values()
    assert min((left&~right).sum(),(right&~left).sum())>100 and not set(starts['.L']).intersection(starts['.R'])
    assert (~left&~right).mean()>.3, 'The ears never rest'
    print(f'Left ear moves {len(starts[".L"])} times and right ear {len(starts[".R"])} times in {PERIOD} frames, each by itself '
          f'and in all {len(POSES)} holds. Up to {max(a.max() for a in angles.values()):.0f} degrees, '
          f'with {depth*1000:.0f} mm to spare at the root. They clear the arms wherever the viewer stands.')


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


def connected(mesh,start):
    """Follow mesh edges from a vertex. Detached spray cannot bridge a gap."""
    edges = [[] for v in mesh.vertices]
    for edge in mesh.edges:
        a,b = edge.vertices
        edges[a].append(b)
        edges[b].append(a)
    todo,sheet = [start],set()
    while todo:
        i = todo.pop()
        if i not in sheet:
            sheet.add(i)
            todo.extend(edges[i])
    return sheet


def check_river(scene,terrain):
    stream, = (o for o in scene.objects if o.name.startswith('River |'))
    jet, = (o for o in scene.objects if o.name.startswith('Waterfall |'))
    mesh,at = stream.data,stream.matrix_world.translation
    line = river.Course()
    sections = river.rows(line)
    # Eleven points across the surface, 21 in the falls, and two below each row.
    sizes = [river.columns(line,i)+2 for i in sections]
    ends = np.cumsum(sizes)
    owner = np.repeat(sections,sizes)
    sheet = connected(mesh,0)
    assert sheet==set(range(ends[-1]))
    keys = [np.array([v.co for v in key.data]) for key in mesh.shape_keys.key_blocks]
    assert abs(keys[0]-keys[-1]).max()<.001
    assert (scene.frame_end-scene.frame_start)%((len(keys)-1)*mesh['Frames per key'])==0
    faces = [tuple(t.vertices) for t in mesh.loop_triangles if t.vertices[0] in sheet]
    shore = lambda p: terrain.ray_cast((p[0],p[1],350),(0,0,-1))[1].z
    for k,points in enumerate(keys):
        surface = BVHTree.FromPolygons([Vector(p) for p in points[:ends[-1]]],faces,all_triangles=True)
        for a,b in surface.overlap(surface):
            assert set(faces[a]).intersection(faces[b]), ('Folded river',k,owner[faces[a][0]])
        # The surface of each row, at the same eleven places.
        world = [(points[end-size:end-2]+at)[::(size-3)//10] for end,size in zip(ends,sizes)]
        middle = np.array([row[5] for row in world])
        assert np.diff(middle[:,2]).max()<.13, ('Uphill',k,middle[np.diff(middle[:,2]).argmax()])
        for row,i in zip(world,sections):
            if line.falling[i]:
                # The water clears the rock behind it.
                for p in row[1:10]:
                    assert shore(p)<p[2], ('Rock through a fall',k,i,p,shore(p))
            if line.falling[i] or line.s[-1]-line.s[i]<3.5:
                continue
            for p in (row[0],row[10]):
                assert shore(p)>p[2]-.02, ('Dry edge',k,i,p,shore(p))
            if i<20:
                continue  # The back of the tarn runs in under its bank.
            for p in row[3:8:2]:
                assert shore(p)<p[2], ('Ground above the water',k,i,p,shore(p))
    # Beyond the flying area it starts high. Here it ends inside the pool.
    start,end = world[0],world[-1]
    assert start[:,0].max()<-250 and start[:,2].min()>60
    local = jet.matrix_world.inverted()
    for p in end:
        x,y,z = local@Vector(p)
        hit,q,*_ = jet.ray_cast((x,y,14),(0,0,-1))
        assert hit and q.z>z, (p,q)
    high,low = line.level[line.lip],line.level[line.foot]
    assert high-low>7
    for lip,foot,above,below in line.falls:
        assert above-below>2 and line.level[foot]<=below+.001, (lip,above,below)
        assert foot<min([b for b,*_ in line.falls if b>lip],default=len(line.s)), ('No pool',lip)
    # Nothing grows in the water.
    group = scene.collection.children['14  |  South Tarn falls']
    own = {o.name for o in group.objects}
    plants = [o for o in scene.objects if o.type=='MESH' and o.data.users>1 and o.location.z>0
              and o.name not in own and not o.data.name.startswith('Fish')]
    gap = line.margin([o.location.xy for o in plants])[0].min()
    assert gap>.8, gap
    # Both tiers of the upper fall show above the lower fall from over the tarn.
    deps = bpy.context.evaluated_depsgraph_get()
    for lip,_,above,_ in line.falls[-2:]:
        x,y = line.plan[lip+5]
        for eye in ((-6,-150,30),(6,-164,33)):
            ray = Vector((x,y,above-1.6))-Vector(eye)
            hit = scene.ray_cast(deps,eye,ray.normalized())
            assert hit[4]==stream, (lip,eye,hit[4])
    print(f'{line.s[-1]:.0f} m of river runs downhill from outside the map into the pool, without folds or dry '
          f'edges in {len(keys)-1} keys. Upper fall {high-low:.1f} m. Nearest plant {gap:.1f} m from the water.')


def check_waterfall(scene,terrain):
    jet, = (o for o in scene.objects if o.name.startswith('Waterfall |'))
    lake, = (o for o in scene.objects if o.name.startswith('Mirror Lake'))
    site = jet.matrix_world
    assert site.translation.y < -110
    sheet = connected(jet.data,max(jet.data.vertices,key=lambda v:v.co.y).index)
    faces = [tuple(t.vertices) for t in jet.data.loop_triangles if t.vertices[0] in sheet]
    deps = bpy.context.evaluated_depsgraph_get()
    original = scene.frame_current
    period = len(jet.data.shape_keys.key_blocks)-1
    assert (scene.frame_end-scene.frame_start)%period==0
    for frame in range(1,period+2):
        scene.frame_set(frame)
        points = [v.co.copy() for v in jet.evaluated_get(deps).data.vertices]
        surface = BVHTree.FromPolygons(points,faces,all_triangles=True)
        for a,b in surface.overlap(surface):
            assert set(faces[a]).intersection(faces[b]), ('Folded waterfall',frame,a,b)
        foot = [site@points[i] for i in sheet if points[i].z<-.04]
        assert foot and max(points[i].z for i in sheet)>10
        for p in foot:
            assert terrain.ray_cast((*p.xy,350),(0,0,-1))[1].z<-.04
            assert lake.ray_cast((*p.xy,1),(0,0,-1))[0]
        if frame==1:
            start = points
        else:
            assert any(2<a.z<8 and b.z<a.z-.2 for a,b in zip(previous,points)), frame
            assert any(a.z<.8 and b.z>a.z+.045 for a,b in zip(previous,points)), frame
        previous = points
    assert max((b-a).length for a,b in zip(start,points))<.001
    # Sightlines from above the pool and from just above the lake.
    views = [((0,y,24),(0,y,0)) for y in (13,1)]
    views += [((0,-24,1.3),(0,y,z)) for y,z in ((-4,.2),(-3,5),(-1,9))]
    for eye,aim in views:
        a,b = site@Vector(eye),site@Vector(aim)
        assert scene.ray_cast(deps,a,(b-a).normalized())[4]==jet, aim
    scene.frame_set(original)
    print(f'Waterfall visible from above and water level. Continuous sheet, falling streaks '
          f'and splash checked over {period} frames.')


def check_campfire(scene):
    fire, = (o for o in scene.objects if o.name.startswith('Campfire | flames'))
    lamp, = (o for o in scene.objects if o.type=='LIGHT' and o.data.type=='POINT')
    camp, = (o for o in scene.objects if o.name.startswith('Ember Cove |'))
    site = Vector(EMBER)
    assert (lamp.location-site).xy.length<.01 and .5<lamp.location.z-site.z<1
    deps = bpy.context.evaluated_depsgraph_get()
    original = scene.frame_current
    period = len(fire.data.shape_keys.key_blocks)-1
    assert (scene.frame_end-scene.frame_start)%period==0
    energy = set()
    for frame in range(1,period+2):
        scene.frame_set(frame)
        points = [fire.matrix_world@v.co-site for v in fire.evaluated_get(deps).data.vertices]
        energy.add(round(lamp.evaluated_get(deps).data.energy,2))
        # Flames stay within the stones. Only sparks climb past the lid.
        assert min(p.z for p in points)>.05
        assert all(p.xy.length<.95 for p in points if p.z<1.3), frame
        assert 1.3<max(p.z for p in points)<2.7, frame
        if frame==1:
            start = points
        else:
            assert max((b-a).length for a,b in zip(previous,points))>.02, frame
        previous = points
    assert max((b-a).length for a,b in zip(start,points))<.001
    assert len(energy)>period/3 and min(energy)>50
    # The kettle can be seen from the browser's landing view.
    eye,aim = Vector((6.45,-122.4,4.08)),site+Vector((0,0,1.08))
    hit,point,_,_,obj,_ = scene.ray_cast(deps,eye,(aim-eye).normalized())
    assert hit and obj==camp and (point-aim).length<.5, (obj,point)
    scene.frame_set(original)
    print(f'Campfire loops over {period} frames inside its stones. Kettle visible on arrival.')


def check_apiary(scene):
    bees, = (o for o in scene.objects if o.name.startswith('Bees |'))
    hives, = (o for o in scene.objects if o.name.startswith('Honey Hill |'))
    deps = bpy.context.evaluated_depsgraph_get()
    original = scene.frame_current
    period = len(bees.data.shape_keys.key_blocks)-1
    assert (scene.frame_end-scene.frame_start)%period==0
    count = sum(n for _,n,_ in apiary.routes())
    size,rest = divmod(len(bees.data.vertices),count)
    assert not rest
    solid = BVHTree.FromPolygons([v.co for v in hives.data.vertices],
                                 [tuple(p.vertices) for p in hives.data.polygons])
    doors = [Vector(apiary.door(name)[0]) for name in apiary.HIVES]
    doors.append(Vector((*apiary.SKEP,.5)))

    def centres(key):
        points = [bees.matrix_world@p.co-Vector(HONEY) for p in key.data]
        return [sum(points[i:i+size],Vector())/size for i in range(0,len(points),size)]

    first = previous = centres(bees.data.shape_keys.key_blocks[0])
    for key in bees.data.shape_keys.key_blocks[1:]:
        now = centres(key)
        for p,q in zip(previous,now):
            assert q.xy.length<6 and .4<q.z<2.6, (key.name,q)
            step = q-p
            assert step.length<.2, (key.name,p,q)
            # Bees pass through the painted doorways and nothing else.
            if step.length>1e-5:
                hit = solid.ray_cast(p,step.normalized(),step.length)[0]
                assert not hit or min((hit-d).length for d in doors)<.7, (key.name,hit)
        previous = now
    # Each bee ends the loop where another began.
    matches = {min(range(count),key=lambda i:(first[i]-p).length) for p in previous}
    assert len(matches)==count
    assert all(min((p-q).length for q in first)<.001 for p in previous)
    starts = []
    for frame in (1,period+1):
        scene.frame_set(frame)
        starts.append([v.co.copy() for v in bees.evaluated_get(deps).data.vertices])
    assert max((a-b).length for a,b in zip(*starts))<.001
    # Every hive front can be seen from the browser's landing view.
    eye = Vector((68,15.45,9.43))
    for name,(x,y,yaw,_) in apiary.HIVES.items():
        aim = Vector(HONEY)+Vector((x+.5*sin(yaw),y-.5*cos(yaw),.92))
        hit,point,_,_,obj,_ = scene.ray_cast(deps,eye,(aim-eye).normalized())
        assert hit and obj==hives and (point-aim).length<.2, (name,obj,point)
    scene.frame_set(original)
    print(f'{count} bees loop over {period} frames, entering only by the doors. All four hives visible on arrival.')


def check_cattle(scene):
    herd, = (o for o in scene.objects if o.name.startswith('Highland |'))
    props, = (o for o in scene.objects if o.name.startswith('Bell Meadow |'))
    deps = bpy.context.evaluated_depsgraph_get()
    original = scene.frame_current
    keys = herd.data.shape_keys.key_blocks
    period = (len(keys)-1)*herd.data['Frames per key']
    assert (scene.frame_end-scene.frame_start)%period==0
    route = [p-Vector(BELL).xy for p in samples(FOOT,.2)]
    route = [p for p in route if p.length<9]
    previous = start = [p.co.copy() for p in keys[0].data]
    moved = [0]*len(start)
    for key in keys[1:]:
        now = [p.co.copy() for p in key.data]
        for i,(p,q) in enumerate(zip(previous,now)):
            step = (q-p).length
            moved[i] = max(moved[i],step)
            # Ripples and splashes shrink away before they start again.
            assert step<(.36 if p.z<.9 and p.y>2 else .24), (key.name,i,p,q)
            # Neither the horns nor the butterflies fly out over the path.
            assert min((r-q.xy).length for r in route)>.55, (key.name,q)
        previous = now
    assert max((a-b).length for a,b in zip(start,previous))<1e-5
    assert sum(m>.004 for m in moved)>.6*len(moved)
    # Butterflies pass the faces, the coat and the timber without touching.
    solid = BVHTree.FromPolygons([v.co for v in props.data.vertices],
                                 [tuple(p.vertices) for p in props.data.polygons])
    small = meadow.CALF@meadow.CALF_HEAD
    noses = [meadow.HEAD@Vector((0,.8,0)),small@Vector((0,.5,0))]
    for i in range(len(meadow.FLIGHTS)):
        for k in range(len(keys)-1):
            p = meadow.butterfly(i,k*meadow.PERIOD/(len(keys)-1))[0]
            assert solid.find_nearest(p)[3]>.12 and min((p-q).length for q in noses)>.3, (i,k,p)
    # The timeline plays the same loop from the first frame to the last.
    ends = []
    for frame in (1,period+1):
        scene.frame_set(frame)
        ends.append([v.co.copy() for v in herd.evaluated_get(deps).data.vertices])
    assert max((a-b).length for a,b in zip(*ends))<1e-4
    # Both noses and the sign can be seen from the browser's landing view.
    eye,site = Vector((32.45,6.7,5.09)),Vector(BELL)
    for frame in (1,1+period//3,1+2*period//3):
        scene.frame_set(frame)
        t = (frame-1)/scene.render.fps
        for name,p,target,reach in [('cow',meadow.nod(t)@meadow.HEAD@Vector((0,.82,.02)),herd,.15),
                                    ('calf',meadow.look(t)@small@Vector((0,.5,.02)),herd,.15),
                                    ('sign',Vector((-2.44,.56,.9)),props,.2)]:
            aim = site+p
            hit,point,_,_,obj,_ = scene.ray_cast(deps,eye,(aim-eye).normalized())
            assert hit and obj==target and (point-aim).length<reach, (name,frame,obj,point-site)
    scene.frame_set(original)
    print(f'Cow, calf and spring loop over {period} frames clear of the footpath. Both faces visible on arrival.')


def check_woodlot(scene):
    """The shed and trees leave the work area in sight. The loop is seamless,
    the woodpecker's beak meets the rail and nothing else touches the props."""
    props, = (o for o in scene.objects if o.name.startswith("Woodcutter's Bend |"))
    live, = (o for o in scene.objects if o.name.startswith('Woodlot |'))
    deps = bpy.context.evaluated_depsgraph_get()
    original = scene.frame_current
    keys = live.data.shape_keys.key_blocks
    step = live.data['Frames per key']
    period = (len(keys)-1)*step
    assert (scene.frame_end-scene.frame_start)%period==0
    parts = woodlot.bustle()[0].parts
    leaves = {start for start,_,_ in parts[-len(woodlot.LEAVES):]}
    assert parts[-1][1]==len(live.data.vertices)
    solid = BVHTree.FromPolygons([v.co for v in props.data.vertices],
                                 [tuple(p.vertices) for p in props.data.polygons])
    previous = start = [p.co.copy() for p in keys[0].data]
    for i,key in enumerate(keys[1:],1):
        now = [p.co.copy() for p in key.data]
        for a,b,_ in parts:
            points = now[a:b]
            if a in leaves:
                # A leaf returns to the roof only while it is too small to see.
                if (points[0]-points[2]).length<.01:
                    continue
                assert min(p.z for p in points)>.02, (key.name,points)
            assert max((p-q).length for p,q in zip(previous[a:b],points))<.3, (key.name,a)
        for a,b,_ in parts[-len(woodlot.LEAVES)-len(woodlot.FLIGHTS):]:
            assert min(solid.find_nearest(p)[3] for p in now[a:b])>.01, (key.name,a)
        previous = now
    assert max((a-b).length for a,b in zip(start,previous))<1e-4
    ends = []
    for frame in (1,period+1):
        scene.frame_set(frame)
        ends.append([v.co.copy() for v in live.evaluated_get(deps).data.vertices])
    assert max((a-b).length for a,b in zip(*ends))<1e-4
    for begin,_ in woodlot.TAPS:
        t = begin+1/6
        tip = woodlot.peer(t)@woodlot.BEAK
        beak = min((p.co for p in keys[round(t*scene.render.fps/step)].data),key=lambda p: (p-tip).length)
        assert (beak-tip).length<.01 and abs(beak.z-woodlot.RAIL.z)<.02, (t,tip,beak)
    # The work area and the moving parts can be seen from the browser's landing view.
    eye = Vector((-46.5,-13,11.65))
    glow = Vector((2.63,.263,1.54))
    for frame in (1,1+period//3,1+2*period//3):
        scene.frame_set(frame)
        t = (frame-1)/scene.render.fps
        for name,p,target in [('axes on gable',(0,.3,2.52),props),('cart hub',(-.64,-1.05,.57),props),
                              ('axe head',(1.15,-1.21,1.02),props),
                              ('woodpecker',woodlot.crouch(t)@Vector((.02,0,.19)),live),
                              ('lantern',woodlot.sway(t)@glow,live)]:
            aim = Vector(BEND)+Vector(p)
            hit,point,_,face,obj,_ = scene.ray_cast(deps,eye,(aim-eye).normalized())
            assert hit and obj==target and (point-aim).length<.19, (name,frame,obj,point)
            if name=='lantern':
                assert live.data.polygons[face].material_index==1
    scene.frame_set(original)
    print(f"Woodpecker, lantern, butterflies and leaves loop over {period} frames at Woodcutter's Bend. Axe and cart visible on arrival.")


def check_lakeview(scene):
    """The evening loop is seamless and clear of the props. The cat keeps to the
    arm of the bench. The low sun and the furnishings show on arrival."""
    props, = (o for o in scene.objects if o.name.startswith('Lakeview Bench |'))
    live, = (o for o in scene.objects if o.name.startswith('Lakeview |'))
    deps = bpy.context.evaluated_depsgraph_get()
    original = scene.frame_current
    keys = live.data.shape_keys.key_blocks
    period = (len(keys)-1)*live.data['Frames per key']
    assert (scene.frame_end-scene.frame_start)%period==0
    herd,_,starts = lakeview.bustle()
    assert len(herd.m.v)==len(live.data.vertices)
    solid = BVHTree.FromPolygons([v.co for v in props.data.vertices],
                                 [tuple(p.vertices) for p in props.data.polygons])
    def clear(p):
        return solid.find_nearest(p)[3]>.01
    previous = start = [p.co.copy() for p in keys[0].data]
    ends = [lakeview.wire(u).x for u in (0,1)]
    for key in keys[1:]:
        now = [p.co.copy() for p in key.data]
        assert max((p-q).length for p,q in zip(previous,now))<.15, key.name
        body,tail = now[:starts['tail']],now[starts['tail']:starts['lights']]
        # The paws rest on the arm. Only the tail hangs below it, and swings free.
        assert -.001<min(p.z for p in body)-lakeview.ARM<.012, key.name
        assert all(clear(p) for p in tail if p.z<lakeview.ARM), key.name
        lights = now[starts['lights']:starts['lantern']]
        assert all(clear(p) for p in lights if ends[0]+.02<p.x<ends[1]-.02), key.name
        lantern = now[starts['lantern']:starts['steam']]
        assert all(clear(p) for p in lantern if p.z<lakeview.HOOK.z-.1), key.name
        assert all(clear(p) for p in now[starts['steam']:]), key.name
        previous = now
    assert max((a-b).length for a,b in zip(start,previous))<1e-4
    # From the browser's landing view, throughout the loop.
    eye,site = Vector((-3.13,34.75,3.55)),Vector(BENCH)
    heart = Vector((0,lakeview.lean(.985),.985))
    for frame in range(1,period+1,period//8):
        scene.frame_set(frame)
        t = (frame-1)/scene.render.fps
        assert not scene.ray_cast(deps,eye,SUN)[0], frame
        # Daylight through the heart sawn out of the back
        d = site+heart-eye
        hit,point,_,_,obj,_ = scene.ray_cast(deps,eye,d.normalized())
        assert hit and obj!=live and (point-eye).length>d.length+.3, (frame,obj,point)
        for name,p,target in [('cat',lakeview.gaze(t)@lakeview.CAT@Vector((0,.068,.44)),live),
                              ('lantern',lakeview.sway(t)@(lakeview.HOOK-Vector((0,0,.3))),live),
                              ('teapot',lakeview.STUMP+Vector((.05,.09,.08)),props),
                              ('throw',(.62,lakeview.lean(.9)-.1,.9),props)]:
            aim = site+Vector(p)
            hit,point,_,_,obj,_ = scene.ray_cast(deps,eye,(aim-eye).normalized())
            assert hit and obj==target and (point-aim).length<.16, (name,frame,obj,point)
    scene.frame_set(original)
    print(f'Cat, lights, steam and fireflies loop over {period} frames at Lakeview Bench. Sun, tea and throw visible on arrival.')


def check_fish(scene,terrain):
    """Every fish stays under the waves and clear of the bed, rocks, piles and
    each other for its whole route. Residents loop. Travelers cross the valley."""
    shoal = fish.released(scene)
    bed = BVHTree.FromPolygons([terrain.matrix_world@v.co for v in terrain.data.vertices],
                               [tuple(p.vertices) for p in terrain.data.polygons])
    water = fish.Water(bed,fish.submerged(scene))
    # The drivers and the shared formula agree, also past the end of the timeline.
    original = scene.frame_current
    with alone(shoal[0][0]):
        deps = bpy.context.evaluated_depsgraph_get()
        for frame in (1,2,430,901,scene.frame_end,9000):
            scene.frame_set(frame)
            for obj,_,route,f in shoal:
                p,heading = fish.locate(route,f,(frame-1)/scene.render.fps)
                matrix = obj.evaluated_get(deps).matrix_world
                facing = matrix.to_3x3().col[0].normalized()
                assert (matrix.translation-p).length<.03, (obj.name,frame,matrix.translation,p)
                assert facing.dot(Vector((cos(heading),sin(heading),0)))>.995, (obj.name,frame)
        scene.frame_set(original)
    travelers = [s for s in shoal if s[1].name=='Fish route | Tour']
    for obj,curve,route,f in shoal:
        line,_,period = route
        flight = (scene.frame_end-scene.frame_start)/scene.render.fps
        length = fish.length_of(line)
        assert .25<length/period<1.2, (obj.name,length/period)
        if curve.name!='Fish route | Tour':
            assert abs(flight/period-round(flight/period))<1e-6, obj.name
        steps = ceil(length/.5)
        for k in range(steps):
            p,heading = fish.locate(route,f,period*k/steps)
            assert p.z+.18*f.length<-.05, (obj.name,p)
            ahead = Vector((cos(heading),sin(heading),0))*f.length
            for s in (-.4,.4):
                assert water.gap(p+ahead*s)>.1*f.length, (obj.name,p+ahead*s)
    ys = [p.y for p in travelers[0][2].line]
    assert min(ys)<-165 and max(ys)>165
    # Schools stay in a cluster, except on the way through a narrow gap.
    schools = {}
    for _,curve,route,f in shoal:
        schools.setdefault((curve.name,f.phase),(route,[]))[1].append(f)
    schools = {k:v for k,v in schools.items() if len(v[1])>1}
    assert len(schools)==17
    together = {}
    for name,(route,group) in schools.items():
        shapes = []
        for k in range(200):
            spots = [fish.locate(route,f,route.period*k/200)[0].xy for f in group]
            across = max((a-b).length for a in spots for b in spots)
            shapes.append(across/sum(f.length for f in group))
        together[name] = sum(s<.75 for s in shapes)/len(shapes)
        assert together[name]>.9 and max(shapes)<1, (name,together[name],max(shapes))
    # Travelers pass over the residents and each other for a whole tour.
    closest = 9
    for t in range(0,ceil(travelers[0][2].period),3):
        spots = [fish.locate(route,f,t)[0] for _,_,route,f in shoal]
        tree = KDTree(len(spots))
        for i,p in enumerate(spots):
            tree.insert(p,i)
        tree.balance()
        for i,p in enumerate(spots):
            for q,j,d in tree.find_range(p,.5):
                if i<j:
                    # Side by side, or one body passing over the other.
                    closest,both = min(closest,d),shoal[i][3].length+shoal[j][3].length
                    assert d>.17*both or abs(p.z-q.z)>.11*both, (t,shoal[i][0].name,shoal[j][0].name,d)
    for mesh in {s[0].data for s in shoal}:
        keys = mesh.shape_keys.key_blocks
        assert max((a.co-b.co).length for a,b in zip(keys[0].data,keys[-1].data))<1e-5, mesh.name
    print(f'{len(shoal)} fish swim clear of the bed, the props and each other, at least {closest:.2f} m apart. '
          f'{len(schools)} schools stay gathered for at least {min(together.values()):.0%} of the way. '
          f'{len(travelers)} tour from the tarn to the north lake in {travelers[0][2].period/60:.0f} minutes.')


def check_cottage(scene,terrain):
    """The settled roof covers the walls, the footing reaches the ground and
    the smoke loops from the pot without touching the chimney or the tiles."""
    site = Vector(cottage.ORIGIN)
    group, = (c for c in bpy.data.collections if c.name.startswith('Chalet |'))
    live, = (o for o in scene.objects if o.name.startswith('Cottage |'))
    vertices,faces,owner = [],[],[]
    for o in group.objects:
        if o==live:
            continue
        start = len(vertices)
        vertices.extend(v.co for v in o.data.vertices)
        faces.extend(tuple(start+i for i in p.vertices) for p in o.data.polygons)
        owner.extend([o.name]*len(o.data.polygons))
    solid = BVHTree.FromPolygons(vertices,faces)
    cover = ('Mossy clay roof','Dormer','Fieldstone chimney','Porch','Ivy')
    for i in range(-33,34):
        for j in range(-24,25):
            x,y = i*.125,j*.125
            face = solid.ray_cast(Vector((x,y,20)),Vector((0,0,-1)))[2]
            assert face is not None and owner[face].startswith(cover), (x,y,face and owner[face])
    # Footing, porch and steps all start below the turf.
    base = [(x,y,-.13) for x in (-4.1,-2,0,2,4.1) for y in (-2.9,2.9)]
    base += [(x,y,-.13) for x in (-4.1,4.1) for y in (-1.4,0,1.4)]
    base += [(x,-4.53,-.1) for x in (-1.5,0,1.5)]+[(x,-5.38,-.2) for x in (-1.1,0,1.1)]
    for x,y,low in base:
        hit,p,*_ = terrain.ray_cast((site.x+x,site.y+y,350),(0,0,-1))
        assert hit and p.z-site.z>low, (x,y,p.z-site.z)
    # Puffs swell above the pot and shrink away before they start again.
    keys = live.data.shape_keys.key_blocks
    period = (len(keys)-1)*live.data['Frames per key']
    assert (scene.frame_end-scene.frame_start)%period==0
    parts = cottage.smoke().parts
    assert parts[-1][1]==len(live.data.vertices)
    previous = start = [p.co.copy() for p in keys[0].data]
    for key in keys[1:]:
        now = [p.co.copy() for p in key.data]
        for a,b,_ in parts:
            points = now[a:b]
            center = sum(points,Vector())/len(points)
            size = max((p-center).length for p in points)
            if size<.04:
                continue
            assert max((p-q).length for p,q in zip(previous[a:b],points))<.12, (key.name,a)
            if center.z>cottage.POTS[0][2]+.25:
                assert min(solid.find_nearest(p)[3] for p in points)>.01, (key.name,a)
        previous = now
    assert max((a-b).length for a,b in zip(start,previous))<1e-4
    # The front and the chimney pot can be seen on the way in from the bridge.
    deps = bpy.context.evaluated_depsgraph_get()
    eye = Vector((-13,-21,11))
    for name,p,reach in [('chimney',(2.65,.3,6.3),.4),('dormer',(-2.49,-2.55,4.32),.4)]:
        aim = site+Vector(p)
        hit,point,_,_,obj,_ = scene.ray_cast(deps,eye,(aim-eye).normalized())
        assert hit and obj.name in group.objects and (point-aim).length<reach, (name,obj,point-site)
    print(f'Cottage roof covers the walls. Footing grounded. Smoke loops over {period} frames.')


def check_well(scene,terrain):
    """The well stands in the turf with its roof over the coping. The pail hangs
    clear of the wall, high above the water in an open shaft where nothing grows.
    It and the lantern show on arrival."""
    site = Vector(well.ORIGIN)
    obj, = (o for o in scene.objects if o.name.startswith('Well |'))
    assert (obj.location-site).length<1e-4
    # The wall, posts and flags are bedded in the ground, and the flags stay above it.
    spots = [(well.CURB*cos(a),well.CURB*sin(a),1) for a in (tau*i/12 for i in range(12))]
    spots += [(s*well.POST,0,1) for s in (-1,1)]
    for x,y,r in well.FLAGS:
        spots += [(x+.7*r*cos(a),y+.7*r*sin(a),.03) for a in (tau*i/6 for i in range(6))]
    for x,y,high in spots:
        hit,p,*_ = terrain.ray_cast((site.x+x,site.y+y,350),(0,0,-1))
        assert hit and -.1<p.z-site.z<high, (x,y,p.z-site.z)
    # Rain falls on the tiles from every side of the coping.
    for i in range(-10,11):
        for j in range(-10,11):
            if hypot(i,j)<=10:
                hit,p,*_ = obj.ray_cast((i*.1,j*.1,20),(0,0,-1))
                assert hit and p.z>2.25, (i,j,p)
    hit,p,*_ = obj.ray_cast(well.PAIL-Vector((0,0,.01)),(0,0,-1))
    assert hit and abs(p.z-well.WATER)<.01 and p.z<well.RIM-2, p
    # The shaft is open from the coping to the water, with no turf or plants inside.
    deps = bpy.context.evaluated_depsgraph_get()
    for r in (0,.2,.4,.55):
        for i in range(12):
            start = site+Vector((r*cos(tau*i/12),r*sin(tau*i/12),.85))
            hit,p,_,_,seen,_ = scene.ray_cast(deps,start,(0,0,-1))
            assert hit and seen==obj and abs(p.z-site.z-well.WATER)<.01, (seen,p-site)
    for o in scene.objects:
        if o.type=='MESH' and o!=obj and o!=terrain and (o.location.xy-site.xy).length<4:
            for v in o.data.vertices:
                p = o.matrix_world@v.co-site
                assert hypot(p.x,p.y)>well.SHAFT or p.z>well.RIM, (o.name,p)
    for h in (.02,.15,.29):
        for i in range(16):
            a = tau*i/16
            d = Vector((cos(a),sin(a),0))
            start = well.PAIL+d*.2+Vector((0,0,h))
            assert not obj.ray_cast(start,d,distance=.1)[0], (h,i)
    lamps = list(obj.data['Lamps'])
    assert len(lamps)==8 and (Vector(lamps[:3])-well.LAMP).length<1e-4
    eye = Vector((-13,-21,11))
    for name,p in [('lantern',well.LAMP),('pail',well.PAIL+Vector((0,0,.16)))]:
        aim = site+p
        hit,point,_,_,seen,_ = scene.ray_cast(deps,eye,(aim-eye).normalized())
        assert hit and seen==obj and (point-aim).length<.25, (name,seen,point-site)
    print('Well bedded in the turf under its roof. Shaft open to the water. Pail hangs free. Lantern and pail visible on arrival.')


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
    # Seen past the lintel by a visitor flying in 3 m above the lane.
    def ground(p):
        return terrain.ray_cast((p[0],p[1],350),(0,0,-1))[1].z
    lane = list(samples(WEST,1))[:56]
    approach = lane[8:52:4]
    seen = sum(cast(place.inverted()@Vector((*p,ground(p)+3)),lamp)[1]==glass for p in approach)
    assert seen>=len(approach)-2, seen
    # The lane, and all the ground from there to the river, stands above the water.
    line = river.Course()
    pool = river.COURSE[river.CASCADE[1]][2]  # The gully holds the falls above this level.
    def freeboard(p):
        edge,i = line.margin(p)
        return edge[0],ground(p)-min(line.level[i[0]],pool)
    dry = min(freeboard(p)[1] for p in lane[3:])
    assert dry>1.2, dry
    low = 9
    for p in lane[3:]:
        bank = Vector(line.plan[line.margin(p)[1][0]])
        for j in range(1,30):
            edge,height = freeboard(p.lerp(bank,j/30))
            if edge>1.2:
                low = min(low,height)
    assert low>.3, low
    # An even walk from the foot of the threshold steps.
    grade = max(abs(ground(b)-ground(a))/(b-a).length for a,b in zip(lane[8:],lane[11:]))
    assert grade<.25, grade
    # The lamp outside hangs above the opening, under the eaves, and lights the lane.
    x,y,z,*_ = frame.data['Lamps']
    assert len(frame.data['Lamps'])==8 and 1.95<x<2.4 and abs(y)<.1 and 2.5<z<3, (x,y,z)
    assert min(v.co.z for v in frame.data.vertices if 2.1<v.co.x<2.45 and abs(v.co.y)<.25 and v.co.z>1)>2.46
    assert cast((6,0,1.5),(x,y,z))[1]==frame
    print(f'Mine is open past the second timber set. Lantern seen from {seen} of {len(approach)} points on the lane, '
          f'which runs at least {dry:.1f} m above the river. Ground between them {low:.1f} m or more above it.')


def landing_clearance(scene,terrain,deps):
    """Measure the saved bank, including obstacles above the bed."""
    pier, = (o for o in scene.objects if o.name.startswith('Lakeview Landing |'))
    x,y,h = LANDING
    down = Vector((0,0,-1))
    tip = min((pier.matrix_world@v.co).x for v in pier.data.vertices)
    for offset in (-.55,0,.55):
        end = terrain.ray_cast((x,y+offset,3),down)[1]
        assert 0<h-end.z<.08, end
        for u in (tip+.12,x-.12):
            hit,p,_,_,obj,_ = scene.ray_cast(deps,(u,y+offset,3),down)
            assert hit and obj==pier and abs(p.z-h)<.01, (p,obj)

    def waterline(direction):
        for i in range(250):
            u = tip+direction*i*.1
            if terrain.ray_cast((u,y,3),down)[1].z>=0:
                return i*.1
        raise AssertionError('Missing bank at Lakeview Landing')

    span,room = waterline(1),waterline(-1)
    assert 4.5<span<5.5 and 15<room<17.5, (span,room)
    # Start below the deepest wave trough. Sweep a 4.4 x 1.5 m berth on
    # the north side and a 10 m turning circle beyond the end of the pier.
    def depth(u,v):
        hit,p,_,_,obj,_ = scene.ray_cast(deps,(u,v,-.05),down)
        assert hit and p.z<-.5, (u,v,p,obj)
        return -p.z

    berth = min(depth(tip-.2+.2*i,y+1.1+.15*j) for i in range(23) for j in range(11))
    turn = min(depth(tip-6+i*.5,y+1.85+j*.5)
               for i in range(-10,11) for j in range(-10,11) if i*i+j*j<=100)
    print(f'Lakeview Landing: {span:.1f} m over water, {room:.1f} m beyond. '
          f'Minimum berth and turning depths {berth:.2f} m and {turn:.2f} m.')


def check_trails(scene,terrain):
    deps = bpy.context.evaluated_depsgraph_get()
    down = Vector((0,0,-1))

    def ground(p):
        hit,point,*_ = terrain.ray_cast((*p,350),down)
        assert hit and point.z>0, p
        return point

    for site,_ in SITES:
        origin = Vector(site)
        prop, = (obj for obj in scene.objects if (obj.location-origin).length<.001)
        feet = [prop.matrix_world@v.co for v in prop.data.vertices if v.co.z<0]
        gaps = [p.z-ground(p.xy).z for p in feet]
        assert gaps and -.25<min(gaps) and max(gaps)<.01, (prop.name,min(gaps),max(gaps))

    for route in (FOOT,CART,FORK):
        # Follow the walking line between the ruts and through the gate.
        # Stop short of the bench back and the final trail furniture.
        points = list(samples(route,.25))
        for p in points:
            if (p-points[-1]).length<.75:
                continue
            floor = ground(p)
            hit,_,_,_,obj,_ = scene.ray_cast(deps,floor-2*down,down,distance=2.1)
            assert hit and obj==terrain, (p,obj)

    landing_clearance(scene,terrain,deps)
    # Seated eye height above the split log. Test the direct and reflected
    # paths to the disc, allowing for the moving water around its mean plane.
    eye = Vector(BENCH)+Vector((0,0,1.29))
    mirror = Vector((SUN.x,SUN.y,-SUN.z))
    glint = eye+mirror*(eye.z/SUN.z)
    assert not scene.ray_cast(deps,eye,SUN)[0]
    water = scene.ray_cast(deps,eye,mirror)[4]
    assert water and water.name.startswith('Mirror Lake')
    assert not scene.ray_cast(deps,glint+1.0*SUN,SUN)[0]
    print('Five sites grounded. Paths and landing fork clear. Sun and lake reflection visible from the bench.')


def check_north_pass(bm):
    # Both cream snow and rose light stand out against the blue granite
    # in the red channel. Look for sharp spikes and holes across all three
    # edges, allowing ordinary contrast along the edge of a snow patch.
    tint = bm.loops.layers.color['Tint']
    def pigment(face):
        r,_,_,a = face.loops[0][tint]
        return r, a if face.material_index==1 else 0

    snow = rose = spikes = 0
    for face in bm.faces:
        x,y,z = face.calc_center_median()
        if y<190 or abs(x)>.8*(y-140) or z<15:
            continue
        red,glow = pigment(face)
        snow += z>65 and red>.8 and glow<.5
        rose += glow>.5
        adjacent = [pigment(loop.link_loop_radial_next.face) for loop in face.loops]
        for value,neighbors,limit in zip((red,glow),zip(*adjacent),(.25,.45)):
            if value>max(neighbors)+limit or value<min(neighbors)-limit:
                spikes += 1
                break
    assert snow and rose and not spikes, (snow,rose,spikes)
    print(f'North Pass has {snow} snowy facets and {rose} rose highlights without isolated spikes or holes.')


def check(scene):
    check_sunlight(scene)
    check_water(scene)
    # Keep the lemur, the plants around it and the cameras it looks at.
    lotus = next(o for o in scene.objects if o.name.startswith('Lotus'))
    rig, = (o for o in scene.objects if o.type=='ARMATURE')
    with alone(rig,lotus,scene.camera):
        skin,reach = check_lemur(scene)
        check_gaze(scene,skin)
        check_ears(scene)
    objects = [o for o in scene.objects if o.type=='MESH' and o.data.polygons]
    terrain = next(o for o in objects if o.name.startswith('Watershed'))
    check_shallows(scene,terrain)
    check_river(scene,terrain)
    check_waterfall(scene,terrain)
    check_campfire(scene)
    check_apiary(scene)
    check_cattle(scene)
    check_woodlot(scene)
    check_lakeview(scene)
    check_cottage(scene,terrain)
    check_well(scene,terrain)
    check_mine(scene,terrain,objects)
    check_fish(scene,terrain)
    check_trails(scene,terrain)
    uses = Counter(o.data for o in objects)
    for mesh in uses:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        if mesh==terrain.data:
            check_north_pass(bm)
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
    for prefix in [TREES,('Granite ',),('Cumulus ',),('Driftwood ',),('Pondweed ',)]:
        counts = [n for mesh,n in uses.items() if mesh.name.startswith(prefix)]
        assert len(counts)>1 and min(counts)>1
        print(f'{prefix}: {sum(counts)} instances, {len(counts)} variants')

    for o in objects:
        if o.data.name.startswith(TREES):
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
