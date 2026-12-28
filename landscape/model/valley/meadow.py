"""Bell Meadow. Local -X faces the footpath, +Y the spring and +X the granite."""
from contextlib import contextmanager
from math import atan2, cos, hypot, pi, radians, sin, tau
from random import Random

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from .apiary import at, disc, leaf, plate, tuft
from .campfire import tube, turned
from .geometry import Mesh, UP, blend, cycle, place, smooth, tint
from .homestead import BARK, CREAM, EDGE, IRON, OAK, STONE, TEAL, WOOD, roof
from .terrain import BELL, FOOT, samples

rng = Random(1186)
pick, rand = rng.choice, rng.uniform
PERIOD,STEP = 10,2  # 120 keys, two frames apart, 7 repetitions in the flight
BRASS,GOLD,RED = 'c98a1e','ffcf50','b5382a'
HOOF,NOSE,DARK = '3a2629','c98a7c','1d1519'
GINGER = ['a24a1f','b55a25','c46a2c','d07c37']
FRINGE = ['c9742f','dc8f42','e9a855']
BLOND = ['bd7a38','cf9049','dea55c','e8b870']
MOSS = ['6d8a34','7f9a3a','5c7a35']

# Fur roots follow the base mesh. The head frame has X across the face, Y
# along the nose and Z out of the forehead.
NECK = [Vector(p) for p in ((-.68,0,1.24),(-.98,-.03,1.36),(-1.24,-.13,1.47),(-1.41,-.3,1.5))]
HEAD = Matrix.Translation((-1.42,-.34,1.55)) @ Matrix.Rotation(radians(143),4,'Z') @ Matrix.Rotation(radians(-38),4,'X')
CALF = Matrix.Translation((1.2,-1.72,0)) @ Matrix.Rotation(radians(22),4,'Z')
CALF_HEAD = Matrix.Translation((-.6,-.05,.75)) @ Matrix.Rotation(radians(114),4,'Z') @ Matrix.Rotation(radians(-21),4,'X')
TROUGH = (-.62,2.5)
SPOUT = Vector((.36,2.56,1.17))
WATER = .665


@contextmanager
def within(m,matrix):
    start = len(m.v)
    yield
    m.v[start:] = [matrix @ p for p in m.v[start:]]


def orb(m,center,radii,color,n=8,top=None):
    """A smooth, closed ellipsoid for eyes and other small round parts."""
    c = Vector(center)
    a,b,h = radii
    low = m.point(c-UP*h)
    prev = None
    for k in (-.55,.12,.72):
        r = (1-k*k)**.5
        ring = [m.point(c+Vector((a*r*cos(i*tau/n),b*r*sin(i*tau/n),h*k))) for i in range(n)]
        if prev:
            m.join(prev,ring,color,.03)
        else:
            for i in range(n):
                m.face((low,ring[i],ring[i-1]),color)
        prev = ring
    high = m.point(c+UP*h)
    for i in range(n):
        m.face((ring[i-1],ring[i],high),top or color)


def squircle(t):
    c,s = cos(t),sin(t)
    return abs(c)**.82*(1 if c>0 else -1),abs(s)**.82*(1 if s>0 else -1)


def loft(m,rows,paint,n=14,along='x',vary=.06):
    """Rows of (station, height, half width, rise, drop) along local X or Y."""
    prev = None
    for k,(u,h,w,up,down) in enumerate(rows):
        ring = []
        for i in range(n):
            c,s = squircle((i+.5)*tau/n)
            z = h+s*(up if s>0 else down)
            ring.append(m.point((u,w*c,z) if along=='x' else (-w*c,u,z)))
        if prev:
            for i in range(n):
                a,b,c,d = prev[i-1],prev[i],ring[i],ring[i-1]
                t = sin((i)*tau/n)  # Height around the section, -1 to 1
                for f in ([(a,b,c),(a,c,d)] if (i+k)%2 else [(a,b,d),(b,c,d)]):
                    m.face(f,tint(paint(k-1,t))*m.rng.uniform(1-vary,1+vary))
        else:
            m.face(ring[::-1],paint(0,0))
        prev = ring
    m.face(ring,paint(len(rows)-2,0))


def limb(m,points,radii,color,n=10,vary=.06,side=None):
    """A muscular tube with separate radii across it and along its depth."""
    prev = None
    u = Vector(side) if side else UP.cross(points[1]-points[0])
    for i,(p,(w,h)) in enumerate(zip(points,radii,strict=True)):
        axis = (points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        u = (u-axis*u.dot(axis)).normalized()
        v = axis.cross(u)
        ring = [m.point(p+u*w*cos(j*tau/n)+v*h*sin(j*tau/n)) for j in range(n)]
        if prev:
            m.join(prev,ring,color,vary,True)
        else:
            m.face(ring[::-1],color)
        prev = ring
    m.face(ring,color)


def surface(m,start):
    return BVHTree.FromPolygons([p.copy() for p in m.v],m.f[start:])


def lock(m,skin,root,length,width,colors,lift=.035,sweep=(0,0,0),down=-UP,steps=3):
    """One tapered lock. It slides over the skin and hangs where that ends."""
    root = Vector(root)
    p,n,_,_ = skin.find_nearest(root)
    p,n = p-n*.012,n.copy()
    path = [(p,n)]
    for k in range(1,steps+1):
        flow = down+Vector(sweep)
        flow -= n*min(0,flow.dot(n))
        if flow.length<.12:
            flow = Vector(sweep)+down*.2
        q = p+flow.normalized()*length/steps
        near,normal,_,_ = skin.find_nearest(q)
        gap = lift*(1+.35*k/steps)
        if (q-near).dot(normal)<gap:
            q = near+normal*gap
            n = normal.copy()
        path.append((q,n))
        p = q
    prev = None
    for k,(p,n) in enumerate(path[:-1]):
        axis = (path[k+1][0]-path[max(0,k-1)][0]).normalized()
        side = axis.cross(n)
        side = (side if side.length>.01 else axis.orthogonal()).normalized()
        out = side.cross(axis)
        w = width*(.74,1,.78,.6)[k]/2
        ring = [m.point(p+d) for d in (out*w*.62,side*w-out*w*.1,-side*w-out*w*.1)]
        if prev:
            m.join(prev,ring,colors[k-1],.045)
        else:
            m.face(ring[::-1],colors[0])
        prev = ring
    tip = m.point(path[-1][0])
    for j in range(3):
        m.face((ring[j-1],ring[j],tip),tint(colors[-1])*m.rng.uniform(.95,1.05))


def shades(palette,depth=0):
    """Dark at the root and pale at the tip. Depth darkens the lower rows."""
    c = blend(pick(palette),pick(palette),rng.random())
    c = blend(c,'70341c',depth)
    return [c*.8,c,blend(c,palette[-1],.45)]


# The mother. Standing side on, with her head turned to the footpath.
BODY = [(-1.13,1.14,.2,.3,.3),(-1,1.13,.37,.44,.46),(-.74,1.12,.51,.545,.52),(-.35,1.1,.56,.53,.53),
        (.1,1.08,.59,.5,.55),(.52,1.09,.585,.52,.52),(.88,1.12,.52,.515,.46),(1.1,1.15,.39,.43,.38),(1.23,1.17,.2,.27,.25)]


def leg(m,points,radii):
    limb(m,points,radii,'b0602c',8,side=(0,1,0))
    foot = points[-1]
    for s in (-1,1):  # Cloven hooves, splayed a little
        prev = None
        for z,grow,shift in ((-.03,1,0),(.05,.97,.006),(.135,.74,.03)):
            ring = [m.point((foot.x+shift+.112*grow*u,foot.y+s*.052+.05*grow*v,z))
                    for u,v in ((-1.12,-.42),(-.4,-1),(.72,-.9),(.72,.9),(-.4,1),(-1.12,.42))]
            if prev:
                m.join(prev,ring,HOOF,.07)
            else:
                m.face(ring[::-1],HOOF)
            prev = ring
        m.face(ring,HOOF)


def feathers(m,start,foot,top,n=9):
    skin = surface(m,start)
    for j,(z,count,length) in enumerate([(.31,n,.25),(top,n,.29)]):
        for i in range(count):
            a = (i+.5*j)*tau/count+rand(-.12,.12)
            lock(m,skin,(foot.x+.13*cos(a),foot.y+.13*sin(a),z+rand(-.02,.02)),length*rand(.85,1.1),.1,
                 shades(FRINGE if j else GINGER,.1),.014,(.1*cos(a),.1*sin(a),0))


def mother(m):
    start = len(m.f)
    loft(m,BODY,lambda k,t:blend('70341c','b75c26',.5+.6*t))
    torso = surface(m,start)
    legs = [([(-.66,-.29,1),(-.72,-.3,.72),(-.8,-.3,.44),(-.8,-.3,.11)],0),
            ([(-.66,.29,1),(-.65,.3,.72),(-.6,.3,.44),(-.57,.3,.11)],0),
            ([(.82,-.27,1.05),(.72,-.31,.74),(.93,-.3,.47),(.86,-.3,.11)],1),
            ([(.86,.27,1.05),(.84,.31,.74),(1.07,.3,.47),(1.03,.3,.11)],1)]
    for points,back in legs:
        points = [Vector(p) for p in points]
        first = len(m.f)
        leg(m,points,[(.2,.27),(.165,.19),(.1,.105),(.078,.08)] if back else
            [(.18,.23),(.145,.16),(.1,.1),(.078,.08)])
        feathers(m,first,points[-1],.52)
    skin = surface(m,start)
    # Overlapping rows, parted along the spine. The lowest hang past the belly.
    rows = [(82,.42,.17),(56,.44,.165),(31,.44,.16),(6,.42,.155),(-18,.42,.15)]
    for j,(angle,length,width) in enumerate(rows):
        for side in (-1,1):
            for i in range(20):
                x = -1.04+.113*(i+.5*(j%2))+rand(-.025,.025)
                a = radians(angle+rand(-6,6))
                hit = torso.ray_cast((min(x,1.18),0,1.13),(0,side*cos(a),sin(a)))[0]
                if not hit:
                    continue
                belly = 1-.24*abs(x) if j==4 else 1
                lock(m,skin,hit,length*belly*rand(.86,1.16),width*rand(.9,1.15),
                     shades(GINGER,.1*j-.08),.03+.006*(4-j),(rand(-.03,.26),side*.12,0))
    for j,z in enumerate((1.34,1.12,.92)):  # Rump and brisket
        for i in range(7):
            y = (i-3)*.1+rand(-.02,.02)
            for x,sweep in ((1.4,.1),(-1.3,-.1)):
                if x<0 and j==0:
                    continue
                lock(m,skin,(x,y,z+rand(-.04,.04)),rand(.36,.46),.15,shades(GINGER,.08*j),.035-.004*j,(sweep,.3*y,0))


def nostrils(m,k):
    for s in (-1,1):
        orb(m,(s*.088*k,.803,.032),(.036*k,.036,.034*k),'47242a',7)


def face(m,calf=False):
    """The skull, muzzle and eyes. Rows run from the poll to the nose."""
    coat = BLOND if calf else GINGER
    k = 1.06 if calf else 1
    rows = [(-.12,-.02,.15,.12,.14),(0,0,.215,.165,.2),(.14,0,.238,.165,.215),(.27,-.005,.212,.142,.2),
            (.41,-.015,.158,.112,.15),(.53,-.02,.136,.098,.11),(.6,-.02,.15,.1,.088),(.69,-.015,.176,.108,.082),
            (.78,-.012,.166,.096,.07),(.84,-.008,.106,.052,.042)]
    def paint(i,t):
        if i>5:
            return blend('f0cda8',NOSE,smooth(6,8,i+.8*t))
        if i==5:
            return blend(coat[-1],'f0cda8',.62)
        return blend(blend(coat[0],coat[2],.5+.6*t),coat[-1],.2*i*max(0,t))
    first = len(m.v)
    loft(m,[(y,z,w*k,a,b) for y,z,w,a,b in rows],paint,12,'y',.035)
    m.rim_from(first,.32)
    nostrils(m,k)
    for s in (-1,1):
        size = 1.28 if calf else 1.15
        x = s*.209*k
        orb(m,(x,.268,.045),(.034*size,.047*size,.047*size),DARK,9)
        orb(m,(x+s*.026*size,.29,.07),(.011*size,.013*size,.013*size),'fff8e6',5)


def jaw(m,coat):
    first = len(m.f)
    loft(m,[(.1,-.16,.125,.05,.07),(.32,-.158,.105,.05,.065),(.52,-.112,.095,.035,.05),
            (.66,-.092,.112,.03,.05),(.75,-.082,.072,.022,.03)],
         lambda i,t:'70343a' if t>.6 and i>1 else (blend('f0cda8',NOSE,.75) if i>1 else coat[1]),10,'y',.04)
    return first


def lids(m,coat,size=1):
    for s in (-1,1):
        orb(m,(s*.211,.27,.1),(.036*size,.054*size,.018),coat[0],7)


def ear(m,s,palette,n=5):
    """A cupped leaf, pink inside, with long hair along the lower edge."""
    a,b = Vector((s*.19,-.01,.035)),Vector((s*.5,-.025,-.03))
    back = Vector((0,-.05,.02))
    side = Vector((0,.42,.9)).normalized()*.085
    ring = [m.point(q) for q in (a-side*.45,a.lerp(b,.38)-side*1.1,a.lerp(b,.76)-side*.8,b,
                                 a.lerp(b,.74)+side*.72,a.lerp(b,.36)+side,a+side*.45)][::s]
    cup,shell = m.point(a.lerp(b,.42)-back*.1),m.point(a.lerp(b,.42)+back)
    for i in range(7):
        m.face((ring[i],ring[i-1],cup),tint('e39a86')*rand(.93,1.05))
        m.face((ring[i-1],ring[i],shell),tint(palette[1])*rand(.94,1.06))
    return a,b,side


def tassel(m,p,length,width,colors,down):
    """A free lock of hair."""
    p = Vector(p)
    down = Vector(down).normalized()
    side = down.orthogonal().normalized()
    out = down.cross(side)
    prev = None
    for t,w in ((0,.7),(.4,1),(.72,.66)):
        c = p+down*length*t
        ring = [m.point(c+(side*cos(i*tau/3)+out*sin(i*tau/3))*width*w/2) for i in range(3)]
        if prev:
            m.join(prev,ring,colors[0 if t<.5 else 1],.05)
        else:
            m.face(ring[::-1],colors[0])
        prev = ring
    tip = m.point(p+down*length)
    for i in range(3):
        m.face((ring[i-1],ring[i],tip),colors[-1])


def horns(m):
    up,ahead = HEAD.to_3x3().inverted()@UP,Vector((0,cos(radians(38)),sin(radians(38))))
    for s in (-1,1):
        path = [Vector((s*x,-.015,.085))+up*u+ahead*f for x,u,f in
                [(.13,0,0),(.27,.02,.01),(.42,.02,.05),(.57,.045,.1),(.7,.13,.13),(.785,.26,.125),(.825,.4,.09),(.845,.52,.045)]]
        tube(m,path,[.078,.074,.069,.062,.052,.04,.026,.006],
             ['cdb07c','e2c994','f3dfb2','fbeccb','f1dbb4','a58366','553836'],8,['cdb07c','3d282a'],up,.035)
        # Growth rings near the base.
        for i,t in ((0,.75),(1,.35),(1,.85)):
            p = path[i].lerp(path[i+1],t)
            d = (path[i+1]-path[i]).normalized()*.011
            tube(m,[p-d,p+d],[.081,.079],['b89a68'],8,None,up,.03)


class Herd:
    """Build the moving parts once at rest, then pose ranges of vertices."""
    def __init__(self):
        self.m = Mesh()
        self.m.rng = rng
        self.parts = []

    @contextmanager
    def part(self,motion):
        start = len(self.m.v)
        yield
        self.parts.append((start,len(self.m.v),motion))

    def at(self,t):
        points = [p.copy() for p in self.m.v]
        for start,end,motion in self.parts:
            points[start:end] = motion(t,points[start:end])
        return points


def wave(t,cycles,phase=0):
    return sin(tau*cycles*t/PERIOD+phase)


def pulse(t,center,width):
    d = (t-center+PERIOD/2)%PERIOD-PERIOD/2
    return cos(pi*d/width)**2 if abs(d)<width/2 else 0


def about(center,yaw=0,pitch=0,roll=0,frame=Matrix()):
    """Turn around a point, with pitch and roll in the axes of a head."""
    basis = frame.to_3x3().normalized().to_4x4()
    turn = Matrix.Rotation(yaw,4,'Z') @ basis @ Matrix.Rotation(pitch,4,'X') @ Matrix.Rotation(roll,4,'Y') @ basis.inverted()
    c = Matrix.Translation(center)
    return c @ turn @ c.inverted()


def nod(t):
    """Her head drifts between the path and the calf, then shakes off a fly."""
    toss = pulse(t,7.4,1.5)
    yaw = .085*wave(t,1,.4)+.03*wave(t,2,1.9)+.09*toss*sin(tau*2.4*(t-7.4))
    pitch = .05*wave(t,1,2.6)+.026*wave(t,3)+.07*toss
    return about((-1.08,-.06,1.4),yaw,pitch,.04*wave(t,2,.6)+.1*toss*sin(tau*2.4*(t-7.4)+.8),HEAD)


def look(t):
    """The calf watches the nearest butterfly."""
    p = butterfly(0,t)[0]
    q = butterfly(0,t-.35)[0]*.6+p*.4  # A little behind it
    d = (CALF.inverted()@q)-CALF_HEAD.translation
    yaw = max(-.3,min(.3,(atan2(-d.x,d.y)-radians(114)+pi)%tau-pi))
    pitch = max(-.12,min(.2,.55*atan2(d.z,d.xy.length)+.1))
    return CALF @ about((-.42,0,.48),.8*yaw,pitch,.07*wave(t,2,1),CALF_HEAD) @ CALF.inverted()


def rigid(matrix):
    return lambda t,points: [matrix(t) @ p for p in points]


def chew(frame,delta,phase=0,rest=5):
    """A slow, sideways grind that pauses while she listens."""
    inverse = frame.inverted()
    def motion(t,points):
        amount = 1-pulse(t,rest,2.4)
        drop = (.5-.5*cos(tau*1.1*t+phase))*amount
        swing = Matrix.Translation((.016*sin(tau*1.1*t+phase+.8)*amount,.1,-.12)) @ Matrix.Rotation(-.085*drop,4,'X') @ Matrix.Translation((0,-.1,.12))
        turn = delta(t) @ frame @ swing @ inverse
        return [turn @ p for p in points]
    return motion


def blink(frame,delta,times,size=1):
    inverse = frame.inverted()
    top = .11
    def motion(t,points):
        close = max(pulse(t,c,.42) for c in times)
        turn = delta(t) @ frame
        result = []
        for p in points:
            q = inverse @ p
            q.z = top-(top-q.z)*(1+2.6*size*close)
            q.x *= 1+.045*close
            result.append(turn @ q)
        return result
    return motion


def flick(frame,delta,s,times):
    inverse = frame.inverted()
    def motion(t,points):
        a = .07*wave(t,2,s)+sum(.5*pulse(t,c,.36) for c in times)
        hinge = Matrix.Translation((s*.2,0,.03)) @ Matrix.Rotation(-s*a*.55,4,'Y') @ Matrix.Rotation(-s*a,4,'Z') @ Matrix.Translation((-s*.2,0,-.03))
        turn = delta(t) @ frame @ hinge @ inverse
        return [turn @ p for p in points]
    return motion


def necked(delta,base,tip):
    """Blend from the still shoulders to the moving head."""
    axis = tip-base
    def motion(t,points):
        turn = delta(t)
        return [p.lerp(turn@p,smooth(.08,.95,(p-base).dot(axis)/axis.length_squared)) for p in points]
    return motion


def locks_on_head(m,skin,matrix,palette,calf):
    down = (matrix.to_3x3().inverted()@-UP).normalized()
    # An undercoat, then a long fringe parted just off the centre.
    rows = [(9,-.02,.31,.1,0),(8,-.045,.36,.115,1),(6,-.06,.33,.12,2)] if calf else \
           [(10,.0,.42,.09,0),(9,-.03,.5,.1,1),(7,-.055,.47,.11,2)]
    for n,y,length,width,k in rows:
        for i in range(n):
            u = (i+.5)/n*2-1
            c = blend(palette[min(k,len(palette)-1)],palette[-1],rand(0,.45))
            reach = length*(1-.42*abs(u)**1.5)*rand(.9,1.1)
            lock(m,skin,(.17*u,y,.19),reach,width*rand(.9,1.1),[c*.78,c*.95,blend(c,'ffd289',.22)],
                 .018+.017*k,(.24*u+rand(-.09,.09),1.05,.12),down*.35,4)
    for s in (-1,1):  # Cheeks and beard
        for i in range(6):
            y = .02+.082*i
            lock(m,skin,(s*.24,y,-.05-.012*i),rand(.17,.24)*(1-.08*i),.085,shades(palette if calf else GINGER,.06),
                 .014,(0,-.1,0),down)


def cowbell(m,center,k=1):
    """A chased brass bell on two leather loops."""
    x,y,z = center
    with within(m,Matrix.Translation((x,y,z)) @ Matrix.Scale(k,4)):
        for s in (-1,1):
            m.beam((s*.045,0,.02),(s*.045,0,-.07),.036,'5a2c1d',.026)
        turned(m,0,0,[(-.37,.13,'7d4d14'),(-.365,.168,GOLD),(-.345,.166,GOLD),(-.31,.136,BRASS),(-.25,.116,BRASS),
                      (-.245,.121,GOLD),(-.225,.119,GOLD),(-.22,.109,BRASS),(-.13,.096,BRASS),(-.125,.101,GOLD),(-.108,.098,GOLD),
                      (-.075,.074,BRASS),(-.058,.03,BRASS)],12)
        orb(m,(0,0,-.375),(.04,.04,.045),'4a2c22',7)


def collar(m):
    """An embroidered strap around the neck, wider than the coat."""
    axis = (NECK[2]-NECK[1]).normalized()
    side = UP.cross(axis).normalized()
    up = axis.cross(side)
    c = NECK[1].lerp(NECK[2],.52)
    n = 18
    def around(a,grow):  # Snug over the crest, slack at the throat
        return side*(.355+grow)*cos(a)+up*((.375 if sin(a)>0 else .455)+grow)*sin(a)
    def ring(d,grow):
        return [m.point(c+axis*d+around(j*tau/n,grow)) for j in range(n)]
    rows = [(-.085,.0,TEAL),(-.085,.05,GOLD),(-.062,.056,TEAL),(.062,.05,GOLD),(.085,.044,TEAL),(.085,-.01,TEAL)]
    rings = [ring(d,g) for d,g,_ in rows]
    for i,(a,b) in enumerate(zip(rings,rings[1:]+rings[:1])):
        m.join(a,b,rows[i][2],.04)
    for j in range(n):  # Alternating felt diamonds
        a = (j+.5)*tau/n
        p = c+around(a,.05)
        out = around(a,0).normalized()
        across = axis.cross(out)
        size = .036
        diamond = [m.point(p+d) for d in (axis*size+out*.006,across*size+out*.006,-axis*size+out*.006,-across*size+out*.006)]
        peak,back = m.point(p+out*.022),m.point(p-out*.03)
        color = RED if j%2 else CREAM
        for i in range(4):
            m.face((diamond[i-1],diamond[i],peak),color)
            m.face((diamond[i],diamond[i-1],back),color)
    return c-up*.485


def swing(pivot,delta,base,tip):
    axis = tip-base
    w = smooth(.08,.95,(pivot-base).dot(axis)/axis.length_squared)
    def motion(t,points):
        # The bell keeps going for a moment after the neck stops.
        toss = pulse(t,7.8,2.4)
        a = .07*wave(t,3,1.1)+.3*toss*sin(tau*1.9*(t-7.4))
        shift = pivot.lerp(delta(t)@pivot,w)-pivot
        turn = Matrix.Translation(pivot+shift) @ Matrix.Rotation(a,4,'X') @ Matrix.Rotation(.6*a,4,'Y') @ Matrix.Translation(-pivot)
        return [turn @ p for p in points]
    return motion


def swish(t,points):
    root = Vector((1.22,0,1.42))
    result = []
    busy = 1+1.6*pulse(t,3.2,3.4)
    for p in points:
        s = max(0,root.z-p.z)
        a = .16*busy*sin(tau*4*t/PERIOD-1.5*s)*min(1,1.4*s)
        turn = Matrix.Rotation(a,3,'X') @ Matrix.Rotation(-.35*abs(a),3,'Y')
        result.append(root+turn@(p-root))
    return result


def tail(m):
    path = [Vector(p) for p in ((1.14,0,1.46),(1.27,0,1.45),(1.36,0,1.31),(1.39,0,1.08),(1.4,0,.86),(1.4,0,.72))]
    tube(m,path,[.07,.062,.05,.042,.038,.036],['b0602c']*5,6)
    for i in range(11):
        a = i*tau/11+rand(-.2,.2)
        z = rand(.76,.98)
        tassel(m,(1.4+.03*cos(a),.03*sin(a),z),z-rand(.34,.5),.085,[c*.8 for c in shades(GINGER,.12)],(.16*cos(a),.16*sin(a),-1))


def head(herd,matrix,delta,calf=False):
    m = herd.m
    palette = BLOND if calf else FRINGE
    coat = BLOND if calf else GINGER
    with herd.part(rigid(delta)), within(m,matrix):
        start = len(m.f)
        face(m,calf)
        # The skin has to be read before this frame moves into place.
        first = len(m.v)
        locks_on_head(m,surface(m,start),matrix,palette,calf)
        m.rim_from(first,.48)
        if calf:
            for s in (-1,1):
                m.pole((s*.12,-.03,.12),(s*.165,-.05,.225),.036,'cdb07c',6,.014)
        else:
            horns(m)
    with herd.part(chew(matrix,delta,*((1.3,1.6) if calf else (0,5)))), within(m,matrix):
        jaw(m,coat)
    with herd.part(blink(matrix,delta,(2.5,6.1,9.2) if calf else (1.5,4.7,8.6),1.2 if calf else 1)), within(m,matrix):
        lids(m,coat,1.25 if calf else 1.12)
    down = (matrix.to_3x3().inverted()@-UP).normalized()
    for s in (-1,1):
        times = {(-1,False):(2.2,2.65),(1,False):(5.8,),(-1,True):(8.1,),(1,True):(3.6,4)}[s,calf]
        with herd.part(flick(matrix,delta,s,times)), within(m,matrix):
            first = len(m.v)
            a,b,side = ear(m,s,coat)
            for i in range(6):
                p = a.lerp(b,.25+.14*i)
                tassel(m,p+down*.03,rand(.15,.23)*(.8 if calf else 1),.055,shades(palette),down+Vector((s*.25,0,0)))
            m.rim_from(first,.48)


def neck(herd,points,radii,palette,delta,calf=False):
    m = herd.m
    base,tip = points[0],points[-1]
    with herd.part(necked(delta,base,tip)):
        start = len(m.f)
        vertex = len(m.v)
        limb(m,points,radii,palette[1],12)
        skin = surface(m,start)
        axis = (tip-base).normalized()
        side = UP.cross(axis).normalized()
        up = axis.cross(side)
        k = .5 if calf else 1
        rows = [(80,.4),(48,.4),(14,.38),(-22,.36),(-62,.3)]
        for j,(angle,length) in enumerate(rows):
            for s in (-1,1):
                n = 4 if calf else 7
                for i in range(n):
                    t = (i+.3+.4*(j%2))/n
                    p = base.lerp(tip,t)
                    q = points[min(len(points)-2,int(t*(len(points)-1)))]
                    p = q.lerp(points[min(len(points)-1,int(t*(len(points)-1))+1)],t*(len(points)-1)%1)
                    a = radians(angle+rand(-8,8))
                    r = radii[min(len(radii)-1,round(t*(len(radii)-1)))]
                    root = p+side*s*r[0]*cos(a)+up*r[1]*sin(a)
                    lock(m,skin,root,length*k*rand(.85,1.15),.15*(.62 if calf else 1)*rand(.9,1.1),
                         shades(palette,.07*j-.05),(.026+.005*(4-j))*k,tuple(side*s*.1-axis*rand(-.05,.2)))
        m.rim_from(vertex,.48)


def reclining(m):
    """The calf lies with its legs folded. Only the head is animated."""
    with within(m,CALF):
        start = len(m.f)
        loft(m,[(-.55,.31,.13,.16,.18),(-.45,.31,.22,.215,.27),(-.22,.29,.275,.25,.3),(.08,.28,.3,.235,.3),
                (.36,.27,.29,.225,.29),(.54,.25,.2,.17,.27),(.62,.23,.09,.09,.14)],
             lambda k,t:blend('8a5226',BLOND[1],.5+.6*t),12)
        for s in (-1,1):  # Haunches
            orb(m,(.33,s*.22,.2),(.25,.15,.235),BLOND[1],8)
        skin = surface(m,start)
        for j,(angle,length) in enumerate([(80,.25),(46,.25),(12,.22),(-16,.17)]):
            for s in (-1,1):
                for i in range(12):
                    x = -.47+.092*(i+.5*(j%2))+rand(-.02,.02)
                    a = radians(angle+rand(-7,7))
                    hit = skin.ray_cast((min(x,.58),0,.27),(0,s*cos(a),sin(a)))[0]
                    if hit:
                        # Aim at the outer surface where the haunch overlaps.
                        far = skin.ray_cast(hit+Vector((0,s*cos(a),sin(a)))*.6,(0,-s*cos(a),-sin(a)))[0] or hit
                        lock(m,skin,far,length*rand(.85,1.15),.11*rand(.9,1.15),shades(BLOND,.07*j-.05),
                             .02+.004*(3-j),(rand(0,.3),s*.1,0))
        def folded(points,r):
            points = [Vector(p) for p in points]
            tube(m,points,r,[BLOND[1],BLOND[2]][:len(points)-1]*2 if len(points)>3 else [BLOND[1],BLOND[2]],7)
            d = (points[-1]-points[-2]).normalized()
            tube(m,[points[-1]-d*.01,points[-1]+d*.045,points[-1]+d*.085],[r[-1]*1.12,r[-1]*1.1,r[-1]*.72],[HOOF,HOOF],7)
        for s in (-1,1):
            folded([(-.3,s*.16,.12),(-.6,s*.15,.085),(-.46,s*.235,.045)],[.08,.066,.045])
            folded([(.3,s*.3,.09),(.06,s*.38,.06),(-.12,s*.37,.05)],[.07,.055,.045])
        # A tail curled along the flank.
        tube(m,[(.6,0,.3),(.68,-.08,.17),(.62,-.27,.07),(.48,-.42,.05)],[.036,.03,.026,.022],[BLOND[1]]*3,6)
        for i in range(5):
            tassel(m,(.5,-.4,.06),rand(.16,.22),.05,shades(BLOND,.15),(-1+.2*i,-.75+.1*i,-.05))


# Butterflies: colors, home, reach and whole turns in each loop.
FLIGHTS = [
    (('f08a1c','ffc04a'),(-.2,-2.05,.95),(.27,.22,.12),(1,2,3),.3),
    (('5b84e8','a9c4ff'),(2.4,-1.4,1.05),(.75,.6,.18),(1,2,3),1.7),
    (('ffe27a','fff4c4'),(-1.2,-2.1,.75),(.45,.45,.15),(2,1,3),3.1),
    (('f4f0e2','ffd9a0'),(-1.9,2.0,1.3),(.55,.45,.2),(1,2,3),4.4),
    (('e8603a','ffb65a'),(3.2,-.3,1.3),(.45,.45,.2),(2,1,3),.9),
]


def butterfly(i,t,flights=FLIGHTS):
    _,home,reach,turns,phase = flights[i]
    def spot(t):
        return Vector(h+r*wave(t,k,phase+1.3*j) for j,(h,r,k) in enumerate(zip(home,reach,turns)))
    p,d = spot(t),spot(t+.05)-spot(t-.05)
    return p,atan2(d.y,d.x)


def flutter(i,flights=FLIGHTS):
    def motion(t,points):
        p,yaw = butterfly(i,t,flights)
        beat = .35+.85*sin(tau*(2.6+.1*i)*t+i)  # Whole beats in every loop
        frame = Matrix.Translation(p) @ Matrix.Rotation(yaw,4,'Z') @ Matrix.Rotation(-.3,4,'Y')
        result = []
        for q in points:
            if abs(q.y)>.008:
                r = q.y
                q = Vector((q.x,r*cos(beat),q.z+abs(r)*sin(beat)))
            result.append(frame @ q)
        return result
    return motion


def wings(m,colors):
    tube(m,[(-.06,0,0),(-.02,0,0),(.03,0,0),(.05,0,0)],[.004,.0075,.0075,.005],[DARK]*3,4,None,(0,0,1))
    for s in (-1,1):
        for outline,color,edge in [([(.03,.009),(.062,.09),(.03,.125),(-.012,.082),(-.006,.009)],*colors),
                                   ([(-.004,.009),(-.012,.078),(-.052,.088),(-.07,.05),(-.034,.009)],*colors[::-1])]:
            ring = [m.point((x,s*y,0)) for x,y in outline][::s]
            c = sum((Vector(p) for p in outline),Vector((0,0)))/5
            top,low = m.point((c.x,s*c.y,.004)),m.point((c.x,s*c.y,-.004))
            for i in range(5):
                m.face((ring[i-1],ring[i],top),color if i%2 else edge)
                m.face((ring[i],ring[i-1],low),edge)


def wagtail(m):
    """A small bird riding on her back. Towards +X."""
    rows = [(-.2,.012,.008,'2c3440'),(-.09,.018,.012,'2c3440'),(-.07,.034,.036,'5c6b7c'),(-.01,.052,.056,'6b7c8e'),
            (.05,.045,.05,'6b7c8e'),(.085,.032,.036,'e9b92e'),(.115,.036,.036,'44505e'),(.145,.02,.022,'44505e'),(.158,.009,.009,DARK),(.185,.003,.003,DARK)]
    prev = None
    for i,(x,w,h,color) in enumerate(rows):
        z = .1+smooth(0,.14,x)*.055-(.02 if i<2 else 0)
        ring = [m.point((x,w*cos(j*tau/7),z+h*sin(j*tau/7))) for j in range(7)]
        if prev:
            for j in range(7):
                belly = sin((j-.5)*tau/7)<-.2 and 2<=i<=6
                m.face((prev[j-1],prev[j],ring[j],ring[j-1]),'ffd84a' if belly else color)
        else:
            m.face(ring[::-1],color)
        prev = ring
    m.face(ring,DARK)
    for s in (-1,1):
        m.pole((.01,s*.018,.07),(.012,s*.02,-.02),.005,DARK,4)
        orb(m,(.125,s*.032,.163),(.007,.006,.007),'fff8e6',4)


def perch(t,points):
    # Turns with a hop, pumping its tail.
    turn = 2.2+1.1*smooth(1.9,2.15,t)-1.1*smooth(6.4,6.65,t)
    hop = .06*(pulse(t,2.05,.4)+pulse(t,6.55,.4))
    tilt = .07*wave(t,14)*(pulse(t,4.2,2.2)+pulse(t,8.7,2))
    frame = Matrix.Translation((.5,.02,1.63+hop)) @ Matrix.Rotation(turn,4,'Z') @ Matrix.Rotation(tilt,4,'Y')
    return [frame @ p for p in points]


def spring(m,t):
    """Water from the spout, with rings spreading over the trough."""
    phase = t/PERIOD
    drop = SPOUT.z-WATER
    prev = None
    for i in range(7):
        s = i/6
        p = Vector((SPOUT.x+.004*wave(t,20,3*s),SPOUT.y-.13*s**.55,SPOUT.z-.005-(drop+.02)*s*s))
        r = (.034-.013*s)*(1+.17*sin(tau*(30*phase-1.4*s)))
        ring = [m.point(p+Vector((r*1.15*cos(j*tau/6),r*sin(j*tau/6),0))) for j in range(6)]
        if prev:
            for j in range(6):
                m.face((ring[j-1],ring[j],prev[j],prev[j-1]),blend('bfe9ee','f0ffff',(j%3)/2))
        else:
            m.face(ring,'dff8fa')
        prev = ring
    m.face(ring[::-1],'dff8fa')
    x,y = SPOUT.x,SPOUT.y-.13
    for k in range(3):
        age = (8*phase+k/3)%1
        r,width = .05+.2*age,.0015+.011*sin(pi*age)
        rows = [[m.point((x+q*1.35*cos(j*tau/14),y+q*sin(j*tau/14),z)) for j in range(14)]
                for q,z in ((r+width,WATER+.002),(r,WATER+.004+width*.6),(r-width,WATER+.002))]
        for a,b in zip(rows,rows[1:]+rows[:1]):
            m.join(a,b,'c9eef0')
    for k in range(5):  # Splashes
        turn,age = divmod(15*phase+k/5,1)
        a = 2.4*k+tau*.38*(turn%5)
        d = .03+.09*age
        size = .003+.009*sin(pi*age)
        p = Vector((x+d*cos(a),y+d*sin(a),WATER+.004+.32*age*(1-age)))
        ring = [m.point(p+Vector((cos(j*tau/3),sin(j*tau/3),0))*size) for j in range(3)]
        top = m.point(p+UP*size*1.5)
        m.face(ring[::-1],'dff8fa')
        for j in range(3):
            m.face((ring[j-1],ring[j],top),'f0ffff')


def herd():
    h = Herd()
    neck(h,NECK,[(.38,.48),(.33,.42),(.28,.35),(.2,.24)],GINGER,nod)
    with h.part(necked(nod,NECK[0],NECK[-1])):
        pivot = collar(h.m)
    pivot += Vector((-.05,-.03,.02))
    with h.part(swing(pivot,nod,NECK[0],NECK[-1])):
        cowbell(h.m,pivot,1.12)
    head(h,HEAD,nod)
    with h.part(swish):
        first = len(h.m.v)
        tail(h.m)
        h.m.rim_from(first,.48)
    young = [CALF@Vector(p) for p in ((-.36,0,.36),(-.46,-.01,.5),(-.55,-.03,.64),(-.6,-.05,.74))]
    neck(h,young,[(.2,.2),(.17,.18),(.14,.15),(.1,.11)],BLOND,look,True)
    small = CALF @ CALF_HEAD @ Matrix.Scale(.62,4)
    head(h,small,look,True)
    for i,(colors,*_) in enumerate(FLIGHTS):
        with h.part(flutter(i)):
            wings(h.m,colors)
    with h.part(perch):
        wagtail(h.m)
    return h


def release(scene,group,mats,site):
    h = herd()
    def pose(t):
        m = Mesh()
        m.rng = Random(29)
        spring(m,t)
        return m,h.at(t)+m.v
    water,points = pose(0)
    offset = len(h.m.v)
    m = Mesh()
    m.v = points
    m.rim = h.m.rim
    m.f = h.m.f+[tuple(offset+i for i in f) for f in water.f]
    m.colors = h.m.colors+water.colors
    obj = m.emit(group,'Highland | cow, calf & spring',mats['coat'],Vector(site)+UP*.003)
    step = STEP/scene.render.fps
    cycle(obj,'Graze',[pose(i*step%PERIOD)[1] for i in range(1,round(PERIOD/step)+1)],STEP)


# The trough and its surroundings
def paving(m,stones):
    for x,y,r in stones:
        turn,n = rand(0,tau),7
        shape = [r*rand(.84,1.12) for _ in range(n)]
        c = tint(pick(STONE))*rand(.74,.86)
        prev = None
        for s,z in ((1.05,-.06),(1,.034),(.88,.054)):
            ring = [m.point((x+q*s*1.12*cos(turn+j*tau/n),y+q*s*.84*sin(turn+j*tau/n),z)) for j,q in enumerate(shape)]
            if prev:
                m.join(prev,ring,c*(.8 if s==1 else 1),.06)
            else:
                m.face(ring[::-1],c)
            prev = ring
        m.face(ring,c*1.04)


def ground(m):
    """Earth trodden by hooves in front of the trough, fraying into turf."""
    n = 24
    rows = []
    soil = [('8e6f4c','7f6343'),('9a7a52','8c6d48'),('a4865a','96794f'),('a08f55','98894f'),('93a04e','8a9c4a')]
    for k,(d,z) in enumerate([(.22,.018),(.45,.021),(.65,.02),(.82,.017),(.94,.012),(1.06,-.05)]):
        row = []
        for i in range(n):
            a = (i+.5*(k%2)+rand(-.24,.24))*tau/n
            u = d*(1+rand(-.07,.07)+.1*sin(3*a+.6)*smooth(.4,1,d))
            x = -.72+2.02*u*cos(a)-.5*max(0,-sin(a))**4*u
            y = 1.72+1.12*u*sin(a)
            row.append(m.point((x,y,z+(rand(-.006,.006) if z>0 else 0))))
        if rows:
            low,high = row,rows[-1]
            for i in range(n):
                p,q,r,s = low[i-1],low[i],high[i],high[i-1]
                for f in ([(p,q,r),(p,r,s)] if k%2 else [(p,q,s),(q,r,s)]):
                    m.face(f,blend(*soil[k-1],rand(0,1)))
        rows.append(row)
    m.face(rows[0],soil[0][0])
    low = [m.point((*m.v[i].xy,-.12)) for i in rows[-1]]
    m.join(low,rows[-1],'8a9c4a')
    m.face(low[::-1],'8a9c4a')


def trough(m):
    """A larch trunk, hollowed out and hooped, on two granite blocks."""
    cx,cy = TROUGH
    half,r,z = 1.5,.42,.6
    for x in (-1,.92):
        with at(m,cx+x,cy,0,rand(-.12,.12)):
            m.lump((0,0,.12),(.25,.46,.2),pick(STONE),8,.1,True)
    n = 9
    prev = None
    stations = [-half,-1.12,-.7,-.2,.26,.8,1.16,half]
    for k,x in enumerate(stations):
        g = 1+.045*sin(2.1*x+1)+rand(-.015,.015)
        ring = []
        for i in range(n):  # Down the near side and up the far one
            a = pi*(.97+1.06*i/(n-1))
            rim = i in (0,n-1)
            q = r*g*(1 if rim else rand(.98,1.02))
            ring.append(m.point((cx+x,cy+q*cos(a),z+(.125 if rim else .085+q*sin(a)))))
        inner = [m.point((cx+x,cy+v,h)) for v,h in ((-.315,z+.125),(-.24,z-.12),(.24,z-.12),(.315,z+.125))]
        profile = ring+inner[::-1]
        if prev:
            for i in range(len(profile)):
                a,b,c,d = prev[i-1],prev[i],profile[i],profile[i-1]
                if i==0 or i==n:
                    color = blend(OAK,EDGE,rand(.2,.9))
                elif i<n:
                    color = blend('6a4030','8d5b3d',rand(0,1))*(1 if i%2 else .88)
                else:
                    color = '9a6238'
                m.face((a,b,c),tint(color)*rand(.95,1.05))
                m.face((a,c,d),tint(color)*rand(.95,1.05))
        else:
            m.face(profile[::-1],EDGE)
        prev = profile
    m.face(prev,EDGE)
    for s in (-1,1):  # Plugs, with the growth rings showing outside
        x = cx+s*(half-.07)
        m.box((x,cy,z),(.13,.66,.25),blend(OAK,EDGE,.35))
        for q,c in ((.33,'cf8f4e'),(.24,EDGE),(.15,'cf8f4e'),(.07,OAK)):
            arc = [(cy+q*cos(a),z+.05+q*sin(a)) for a in (pi+i*pi/10 for i in range(11))]
            arc = [(v,min(h,z+.05)) for v,h in arc]
            face = [(cx+s*(half-.02),v,h) for v,h in arc]
            m.solid(face if s>0 else face[::-1],(s*(.026+.012*(1-q)),0,0),c,.02)
    for x in (-1.22,1.2):  # Iron hoops
        hoop = [(cx+x,cy+(r+.022)*cos(a),z+.085+(r+.022)*sin(a)) for a in (pi*1.01+i*pi*.98/12 for i in range(13))]
        for d in (-.026,0,.026):
            tube(m,[(u+d,v,h) for u,v,h in hoop],[.019]*13,[IRON]*12,5,None,(1,0,0),.05)
    # The surface is a quilt of facets, paler where it catches the sky.
    xs = [cx-half+.12+i*(2*half-.24)/12 for i in range(13)]
    rows = [[m.point((x+(rand(-.05,.05) if 0<j<3 and 0<i<12 else 0),cy+v+(rand(-.03,.03) if 0<j<3 and 0<i<12 else 0),WATER)) for i,x in enumerate(xs)]
            for j,v in enumerate((-.295,-.1,.1,.295))]
    base = [[m.point((m.v[i].x,m.v[i].y,z-.1)) for i in row] for row in rows]
    for j in range(3):
        for i in range(12):
            a,b,c,d = rows[j][i],rows[j][i+1],rows[j+1][i+1],rows[j+1][i]
            tone = .5+.5*sin(.9*i+1.7*j)
            for f in ([(a,b,c),(a,c,d)] if (i+j)%2 else [(a,b,d),(b,c,d)]):
                m.face(f,blend('2c7f92','64b9bd',.7*tone+rand(-.15,.3)))
            a,b,c,d = base[j][i],base[j][i+1],base[j+1][i+1],base[j+1][i]
            m.face((d,c,b,a),'2c7f92')
    edge = [(0,i) for i in range(12)]+[(j,12) for j in range(3)]+[(3,i) for i in range(12,0,-1)]+[(j,0) for j in range(3,0,-1)]
    for (j,i),(q,p) in zip(edge,edge[1:]+edge[:1]):
        m.face((base[j][i],base[q][p],rows[q][p],rows[j][i]),'2c7f92')
    for x,s,size in ((-1.32,1,.13),(-.86,1,.1),(-.2,1,.15),(.08,1,.09),(1.32,-1,.1),(-1.36,-1,.09),(.86,1,.12)):
        m.lump((cx+x,cy+s*.375,z+.125),(size,.058,.03),pick(MOSS),7,.2)


def fountain(m):
    """A carved post carries the spring water to the trough."""
    x,y = SPOUT.x,3.12
    post = [(-.12,.115,BARK),(.1,.115,WOOD),(.98,.105,WOOD),(1,.085,'5f3322'),(1.035,.085,'5f3322'),(1.055,.105,WOOD),
            (1.36,.103,WOOD),(1.375,.085,'5f3322'),(1.405,.085,'5f3322'),(1.42,.105,OAK),(1.5,.1,OAK)]
    prev = None
    for z,w,color in post:
        ring = [m.point((x+w*u,y+w*v,z)) for u,v in ((-1,-.62),(-.62,-1),(.62,-1),(1,-.62),(1,.62),(.62,1),(-.62,1),(-1,.62))]
        if prev:
            m.join(prev,ring,color,.06)
        else:
            m.face(ring[::-1],color)
        prev = ring
    m.face(ring,color)
    with at(m,x,y,1.49):
        roof(m,(0,0,0),.44,.23,.17,2,.15,True,rng,['1c5a60','2a7478','35807f'],GOLD)
    # The channel is open, so the stream shows from above.
    a,b = Vector((x,y+.06,1.245)),Vector((x,SPOUT.y,SPOUT.z+.005))
    d = b-a
    profile = [(-.07,.06),(-.062,-.03),(0,-.062),(.062,-.03),(.07,.06),(.04,.06),(.032,-.006),(0,-.022),(-.032,-.006),(-.04,.06)]
    ring = [a+Vector((u,0,v)) for u,v in profile]
    low = len(m.f)
    m.solid(ring,d,EDGE,.06)
    m.beam((x,y-.1,.98),(x,y-.36,1.12),.05,WOOD,.05)
    m.solid([a+Vector((u,0,v)) for u,v in ((-.034,.022),(-.03,-.004),(.03,-.004),(.034,.022))],d*.985,'a5dfe6',.05)


def churn(m,x,y,k=1):
    tin,light,shade = '93a4b1','bccad3','6f7f8d'
    turned(m,x,y,[(z*k,r*k,c) for z,r,c in [
        (-.02,.17,shade),(.03,.185,shade),(.045,.175,tin),(.4,.172,tin),(.415,.182,light),(.44,.182,light),(.45,.172,tin),
        (.55,.105,tin),(.64,.1,light),(.655,.13,light),(.69,.132,light),(.7,.07,tin),(.74,.06,light)]],12)
    for s in (-1,1):
        tube(m,[(x+s*k*u,y,k*z) for u,z in ((.1,.6),(.17,.6),(.19,.53),(.165,.47))],[.014*k]*4,[shade]*3,5,None,(0,1,0))


def pail(m,x,y):
    """Coopered staves, two hoops and a rope handle."""
    n = 11
    turned(m,x,y,[(-.01,.13,BARK),(.02,.135,OAK),(.06,.143,OAK),(.062,.153,IRON),(.095,.156,IRON),(.097,.148,EDGE),
                  (.2,.163,OAK),(.202,.172,IRON),(.23,.175,IRON),(.232,.166,EDGE),(.29,.175,EDGE),(.292,.15,EDGE),(.25,.146,'64b9bd')],n)
    tube(m,[(x+.17*cos(a),y+.05*sin(a),.27+.19*sin(a)) for a in (i*pi/7 for i in range(8))],[.013]*8,['d8bd82']*7,5,None,(0,1,0))


def hayrack(m):
    """Slatted sides hold the hay under a shingled roof."""
    with at(m,2.5,1.62,0,-.62):
        for s in (-1,1):
            m.beam((s*.78,0,-.13),(s*.78,0,1.62),.12,BARK,.13)
            for t in (-1,1):
                m.beam((s*.78,t*.4,-.12),(s*.78,t*.03,.62),.075,WOOD,.08)
                m.beam((s*.78,0,1.2),(s*.78,t*.44,1.6),.07,WOOD,.07)
                m.beam((s*.72,t*.05,.52),(s*.72,t*.4,1.2),.06,OAK,.06)
            m.beam((s*.78,-.55,1.6),(s*.78,.55,1.6),.09,WOOD,.1)
        m.beam((-.86,0,.5),(.86,0,.5),.1,WOOD,.09)
        for t in (-1,1):
            m.beam((-.84,t*.41,1.21),(.84,t*.41,1.21),.065,OAK,.075)
            for i in range(9):
                u = -.62+.155*i
                m.beam((u,t*.06,.54),(u+rand(-.012,.012),t*.405,1.2),.034,blend(OAK,EDGE,rand(0,.8)),.034)
        roof(m,(0,0,1.62),1.9,.66,.42,4,.24,False,rng,['8d5a38','a26c42','7c4c32','b07a4a'],'6a3f2c')
        # Packed hay, with stalks poking out between the slats.
        for i in range(5):
            m.lump((-.56+.28*i,rand(-.03,.03),1.0),(.22,.31,.27),blend('c79a3a','dfb953',rand(0,1)),8,.13)
        m.lump((0,0,.75),(.68,.13,.17),'b98a34',9,.1)
        for i in range(120):
            t = pick((-1,1))
            u,z = rand(-.68,.68),rand(.66,1.27)
            y = t*(.06+.52*(z-.54))*rand(.75,1)
            out = Vector((rand(-.7,.7),t*rand(.5,1),rand(-.75,.5))).normalized()*rand(.12,.24)
            m.pole((u,y,z),Vector((u,y,z))+out,.012,pick(['e6c25c','d3a640','f1d67d','bf9336']),3,.004)
        for i in range(46):  # Dropped on the grass
            a,d = rand(0,tau),rand(.05,1)
            p = Vector((.85*d*cos(a),-.3+.42*d*sin(a),.012+.05*(1-d)))
            yaw = rand(0,tau)
            m.pole(p,p+Vector((cos(yaw),sin(yaw),rand(-.02,.14)))*rand(.12,.24),.012,pick(['e6c25c','d3a640','bf9336']),3,.004)


def waysign(m):
    """An arched board with a painted cowbell, beside the footpath."""
    with at(m,-2.44,.62,0,-.62):
        m.beam((0,.05,-.14),(0,.05,1.2),.1,BARK,.1)
        z = .92
        arch = [(-.27,z-.26),(.27,z-.26),(.27,z+.08)]+[(.27*cos(a),z+.08+.21*sin(a)) for a in (i*pi/8 for i in range(1,8))]+[(-.27,z+.08)]
        def grow(k):
            return [(x*k,z+(h-z)*k) for x,h in arch]
        plate(m,grow(1.13),.0,.05,WOOD)
        plate(m,grow(1),.0,.066,EDGE)
        plate(m,grow(.9),.0,.074,TEAL)
        plate(m,[(-.055,z+.12),(.055,z+.12),(.055,z+.19),(-.055,z+.19)],0,.084,RED)
        plate(m,[(-.028,z+.12),(.028,z+.12),(.028,z+.16),(-.028,z+.16)],0,.088,TEAL)
        plate(m,[(-.155,z-.15),(.155,z-.15),(.135,z-.1),(.1,z+.06),(.06,z+.125),(-.06,z+.125),(-.1,z+.06),(-.135,z-.1)],0,.084,GOLD)
        plate(m,[(-.127,z-.075),(.127,z-.075),(.119,z-.035),(-.119,z-.035)],0,.09,RED)
        plate(m,disc(0,z-.165,.034,8),0,.084,CREAM)
        for s in (-1,1):
            m.beam((0,.03,z+.42),(s*.36,.03,z+.2),.17,'2a7478',.035)
        m.beam((0,-.07,z+.43),(0,.13,z+.43),.07,GOLD,.05)


def meadow(m):
    m.rng = rng
    ground(m)
    paving(m,[(-1.62,1.72,.27),(-1.02,1.56,.3),(-.42,1.72,.26),(.16,1.58,.28),(-1.98,1.2,.24),(-2.42,1.72,.22),(.68,1.86,.23)])
    trough(m)
    fountain(m)
    churn(m,1.02,2.82)
    churn(m,1.4,2.62,.8)
    pail(m,.86,2.2)
    hayrack(m)
    waysign(m)
    start = len(m.v)
    mother(m)
    reclining(m)
    m.rim_from(start,.48)


# Planting
def thistle():
    m = Mesh()
    m.rng = rng
    for i in range(7):
        a = i*tau/7+rand(-.2,.2)
        leaf(m,(0,0,0),(.32*cos(a),.32*sin(a),rand(.08,.2)),.12,pick(['6f8f62','83a070','5f7f58']))
    for x,y,h in ((0,0,1),(.2,.05,.78),(-.13,.17,.84),(-.1,-.19,.66)):
        m.pole((x*.3,y*.3,-.1),(x,y,h-.08),.017,'6f8f62',5,.012)
        for k in range(3):
            a,z = 2.4*k+x*9,h*(.3+.19*k)
            leaf(m,(x*(.3+.7*z/h),y*(.3+.7*z/h),z),(x*.8+.16*cos(a),y*.8+.16*sin(a),z+.07),.06,'83a070')
        turned(m,x,y,[(h-.1,.02,'5f7f58'),(h-.06,.058,'6f8f62'),(h-.01,.056,'83a070'),(h+.015,.036,'9b4fb5')],7)
        for i in range(8):
            a = i*tau/8
            m.pole((x+.018*cos(a),y+.018*sin(a),h),(x+.068*cos(a),y+.068*sin(a),h+rand(.07,.1)),.017,pick(['a85cc8','c07ade','9148b0']),3,.006)
        orb(m,(x,y,h+.045),(.03,.03,.045),'d9a0ee',6)
    return m


def poppies():
    m = Mesh()
    m.rng = rng
    tuft(m,9,.42,.42,['6d9a3c','7f9f45','5c8538'])
    for i in range(6):
        a,d = i*2.4+rand(-.3,.3),.42*((i+.6)/6)**.5
        p = Vector((d*cos(a),d*sin(a),rand(.55,1)))
        m.pole((p.x*.55,p.y*.55,-.1),p,.012,'5c8538',3)
        # Four broad, cupped petals around a dark eye.
        r = rand(.12,.155)
        lean = Vector((rand(-.3,.3),rand(-.45,.1),1)).normalized()
        u = lean.orthogonal().normalized()
        v = lean.cross(u)
        n = 8
        ring = [m.point(p+(u*cos(j*tau/n)+v*sin(j*tau/n))*r*(1.06 if j%2 else .9)+lean*r*(.42 if j%2 else .5)) for j in range(n)]
        top,low = m.point(p+lean*.012),m.point(p-lean*.022)
        c = tint(pick(['e2391f','ee4e26','d42f1c']))
        for j in range(n):
            shade = c*(1.04 if (j//2)%2 else .9)
            m.face((ring[j-1],ring[j],top),shade)
            m.face((ring[j],ring[j-1],low),shade*.95)
        orb(m,p+lean*.03,(.026,.026,.026),'2a1a22',6,'5b6a35')
    return m


def heather():
    """A low mound of flowering sprigs."""
    m = Mesh()
    m.rng = rng
    m.lump((0,0,.14),(.4,.4,.26),'5b7340',9,.14,True)
    n = 46
    for i in range(n):
        a,d = i*2.4,.46*((i+.5)/n)**.5
        root = Vector((d*.8*cos(a),d*.8*sin(a),.12))
        tip = Vector((d*1.22*cos(a+.1),d*1.22*sin(a+.1),rand(.56,.7)-1.35*d*d))
        c = blend(pick(['b3579f','c673b0','a34c96']),'efb9d8',rand(0,.45))
        tube(m,[root,root.lerp(tip,.55),root.lerp(tip,.8),tip],[.018,.034,.031,.012],['6f8a45',c*.88,c],4,None,None,.09)
    return m


def garden(group,basin,mat,grass):
    """Poppies and daisies by the path, thistles behind the calf and heather
    along the granite. Short turf stays open around the cattle."""
    near = [o for o in group.objects if o.data.name in {g.name for g in grass}
            and hypot(o.location.x-BELL[0],o.location.y-BELL[1])<6.8]
    bpy.data.batch_remove(near)
    white,yellow,pink = [bpy.data.meshes['Meadow | '+n] for n in ('daisies','buttercups','foxglove')]
    red = poppies().data('Meadow | poppies',mat)
    spiny = thistle().data('Meadow | thistle',mat)
    heath = heather().data('Meadow | heather',mat)
    route = [Vector((p.x-BELL[0],p.y-BELL[1])) for p in samples(FOOT,.3)]
    route = [p for p in route if p.length<9]
    planted = []
    # Keep flowers out of the animals, the timber and the trodden ground.
    solid = [(-.95,-.1,.5),(-.4,0,.62),(.25,0,.66),(.9,0,.6),(-1.75,-.7,.5),(1.15,-1.72,.62),(.62,-1.95,.42),(1.62,-1.55,.42),
             (2.5,1.62,.72),(2.05,1.95,.5),(2.95,1.3,.5),(1.02,2.82,.3),(1.4,2.62,.25),(.86,2.2,.25),(-2.44,.62,.22),(.36,3.12,.25)]
    def plant(x,y,mesh,h,yaw=None,gap=.2):
        if any(hypot(x-u,y-v)<r+.12*h for u,v,r in solid) or -2.25<x<1.05 and 2<y<3:
            return
        if ((x+.72)/1.95)**2+((y-1.72)/1.05)**2<1:
            return
        if min((p-Vector((x,y))).length for p in route)<.68+.2*h:
            return
        if any(hypot(x-u,y-v)<gap*(h+k) for u,v,k in planted):
            return
        u,v = BELL[0]+x,BELL[1]+y
        z,n = basin.ground(u,v)
        if n>.76:
            planted.append((x,y,h))
            place(group,mesh,(u,v,z-.03*h),h,rand(0,tau) if yaw is None else yaw)

    for x,y,h in [(2.2,-1.35,.86),(2.55,-1.75,1.02),(2.35,-2.25,.8),(2.95,-1.2,.9),(-2.3,-.1,.62),(-2.05,3.3,.85),(-2.5,3.05,.7),(3.3,.35,.95)]:
        plant(x,y,spiny,h)
    for x,y,h in [(3.55,2.1,1.1),(3.9,1.5,1.2),(3.35,2.75,1),(2.75,3.1,1.12),(4.15,.8,1.05),(2.1,3.5,.95),(-.95,3.65,1),(-.4,3.8,1.12),(-1.5,3.75,.85)]:
        plant(x,y,pink,h)
    for _ in range(90):  # Heather, thickest at the foot of the granite
        a,d = rand(-.75,1.75),rand(3.5,5.6)
        x,y = d*cos(a),d*sin(a)
        if sin(2.3*a+.8*d)+.4*sin(5*a)>.05:
            plant(x,y,heath,rand(.5,.95),None,.36)
    for _ in range(620):
        a,d = rand(0,tau),2.05+4.6*rng.random()**.8
        x,y = d*cos(a),d*sin(a)
        drift = sin(1.25*x+.9)+.8*sin(1.5*y-.8*x+.4)
        # Low planting in front of the arrival view, thinning out up the hill.
        if rng.random()>(1.15-.13*d)*(.62+.38*smooth(-1,1,drift)):
            continue
        front = y<-1.6 and x<.6
        if drift>.55:
            species = [red,red,red,white]
        elif drift>-.35:
            species = [white,white,yellow,red]
        else:
            species = [yellow,yellow,white,grass[0]]
        plant(x,y,pick([*species,grass[pick((0,1))]]),rand(.26,.42) if front else rand(.34,.62),None,.26)
    # Cropped tufts between their feet, longer grass against the timber.
    for _ in range(130):
        x,y = rand(-2.2,2.3),rand(-2.4,1)
        u,v = BELL[0]+x,BELL[1]+y
        if min((p-Vector((x,y))).length for p in route)>.8 and hypot(x-1.1,y+1.75)>.5:
            place(group,pick(grass[:2]),(u,v,basin.ground(u,v)[0]-.01),rand(.09,.18),rand(0,tau))
    for cx,cy,w,d,n in [(-.62,3.02,1.55,.13,15),(-2.3,2.5,.12,.4,4),(2.5,1.62,.9,.66,12),(-2.44,.62,.22,.22,6),(1.2,2.95,.4,.2,6)]:
        for _ in range(n):
            x,y = cx+rand(-w,w),cy+rand(-d,d)
            u,v = BELL[0]+x,BELL[1]+y
            place(group,pick([*grass[:2],*grass[:2],yellow]),(u,v,basin.ground(u,v)[0]-.02),rand(.24,.42),rand(0,tau))
