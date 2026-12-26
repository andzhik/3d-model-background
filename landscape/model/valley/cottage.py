"""The old cottage at Juniper Crossing: rubble stone, crooked oak and a mossy, sagging roof.

Units are metres from the middle of the house, with the door facing -Y. Every part
draws from its own seed, so a change here leaves the rest of the valley in place.
"""
from contextlib import contextmanager
from math import cos, pi, sin, sqrt, tau
from random import Random

from mathutils import Matrix, Vector, noise

from .campfire import tube, turned
from .geometry import Mesh, UP, blend, clamp, collection, cycle, smooth, tint
from .homestead import BARK, EDGE, IRON, STONE, LitMesh
from .meadow import PERIOD, STEP, Herd, orb, wave, within

ORIGIN = (17.5,10.55,1.32)
OLD_OAK = ['6b4534','75503c','805a42','6a493b']
SILVERED = ['94705a','a07c62','8a6753','a98468']
LIME,BUTTER,DAMP = 'fbe6ba','ecca92','b59a6c'
CLAY = ['a8482f','b9573a','9a4231','c46a47','8c4336','b0604a','cc7c55']
MOSS = ['7f8f3a','68803a','93a045']
BRICK = ['a9573c','bb6a49','954a38','c47b58']
TEAL = ['3f7672','4d857c','376a69','5c9185']
IVY = ['3f7038','4f8240','67953f','35633a']
ROSES = ['f07f86','f8b0a4','e65f70','ffd9c4']
DECK = .478
POTS = [(2.43,.86,7.56),(2.89,.8,7.4)]  # Rims of the two chimney pots


# Shapes
@contextmanager
def closed(m):
    """Turn a closed part to face outwards, however its outline was wound."""
    first = len(m.f)
    yield
    volume = 0
    for f in m.f[first:]:
        a = m.v[f[0]]
        for i,j in zip(f[1:],f[2:]):
            volume += a.dot(m.v[i].cross(m.v[j]))
    if volume<0:
        m.f[first:] = [f[::-1] for f in m.f[first:]]


def loft(m,rings,colors,vary=.05):
    """Join outlines with the same number of corners and cap both ends."""
    with closed(m):
        rows = [[m.point(p) for p in ring] for ring in rings]
        m.face(rows[0][::-1],colors[0])
        for a,b,c in zip(rows,rows[1:],colors):
            m.join(a,b,c,vary)
        m.face(rows[-1],colors[-1])


def plate(m,outline,y,depth,color):
    """Extrude (x, z) points towards the front."""
    with closed(m):
        m.solid([(x,y,z) for x,z in outline],(0,-depth,0),color)


def timber(m,a,b,width,depth=None,colors=OLD_OAK,warp=.016):
    """A hand-hewn beam, never quite straight or square."""
    a,b = Vector(a),Vector(b)
    axis = (b-a).normalized()
    side = UP.cross(axis).normalized() if abs(axis.z)<.999 else Vector((1,0,0))
    up = axis.cross(side)
    n = max(1,round((b-a).length/1.5))
    rings = []
    for i in range(n+1):
        bend = warp*(0<i<n)
        c = a.lerp(b,i/n)+side*m.rng.uniform(-bend,bend)+up*m.rng.uniform(-bend,bend)
        u = side*width/2*m.rng.uniform(.93,1.06)
        v = up*(depth or width)/2*m.rng.uniform(.93,1.06)
        rings.append([c-u-v,c+u-v,c+u+v,c-u+v])
    tone = m.rng.choice(colors)
    loft(m,rings,[tint(tone)*m.rng.uniform(.93,1.07) for _ in range(n)])


def strip(m,points,across,depth,color):
    """A board bent along a line, with its depth upright."""
    w,h = Vector(across)/2,UP*depth/2
    loft(m,[[p-w-h,p+w-h,p+w+h,p-w+h] for p in map(Vector,points)],
         [tint(color)*m.rng.uniform(.93,1.06) for _ in points[1:]])


def leaf(m,p,along,out,size,color):
    """A pointed, folded leaf lying against a surface that faces out."""
    p,out = Vector(p),Vector(out).normalized()
    along = (Vector(along)-out*Vector(along).dot(out)).normalized()
    side = along.cross(out)
    with closed(m):
        ring = [m.point(p+q) for q in (-along*size*.35+out*size*.08,side*size*.46,
                                       along*size*.72+out*size*.05,-side*size*.46)]
        top = m.point(p+out*size*.24)
        c = tint(color)
        for i in range(4):
            m.face((ring[i-1],ring[i],top),c*(1.1 if i in (0,3) else .92))
        m.face(ring[::-1],c*.7)


def knob(m,p,radii,color,n=5):
    """A small bloom or cushion of moss, just a ring between two points."""
    x,y,z = p
    a,b,h = radii
    turn,c = m.rng.uniform(0,tau),tint(color)
    with closed(m):
        low,top = m.point((x,y,z-h)),m.point((x,y,z+h))
        ring = [m.point((x+a*cos(turn+i*tau/n),y+b*sin(turn+i*tau/n),z+h*m.rng.uniform(-.2,.35))) for i in range(n)]
        for i in range(n):
            m.face((ring[i-1],ring[i],top),c*m.rng.uniform(.94,1.08))
            m.face((ring[i],ring[i-1],low),c*.8)


def masonry(m,put,span,low,high,course,depth,colors,skip=None,rough=True):
    """Rubble in rough courses. put(u, z, d) finds a point d out from the wall and
    span(z) its two ends. Leave out the stones where skip(u, z) is true. Bricks are
    not rough and keep all four corners."""
    rand = m.rng.uniform
    z = low
    while z<high-.03:
        h = course*rand(.8,1.2)
        if high-z-h<course*.5:
            h = high-z
        u,end = span(z+h/2)
        while u<end-.02:
            w = course*rand(1.05,2.1)
            if end-u-w<course*.7:
                w = end-u
            if not (skip and skip(u+w/2,z+h/2)):
                g = .05*course
                x0,x1,z0,z1 = u+g,u+w-g,z+g,z+h-g
                cut = [min(w,h)*rand(.12,.32) for _ in range(8)]
                ring = [(x0+cut[0],z0),(x1-cut[1],z0),(x1,z0+cut[2]),(x1,z1-cut[3]),
                        (x1-cut[4],z1),(x0+cut[5],z1),(x0,z1-cut[6]),(x0,z0+cut[7])]
                # Leave one corner of each stone square.
                square = m.rng.randrange(4)
                corners = [(ring[k-1],ring[k]) if k else (ring[7],ring[0]) for k in (0,2,4,6)]
                corners[square] = ((x0,z0),(x1,z0),(x1,z1),(x0,z1))[square],
                ring = [q for corner in corners for q in corner] if rough else [(x0,z0),(x1,z0),(x1,z1),(x0,z1)]
                cx,cz,k,d = (x0+x1)/2,(z0+z1)/2,.86,depth*rand(.65,1.25)
                c = blend(m.rng.choice(colors),m.rng.choice(colors),.4)*rand(.92,1.07)
                loft(m,[[put(x,q,-.03) for x,q in ring],
                        [put(cx+(x-cx)*k,cz+(q-cz)*k,d) for x,q in ring]],[c])
            u += w
        z += h


# The four walls, as (u, z, d) with d out from the plaster
def south(u,z,d): return Vector((u,-2.815-d,z))
def north(u,z,d): return Vector((-u,2.815+d,z))
def east(u,z,d): return Vector((4.015+d,u,z))
def west(u,z,d): return Vector((-4.015-d,-u,z))


# Roofs
class Tiled:
    """A gabled roof that has settled: the ridge sags, the slopes dip and the eaves wander."""
    def __init__(self,center,length,span,rise,cross=False,sag=0,dip=.075,wander=.03,seed=0):
        self.center,self.half,self.span,self.rise = Vector(center),length/2,span,rise
        self.cross,self.sag,self.dip,self.wander,self.seed = cross,sag,dip,wander,seed

    def on(self,s,u,t,h=0):
        """A point on slope s, u along the ridge, t from eave to ridge, h above the rafters."""
        z = self.rise*(t-self.dip*sin(pi*clamp(t)))-self.sag*(1-(u/self.half)**2)*t*t
        z += self.wander*noise.noise((.8*u+self.seed,3.1*s,.5))*(1-t)
        v = s*self.span*(1-t)
        return self.center+Vector((v,u,z+h) if self.cross else (u,v,z+h))

    def frame(self,s,u,t,h):
        """Axes along the ridge, up the slope and out of it."""
        p = self.on(s,u,t,h)
        x = (self.on(s,u+.05,t,h)-p).normalized()
        y = (self.on(s,u,t+.02,h)-p).normalized()
        z = x.cross(y).normalized()
        if z.z<0:
            x,z = -x,-z
        return Matrix.Translation(p) @ Matrix((x,z.cross(x),z)).transposed().to_4x4()

    def moss(self,s,u,t):
        """Damp patches, thickest near the eaves and on the shaded north side."""
        n = noise.noise((.62*u+self.seed+7,2.3*t+5*s,1.7))
        shade = .16 if s>0 and not self.cross else 0
        return smooth(.04,.46,n+.3*(1-t)**2+shade-.13)

    def build(self,m,rows,width,trim,gone=(),hidden=None,bays=12):
        rand,pick = m.rng.uniform,m.rng.choice
        half = self.half
        stations = [-half+2*half*i/bays for i in range(bays+1)]
        steps = (0,.25,.5,.75)
        deck = []
        for u in stations:
            under = [self.on(-1,u,t) for t in steps]+[self.on(1,u,1)]+[self.on(1,u,t) for t in steps[::-1]]
            deck.append(under+[p+UP*.06 for p in under[::-1]])
        loft(m,deck,['4a3029']*bays)
        for s in (-1,1):
            for i in range(rows):
                u = -half-(width*.5 if i%2 else 0)
                j = 0
                while u<half-.02:
                    w = width*rand(.86,1.16)
                    a,b = max(u,-half),min(u+w,half)
                    if half-b<width*.3:
                        b = half
                    u,j = b,j+1
                    if b-a<.05 or (s,i,j) in gone or hidden and hidden(s,a,b,(i+.5)/rows):
                        continue
                    lo = (i-.36+rand(-.07,.07))/rows
                    slip = rand(.12,.3)/rows if rand(0,1)<.035 and i else 0
                    skew = rand(-.05,.05)/rows+(rand(-.18,.18)/rows if slip else 0)
                    end = (i+1)/rows
                    lift = rand(-.008,.012)
                    g,c = .006,.27*(b-a)
                    ring = []
                    for x,t in ((a+c,lo),(b-c,lo),(b-g,lo+.32/rows),(b-g,end),(a+g,end),(a+g,lo+.32/rows)):
                        k = (end-t)/(end-lo)
                        ring.append(self.on(s,x,min(1,t-slip+skew*(1 if x>(a+b)/2 else -1)),.063+.075*k+lift))
                    tone = blend(pick(CLAY),pick(CLAY),.3)*rand(.93,1.08)
                    green = self.moss(s,(a+b)/2,(i+.5)/rows)
                    tone = blend(tone,pick(MOSS),clamp(green*rand(.45,1.0)))
                    # The upper tile hides this one's top edge, so taper it to nothing.
                    with closed(m):
                        top = [m.point(q+UP*.052) for q in ring]
                        low = [m.point(ring[k]) if k not in (3,4) else top[k] for k in range(6)]
                        m.face(top,tone)
                        m.face(low[::-1],tone*.8)
                        for k in (0,1,5):
                            m.face((low[k],low[(k+1)%6],top[(k+1)%6],top[k]),tone*rand(.93,1.02))
                        m.face((low[2],top[3],top[2]),tone)
                        m.face((low[5],top[5],top[4]),tone)
            # Cushions of moss sit on the dampest tiles.
            for _ in range(int(17*half)):
                u,t = rand(-half+.15,half-.15),rand(.03,.93)
                if self.moss(s,u,t)<.62:
                    continue
                r = rand(.07,.15)
                with within(m,self.frame(s,u,t,.17)):
                    knob(m,(0,0,0),(r,r*rand(.6,1),.06),pick(MOSS),6)
            strip(m,[self.on(s,u,0,-.02) for u in stations],(0,.1,0) if not self.cross else (.1,0,0),
                  trim*1.25,pick(OLD_OAK))
            for end in (-1,1):
                along = Vector((0,.12,0) if self.cross else (.12,0,0))
                strip(m,[self.on(s,end*(half+.03),t,.02) for t in (-.02,.25,.5,.75,1)],along,trim*1.75,pick(SILVERED))
        # Half-round ridge tiles, each bedded a little differently
        n = max(4,round(2*half/.4))
        for i in range(n):
            a,b = (self.on(1,-half-.06+(2*half+.12)*k/n,1,.1+rand(-.012,.014)) for k in (i-.08,i+1))
            r = trim*rand(.98,1.12)+(.012 if i%2 else 0)
            across = Vector((1,0,0) if self.cross else (0,1,0))
            shape = [(-1.25,-.85),(1.25,-.85),(.82,.12),(0,.52),(-.82,.12)]
            c = blend(pick(CLAY),pick(MOSS),.55*rand(0,1)**3)
            loft(m,[[p+across*r*x+UP*r*z for x,z in shape] for p in (a,b)],[c])


ROOF = Tiled((0,0,2.86),9.44,3.56,3.02,sag=.34,wander=.09,seed=2)
PORCH = Tiled((0,-3.84,2.6),2.41,1.72,1.02,True,.07,.05,.04,11)
DORMER = Tiled((-2.49,-1.44,4.62),2.68,1.13,.86,True,.05,.05,.02,23)


def beneath(s,a,b,t):
    """Tiles inside the dormer, where nobody will see them."""
    x = DORMER.center.x
    return s<0 and x-.8<a and b<x+.8 and .42<t<.88


def under(y,x=4):
    """Height of the rafters above the gable wall."""
    return ROOF.on(1,x,1-abs(y)/ROOF.span).z


# Walls
def plaster(m,put,a,b,low,high):
    """Lime wash over uneven plaster, stained where the rain splashes up."""
    rand = m.rng.uniform
    nu,nz = round((b-a)/.55),6
    with closed(m):
        grid = [[m.point(put(a+(b-a)*(i+(rand(-.3,.3) if 0<i<nu else 0))/nu,
                             low+(high-low)*(k+(rand(-.3,.3) if 0<k<nz else 0))/nz,
                             rand(-.014,.014))) for i in range(nu+1)] for k in range(nz+1)]
        for k in range(nz):
            for i in range(nu):
                p,q,r,s = grid[k][i],grid[k][i+1],grid[k+1][i+1],grid[k+1][i]
                for f in ((p,q,r),(p,r,s)):
                    c = sum((m.v[j] for j in f),Vector())/3
                    n = .5+.8*noise.noise(c*.9)
                    tone = blend(LIME,BUTTER,n)
                    m.face(f,blend(tone,DAMP,.75*smooth(1.25,.45,c.z+.35*n))*rand(.98,1.02))
        rim = (grid[0]+[row[-1] for row in grid[1:]]+grid[-1][-2::-1]+[row[0] for row in grid[-2:0:-1]])
        spots = [(a,low),(b,low),(b,high),(a,high)]
        back = [m.point(put(*q,-.08)) for q in spots]
        corners = [0,nu,nu+nz,2*nu+nz]
        for i in range(4):
            start,stop = corners[i],corners[(i+1)%4] or len(rim)
            edge = [rim[j%len(rim)] for j in range(start,stop+1)]
            m.face(edge[::-1]+[back[i],back[(i+1)%4]],BUTTER)
        m.face(back[::-1],BUTTER)


def bare(m,put,u,z,r,squash=.7):
    """Plaster has come away here and shows the bricks behind."""
    rand = m.rng.uniform
    ring = []
    for i in range(11):
        a,k = tau*i/11,rand(.8,1.12)
        ring.append((u+r*k*cos(a),z+r*squash*k*sin(a)))
    loft(m,[[put(*p,-.03) for p in ring],[put(*p,.021) for p in ring]],['b08d72'])
    masonry(m,put,lambda q: (u-r,u+r),z-r*squash,z+r*squash,.092,.036,BRICK,
            lambda p,q: ((p-u)/r)**2+((q-z)/(r*squash))**2>.5,False)


def walls(m):
    rand,pick = m.rng.uniform,m.rng.choice
    m.box((0,0,.16),(8.08,5.72,.6),'6e5c60')
    m.box((0,0,1.88),(7.94,5.54,2.9),BUTTER)
    for put,half in ((south,4),(north,4),(east,2.8),(west,2.8)):
        plaster(m,put,-half,half,.42,3.36)
        # The footing climbs at the corners, where the builders used the best stone.
        def height(u):
            return .47+.62*smooth(.95,.2,half-abs(u))+.07*noise.noise((1.7*u,half,9))
        masonry(m,put,lambda z: (-half-.09,half+.09),-.17,1.15,.26,.105,STONE,
                lambda u,z: z>height(u) or (put is south and abs(u)<1.3))
    for spot in ((south,-1.42,.86,.26),(south,1.55,2.92,.25),(east,-.02,1.0,.44),(east,2.28,2.78,.3),
                 (north,-1.0,.98,.4),(north,3.1,2.82,.28),(west,.1,2.5,.36),(west,-2.2,.95,.33)):
        bare(m,*spot)
    # Frame
    for s in (-1,1):
        timber(m,(-4.12,s*2.83,3.24),(4.12,s*2.83,3.24),.2,.22)
        timber(m,(s*4.04,-2.95,3.27),(s*4.04,2.95,3.27),.2,.22)
        for x in (-3.94,-1.2,1.2,3.94):
            timber(m,(x,s*2.85,.5 if abs(x)<2 else .98),(x,s*2.85,3.2),.19,.17)
        for y in (-2.73,0,2.73):
            timber(m,(s*4.05,y,.5 if y==0 else .98),(s*4.05,y,3.2),.17,.19)
        timber(m,(-3.9,s*2.835,.53),(3.9,s*2.835,.53),.15,.17) if s>0 else None
        for x in (-1,1):  # Curved braces in the corner bays
            timber(m,(x*3.87,s*2.835,2.42),(x*3.2,s*2.835,3.14),.1,.13)
            timber(m,(s*4.035,x*2.66,2.42),(s*4.035,x*2.05,3.16),.1,.13)
        # Gable: thin wall, silvered boards and purlin ends
        edge = [-2.8,-2,-1,0,1,2,2.8]
        with closed(m):
            m.solid([(s*3.84,-2.8,3.3),(s*3.84,2.8,3.3)]+[(s*3.84,y,under(y)-.02) for y in edge[::-1]],
                    (s*.16,0,0),'5d4034')
        y = -2.6
        while y<2.6:
            w = min(rand(.27,.42),2.6-y)
            a,b = y+.008,y+w-.008
            low = 3.36+rand(-.05,.03)
            top = [(a,under(a)-.05),(b,under(b)-.05)]
            if a<0<b:
                top.insert(1,(0,under(0)-.05))
            if w>.05 and min(h for _,h in top)>low+.08:
                with closed(m):
                    m.solid([(s*3.98,a,low+.05),(s*3.98,(a+b)/2,low),(s*3.98,b,low+.05)]+
                            [(s*3.98,p,h) for p,h in top[::-1]],
                            (s*rand(.07,.1),0,0),blend(pick(SILVERED),'b0622f',rand(0,.55)))
            y += w
        for y in (-2.69,-1.52,0,1.52,2.69):
            z = under(y,4.4)-.13
            timber(m,(s*3.95,y,z),(s*4.62,y,z),.17,.19)
        for i in range(12):
            x = (i-5.5)*.75
            timber(m,ROOF.on(s,x,.27,-.09),ROOF.on(s,x,.012,-.1),.1,.14,warp=0)


# Chimney
def lean(z):
    """The stack has leaned a little to the east over the years."""
    return Vector((2.65+.022*(z-4.6)**1.5,.84,z))


def chimney(m):
    def half(z):
        return .55-.045*(z-4.4)
    rings = []
    for z in (4.2,4.9,5.6,6.3,6.9):
        c,h = lean(max(z,4.6)),half(z)-.02
        c.z = z
        rings.append([c+Vector((x*h,y*h,0)) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))])
    loft(m,rings,['7d6a66']*4)
    for k in range(4):
        turn = Matrix.Rotation(k*tau/4,3,'Z')
        def put(u,z,d):
            c = lean(max(z,4.6))
            c.z = z
            return c+turn@Vector((u,-half(z)-d,0))
        def hidden(u,z):
            p = put(u,z,.07)
            return z+.16<ROOF.on(1 if p.y>0 else -1,p.x,1-abs(p.y)/ROOF.span).z
        masonry(m,put,lambda z: (-half(z)-.03,half(z)+.03),4.35,6.9,.23,.07,
                STONE+['a88f7c','8b7a72'],hidden)
    c = lean(6.9)
    for z,w,h,color in ((6.93,1.18,.11,'9a867e'),(7.03,1.32,.1,'ad9689'),(7.11,1.02,.08,'857470')):
        r = m.rng.uniform
        with closed(m):
            m.solid([(c.x+x*w/2*r(.94,1.04),c.y+y*w/2*r(.94,1.04),z-h/2)
                     for x,y in ((-1,-1),(0,-1.04),(1,-1),(1,1),(0,1.03),(-1,1))],(0,0,h),color)
    for (x,y,z),color in zip(POTS,('bd6442','a95538')):
        turned(m,x,y,[(7.1,.165,color),(z-.17,.128,color),(z-.13,.165,'d07c55'),(z-.03,.168,'d07c55'),
                      (z,.142,color),(z-.02,.105,'3a2624'),(z-.12,.1,'241819')],9)
    for _ in range(9):
        a = m.rng.uniform(0,tau)
        knob(m,(c.x+.6*cos(a),c.y+.58*sin(a),7.09),(.1,.09,.04),m.rng.choice(MOSS))


# Windows
HEART = [(0,-.1),(.085,-.005),(.09,.05),(.05,.083),(0,.048),(-.05,.083),(-.09,.05),(-.085,-.005)]


def panes(m,w,h,columns,rows,y,color='f0dfb6'):
    for i in range(columns+1):
        wide = .062 if i in (0,columns) else .05 if 2*i==columns else .026
        m.box((w*(i/columns-.5),y,0),(wide,.05,h+.05),color)
    for k in range(rows+1):
        m.box((0,y-.002,h*(k/rows-.5)),(w+.05,.05,.062 if k in (0,rows) else .026),color)


def curtains(m,w,h,y,color):
    """Tied back to either side, with a frill along the top."""
    for s in (-1,1):
        fall = [(.5,.5),(.05,.5),(.1,.3),(.24,.1),(.4,-.06),(.36,-.3),(.34,-.5),(.5,-.5)]
        plate(m,[(s*x*w,z*h) for x,z in fall],y,.018,color)
        m.box((s*.44*w,y-.02,-.06*h),(.12*w,.02,.04*h),'c8694f')
    n = 8
    lower = [(w*(i/n-.5),h*(.37 if i%2 else .33)) for i in range(n+1)]
    plate(m,lower+[(w/2,h*.5),(-w/2,h*.5)],y-.012,.014,'fff0d0')


def shutter(m,s,tilt=0,heart=True):
    """Three faded boards on a pair of battens, hung at local x = 0."""
    rand,pick = m.rng.uniform,m.rng.choice
    with within(m,Matrix.Translation((s*.67,0,0)) @ Matrix.Rotation(tilt,4,'Y')):
        for j in range(3):
            h = 1.36+rand(-.03,.03)
            color = blend(pick(TEAL),pick(SILVERED),rand(.02,.26))
            m.box((s*(.09+.147*j),-.09,rand(-.01,.01)),(.139,.06,h),color)
        for h in (-.45,.45):
            m.box((s*.235,-.135,h),(.45,.045,.085),blend(TEAL[2],BARK,.25))
            m.box((s*.03,-.15,h),(.13,.03,.05),IRON)
        if heart:
            plate(m,[(s*.237+x*1.15,z*1.15+.14) for x,z in HEART],-.115,.018,'f6dfae')


def flowers(m,width,y,z):
    """Geraniums crowd a weathered trough and spill over the front."""
    rand,pick = m.rng.uniform,m.rng.choice
    timber(m,(-width/2,y,z),(width/2,y,z),.34,.25,SILVERED,.008)
    m.box((0,y-.175,z+.09),(width+.05,.035,.06),'c29a78')
    for s in (-1,1):
        m.beam((s*width*.36,y+.27,z-.42),(s*width*.36,y-.05,z-.1),.07,'6b4534')
    n = 7
    for i in range(n):
        x = width*((i+.5)/n-.5)
        knob(m,(x,y+rand(-.05,.05),z+.17),(.17,.18,.13),pick(IVY),6)
        for _ in range(2):
            knob(m,(x+rand(-.06,.06),y+rand(-.2,.06),z+rand(.22,.35)),(rand(.08,.1),rand(.08,.1),.065),
                 pick(['ee4b3c','f26d55','d93a3a','ffd0b4']),6)
    for i in range(18):
        x = rand(-.48,.48)*width
        leaf(m,(x,y-.2-rand(0,.03),z+rand(-.24,.12)),(rand(-.5,.5),0,-1),(0,-1,.25),rand(.09,.15),pick(IVY))


def window(m,lights,center,angle=0,scale=.84,box=False,tilts=(0,0),shutters=True,rows=4,cloth='f7e3bd'):
    """A small-paned casement, facing local -Y."""
    matrix = Matrix.Translation(center) @ Matrix.Rotation(angle,4,'Z') @ Matrix.Scale(scale,4)
    with within(m,matrix):
        m.box((0,-.035,0),(1.3,.12,1.48),BARK)
        curtains(m,1.09,1.26,-.121,cloth)
        panes(m,1.12,1.28,4,rows,-.166)
        timber(m,(-.83,-.12,.8),(.83,-.12,.8+m.rng.uniform(-.03,.03)),.2,.14)
        timber(m,(-.76,-.15,-.74),(.76,-.15,-.74),.3,.095,SILVERED,.006)
        if shutters:
            for s,tilt in zip((-1,1),tilts):
                shutter(m,s,tilt)
        if box:
            flowers(m,1.38,-.37,-.83)
    # The source sits outside the frame, where it catches the shutters and flowers.
    turn = Matrix.Rotation(angle,3,'Z')
    lights.glass(matrix@Vector((0,-.106,0)),(scale*1.09,scale*.041,scale*1.26),4.4*scale,
                 angle,turn@Vector((0,-.46,0)),'ffb844')


def dormer(m,lights):
    """A small projecting gable over the western flower box."""
    pick = m.rng.choice
    x,y,_ = DORMER.center
    front = -2.38
    m.box((x,-1.3,4.1),(1.68,2.1,1.2),'5d4034')
    def rake(u):
        return DORMER.on(1,0,1-abs(u)/DORMER.span).z
    for i in range(9):  # Upright boards, up to the rafters
        u = (i-4)*.19
        ends = sorted((u-.088,u+.088))
        plate(m,[(x+ends[0],3.55),(x+ends[1],3.55),(x+ends[1],rake(ends[1])-.03),(x+u,rake(u)-.03),
                 (x+ends[0],rake(ends[0])-.03)],front+.06,.1+.012*(i%2),blend(pick(SILVERED),'b0622f',.3))
    with within(m,Matrix.Translation((x,front,4.32)) @ Matrix.Scale(.72,4)):
        m.box((0,-.05,0),(1.52,.13,1.16),BARK)
        curtains(m,1.34,1.0,-.136,'f3cfae')
        panes(m,1.36,1.02,4,3,-.18)
        timber(m,(-.98,-.14,.62),(.98,-.14,.62),.2,.13)
        timber(m,(-.98,-.17,-.63),(.98,-.17,-.63),.34,.11,SILVERED,.006)
    lights.glass((x,front-.087,4.32),(.965,.03,.72),2.6,offset=(0,-.35,0),color='ffb844')
    plate(m,[(x+u*1.5,z*1.5+5.05) for u,z in HEART],front-.03,.04,'5a372c')
    DORMER.build(m,5,.32,.12)


# Porch
def doorway(m,lights):
    """An arched plank door in a surround of worn stone."""
    rand,pick = m.rng.uniform,m.rng.choice
    r,spring = .57,1.96
    def arc(x,q=r):
        return spring+sqrt(max(0,q*q-x*x))
    outline = [(-r-.05,DECK-.04),(r+.05,DECK-.04)]+[((r+.05)*cos(pi*i/10),spring+(r+.05)*sin(pi*i/10)) for i in range(11)]
    plate(m,outline,-2.8,.15,'2e211f')
    n = 7
    for i in range(n):
        a,b = r*(2*i/n-1)+.006,r*(2*i/n+2/n-1)-.006
        plate(m,[(a,DECK+.015),(b,DECK+.015),(b,arc(b)-.015),((a+b)/2,arc((a+b)/2)-.012),(a,arc(a)-.015)],
              -2.94,.075+rand(0,.012),blend(pick(TEAL),pick(SILVERED),rand(.02,.2)))
    for z in (.82,1.52):  # Hand-forged strap hinges
        plate(m,[(-r+.01,z-.045),(.2,z-.028),(.31,z-.055),(.4,z),(.31,z+.055),(.2,z+.028),(-r+.01,z+.045)],
              -3.02,.026,IRON)
        for x in (-.44,-.12,.17):
            m.pole((x,-3.04,z),(x,-3.063,z),.021,'59586a',5)
    z = 1.99
    m.box((0,-3.035,z),(.46,.045,.46),BARK)
    lights.glass((0,-3.062,z),(.37,.03,.37),1.5,offset=(0,-.3,0),color='ffbf52')
    m.box((0,-3.08,z),(.03,.03,.38),'6b4534')
    m.box((0,-3.081,z),(.38,.03,.03),'6b4534')
    m.pole((.41,-3.02,1.27),(.41,-3.07,1.27),.055,IRON,8)
    ring = [(.41+.065*sin(a),-3.085,1.2+.065*cos(a)) for a in (tau*k/8 for k in range(8))]
    tube(m,ring+[ring[0]],[.013]*9,['ffc467']*8,5,side=(0,1,0))
    # Jambs and arch
    for s in (-1,1):
        z = DECK-.02
        while z<spring-.02:
            h = min(rand(.24,.4),spring-z)
            if spring-z-h<.12:
                h = spring-z
            wide = rand(.15,.25)
            c = pick(STONE)
            loft(m,[[(s*q,y,p) for q,p in ((r+.01,z+.008),(r+wide,z+.008),(r+wide,z+h-.008),(r+.01,z+h-.008))]
                    for y in (-2.78,-3.02-rand(0,.04))],[c])
            z += h
    n = 7
    for i in range(n):
        a,b = pi*i/n+.014,pi*(i+1)/n-.014
        q = r+(.25 if i==n//2 else rand(.16,.2))
        c = 'c3ae99' if i==n//2 else pick(STONE)
        loft(m,[[(d*cos(t),y,spring+d*sin(t)) for d,t in ((r+.01,a),(q,a),(q,b),(r+.01,b))]
                for y in (-2.78,-3.03-rand(0,.03))],[c])


def rocker(m):
    """A rocking chair with a patchwork quilt, facing -Y and standing on z = 0."""
    oak,dark = '9a6a45','7c5237'
    for s in (-1,1):
        x = s*.215
        tube(m,[(x,y,.02+.42*y*y) for y in (-.36,-.2,0,.2,.36)],[.02]*5,[dark]*4,5,side=(1,0,0))
        tube(m,[(x,-.2,.035),(x,-.21,.38),(x,-.2,.6)],[.021,.025,.018],[oak]*2,6)
        tube(m,[(x,.19,.035),(x,.2,.38),(x*.98,.33,1.08)],[.021,.024,.018],[oak]*2,6)
        m.beam((x,-.27,.61),(x,.25,.62),.065,oak,.026)
        orb(m,(x*.98,.335,1.1),(.026,.026,.032),dark,6)
    m.box((0,0,.385),(.47,.46,.035),oak)
    for z,y in ((.62,.245),(.84,.287),(1.0,.317)):
        m.box((0,y,z),(.4,.022,.09),dark)
    # Quilt over the back and the seat, in patches
    patches = ['d9685a','f2d9a6','5c9185','e8a64e','b65a6a','f7ead0']
    path = [(.36,.62),(.34,1.09),(.29,1.1),(.215,.62),(.17,.43),(-.23,.43),(-.262,.24)]
    for i,(p,q) in enumerate(zip(path,path[1:])):
        for j in range(4):
            a,b = -.17+.085*j,-.085+.085*j
            d = Vector((0,q[0]-p[0],q[1]-p[1]))
            out = Vector((0,-d.z,d.y)).normalized()*.022
            if d.y>0:
                out = -out
            with closed(m):
                m.solid([(a,p[0],p[1]),(b,p[0],p[1]),(b,q[0],q[1]),(a,q[0],q[1])],out,patches[(2*i+j*5)%6])


def pumpkin(m,x,y,z,r,color):
    n = 14
    rings = []
    for h,k in ((0,.45),(.16,.85),(.52,1),(.86,.8),(1,.38),(.93,.12)):
        rings.append([(x+r*k*(1 if i%2 else .87)*cos(tau*i/n),y+r*k*(1 if i%2 else .87)*sin(tau*i/n),z+1.35*r*h)
                      for i in range(n)])
    loft(m,rings,[tint(color)*k for k in (.8,.95,1,1.05,.85)],.04)
    tube(m,[(x,y,z+1.2*r),(x+.01,y,z+1.5*r),(x+.05,y+.02,z+1.68*r)],[.03,.022,.026],['6f7a3a']*2,5)


def daisies(m,x,y,z):
    """A clay pot of daisies standing at height z."""
    rand,pick = m.rng.uniform,m.rng.choice
    turned(m,x,y,[(z,.085,'a95538'),(z+.17,.12,'bd6442'),(z+.17,.14,'d07c55'),(z+.23,.14,'d07c55'),(z+.215,.1,'4a3029')],8)
    for _ in range(5):
        a,d = rand(0,tau),rand(0,.1)
        m.lump((x+d*cos(a),y+d*sin(a),z+rand(.24,.33)),(.075,.075,.07),pick(IVY),5)
    for _ in range(5):
        a,d = rand(0,tau),rand(.03,.15)
        knob(m,(x+d*cos(a),y+d*sin(a),z+rand(.36,.44)),(.05,.05,.04),pick(['fff6de','ffe2a0','f8b0a4']))


def porch(m,lights):
    rand,pick = m.rng.uniform,m.rng.choice
    m.box((0,-3.72,.2),(2.94,1.6,.42),'5d4034')
    masonry(m,lambda u,z,d: Vector((u,-4.5-d,z)),lambda z: (-1.5,1.5),-.12,.39,.25,.05,STONE)
    for s in (-1,1):
        masonry(m,lambda u,z,d: Vector((s*(1.46+d),u,z)),lambda z: (-4.52,-2.95),-.12,.39,.25,.05,STONE)
    for j in range(8):
        y = -3.02-j*.212
        with closed(m):
            a,b = -1.55-rand(0,.05),1.55+rand(0,.05)
            m.solid([(a,y-.1,.39),(b,y-.1+rand(-.006,.006),.39),(b,y+.1,.39),(a,y+.1,.39)],(0,0,DECK-.39+rand(-.006,.006)),pick(SILVERED))
    # Two treads, hollowed by use
    for y,z,w,d in ((-5.12,.13,2.34,.52),(-4.76,.29,1.98,.46)):
        rows = []
        for i in range(7):
            u = i/3-1
            dish = .035*(1-u*u)
            x,b,f = u*w/2,y+d/2,y-d/2*rand(.93,1.05)*(.86 if abs(u)==1 else 1)
            rows.append([(x,b,z-.34),(x,f,z-.34),(x,f-.01,z-.035-dish),(x,f+.04,z-dish),(x,b,z-dish*.6)])
        loft(m,rows,[blend(pick(STONE),'b3a093',.5) for _ in range(6)])
    for s in (-1,1):
        for y in (-3.1,-4.38):
            foot,head = Vector((s*1.31,y,DECK-.02)),Vector((s*1.31,y,2.7))
            bend = [foot.lerp(head,k)+Vector((rand(-.035,.035),rand(-.035,.035),0))*(0<k<1) for k in (0,.2,.45,.7,1)]
            tube(m,bend,[.105,.092,.086,.085,.095],[blend(pick(OLD_OAK),pick(SILVERED),.35) for _ in range(4)],8,side=(1,0,0))
            m.lump((s*1.31,y,DECK+.03),(.17,.17,.09),pick(STONE),7,.12)
            tube(m,[(s*1.31,y,2.12),(s*1.13,y,2.42),(s*.78,y,2.7)],[.055,.05,.055],[pick(OLD_OAK)]*2,6)
        timber(m,(s*1.31,-4.42,1.2),(s*1.31,-3.02,1.22),.13,.1,SILVERED)
        timber(m,(s*1.31,-4.4,.66),(s*1.31,-3.05,.66),.07,.07)
        for j in range(5):
            y = -3.3-.215*j
            tube(m,[(s*1.31,y,.62),(s*1.31+rand(-.02,.02),y+rand(-.02,.02),.92),(s*1.31,y,1.18)],[.026,.031,.025],[pick(SILVERED)]*2,6)
        timber(m,(s*1.31,-4.9,2.75),(s*1.31,-2.85,2.75),.16,.17)
        tube(m,[(s*1.31,-4.45,2.18),(s*1.31,-4.7,2.42),(s*1.31,-4.88,2.7)],[.05,.046,.05],[pick(OLD_OAK)]*2,6)
        for z in (1.89,2.21):
            m.box((s*.98,-3.11,z),(.23,.23,.05),IRON)
        lights.glass((s*.98,-3.11,2.05),(.17,.17,.28),1.7)
        for dx in (-.09,.09):
            m.box((s*.98+dx,-3.2,2.05),(.02,.02,.3),IRON)
        m.pole((s*.98,-3.11,2.23),(s*.98,-3.11,2.33),.13,IRON,4,.03)
        m.beam((s*.98,-2.85,2.36),(s*.98,-3.13,2.36),.035,IRON)
    timber(m,(-1.5,-4.68,2.74),(1.5,-4.68,2.74),.15,.17)
    timber(m,(0,-4.68,2.8),(0,-4.68,3.5),.11)
    for s in (-1,1):
        tube(m,[(s*.08,-4.7,2.83),(s*.42,-4.7,2.95),(s*.66,-4.7,3.17)],[.036]*3,[pick(OLD_OAK)]*2,6)
    # The old horseshoe brings luck to the gable.
    shoe = [(.105*sin(a),-4.785,3.12-.12*cos(a)) for a in (-2.5+5*k/9 for k in range(10))]
    tube(m,shoe,[.02]*10,['8a8494']*9,5,side=(0,1,0))
    PORCH.build(m,6,.33,.125)
    # Lived in
    with within(m,Matrix.Translation((.93,-3.62,DECK+.005)) @ Matrix.Rotation(-.22,4,'Z')):
        rocker(m)
    for j in range(5):
        m.box((0,-3.24-.075*j,DECK+.012),(.74,.07,.022),'b9824e' if j%2 else 'd8a566')
    tube(m,[(-.86,-3.24,DECK+.36),(-.9,-3.1,1.72)],[.017,.015],['b98a5c'],6)  # Broom
    turned(m,-.86,-3.25,[(DECK+.004,.115,'d9a94f'),(DECK+.2,.085,'e0b45c'),(DECK+.29,.045,'b5382a'),(DECK+.38,.024,'d9a94f')],7)
    for x,turn in ((-1.05,.1),(-1.19,-.25)):  # Boots
        with within(m,Matrix.Translation((x,-3.62,DECK+.004)) @ Matrix.Rotation(turn,4,'Z')):
            turned(m,0,0,[(0,.05,'4a3029'),(.1,.045,'7a4a33'),(.27,.055,'8a563b'),(.24,.04,'3a2624')],7)
            m.lump((0,-.08,.04),(.047,.095,.042),'7a4a33',7,.06)
    pumpkin(m,-1.02,-4.2,DECK,.17,'ee8a2c')
    pumpkin(m,-.76,-4.33,DECK,.11,'f3a744')
    pumpkin(m,-.83,-5.05,.12,.19,'e67a26')
    for spot in ((.8,-4.36,DECK),(1.03,-4.98,-.02)):
        daisies(m,*spot)


# Climbers
def ivy(m,put,out,spots,size=(.15,.25)):
    """Leaves hang down the wall and overlap like tiles."""
    rand = m.rng.uniform
    for u,z,d in spots:
        leaf(m,put(u,z,d),put(u+rand(-.55,.55),z-1,0)-put(u,z,0),
             Vector(out)+Vector((rand(-.3,.3),rand(-.3,.3),rand(0,.45))),rand(*size),
             blend(m.rng.choice(IVY),'b5623a',.7 if rand(0,1)<.05 else 0))


def rose(m,stem,leaves,blooms):
    """A climber along a stem, crowded with leaves that face south and west."""
    rand,pick = m.rng.uniform,m.rng.choice
    tube(m,stem,[.034-.0022*k for k in range(len(stem))],['6d5a3c']*(len(stem)-1),5)
    path = [Vector(p) for p in stem]
    def along(t):
        k = min(int(t*(len(path)-1)),len(path)-2)
        return path[k].lerp(path[k+1],t*(len(path)-1)-k)
    for i in range(leaves):
        t = .05+.95*(i+rand(0,1))/leaves
        out = Vector((rand(-1,.6),rand(-1.2,.2),rand(-.3,.8)))
        p = along(t)+out.normalized()*rand(.04,.2)*(1.15-.4*t)
        leaf(m,p,(rand(-1,1),rand(-.4,.4),-rand(.2,1)),out,rand(.11,.18),pick(IVY[1:3]+['7da04a']))
    for i in range(blooms):
        t = .14+.86*(i+rand(0,1))/blooms
        out = Vector((rand(-1,.5),rand(-1.3,-.1),rand(-.1,.8))).normalized()
        p = along(t)+out*rand(.13,.23)*(1.15-.4*t)
        r = rand(.05,.085)
        knob(m,p,(r*1.08,r*1.08,r),pick(ROSES),6)


def climbers(m):
    """Ivy has taken the southeast corner. A rose arches over the porch."""
    rand,pick = m.rng.uniform,m.rng.choice
    def cover(n,reach):
        """Spots thinning away from the corner, and following the eaves."""
        spots = []
        while len(spots)<n:
            u,z = 4.12-rand(0,reach),rand(0,3.2)
            edge = 4.12-u
            wall = edge<.3+.32*noise.noise((2.1*z,1,4))+.12*z/3
            eaves = z>2.95-.2*rand(0,1)-.18*noise.noise((3*u,2,7)) and rand(0,1)<1-edge/reach
            if wall or eaves:
                spots.append((u,z,rand(.13,.24)))
        return spots
    ivy(m,south,(0,-1,0),cover(170,2.4))
    ivy(m,east,(1,0,0),[(-(u-4.12)-2.95,z,d) for u,z,d in cover(170,2.6)])
    for u in (3.78,3.93):
        tube(m,[south(u+.05*sin(3*k),.02+.5*k,.12) for k in range(6)],[.035-.004*k for k in range(6)],['6d5a3c']*5,5)
        tube(m,[east(-u+1.12+.05*sin(3*k+1),.02+.5*k,.12) for k in range(6)],[.035-.004*k for k in range(6)],['6d5a3c']*5,5)
    for _ in range(46):  # Over the edge of the tiles
        u,t = 4.6-abs(rand(-1,1)*rand(0,1))*1.5,rand(0,.2)
        p = ROOF.frame(-1,u,t,.2)
        leaf(m,p.translation,-p.col[1].xyz+p.col[0].xyz*rand(-.8,.8),p.col[2].xyz,rand(.13,.2),pick(IVY))
    # Rose
    stem = [(-1.52,-4.44,-.1),(-1.42,-4.5,.6),(-1.43,-4.3,1.2),(-1.4,-4.48,1.8),(-1.45,-4.55,2.4),
            (-1.62,-4.95,2.72),(-1.25,-5.12,3.05),(-.8,-5.13,3.32),(-.35,-5.13,3.6),(.1,-5.12,3.68),(.5,-5.13,3.5)]
    rose(m,stem,140,36)


# Around the back
def stores(m):
    """Winter logs under a lean-to and a rain barrel by the east wall."""
    rand,pick = m.rng.uniform,m.rng.choice
    for layer in range(3):
        for j in range(6-layer%2):
            x = -3.3+(layer%2)*.16+j*.325
            z = .13+.272*layer
            r,y = rand(.13,.165),rand(3.72,3.92)
            m.pole((x,3.02,z),(x,y,z),r,pick([BARK,'6d412f','7b4934']),7)
            m.pole((x,y,z),(x,y+.012,z),r*.82,pick([EDGE,'f0c078','d99f58']),7)
    for x in (-3.6,-1.38):
        timber(m,(x,3.98,-.12),(x,3.98,1.0),.11)
        timber(m,(x,2.95,1.13),(x,4.1,.99),.09,.1)
    for j in range(9):
        x = -3.62+j*.283
        y = 4.18+rand(-.05,.04)
        with closed(m):
            m.solid([(x-.136,2.95,1.17),(x+.136,2.95,1.17),(x+.136,y,1.03),(x-.136,y,1.03)],
                    (0,0,.04+rand(0,.015)),blend(pick(SILVERED),pick(MOSS),rand(0,.4)))
    x,y = 4.56,2.2
    turned(m,x,y,[(-.12,.25,'8a5b3c'),(.12,.295,'94643f'),(.42,.315,'9d6b45'),(.7,.29,'94643f'),(.86,.26,'8a5b3c'),
                  (.86,.225,'6b4534'),(.79,.22,'3b7f8c')],12)
    for z,r in ((.1,.302),(.62,.309)):
        m.pole((x,y,z),(x,y,z+.05),r,IRON,12)


# Smoke
PUFFS = 6


def drift(i):
    """Rise from the taller pot, swell, lean downwind and thin away to nothing."""
    def motion(t,points):
        k = (t/PERIOD+i/PUFFS)%1
        size = max(.02,(.13+.4*k**.75)*smooth(0,.09,k)*smooth(.97,.6,k))
        x,y,z = POTS[0]
        sway = .24*k*sin(tau*k*1.2+2.4*i)
        p = Vector((x+1.15*k**1.6+sway,y+.35*k**1.5+.08*k*wave(t,1,i),z-.08+2.5*k))
        turn = Matrix.Rotation(1.7*i+1.2*k,3,'Z') @ Matrix.Rotation(.9*sin(2.1*i),3,'X')
        return [p+turn@q*size for q in points]
    return motion


def smoke():
    live = Herd()
    live.m.rng = Random(77)
    for i in range(PUFFS):
        with live.part(drift(i)):
            live.m.lump((0,0,0),(1,.9,.78),blend('f4e8e0','dcd6e0',(i%3)/3),8,.13)
    return live


def release(scene,group,mats):
    live = smoke()
    rest = live.m.v
    live.m.v = live.at(0)
    obj = live.m.emit(group,'Cottage | chimney smoke',mats['foam'],ORIGIN)
    live.m.v = rest
    step = STEP/scene.render.fps
    cycle(obj,'Smoke',[live.at(i*step%PERIOD) for i in range(1,round(PERIOD/step)+1)],STEP)


def cottage(scene,parent,mats):
    group = collection('Chalet | stone, oak & moss',parent)
    lights = LitMesh()
    lights.rng = Random(410)
    def build(seed,name,*steps):
        m = Mesh()
        m.rng = Random(seed)
        for step in steps:
            step(m)
        m.emit(group,name,mats['land'],ORIGIN)

    build(401,'Rubble footing, lime plaster & oak frame',walls)
    build(402,'Mossy clay roof',lambda m: ROOF.build(m,12,.45,.17,{(-1,5,15),(1,7,8)},beneath))
    build(403,'Fieldstone chimney',chimney)
    build(404,'Dormer',lambda m: dormer(m,lights))

    def windows(m):
        cloths = ['f7e3bd','f3cfae']
        window(m,lights,(-2.55,-2.8,1.95),box=True,tilts=(0,.045))
        window(m,lights,(2.55,-2.8,1.95),box=True,cloth=cloths[1])
        for x in (-2.55,2.55):
            window(m,lights,(x,2.8,1.95),pi,tilts=(-.03,0) if x<0 else (0,0))
        window(m,lights,(0,2.8,2.0),pi,.68,shutters=False,rows=3)
        for s in (-1,1):
            for y in (-1.32,1.32):
                window(m,lights,(s*4,y,1.95),s*tau/4,.74,y<0,cloth=cloths[y>0])
            window(m,lights,(s*4.08,0,4.12),s*tau/4,.52,shutters=False,rows=3)
    build(405,'Casements, faded shutters & geraniums',windows)
    build(406,'Porch, arched door & rocking chair',lambda m: porch(m,lights),lambda m: doorway(m,lights))
    build(407,'Ivy & climbing rose',climbers)
    build(408,'Woodpile & rain barrel',stores)
    lights.emit_lit(group,'Amber glass',mats,ORIGIN)
    release(scene,group,mats)
