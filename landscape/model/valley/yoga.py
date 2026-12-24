"""Bake a short yoga flow and individual holds as ordinary Blender actions."""
from math import asin, atan2, radians, sqrt, tau

from mathutils import Quaternion, Vector

from .geometry import UP, smooth

PERIOD = 336
POSES = {'Mountain': 1, 'Upward salute': 70, 'Bend left': 112,
         'Bend right': 175, 'Lotus': 253}
BLINKS = (34, 137, 213, 268)


def cycle(action):
    for curve in action.layers[0].strips[0].channelbags[0].fcurves:
        curve.modifiers.new('CYCLES')


def idle(skin, model, unit):
    # Independent of the armature action so the held poses stay alive too.
    skin.shape_key_add(name='Basis')
    blink = skin.shape_key_add(name='Blink',from_mix=False)
    for i,delta in model.blink.items():
        blink.data[i].co += unit*delta
    for name,delta in [('Look sideways',(2.1,0,0)),('Look up',(0,0,1.15))]:
        key = skin.shape_key_add(name=name,from_mix=False)
        key.slider_min = -1
        for i,travel in model.gaze.items():
            key.data[i].co += unit*travel*Vector(delta)
    breath = skin.shape_key_add(name='Inhale',from_mix=False)
    for v,weights in zip(breath.data,model.weights,strict=True):
        joint = next(iter(weights)).split('.')[0]
        x,y,z = v.co/unit
        if joint in ('Spine','Chest','Neck','Head','Ear','Arm'):
            lift = smooth(430,585,z)
            if joint=='Arm':
                lift *= smooth(171,65,abs(x))
            v.co.z += unit*4.5*lift
            if joint in ('Spine','Chest','Neck'):
                swell = smooth(430,535,z)*smooth(635,560,z)
                v.co.x += unit*.035*x*swell
                v.co.y += unit*.09*y*swell
    for f in (1,PERIOD+1):
        blink.value = 0
        blink.keyframe_insert('value',frame=f)
    for f in BLINKS:
        for offset,value in [(-3,0),(0,1),(1,1),(5,0)]:
            blink.value = value
            blink.keyframe_insert('value',frame=f+offset)
    for f,value in [(1,0),(49,1),(113,0)]:
        breath.value = value
        breath.keyframe_insert('value',frame=f)
    action = skin.data.shape_keys.animation_data.action
    action.name = 'Lotus | breathing and blinking'
    cycle(action)


def legs(model, rotations, sit, rise):
    # Solve each knee from the two fixed bone lengths. Slide the ankles
    # forward and cross them as the hips descend to the original landmarks.
    for s,side in [(1,'.L'),(-1,'.R')]:
        thigh,shin,foot = (joint+side for joint in ('Thigh','Shin','Foot'))
        _,hip,knee = model.rest[thigh]
        ankle = model.rest[foot][1]
        a,b = (knee-hip).length,(ankle-knee).length
        seat = model.motion[foot] @ ankle
        target = Vector((s*57,0,ankle.z)).lerp(seat,sit)
        # Leave room for the long toes as the left foot passes in front.
        crossing = 4*sit*(1-sit)
        target.y -= s*47*crossing
        target.z += 1.5*crossing
        start = hip+UP*(rise-311.1)
        line = target-start
        axis = line.normalized()
        length = line.length
        along = (a*a-b*b+length*length)/(2*length)
        pole = Vector((s*.58,-1,0)).lerp((model.motion[thigh] @ knee-start).normalized(),sit)
        outward = (pole-axis*axis.dot(pole)).normalized()
        joint = start+axis*along+outward*sqrt(max(0,a*a-along*along))
        rotations[thigh] = (-UP).rotation_difference(joint-start)
        rotations[shin] = (-UP).rotation_difference(target-joint)
        rotations[foot] = Quaternion(UP,s*.19).slerp(model.motion[foot].to_quaternion(),sit)


def tail(model, rotations, rise, bend):
    # Let the first part hang down from the pelvis, distributing the drop
    # across the links. The tip curls up behind the standing figure.
    drop = [0.32,.67,.91,1,1,1,1,1,.97,.81,.54,.23,0,0,0,-.12,-.38,-.65,-.9,-1,-1]
    names = [name for name in model.rest if name.startswith('Tail.')]
    lengths = [(model.rest[n][2]-model.rest[n][1]).length for n in names]
    scale = rise/sum(d*l for d,l in zip(drop,lengths) if d>0)
    for i,name in enumerate(names):
        tangent = model.motion[name].to_3x3() @ Vector((0,1,0))
        yaw = atan2(-tangent.x,tangent.y)
        if yaw>0:
            yaw -= tau
        yaw += (max(yaw,-2.35)-yaw)*rise/309 + .18*bend*smooth(9,19,i)
        rotations[name] = Quaternion(UP,yaw) @ Quaternion((1,0,0),-asin(scale*drop[i]))


def motion(model, frame):
    sit = smooth(202,244,frame)-smooth(286,331,frame)
    reach = smooth(19,64,frame)-smooth(187,232,frame)
    bend = (smooth(76,109,frame)-2*smooth(118,172,frame)+smooth(181,208,frame))
    rise = 309*(1-sit)
    rotations = {'Pelvis': Quaternion()}
    fold = 4*sit*(1-sit)
    for name,angle,lean in [('Spine',12,18),('Chest',23,23),('Neck',26,14),('Head pose',21,0)]:
        rotations[name] = (Quaternion((0,1,0),radians(angle*bend)) @
                           Quaternion((1,0,0),radians(lean*fold)))
    rotations['Head pose'] @= Quaternion((1,0,0),radians(-9*reach+4*sit*(1-sit)))
    for s,side in [(1,'.L'),(-1,'.R')]:
        # Let the inside hand descend as the opposite side lengthens.
        lower = smooth(0,1,bend) if s>0 else smooth(145,175,frame)*reach
        for name,start,end,down in [('Arm',73,-57,47),('Forearm',85,-76,70),('Hand',84,-83,71)]:
            joint = name+side
            angle = start+(end-start)*reach+(down-end)*lower
            angle -= 22*fold  # clear the folding knees
            sweep = Quaternion((0,1,0),s*radians(angle))
            turn = Quaternion(UP,-s*radians(10*(1-reach)))
            upright = rotations['Chest'] @ turn @ sweep
            rotations[joint] = upright.slerp(model.motion[joint].to_quaternion(),sit)
    legs(model,rotations,sit,rise)
    tail(model,rotations,rise,bend)
    return rotations,rise-311.1


def animate(scene, rig, skin, model, unit):
    idle(skin,model,unit)
    rig.animation_data_create()
    # Convert absolute orientations to parent-relative bone channels.
    rest = {b.name:b.matrix_local.to_quaternion() for b in rig.data.bones}
    for label,frames in [('Flow',range(1,PERIOD+2,3))]+[(k,[v]) for k,v in POSES.items()]:
        rig.animation_data.action = None
        for frame in frames:
            turns,height = motion(model,frame)
            for name,turn in turns.items():
                parent = model.rest[name][0]
                local = turns.get(parent,Quaternion()).inverted() @ turn
                bone = rig.pose.bones[name]
                q = rest[name].inverted() @ local @ rest[name]
                q.make_compatible(bone.rotation_quaternion)
                bone.rotation_quaternion = q
                bone.keyframe_insert('rotation_quaternion',frame=frame)
            pelvis = rig.pose.bones['Pelvis']
            pelvis.location = rest['Pelvis'].inverted() @ (UP*height*unit)
            pelvis.keyframe_insert('location',frame=frame)
        action = rig.animation_data.action
        action.name = 'Yoga | '+label
        action.use_fake_user = True
        if label=='Flow':
            flow = action
            cycle(flow)
    rig.animation_data.action = flow
    for label,frame in POSES.items():
        flow.pose_markers.new(label).frame = frame
    scene.frame_set(1)
