"""The fire ring at Ember Cove. Local +X faces the seat, -X the open water."""
from math import cos, pi, sin, tau
from random import Random

import bpy
from mathutils import Matrix, Vector

from .geometry import Mesh, UP, blend, cycle, place, smooth
from .homestead import BARK, CREAM, EDGE, IRON, OAK, STONE, TEAL

rng = Random(613)
pick, rand = rng.choice, rng.uniform
PERIOD = 2  # 48 frames, 35 repetitions in the flight
CHAR, SOOT, ROPE, BRASS = '2b1d24','1f1c26','d8bd82','ffb823'
KETTLE = .74  # Underside, clear of the logs and within reach of the flames


def polar(a,d,z=0):
    return Vector((d*cos(a),d*sin(a),z))


def tube(m,points,radii,colors,sides=7,ends=None,side=None,vary=.08):
    """A closed limb along a polyline, with one color for each segment."""
    points = [Vector(p) for p in points]
    u = Vector(side) if side else (points[-1]-points[0]).orthogonal()
    prev = None
    start = len(m.f)
    for i,(p,r) in enumerate(zip(points,radii,strict=True)):
        axis = (points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
        u = (u-axis*u.dot(axis)).normalized()
        v = axis.cross(u)
        ring = [m.point(p+(u*cos(j*tau/sides)+v*sin(j*tau/sides))*r) for j in range(sides)]
        if prev:
            m.join(prev,ring,colors[i-1],vary)
        else:
            m.face(ring[::-1],(ends or colors)[0])
        prev = ring
    m.face(ring,(ends or colors)[-1])
    return start


def turned(m,x,y,rows,sides=14):
    """Stack rings of (height, radius, color) from the foot to the rim."""
    prev = None
    for z,r,color in rows:
        ring = [m.point((x+r*cos(j*tau/sides),y+r*sin(j*tau/sides),z)) for j in range(sides)]
        if prev:
            m.join(prev,ring,color,.045)
        else:
            m.face(ring[::-1],color)
        prev = ring
    m.face(ring,color)


def billet(m,a,b,r,spin):
    """A quarter log: bark on the arc, pale heartwood on both split faces."""
    a,b = Vector(a),Vector(b)
    axis = (b-a).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    ring = [a-r*.45*(u*cos(spin)+v*sin(spin))]
    ring += [a+r*(u*cos(spin+t)+v*sin(spin+t)) for t in (-.95,-.34,.34,.95)]
    first = len(m.f)
    m.solid(ring,b-a,pick([BARK,'6d412f','7b4934']))
    pale = pick([EDGE,'f0c078','d99f58'])
    for i in (0,1,2,6):  # Both ends and the faces beside the first corner
        m.colors[first+i] = blend(pale,OAK,rand(0,.35))


def clearing(m):
    """Trodden earth, spreading under the seat and sinking below the turf."""
    n = 26
    rows = []
    for d,z in [(.72,.036),(1.3,.045),(1.78,.03),(2.12,-.06)]:
        row = []
        for i in range(n):
            a = i*tau/n
            reach = 1+(.27*max(0,cos(a))**2+rand(-.13,.13))*smooth(1.2,1.9,d)
            row.append(m.point(polar(a+rand(-.05,.05),d*reach,z+rand(-.009,.009))))
        if rows:
            shade = ['5d483f','74604a','7f7f4a'][len(rows)-1]
            m.join(row,rows[-1],shade,.085,True)
        rows.append(row)
    m.face(rows[0],'4d3c3d')
    low = [m.point((*m.v[i].xy,-.12)) for i in rows[-1]]
    m.join(low,rows[-1],'5d483f')
    m.face(low[::-1],'5d483f')


def ring_stones(m):
    def stone(a,d,radii,color):
        point,face = len(m.v),len(m.f)
        m.lump((0,0,radii[2]*.52),radii,color,7,.17,True)
        turn = Matrix.Translation(polar(a,d)) @ Matrix.Rotation(a+rand(-.2,.2),4,'Z')
        m.v[point:] = [turn @ p for p in m.v[point:]]
        for i in range(face,len(m.f)):
            # Soot on the faces turned in towards the flames.
            inward = -m.normal(m.f[i]).dot(polar(a,1))
            m.colors[i] = blend(m.colors[i],'33282e',.72*smooth(.05,.75,inward))
    a = 0
    sizes = [rand(.86,1.2) for _ in range(12)]
    for size in sizes:
        width = tau*size/sum(sizes)
        stone(a+width/2,1.05+rand(-.035,.045),(rand(.2,.26),1.05*width*.56,rand(.21,.33)*size),pick(STONE))
        a += width
    # Smaller stones wedge the ring from outside.
    for a in (.33,1.05,1.92,2.7,3.05,4.1,4.72,5.95):
        size = rand(.085,.14)
        stone(a,1.36+rand(-.04,.07),(size,size*1.3,size),pick(STONE))


def fuel(m,glow):
    """Logs burned through at the centre, over ash and live coals."""
    turned(m,0,0,[(-.02,.95,'3a3133'),(.075,.86,'463c3c'),(.105,.5,'625856'),(.12,.2,'81766f')],13)
    for i in range(6):
        a = .15+i*tau/6+rand(-.16,.16)
        r = rand(.075,.1)
        tail,tip = polar(a,rand(.76,.86),rand(.2,.27)),polar(a+2.9,.09,rand(.43,.5))
        steps = [0,.34,.46,.64,.83,1]
        bark = pick(['70432f','7f4d33','633a2d'])
        start = tube(m,[tail.lerp(tip,t) for t in steps],[r,r*1.03,r*.96,r*.9,r*.78,r*.55],
                     [bark,'46292a',CHAR,CHAR,CHAR],7,[pick([EDGE,'dfa65d']),CHAR])
        # The heat shows through splits in the charred half.
        for j in range(start+1+2*7,start+1+5*7):
            if rng.random()<.3:
                m.colors[j] = blend('c22a08','ff7a1a',rng.random())
                glow.append(j)
    for _ in range(62):
        d = .8*rng.random()**.62
        a,size = rand(0,tau),rand(.036,.078)
        first = len(m.f)
        heat = rand(0,1.25)-d
        color = blend('c42c08','ff9226',heat) if heat>-.12 else pick([CHAR,'3d3035','93868a'])
        m.lump((*polar(a,d).xy,.1+.07*(1-d)+rand(-.01,.025)),(size,size*.9,size*.8),color,5)
        if heat>-.12:
            glow.extend(range(first,len(m.f)))


def tripod(m):
    # No leg stands between the kettle and the seat or the approach.
    for a,wood in [(1.62,'8a4c2c'),(3.68,'79412a'),(5.72,'935433')]:
        foot,top = polar(a,1.78,-.1),polar(a+pi,.17,2.24)
        steps = [0,.3,.62,.9,1]
        bend = polar(a+pi/2,.035)
        points = [foot.lerp(top,t)+bend*sin(7*t+a) for t in steps]
        tube(m,points,[.067,.06,.055,.047,.042],[wood,'8a5031',wood,'9a5b38'],7,[wood,EDGE])
        for t,s in ((.22,1),(.52,-1)):  # Trimmed side shoots
            p = foot.lerp(top,t)
            tube(m,[p,p+polar(a+s*1.4,.115,.06)],[.03,.021],[wood],5,[wood,EDGE])
    # Turns of rope over the crossing, with a loose tail.
    for i in range(6):
        z = 1.925+.036*i
        r = .122+.018*abs(i-2.5)/2.5+rand(-.004,.006)
        m.pole((0,0,z),(.006*(-1)**i,0,z+.034),r,blend(ROPE,'a98650',.45*(i%2)),9)
    tube(m,[(.1,.08,1.95),(.155,.125,1.87),(.15,.13,1.76)],[.016,.015,.018],[ROPE,'c2a266'],5)


def kettle(m):
    # The spout crosses the view from both the seat and the approach.
    spout = polar(2.12,1)
    side = UP.cross(spout)
    enamel = '2d7f7c'
    def soot(z):
        return blend(SOOT,enamel,smooth(.05,.3,z))
    body = [(0,.23),(.035,.315),(.11,.362),(.2,.358),(.285,.315),(.35,.245)]
    turned(m,0,0,[(KETTLE+z,r,soot(z)) for z,r in body]+[(KETTLE+.375,.225,CREAM)])
    turned(m,0,0,[(KETTLE+z,r,c) for z,r,c in [
        (.366,.236,CREAM),(.393,.236,CREAM),(.425,.195,enamel),(.46,.105,'35918b')]])
    turned(m,0,0,[(KETTLE+.455,.028,BRASS),(KETTLE+.48,.052,BRASS),(KETTLE+.52,.045,'ffdc63')],8)
    def at(d,z):
        return spout*d+UP*(KETTLE+z)
    tube(m,[at(.29,.105),at(.42,.17),at(.485,.285),at(.565,.36)],[.085,.062,.046,.041],
         [soot(.13),soot(.24),enamel],8,[SOOT,'14121a'],side)
    tube(m,[at(.552,.348),at(.575,.369)],[.051,.051],[CREAM],8,None,side)
    # The bail pivots on two lugs and hangs from a hook and chain.
    arch = [at(.262*cos(t*pi/10),.315+.37*sin(t*pi/10)) for t in range(11)]
    tube(m,arch,[.016]*11,[IRON]*10,5,None,side)
    tube(m,arch[4:7],[.028,.031,.028],[OAK,OAK],7,None,side)
    for s in (-1,1):
        m.lump(at(s*.262,.315),(.036,.036,.045),IRON,5)
    z = KETTLE+.655
    tube(m,[(0,0,z+.17),(0,0,z+.1),side*.045+UP*(z+.05),side*.04+UP*z,-side*.02+UP*(z-.01)],
         [.013]*5,[IRON]*4,5,None,spout)
    z += .15
    for i in range(8):
        across = side if i%2 else spout
        for s in (-1,1):
            m.beam(across*s*.022+UP*z,across*s*.022+UP*(z+.068),.012,'474a5c',.014)
        for h in (0,.068):
            m.beam(-across*.028+UP*(z+h),across*.028+UP*(z+h),.013,'474a5c')
        z += .052


def section(x,z,r,cut,n=14):
    """A trunk seen from its end, with the upper side hewn level."""
    return [(x+r*cos(j*tau/n),z+min(r*sin(j*tau/n),cut)) for j in range(n)]


def seat(m):
    x,z,r,cut = 2.14,.41,.285,.155
    for y in (-1.06,1.02):  # Notched bearers keep the trunk off the wet grass.
        tube(m,[(x-.4,y,.055),(x+.42,y+.03,.055)],[.125,.118],['6a3f30'],8,[EDGE,EDGE])
    prev = None
    for y in (-1.58,-1.2,-.62,.05,.7,1.16,1.56):
        k = r*rand(.95,1.045)
        dx = rand(-.018,.018)
        ring = [m.point((u+dx,y,v)) for u,v in section(x,z,k,cut)]
        if prev:
            first = len(m.f)
            m.join(ring,prev,pick(['734632','693e2f','7d4e36']),.13)
            for i in range(first,len(m.f)):
                if m.normal(m.f[i]).z>.97:
                    m.colors[i] = blend('d79a56','e9b469',rng.random())
        else:
            m.face(ring,'5b3529')
        prev = ring
    m.face(ring[::-1],'5b3529')
    for y,s in ((-1.58,-1),(1.56,1)):
        for k,out,color in [(.87,.012,EDGE),(.62,.018,'cf8f4e'),(.52,.024,EDGE),(.22,.03,OAK)]:
            face = [(u,y-s*.02,v) for u,v in section(x,z,r*k,cut*k)]
            m.solid(face[::-s],(0,s*(.02+out),0),color,.02)
    for a,b,k in [((x+.2,-.86,.45),(x+.42,-.97,.56),.062),((x-.2,1.2,.36),(x-.38,1.28,.43),.05)]:
        tube(m,[a,b],[k,k*.82],['6a3f30'],7,[BARK,EDGE])
    blanket(m,x,z,r,cut)


def blanket(m,x,z,r,cut):
    """A striped wool blanket folded over the seat, fringed at both hems."""
    outline = [(-r-.028,-.2),(-r-.035,-.02),(-r*.88,cut+.012),(-.1,cut+.026),(.1,cut+.022),
               (r*.88,cut+.014),(r+.035,-.03),(r+.05,-.25)]
    y = .28
    red = 'b5382a'
    for i,(w,color) in enumerate([(.13,red),(.05,CREAM),(.06,TEAL),(.05,CREAM),(.21,red),
                                  (.05,CREAM),(.06,TEAL),(.05,CREAM),(.13,red)]):
        sag = .014*sin(1.7*i)
        path = [(x+u,z+v-(sag if j in (0,7) else 0)) for j,(u,v) in enumerate(outline)]
        inner = [(x+(u-x)*.93,v-.018) for u,v in path]
        ring = [(u,y,v) for u,v in path+inner[::-1]]
        m.solid(ring,(0,w,0),color,.07)
        for u,v in (path[0],path[-1]):
            for j in range(max(1,round(w/.045))):
                h = y+.022+.045*j
                m.pole((u,h,v+.012),(u+rand(-.006,.006),h,v-.058),.014,CREAM,4,.007)
        y += w


def woodpile(m):
    centre,along = Vector((-.78,2.03,0)),Vector((.94,.34,0))
    across = UP.cross(along)
    for row in range(3):
        for i in range(4-row):
            p = centre+across*((i+row/2-1.5)*.245+rand(-.012,.012))+UP*(.085+.17*row)
            half = along*rand(.36,.45)
            shift = along*rand(-.06,.06)
            billet(m,p-half+shift,p+half+shift,.13,rand(0,tau))


def flames(seconds):
    """Rebuild the vertex positions at each sample, in a fixed order."""
    m = Mesh()
    r = Random(641)
    phase = seconds/PERIOD

    def tongue(x,y,height,radius):
        a,b,c,d = (r.random()*tau for _ in range(4))
        height *= 1+.15*sin(2*tau*phase+a)+.09*sin(5*tau*phase+b)
        lean = Vector((x,y,0))*.16
        prev = None
        sides = 6
        def spine(s):
            # Sway travels up each tongue and is strongest at the tip.
            sway = radius*1.15*s**1.4
            turn = tau*(3*phase-.85*s)
            return Vector((x+sway*sin(turn+c),y+sway*sin(turn+d),.03+height*s))+lean*s*s
        def paint(s):
            color = blend('ffa23a','fb5a10',smooth(0,.36,s))
            return blend(color,'b32608',smooth(.36,.92,s))*r.uniform(.9,1.05)
        for s,k in [(0,.62),(.15,1),(.36,.9),(.58,.62),(.8,.31)]:
            centre = spine(s)
            ring = [m.point(centre+polar(j*tau/sides+a+1.1*s,radius*k*r.uniform(.86,1.14)))
                    for j in range(sides)]
            if prev:
                for j in range(sides):
                    p,q,u,v = prev[j-1],prev[j],ring[j],ring[j-1]
                    m.face((p,q,u),paint(s-.12))
                    m.face((p,u,v),paint(s-.05))
            else:
                m.face(ring[::-1],paint(0))
            prev = ring
        tip = m.point(spine(1))
        for j in range(sides):
            m.face((ring[j-1],ring[j],tip),paint(.95))

    # Short flames spread under the kettle, tall ones climb around it.
    for i in range(5):
        p = polar(i*tau/5+r.uniform(-.3,.3),.17)
        tongue(p.x,p.y,r.uniform(.42,.53),r.uniform(.1,.13))
    for i in range(11):
        a = i*tau/11+r.uniform(-.14,.14)
        p = polar(a,r.uniform(.41,.53))
        # Lower on the near side, where they would hide the kettle.
        height = r.uniform(.68,1)*(1-.42*max(0,cos(a-.6)))
        tongue(p.x,p.y,height,r.uniform(.1,.145))
    for i in range(7):
        p = polar(r.uniform(0,tau),r.uniform(.58,.68))
        tongue(p.x,p.y,r.uniform(.2,.34),r.uniform(.05,.075))

    # Sparks shrink away at both ends of the climb, so none jumps back down.
    for i in range(16):
        t = (phase+r.random())%1
        a = r.uniform(0,tau)+r.uniform(-.8,.8)*t
        p = polar(a,r.uniform(.3,.5)+.22*t,.35+r.uniform(1.2,2)*t)
        p += Vector((sin(9*t+i),cos(8*t+2*i),0))*.05*t
        size = .004+r.uniform(.011,.02)*sin(pi*t)**.6
        low,high = m.point(p-UP*size*1.7),m.point(p+UP*size*1.7)
        ring = [m.point(p+polar(j*tau/4,size)) for j in range(4)]
        color = blend('f4530f','ff9a34',r.random())
        for j in range(4):
            m.face((low,ring[j],ring[j-1]),color)
            m.face((high,ring[j-1],ring[j]),color)
    return m


def ignite(scene,group,mats,site):
    """Animated flames and the light they throw on the camp."""
    fire = flames(0).emit(group,'Campfire | flames & sparks',mats['flame'],Vector(site)+UP*.08)
    fire.visible_shadow = False
    frames = round(PERIOD*scene.render.fps)
    cycle(fire,'Flicker',[flames(i/scene.render.fps).v for i in range(1,frames+1)])
    lamp = bpy.data.lights.new('Campfire | glow','POINT')
    lamp.color = (1,.42,.12)
    lamp.shadow_soft_size = .3
    place(group,lamp,Vector(site)+UP*.72)
    pulse = lamp.driver_add('energy').driver
    pulse.expression = f'95+11*sin(frame*{tau*3/frames:.6f})+7*sin(frame*{tau*7/frames:.6f})'
    flicker = mats['fire rim'].node_tree.nodes['Fire flicker'].inputs[1]
    flicker.driver_add('default_value').driver.expression = f'({pulse.expression})/95'


def camp(m):
    """Returns the faces that glow."""
    m.rng = rng
    glow = []
    clearing(m)
    start = len(m.v)
    ring_stones(m)
    m.rim_from(start,.64)
    fuel(m,glow)
    tripod(m)
    start = len(m.v)
    kettle(m)
    m.rim_from(start,1)
    seat(m)
    woodpile(m)
    return glow
