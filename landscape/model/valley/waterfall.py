"""A spring above the northwest shore of the southern tarn. Local +Y is upstream."""
from math import atan2, cos, sin, sqrt, tau
from random import Random

import bpy
from mathutils import Matrix, Vector

from .geometry import Mesh, UP, blend, collection, place, smooth


SITE = Matrix.Translation((-45,-126,0)) @ Matrix.Rotation(atan2(.6,.8),4,'Z')
# Distance behind the lip, centre, half width and water level. The same
# sections shape the rock bed and the stream winding out of the upper pool.
BROOK = [
    (19,-.6,1,10.65),(17,-.9,2.6,10.61),(15,-.5,3.7,10.58),
    (13,.35,3.9,10.54),(11,1.2,3.1,10.48),(9,1.5,2.2,10.36),
    (7,1.1,1.85,10.05),(5,.2,2.2,9.88),(3,-.35,2.9,9.8),
    (1.6,-.22,2.82,9.71),(.7,-.08,2.6,9.62),(0,0,2.55,9.5),
]
HEIGHT = BROOK[-1][-1]
SPEED = 3.2
GRAVITY = 9.81
FALL = sqrt(2*HEIGHT/GRAVITY)
PERIOD = 1.75  # 42 frames, 40 repetitions in the flight


def ledge():
    """A closed granite outcrop, with the bed recessed between broken banks."""
    m = Mesh()
    r = Random(117)
    rows = []
    for y,x,w,z in [(22,0,1,7),(20,-.5,1,12),*BROOK]:
        row = []
        for side in (-1,1):
            bank = [(w-.55,z-.38),(w+.52,z+r.uniform(.25,1.25)),
                    (w+r.uniform(1.4,2.6),z+r.uniform(.4,2.2)),
                    (w+r.uniform(3.1,4.5),z*r.uniform(.55,.92)),
                    (w+r.uniform(5,7),z*r.uniform(.18,.52))]
            row.extend((x+side*d,y,h) for d,h in (bank[::-1] if side<0 else bank))
        rows.append(row)
    # A steep, stepped face receding behind the free jet.
    brow = rows[-1]
    for depth,height in [(.35,.89),(.69,.67),(1.1,.49),(1.55,.12),(1.95,-.12)]:
        jag = .15 if height>0 else 0
        rows.append([(x+r.uniform(-.31,.31),-depth+r.uniform(-jag,jag),z*height)
                     for x,_,z in brow])
    for i,row in enumerate(rows):
        ring = [m.point(p) for p in row]
        ring += [m.point((x,y,-2)) for x,y,_ in (row[-1],row[0])]
        if i:
            m.join(ring,prev,blend('49506a','928c97',r.random()),.13,True)
        else:
            m.face(ring,'625e70')
        prev = ring
    m.face(ring[::-1],'494c60')
    return m


def water(seconds):
    """Rebuild just the vertex positions at each sample, in a fixed order."""
    m = Mesh()
    r = Random(370)
    phase = seconds/PERIOD
    rows = []
    columns = 17

    def cap(ring):
        for j in range(1,columns):
            m.face((ring[j-1],ring[j],ring[-1-j],ring[-j]),'277891')

    def section(y,x,w,z,elapsed):
        # Rotate the thickness from vertical in the brook to horizontal
        # behind the curtain. Ripples accelerate with the falling water.
        normal = Vector((0,-GRAVITY*max(0,elapsed),SPEED)).normalized()
        drop = smooth(-.35,.45,elapsed)
        ring = []
        for j in range(columns):
            u = 2*j/(columns-1)-1
            a = tau*(phase-elapsed/PERIOD)
            ripple = .081*sin(3*a+7*u)+.049*sin(5*a-11*u)
            flutes = .16*cos(9*u)+.09*sin(22*u)-.36*u**4
            # The two margins spill at different speeds over uneven rock.
            edge = drop*u**4
            p = Vector((x+w*u+.115*edge*sin(4*a+u),y,z))
            p += normal*(ripple+drop*flutes+.13*edge*cos(3*a-5*u))
            if 0<y<BROOK[0][0]:
                p.y += r.uniform(-.17,.17)
            ring.append(m.point(p))
        thickness = .60-.37*smooth(-.08,.32,elapsed)
        for j in reversed(range(columns)):
            ring.append(m.point(m.v[ring[j]]-normal*thickness))
        if rows:
            prev = rows[-1]
            base = blend('19769a','3bb3ce',smooth(12,0,y))
            for j in range(len(ring)):
                a,b,c,d = ring[j-1],ring[j],prev[j],prev[j-1]
                # Broken white lanes grow brighter toward the plunge pool.
                foam = drop*(.29+.21*cos(1.65*j))+.48*smooth(3,0,z)
                for f in ((a,b,c),(a,c,d)):
                    m.face(f,blend(base,'e5fcff',foam+r.uniform(-.12,.19)))
        else:
            cap(ring)
        rows.append(ring)

    for y,x,w,z in BROOK:
        section(y,x,w,z,-y/SPEED)
    for i in range(1,19):
        t = (FALL+.04)*i/18
        section(-SPEED*t,0,2.55-.24*sin(3*t),HEIGHT-GRAVITY*t*t/2,t)
    cap(rows[-1][::-1])

    def fleck(p,axis,width,depth,color):
        # Tapered white crests, streaks and spray, all closed solids.
        a,b = m.point(p-axis),m.point(p+axis)
        ring = [m.point(p+d) for d in (width,depth,-width,-depth)]
        for j in range(4):
            m.face((a,ring[j],ring[j-1]),color*.91)
            m.face((b,ring[j-1],ring[j]),color)

    across = Vector((1,0,0))
    out = Vector((0,-1,0))
    # Short caps in the two upstream narrows follow the bend of the bed.
    for i in range(23):
        t = (phase+r.random())%1
        section_index = (4 if i%2 else 7)+3*t
        j = int(section_index)
        y,x,w,z = Vector(BROOK[j]).lerp(Vector(BROOK[j+1]),section_index-j)
        p = Vector((x+w*r.uniform(-.76,.76),y,z-.18+.24*sin(t*tau/2)))
        fleck(p,out*r.uniform(.18,.59),across*r.uniform(.057,.185),UP*.067,
              blend('6dc5df','cfffff',r.random()))

    # Trace the same parabola as the sheet. Streaks lengthen with speed
    # and shrink away at the ends so their cycle never runs back uphill.
    for i in range(64):
        t = PERIOD*((phase+r.random())%1)-.29
        x = r.uniform(-2.43,2.43)
        u = x/2.55
        front = .16*cos(9*u)+.09*sin(22*u)+r.uniform(.035,.21)
        velocity = SPEED*out-GRAVITY*max(t,0)*UP
        normal = velocity.cross(across).normalized()
        p = Vector((x*(1-.09*sin(3*t)),-SPEED*t,HEIGHT-GRAVITY*max(t,0)**2/2))
        # Leave enough thickness for millimetre precision in the web export.
        size = .035+.965*smooth(-.24,-.04,t)*smooth(1.41,1.29,t)
        fleck(p+normal*front,velocity*r.uniform(.045,.138)*size,
              across*r.uniform(.045,.142)*size,normal*.073*size,blend('91e9f5','ffffff',r.random()))

    # Thin strands leaving the ragged margins of the main sheet.
    for i in range(24):
        t = PERIOD*((phase+r.random())%1)-.29
        side = 1 if i%2 else -1
        speed = r.uniform(2.37,3.45)
        p = Vector((side*(2.32+r.uniform(.06,.56)*t),-speed*t,HEIGHT-GRAVITY*max(t,0)**2/2))
        size = .035+.965*smooth(0,.44,t)*smooth(1.39,1.18,t)
        fleck(p,(speed*out-GRAVITY*max(0,t)*UP)*r.uniform(.026,.094)*size,
              across*.077*size,(-out+UP)*.078*size,blend('7dd2e4','ffffff',r.random()))

    impact = -SPEED*FALL
    # Rolling aerated water straddles the troughs and crests of the tarn.
    for i in range(42):
        a = tau*(phase*3+r.random())
        p = Vector((r.uniform(-2.94,2.94),impact+r.uniform(-.96,.7),.08+.105*sin(a)))
        fleck(p,UP*(.34+.13*cos(a)),across*r.uniform(.37,.95),-out*r.uniform(.4,.94),
              blend('74d6e4','ffffff',r.random()))
    for i in range(60):
        t = (phase*2+r.random())%1
        p = Vector((r.uniform(-2.74,2.74),impact,0))
        p += Vector((r.uniform(-1.4,1.4),r.uniform(-2.55,.45),0))*t
        p.z = 4*t*(1-t)*r.uniform(.54,1.18)-.15
        size = r.uniform(.034,.112)
        fleck(p,UP*size*1.38,across*size,-out*size,blend('b4edf5','ffffff',r.random()))
    # Broken wave fronts spread out from the plunge pool.
    for i in range(3):
        t = (phase+i/3)%1
        for j in range(13):
            a = (j-6)*.205+r.uniform(-.05,.05)
            radial = Vector((sin(a),-cos(a),0))
            p = Vector((2*sin(a),impact,-.14+.2*sin(tau*t/2)))
            p += radial*(.54+4*t+r.uniform(-.19,.19))
            fleck(p,UP*.089,UP.cross(radial)*r.uniform(.26,.85),-radial*r.uniform(.08,.23),
                  blend('409fbd','ade7ed',r.random()))
    return m


def waterfall(scene,mats,rocks):
    group = collection('14  |  South Tarn falls',scene.collection)
    # Add the outcrop after planting to preserve the seeded valley elsewhere.
    local = SITE.inverted()
    for obj in list(scene.objects):
        if obj.type=='MESH' and obj.data.users>1:
            x,y,z = local @ obj.location
            if -2<y<21 and abs(x)<8 and z>0:
                bpy.data.objects.remove(obj)
    ledge().emit(group,'South Tarn | granite ledge',mats['land']).matrix_world = SITE
    r = Random(617)
    for x,y,z,w,d,h in [
        (-4.6,.8,3.2,2.4,2.5,7.4),(4.9,1,3,2.55,2.5,7.8),
        (-7.2,.3,2.3,2.25,2.9,5.7),(7,1.2,2.1,2.6,3.2,4.4),
        (-5,-1.3,.6,2.2,1.86,3.7),(4.4,-1.5,.8,1.9,1.8,2.5),
        (-3.7,6,6.1,2.9,3.1,5.9),(6,7,6.8,2.6,3.2,5.4),
        (-2.2,17,10.1,1.8,1.9,1.9),(1.3,18,10.3,1.85,2.5,2.25),
        (2.65,4,9.6,1.06,1.05,.91),(-1.33,8,9.7,1.12,.92,1.08),
        (-2.3,2,9.28,.88,.95,.67),(-.74,6.9,9.5,.85,1.36,.75),
        (3.86,10,9.95,1.64,2.16,1.12),(-4.5,12,9.6,2.37,3.73,2.37),
        (8.35,5,2.8,3.12,3.4,3.69),(-8.8,2,2.8,2.46,2.6,2.34),
        (-7.3,-1,.88,1.71,2.8,2.49),(-6,-2.6,.35,1.61,1.74,1.28),
        (6.95,-1.68,.24,2.31,2.14,1.4),(8.81,-.73,.1,1.41,1.67,1.1),
        (4.45,-3,-.35,1.24,1.07,1.08),(-4.52,-2.91,-.24,.87,.97,.71),
    ]:
        obj = place(group,r.choice(rocks),(x,y,z),(w,d,h),r.uniform(-.36,.36))
        obj.matrix_world = SITE @ obj.matrix_basis

    jet = water(0).emit(group,'Waterfall | spring, cascade & spray',mats['foam'])
    jet.matrix_world = SITE
    jet.visible_shadow = False
    jet.shape_key_add(name='Basis')
    keys = jet.data.shape_keys
    keys.use_relative = False
    frames = round(PERIOD*scene.render.fps)
    for i in range(1,frames+1):
        key = jet.shape_key_add(name=f'Flow {i:02}',from_mix=False)
        for vert,p in zip(key.data,water(i/scene.render.fps).v,strict=True):
            vert.co = p
    for key in keys.key_blocks:
        key.interpolation = 'KEY_LINEAR'
    clock = keys.driver_add('eval_time').driver
    clock.expression = f'((frame-1) % {frames}) * {keys.key_blocks[1].frame}'
