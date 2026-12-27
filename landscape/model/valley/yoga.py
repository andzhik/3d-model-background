"""Bake a yoga flow and individual holds as ordinary Blender actions.

The flow is choreographed on tracks of (frame, value) keys. Each track eases
between its keys and rests on them. The hips move over the standing foot before
the other one lifts, and a planted foot stays where it landed.
"""
from functools import lru_cache
from math import asin, atan2, cos, pi, radians, sqrt, tau

from mathutils import Matrix, Quaternion, Vector

from .geometry import UP, smooth

PERIOD = 840
POSES = {'Mountain': 1, 'Upward salute': 70, 'Bend left': 112, 'Bend right': 175,
         'Tree': 265, 'Chair': 340, 'Lotus': 421, 'Warrior I': 631, 'Warrior II': 712}
BLINKS = (34, 137, 213, 307, 436, 552, 663, 778)

SEAT = 311.1  # From the hips in Lotus up to straight legs, in model units.
STANDING = SEAT-2.1
REACH = 352  # Hip to ankle. Fully straight knees would snap as they bend.

# Hips across the shelf. +x is the lemur's left and -y is towards the viewer.
HIPS = [(172,(0,0)),(201,(-46,0)),(240,(50,-114)),(278,(50,-114)),(328,(0,-54)),(346,(0,-54)),
        (386,(0,0)),(472,(0,0)),(518,(0,-114)),(524,(0,-114)),(556,(50,-116)),
        (608,(-165,-112)),(644,(-165,-112)),(696,(-152,-112)),(715,(-152,-112)),
        (768,(50,-108)),(804,(-46,0)),(834,(0,0))]
# Height below standing.
SINK = [(292,0),(330,108),(346,108),(388,309),(472,309),(518,0),(550,0),(608,66),(644,66),(696,50),(715,50),(768,0)]
# (start, end, x, y, turn) for each foot, from Mountain. Positive turns swing the toes left.
STEPS = {'.L': [(196,228,60,-120,.08),(796,828,57,0,.19)],
         '.R': [(272,304,-66,-120,-.12),(550,586,-295,-100,-pi/2),(740,781,-57,0,-.19)]}
# Lift the right foot to the calf and lower it again. Cross the seated legs and uncross them.
TREE = (228,260,272,304)
CROSS = (378,412,452,481)
# How far each foot leads the crossing, how soon it turns, and its detour on the way.
PASS = {'.L':(-.09,-.24,-5,-97,11),'.R':(-.24,.24,-34,-39,4)}

# Turn of each joint into the warriors, in degrees.
TURN = {'Pelvis':    [(556,0),(612,-64),(644,-64),(696,-12),(722,-12),(770,0)],
        'Spine':     [(556,0),(614,-67),(644,-67),(697,-8),(722,-8),(770,0)],
        'Chest':     [(556,0),(616,-70),(645,-70),(698,-3),(722,-3),(770,0)],
        'Neck':      [(550,0),(612,-74),(645,-74),(698,-36),(722,-36),(774,0)],
        'Head pose': [(544,0),(608,-78),(720,-74),(778,0)]}
# Forward lean of the pelvis, spine, chest, neck and head.
LEAN = {'Pelvis':    [(292,0),(330,14),(346,14),(386,0),(464,0),(492,16),(522,0)],
        'Spine':     [(292,0),(330,24),(346,24),(362,30),(398,0),(460,0),(490,32),(524,0),
                      (566,0),(616,-3),(644,-3),(692,0)],
        'Chest':     [(292,0),(330,28),(346,28),(362,34),(402,0),(458,0),(488,35),(526,0),
                      (566,0),(618,-7),(646,-7),(694,0)],
        'Neck':      [(292,0),(330,14),(346,14),(364,20),(406,0),(458,0),(488,20),(528,0)],
        'Head pose': [(19,0),(64,-9),(187,-9),(232,0),(292,0),(330,-4),(346,-4),(368,8),(410,0),
                      (458,0),(486,8),(528,0)]}

# Upper arm, forearm and hand, in degrees below the shoulder line.
DOWN, LOW, HIGH = (70,81,80), (47,70,71), (-57,-76,-83)
CROWN, REACHING, LIFTED, WIDE = (-50,-104,-112), (-66,-80,-86), (-60,-79,-86), (-3,-1,2)
OPEN = (24,33,36)
THEN = [(394,OPEN),(500,OPEN),(538,DOWN),(616,LIFTED),(646,LIFTED),(696,WIDE),(722,WIDE),(834,DOWN)]
ARMS = {'.L': [(19,DOWN),(64,HIGH),(76,HIGH),(109,LOW),(118,LOW),(147,HIGH),(212,HIGH),(256,CROWN),(276,CROWN),
               (328,REACHING),(348,REACHING),*THEN],
        '.R': [(19,DOWN),(64,HIGH),(143,HIGH),(173,LOW),(182,LOW),(252,CROWN),(276,CROWN),
               (328,REACHING),(348,REACHING),*THEN]}
# Turn the palms to the ground in Warrior II. Low arms hang slightly forward.
ROLL = [(652,0),(698,180),(722,180),(780,0)]
FORWARD = [(19,10),(64,0),(348,0),(394,10),(556,10),(616,0),(722,0),(790,10)]
# Keep the tail this far unwrapped, from 0 to 1, until the legs cross in front of it.
LOOSE = .6
# Swing the tail behind the straight leg in the warriors.
TRAIL = (556,618,712,770)
# Rest both hands on the knees in Lotus.
LAP = (352,404,456,488)


def track(frame, keys):
    """Ease between keys, coming to rest on each one."""
    for (a,p),(b,q) in zip(keys,keys[1:]):
        if frame<b:
            t = smooth(a,b,frame)
            return Vector(p).lerp(Vector(q),t) if isinstance(p,tuple) else p+(q-p)*t
    p = keys[-1][1]
    return Vector(p) if isinstance(p,tuple) else p


def window(frame, a, b, c, d):
    """Rise from 0 to 1 over a-b and return over c-d."""
    return smooth(a,b,frame)-smooth(c,d,frame)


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
    for f,value in [(1,0),(49,1),(121,0)]:
        breath.value = value
        breath.keyframe_insert('value',frame=f)
    action = skin.data.shape_keys.animation_data.action
    action.name = 'Lotus | breathing and blinking'
    cycle(action)


def turned(yaw, lean, side=0):
    """Lean and bend in the lemur's own frame, then turn about the vertical."""
    return Quaternion(UP,radians(yaw)) @ Quaternion((0,1,0),radians(side)) @ Quaternion((1,0,0),radians(lean))


def feet(model, frame):
    """Ankle position and orientation of each foot."""
    result = {}
    crossed = window(frame,*CROSS)
    for s,side in [(1,'.L'),(-1,'.R')]:
        rest = model.rest['Foot'+side][1]
        ankle,turn,lift = Vector((s*57,0,rest.z)),s*.19,0
        for start,end,x,y,swing in STEPS[side]:
            t = (frame-start)/(end-start)
            if t>0:
                across = smooth(.1,.9,t)
                ankle = ankle.lerp(Vector((x,y,rest.z)),across)
                turn += (swing-turn)*across
                lift = window(t,0,.5,.5,1)
        # Peel the heel off first. The toes hang without touching the stone.
        aim = Quaternion(UP,turn) @ Quaternion((1,0,0),.24*lift)
        ankle.z += 30*lift
        raised = window(frame,*TREE) if s<0 else 0
        if raised:
            # Press the sole to the standing calf with the toes hanging down.
            down = Vector((.03,-.22,-1)).normalized()
            sole = (Vector((1,0,0))-down*down.x).normalized()
            press = Matrix((down.cross(sole),-down,-sole)).transposed().to_quaternion()
            aim = aim.slerp(press,raised)
            ankle = ankle.lerp(result['.L'][0]+Vector((-32,-6,180)),raised)
            # Swing out around the standing leg before pressing in.
            ankle.x -= 60*4*raised*(1-raised)
        if crossed:
            # Seated, so both feet are free. The left passes in front.
            seat = model.motion['Foot'+side]
            passing = 4*crossed*(1-crossed)
            lead,turning,*path = PASS[side]
            ankle = ankle.lerp(seat @ rest,crossed+lead*passing)
            # Clear the ground at once, then swing around the other foot.
            path[2] *= 1-(1-passing)**4
            ankle += Vector((path[0]*passing,path[1]*passing,path[2]))
            aim = aim.slerp(seat.to_quaternion(),crossed+turning*passing)
        result[side] = ankle,aim
    return result


def pelvis(model, frame, dip=0):
    """Place the hips over the feet. Return the whole transform, its turn and the offset."""
    x,y = track(frame,HIPS)
    root = model.rest['Pelvis'][1]
    turn = turned(track(frame,TURN['Pelvis']),track(frame,LEAN['Pelvis']))
    offset = Vector((x,y,STANDING-track(frame,SINK)-dip-SEAT))
    return Matrix.Translation(root+offset) @ turn.to_matrix().to_4x4() @ Matrix.Translation(-root),turn,offset


@lru_cache(None)
def dips(model):
    """Lower the hips wherever a foot would be out of reach.

    Take the deepest dip needed nearby, then average over the same span, so the
    knees soften early and straighten late.
    """
    short = []
    for f in range(1,PERIOD+1):
        place,_,_ = pelvis(model,f)
        over = 0
        for side,(ankle,_) in feet(model,f).items():
            hip = place @ model.rest['Thigh'+side][1]
            over = max(over,hip.z-ankle.z-sqrt(REACH**2-(hip-ankle).xy.length_squared))
        short.append(over)
    span = range(-14,15)
    deepest = [max(short[(f+i)%PERIOD] for i in span) for f in range(PERIOD)]
    share = [1+cos(pi*i/15) for i in span]
    return [sum(w*deepest[(f+i)%PERIOD] for i,w in zip(span,share))/sum(share) for f in range(PERIOD)]


def legs(model, frame, rotations, place):
    # Solve each knee from the two fixed bone lengths.
    crossed = window(frame,*CROSS)
    for (side,(target,aim)),s in zip(feet(model,frame).items(),(1,-1)):
        thigh,shin,foot = (joint+side for joint in ('Thigh','Shin','Foot'))
        _,hip,knee = model.rest[thigh]
        a,b = (knee-hip).length,(model.rest[foot][1]-knee).length
        start = place @ hip
        line = target-start
        axis = line.normalized()
        length = line.length
        assert length<a+b, (frame,side,length)
        along = (a*a-b*b+length*length)/(2*length)
        pole = Vector((s*.58,-1,0))
        pole = pole.lerp(Vector((s*1.1,-1,0)),window(frame,336,380,466,514))
        if s<0:
            pole = pole.lerp(Vector((-1,-.34,0)),window(frame,*TREE))
            pole = pole.lerp(Vector((-1,-.1,0)),window(frame,552,600,722,774))
        pole = pole.lerp((model.motion[thigh] @ knee-start).normalized(),crossed)
        outward = (pole-axis*axis.dot(pole)).normalized()
        joint = start+axis*along+outward*sqrt(a*a-along*along)
        rotations[thigh] = (-UP).rotation_difference(joint-start)
        rotations[shin] = (-UP).rotation_difference(target-joint)
        rotations[foot] = aim


def tail(model, frame, rotations, place, bend):
    # Let the first part hang down from the pelvis, distributing the drop
    # across the links. The tip curls up behind the standing figure.
    drop = [0.32,.67,.91,1,1,1,1,1,.97,.81,.54,.23,0,0,0,-.12,-.38,-.65,-.9,-1,-1]
    names = [name for name in model.rest if name.startswith('Tail.')]
    lengths = [(model.rest[n][2]-model.rest[n][1]).length for n in names]
    base = model.rest[names[0]][1]
    rise = (place @ base).z-(model.motion[names[0]] @ base).z
    scale = rise/sum(d*l for d,l in zip(drop,lengths) if d>0)
    # Wrap around the front once the feet have crossed.
    upright = max(rise/309,LOOSE*(1-window(frame,*CROSS)))
    # Curl more tightly on the way to the flowers at the front.
    limit = -2.35+.0042*track(frame,HIPS).y
    lunge = window(frame,*TRAIL)
    for i,name in enumerate(names):
        tangent = model.motion[name].to_3x3() @ Vector((0,1,0))
        yaw = atan2(-tangent.x,tangent.y)
        if yaw>0:
            yaw -= tau
        yaw += (max(yaw,limit)-yaw)*upright + .18*bend*smooth(9,19,i)
        yaw += (radians(-50-6.8*i)-yaw)*lunge
        rotations[name] = Quaternion(UP,yaw) @ Quaternion((1,0,0),-asin(scale*drop[i]))


def motion(model, frame):
    """Orientations of the moving joints, and the offset of the pelvis."""
    if frame>PERIOD:
        frame -= PERIOD
    bend = smooth(76,109,frame)-2*smooth(118,172,frame)+smooth(181,208,frame)
    place,hips,offset = pelvis(model,frame,dips(model)[frame-1])
    rotations = {'Pelvis':hips}
    for name,angle in [('Spine',12),('Chest',23),('Neck',26),('Head pose',21)]:
        rotations[name] = turned(track(frame,TURN[name]),track(frame,LEAN[name]),angle*bend)
    lap = window(frame,*LAP)
    for s,side in [(1,'.L'),(-1,'.R')]:
        turn = Quaternion(UP,-s*radians(track(frame,FORWARD)))
        for name,angle,share in zip(('Arm','Forearm','Hand'),track(frame,ARMS[side]),(.6,.85,1)):
            joint = name+side
            roll = Quaternion((1,0,0),radians(share*track(frame,ROLL)))
            upright = rotations['Chest'] @ turn @ Quaternion((0,1,0),s*radians(angle)) @ roll
            rotations[joint] = upright.slerp(model.motion[joint].to_quaternion(),lap)
    legs(model,frame,rotations,place)
    tail(model,frame,rotations,place,bend)
    return rotations,offset


def animate(scene, rig, skin, model, unit):
    idle(skin,model,unit)
    rig.animation_data_create()
    # Convert absolute orientations to parent-relative bone channels.
    rest = {b.name:b.matrix_local.to_quaternion() for b in rig.data.bones}
    for label,frames in [('Flow',range(1,PERIOD+2))]+[(k,[v]) for k,v in POSES.items()]:
        rig.animation_data.action = None
        for frame in frames:
            turns,offset = motion(model,frame)
            for name,turn in turns.items():
                # The hips and legs need every frame to hold a planted foot still.
                if (frame-1)%3 and not name.startswith(('Pelvis','Thigh','Shin','Foot')):
                    continue
                parent = model.rest[name][0]
                local = turns.get(parent,Quaternion()).inverted() @ turn
                bone = rig.pose.bones[name]
                q = rest[name].inverted() @ local @ rest[name]
                q.make_compatible(bone.rotation_quaternion)
                bone.rotation_quaternion = q
                bone.keyframe_insert('rotation_quaternion',frame=frame)
            pelvis = rig.pose.bones['Pelvis']
            pelvis.location = rest['Pelvis'].inverted() @ (offset*unit)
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
