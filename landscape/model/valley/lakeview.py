"""Lakeview Bench. Local -Y faces the footpath, +Y the lake and the low sun."""
from math import cos, hypot, pi, sin, tau
from random import Random

import bpy
from mathutils import Matrix, Vector

from .apiary import at, leaf, plate
from .campfire import tube, turned
from .geometry import Mesh, UP, blend, clamp, cycle, place, smooth, tint
from .homestead import BARK, CREAM, EDGE, IRON, OAK, STONE, TEAL, WOOD, LitMesh, source
from .meadow import PERIOD, STEP, Herd, about, orb, pulse, rigid, wave, within
from .terrain import BENCH, FOOT, LANDING, samples

rng = Random(2718)
pick, rand = rng.choice, rng.uniform
RED,MUSTARD,WOOL,BRASS = 'b8392c','e2a02c','f3dfb4','e8a143'
PINE = ['c47a3a','d08a45','b96f33','cb8240']
PAVING = ['c3ae99','cdb79c','b9a48f','d6c2a5','ae9d92','c9b3a6']
PINK = ['f27a9b','f9a5b8','e85f86']
HALF = 1.22  # Half the length of the bench, to the middle of the end frames
SEAT = .5
ARM = .83
STUMP = Vector((1.82,.06,.53))
POSTS = [Vector((-1.85,.2,2.6)),Vector((2.2,.36,2.6))]  # Tops of the light posts
HOOK = Vector((1.89,.36,1.86))
CUP = Vector((1.68,-.05,STUMP.z))
CAT = Matrix.Translation((-1.31,.17,ARM+.006)) @ Matrix.Scale(1.06,4)
# Glass, then the light it casts at night. In order of hue, so that neighbours
# blend into bands of color instead of white. On arrival the low sun sits
# between two of the nine.
BULBS = [
    ('d01410',(1,.02,.01)),('e0420c',(1,.12,0)),('f07c08',(1,.42,0)),
    ('5cb010',(.25,1,0)),('149c38',(0,1,.12)),('0e94a0',(0,.6,1)),
    ('1c40e0',(.02,.12,1)),('6a24d8',(.35,.02,1)),('d0187c',(1,.02,.4)),
]


def crest(x):
    """Top edge of the arched back."""
    return 1.03+.27*cos(pi*x/(2*HALF+.24))**1.3


def lean(z):
    """Front of the reclined backrest."""
    return -.33-.15*(z-SEAT)


def shell(m,rings,color,vary=.05):
    """Close a run of matching rings, wound counterclockwise as seen from the end."""
    prev = None
    for i,points in enumerate(rings):
        ring = [m.point(p) for p in points]
        c = color[max(i-1,0)] if isinstance(color,list) else color
        if prev:
            m.join(prev,ring,c,vary)
        else:
            m.face(ring[::-1],c)
        prev = ring
    m.face(ring,c)


# The terrace
def edge(a,k=1):
    """Outline of the paving. The corner above the steep bank is drawn in."""
    k *= 1-.17*max(0,cos(a-2.25))**6
    return Vector((.17+2.21*k*cos(a),.15+1.2*k*sin(a)))


def cells(count):
    """Irregular paving: each cell is the ground nearest to one of the seeds."""
    seeds = []
    while len(seeds)<count:
        spots = [edge(rand(0,tau),1.06*rng.random()**.5) for _ in range(12)]
        seeds.append(max(spots,key=lambda p: min(((p-q).length for q in seeds),default=0)))
    for p in seeds:
        shape = [edge(i*tau/28,.985) for i in range(28)]
        for q in seeds:
            if q is p:
                continue
            axis = (q-p).normalized()
            limit = (p+q).dot(axis)/2-.022
            kept = []
            for a,b in zip(shape,shape[1:]+shape[:1]):
                u,v = a.dot(axis)-limit,b.dot(axis)-limit
                if u<=0:
                    kept.append(a)
                if u*v<0:
                    kept.append(a.lerp(b,u/(u-v)))
            shape = kept
        # Merge the closest corners so every edge can carry a bevel.
        tidy = []
        for a in shape:
            if not tidy or (a-tidy[-1]).length>.075:
                tidy.append(a)
        if len(tidy)>2 and (tidy[0]-tidy[-1]).length<=.075:
            tidy.pop()
        if len(tidy)>2:
            yield tidy


def terrace(m,ground):
    """Level flagstones set in moss, on a low wall down to the bank."""
    n = 32
    rows = []
    for d in (.34,.68,1):
        rows.append([m.point((*edge((i+.5*(len(rows)%2))*tau/n,d),.016)) for i in range(n)])
        if len(rows)>1:
            m.join(rows[-1],rows[-2],['7d8a3f','83923f'][len(rows)-2],.1,True)
    m.face(rows[0],'7d8a3f')
    foot = []
    for i in range(n):
        x,y = edge(i*tau/n,1.03+rand(-.012,.012))
        foot.append(m.point((x,y,ground(x,y)-.07)))
    first = len(m.f)
    m.join(foot,rows[-1],STONE[0])
    m.colors[first:] = [tint(pick(PAVING))*rand(.6,.92) for _ in m.colors[first:]]
    m.face(foot[::-1],STONE[0])
    for shape in cells(34):
        c = tint(pick(PAVING))*rand(.92,1.06)
        core = sum(shape,Vector((0,0)))/len(shape)
        tilt,rise = Vector((rand(-.012,.012),rand(-.012,.012))),rand(.036,.05)
        def ring(k,h):
            return [(*(core+(p-core)*k),h+(p-core).dot(tilt)) for p in shape]
        shell(m,[[(*p,.004) for p in shape],ring(.985,rise-.014),ring(.9,rise)],[c*.72,c*.94],.05)
        m.colors[-1] = c*1.05


# The bench
def board(m,x0,x1,hearts):
    """An upright back board. Half a heart is sawn out of an edge, so two make
    a whole one: (edge, height, size)."""
    half = [(0,.045),(.04,.082),(.074,.08),(.095,.05),(.089,.006),(.052,-.05),(0,-.108)]
    low = .57
    outline = [(x0,low),(x1,low)]
    for s,z,k in hearts:
        if s>0:
            outline += [(x1-u*k,z+v*k) for u,v in half[::-1]]
    outline += [(x1,crest(x1)),((x0+x1)/2,crest((x0+x1)/2)),(x0,crest(x0))]
    for s,z,k in hearts:
        if s<0:
            outline += [(x0+u*k,z+v*k) for u,v in half]
    m.solid([(x,lean(z),z) for x,z in outline],(0,-.042,0),tint(pick(PINE))*rand(.94,1.05),.05)


def backrest(m):
    count = 10
    width = 2*(HALF-.05)/count
    holes = {5:(.985,1.25),2:(.86,.82),8:(.86,.82)}
    for i in range(count):
        x = -HALF+.05+i*width
        hearts = [(-1,*holes[i])] if i in holes else []
        hearts += [(1,*holes[i+1])] if i+1 in holes else []
        board(m,x+.004,x+width-.004,hearts)
    # A batten behind the boards, pinned through each one.
    z = .66
    y = lean(z)-.058
    m.box((0,y,z),(2*HALF,.034,.075),WOOD)
    for i in range(count):
        x = -HALF+.05+(i+.5)*width
        m.pole((x,y-.014,z),(x,y-.027,z),.014,BRASS,6)
    # A steamed cap follows the arch.
    rings = []
    for i in range(17):
        x = (HALF+.035)*(i/8-1)
        z = crest(x)
        y = lean(z)-.021
        rings.append([(x,y-.046,z-.012),(x,y+.046,z-.012),(x,y+.046,z+.026),(x,y+.026,z+.044),
                      (x,y-.026,z+.044),(x,y-.046,z+.026)])
    shell(m,rings,EDGE,.05)


def ends(m):
    """Turned posts and broad, scrolled arms."""
    for s in (-1,1):
        x = s*HALF
        top = crest(HALF)+.05
        m.beam((x,lean(0)-.015,.005),(x,lean(top)-.02,top),.092,WOOD,.098)
        y = lean(top)-.02
        turned(m,x,y,[(top-.01,.05,BARK),(top+.016,.062,OAK),(top+.032,.04,OAK),(top+.05,.056,EDGE),
                      (top+.085,.068,EDGE),(top+.118,.052,EDGE),(top+.136,.018,EDGE)],10)
        m.beam((x,.33,.005),(x,.33,ARM-.03),.092,WOOD,.092)
        for z,h in ((.17,.07),(.42,.09)):
            m.beam((x,lean(z)-.02,z),(x,.33,z),.05,OAK,h)
        # The arm widens towards the front, then rolls over.
        rows = []
        for y,w,z,h in [(-.425,.05,0,.04),(-.2,.07,.002,.046),(.1,.1,0,.05),(.33,.107,0,.052),
                        (.43,.1,-.004,.056),(.485,.092,-.024,.06),(.505,.086,-.052,.05)]:
            q = ARM+z
            rows.append([(x+s*.05+a*w,y,q+b*h) for a,b in ((1,-1),(-1,-1),(-1,-.25),(-.86,0),(.86,0),(1,-.25))])
        shell(m,rows,tint('d99550'),.06)
        m.beam((x+s*.05,.3,.6),(x+s*.05,.12,ARM-.045),.05,OAK,.05)


def seat(m):
    for i in range(4):
        m.box((0,-.235+.187*i,SEAT-.027),(2*HALF+.06,.178,.054),tint(pick(PINE))*rand(.96,1.08))
    # Scalloped apron under the front edge.
    outline = []
    for i in range(45):
        x = -HALF+.05+(2*HALF-.1)*i/44
        outline.append((x,.355+.05*abs(cos(pi*7*i/44))))
    plate(m,[*outline,(HALF-.05,.447),(-HALF+.05,.447)],.372,.034,OAK)


def cushion(m,matrix,a,b,h,color,trim,pinch=0):
    """A stuffed cover: piping around the middle and rounded faces on both sides.
    Pinch draws in the sides, which leaves the corners pointed."""
    r = .09
    corners = [(u*(a-r),v*(b-r),q) for q,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))]
    def outline(k,z):
        result = []
        for j,(x,y,q) in enumerate(corners):
            for i in range(4):
                t = (q+i/3)*pi/2
                result.append((x+r*cos(t),y+r*sin(t)))
            u,v,_ = corners[(j+1)%4]
            t = (q+1)*pi/2
            for i in (1,2):
                w = i/3
                result.append((x+(u-x)*w+(r-pinch*a)*cos(t),y+(v-y)*w+(r-pinch*a)*sin(t)))
        inset = (1-k)*b  # The same margin on every side of a long cushion
        return [matrix@Vector((x*(1-inset/a),y*(1-inset/b),z*h)) for x,y in result]
    rows = [(.5,-1),(.86,-.84),(.985,-.22),(1.02,-.12),(1.02,.12),(.985,.22),(.86,.84),(.5,1)]
    c = tint(color)
    shell(m,[outline(k,z) for k,z in rows],[c*.9,c*.94,trim,trim,trim,c,c*1.05],.035)


def cushions(m):
    cushion(m,Matrix.Translation((0,.02,SEAT+.052)),1.13,.29,.052,WOOL,RED)
    for x,z,yaw,roll,c,trim in [(-.83,.8,.16,.12,MUSTARD,CREAM),(-.45,.77,-.12,-.17,TEAL,WOOL),(.93,.79,-.2,.1,RED,WOOL)]:
        size = .21 if c!=TEAL else .185
        frame = (Matrix.Translation((x,-.21,z)) @ Matrix.Rotation(yaw,4,'Z') @ Matrix.Rotation(1.27,4,'X')
                 @ Matrix.Rotation(roll,4,'Z'))
        cushion(m,frame,size,size,.08,c,trim,.05)


def cloth(m,front,back,paint):
    """Two matching grids of points sewn together at their edges."""
    rows,cols = len(front),len(front[0])
    a = [[m.point(p) for p in row] for row in front]
    b = [[m.point(p) for p in row] for row in back]
    for i in range(rows-1):
        for j in range(cols-1):
            c = tint(paint(i,j))
            for f in ((a[i][j],a[i][j+1],a[i+1][j+1]),(a[i][j],a[i+1][j+1],a[i+1][j])):
                m.face(f,c)
            for f in ((b[i][j],b[i+1][j+1],b[i][j+1]),(b[i][j],b[i+1][j],b[i+1][j+1])):
                m.face(f,c*.9)
    rim = [(0,j) for j in range(cols)]+[(i,cols-1) for i in range(1,rows)]
    rim += [(rows-1,j) for j in range(cols-2,-1,-1)]+[(i,0) for i in range(rows-2,0,-1)]
    for (i,j),(k,l) in zip(rim,rim[1:]+rim[:1]):
        c = paint(min(i,k,rows-2),min(j,l,cols-2))
        m.face((a[k][l],a[i][j],b[i][j],b[k][l]),c)


def throw(m):
    """A plaid wool throw, folded over the back and fringed at both hems."""
    left,right,cols = .3,.94,11
    front,back = [],[]
    drop = [.93,.86,.79,.72,.65,.58,.51,.44,.37]
    for j in range(cols+1):
        x = left+(right-left)*j/cols
        t = crest(x)
        path = [(lean(z)+.02,z) for z in (.7,.8,.92,t-.06)]
        y = lean(t)-.021
        path += [(y+.066,t+.022),(y+.03,t+.066),(y-.03,t+.068),(y-.07,t+.024)]
        for z in [t-.05,*drop]:
            k = smooth(.95,.4,z)
            path.append((lean(max(z,.6))-.088-.03*k*(1+sin(1.45*j+.6)),z-.012*k*sin(.9*j)))
        points = [Vector((x+.014*sin(.55*i+j*.1)*(i>7),y,z)) for i,(y,z) in enumerate(path)]
        outer = []
        for i,p in enumerate(points):
            d = points[min(i+1,len(points)-1)]-points[max(i-1,0)]
            outer.append(p+Vector((0,-d.z,d.y)).normalized()*-.016)
        front.append(points)
        back.append(outer)
    warp = [RED,RED,WOOL,RED,TEAL,TEAL,RED,WOOL,RED,RED,MUSTARD]
    def paint(j,i):
        weft = [RED,WOOL,RED,TEAL,TEAL,RED,WOOL,RED,MUSTARD][i%9]
        return blend(warp[j],weft,.5) if warp[j]!=weft else tint(weft)
    cloth(m,back,front,paint)
    for i,sign in ((0,1),(-1,-1)):
        for j in range(2*cols+1):
            p = front[j//2][i].lerp(front[min(j//2+1,cols)][i],.5*(j%2))
            q = p+Vector((rand(-.008,.008),rand(-.004,.004)*sign,-.062+rand(-.008,.008)))
            m.pole(p+UP*.012,q,.0085,WOOL,4,.012)


# Things to hand
def stump(m):
    """A slice of trunk with spreading roots, topped by its growth rings."""
    n = 16
    ridge = [rand(.93,1.06) for _ in range(n)]
    def ring(z,r,flare=0):
        return [(STUMP.x+(r*k+(flare if i%4==0 else 0))*cos(i*tau/n),
                 STUMP.y+(r*k+(flare if i%4==0 else 0))*sin(i*tau/n),z) for i,k in enumerate(ridge)]
    z = STUMP.z
    rings = [ring(.005,.3,.09),ring(.12,.285,.05),ring(.24,.262),ring(z-.03,.268),ring(z-.012,.262),
             ring(z-.006,.236),ring(z-.005,.228),ring(z-.003,.17),ring(z-.003,.162),ring(z,.09),ring(z,.082)]
    shell(m,rings,['5d382e','6d4433','7a4d38',BARK,EDGE,'f2c67d',OAK,'f2c67d',OAK,'f2c67d'],.07)


def teacup(m,p,color=TEAL,yaw=0):
    with within(m,Matrix.Translation(p) @ Matrix.Rotation(yaw,4,'Z')):
        turned(m,0,0,[(0,.042,color),(.012,.05,color),(.085,.058,color),(.094,.06,CREAM),(.094,.05,CREAM),
                      (.082,.048,'6b3a22')],12)
        tube(m,[(.052,0,.074),(.088,0,.07),(.094,0,.044),(.052,0,.024)],[.008]*4,[color]*3,5,side=(0,1,0))


def teapot(m,p,yaw):
    """Enamel over iron, with a chain of small white flowers."""
    with within(m,Matrix.Translation(p) @ Matrix.Rotation(yaw,4,'Z')):
        turned(m,0,0,[(0,.07,RED),(.02,.094,RED),(.066,.112,RED),(.112,.099,RED),(.142,.066,RED),
                      (.15,.07,CREAM),(.158,.066,CREAM),(.176,.035,RED),(.186,.012,CREAM),
                      (.2,.018,CREAM),(.213,.009,CREAM)],14)
        tube(m,[(.085,0,.05),(.14,0,.08),(.16,0,.128),(.19,0,.15)],[.03,.022,.015,.013],[RED]*3,7,[RED,BARK])
        tube(m,[(-.082,0,.12),(-.135,0,.135),(-.16,0,.09),(-.13,0,.04),(-.095,0,.035)],[.011]*5,[CREAM]*4,6,side=(0,1,0))
        for i in range(8):
            a = i*tau/8+.3
            orb(m,(.108*cos(a),.108*sin(a),.074),(.013,.013,.013),WOOL,5,MUSTARD)


def tea(m):
    teapot(m,STUMP+Vector((.05,.09,0)),2.5)
    teacup(m,CUP,TEAL,-2.3)
    # Ginger biscuits on a saucer.
    x,y,z = STUMP+Vector((.1,-.15,0))
    turned(m,x,y,[(z,.05,CREAM),(z+.012,.082,CREAM),(z+.015,.076,WOOL)],12)
    for dx,dy,h in [(-.026,-.01,.015),(.03,.012,.015),(.002,.004,.029)]:
        turned(m,x+dx,y+dy,[(z+h,.03,'b8702f'),(z+h+.009,.034,'c98039'),(z+h+.014,.026,'d4914a')],8)


def book(m):
    """Left open on the cushion."""
    with within(m,Matrix.Translation((.12,.05,SEAT+.108)) @ Matrix.Rotation(.35,4,'Z')):
        for s in (-1,1):
            outline = [(0,.0),(s*.125,.004),(s*.125,.012),(0,.008)]
            plate(m,outline[::s],.092,.184,'2f5f7c')
            pages = [(0,.009),(s*.115,.013),(s*.115,.024),(s*.06,.034),(s*.012,.026)]
            plate(m,pages[::s],.083,.166,'fff2d6')
        m.box((.014,-.1,.03),(.012,.05,.004),RED)


def basket(m):
    """Willow, with the knitting in it."""
    x,y = 1.03,-.76
    with at(m,x,y,.047,.5):
        rows = [(0,.165,BARK)]
        for i in range(7):
            z = .012+.034*i
            c = ['a8692f','c98d45'][i%2]
            rows += [(z,.178+.012*i,c),(z+.017,.19+.012*i,c),(z+.031,.18+.012*i,c)]
        rows += [(.252,.285,EDGE),(.272,.275,EDGE),(.27,.245,BARK),(.2,.232,'5a3826')]
        turned(m,0,0,rows,16)
        tube(m,[(.262*cos(a),0,.25+.27*sin(a)) for a in (i*pi/9 for i in range(10))],[.015]*10,
             [['a8692f','c98d45'][i%2] for i in range(9)],6,side=(0,1,0))
        for u,v,w,r,c in [(-.11,-.05,.26,.1,RED),(.09,-.08,.262,.098,MUSTARD),(.03,.11,.255,.1,WOOL),(-.02,-.01,.34,.09,'3f8a88')]:
            with within(m,Matrix.Translation((u,v,w)) @ Matrix.Rotation(rand(0,tau),4,'Z') @ Matrix.Rotation(rand(.4,1.2),4,'X')):
                # Turns of wool catch the light in bands.
                turned(m,0,0,[(r*sin(t),r*cos(t),tint(c)*(1.08 if j%2 else .86))
                              for j,t in enumerate(-1.35+2.7*j/9 for j in range(10))],10)
        for a,b in (((-.05,-.12,.3),(.17,.06,.53)),((.1,-.14,.29),(-.06,.1,.55))):
            m.pole(a,b,.007,EDGE,5)
            orb(m,b,(.014,.014,.014),RED,5)


# The lights
def rose(m,p,r,facing,color):
    """Two whorls of petals around a tight bud."""
    axis = Vector(facing).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    p = Vector(p)
    turn = rand(0,tau)
    rows = []
    for d,h,k in ((.45,-.5,5),(1,0,5),(.62,.22,5),(.36,.3,5)):
        rows.append([m.point(p+axis*h*r+(u*cos(a)+v*sin(a))*r*d*(1 if i%2 else .8))
                     for i,a in enumerate(turn+j*pi/k for j in range(2*k))])
    c = tint(color)
    m.face(rows[0][::-1],'5c8538')
    for a,b,q in zip(rows,rows[1:],(c*.72,c,c*.84)):
        m.join(a,b,q,.09)
    top = m.point(p+axis*.5*r)
    for i in range(10):
        m.face((rows[-1][i-1],rows[-1][i],top),blend(c,'fff0dc',.35))


def light_post(m,top):
    """A peeled pole with a climbing rose."""
    x,y,z = top
    s = 1 if x>0 else -1
    path = [Vector((x+s*.012,y,.005)),Vector((x+.012,y+.01,.55)),Vector((x-.014,y-.008,1.25)),
            Vector((x+.008,y,1.95)),Vector((x,y,z))]
    tube(m,path,[.066,.056,.051,.046,.042],['8c5330','9c6038','a56a3f','a56a3f'],8,[BARK,EDGE],vary=.09)
    for h in (.9,1.62):  # Trimmed branches
        p = Vector((x,y,h))
        tube(m,[p,p+Vector((s*.075,.03,.075))],[.026,.019],['8c5330'],6,[BARK,EDGE])
    turned(m,x,y,[(z-.12,.05,IRON),(z-.085,.052,IRON)],8)
    tube(m,[(x,y,z-.1),(x-s*.075,y,z-.1),(x-s*.09,y,z-.07)],[.011]*3,[IRON]*2,5,side=(0,1,0))
    # Stones wedge the foot.
    for i in range(6):
        a = i*tau/6+rand(-.2,.2)
        u,v = x+.15*cos(a),y+.15*sin(a)
        r,h = rand(.07,.1),rand(.045,.065)
        m.lump((u,v,.03+1.1*h),(r,r*1.1,h),pick(STONE),6,.15)
    turns,reach = 3.6,(1.95 if s<0 else 1.5)
    def vine(t):
        a = tau*turns*t+(.6 if s<0 else 2.4)
        q = .06+(reach-.06)*t
        r = .085-.018*t+.012*sin(9*t)
        return Vector((x+r*cos(a),y+r*sin(a),q)),Vector((cos(a),sin(a),0))
    n = 34
    tube(m,[vine(i/n)[0] for i in range(n+1)],[.017-.009*i/n for i in range(n+1)],['5f6b33']*n,4)
    for i in range(46):
        p,out = vine(.05+.95*(i+rand(0,.6))/46)
        d = (Matrix.Rotation(rand(-1,1),3,'Z')@out)*rand(.08,.15)+UP*rand(-.02,.07)
        leaf(m,p,p+d,rand(.06,.085),pick(['4f7f35','6d9a3c','84a238','5c8538']))
    for i in range(12):
        p,out = vine(.16+.84*(i+rand(0,.5))/12)
        out = Matrix.Rotation(rand(-.7,.7),3,'Z')@out
        rose(m,p+out*rand(.035,.07),rand(.044,.066),out+UP*rand(.1,.6),pick(PINK))


def bracket(m):
    x,y,_ = POSTS[1]
    tube(m,[(x,y,HOOK.z+.07),(x-.14,y,HOOK.z+.13),(HOOK.x+.02,y,HOOK.z+.09),(HOOK.x-.012,y,HOOK.z+.03),(HOOK.x,y,HOOK.z)],
         [.016,.015,.014,.012,.01],[IRON]*4,6,side=(0,1,0))
    m.beam((x,y,HOOK.z-.1),(x-.13,y,HOOK.z+.11),.016,IRON,.016)


def lantern(m):
    """Glass around a candle. Returns the faces that glow."""
    x,y,z = HOOK
    m.pole((x,y,z-.11),(x,y,z-.012),.008,IRON,5)
    turned(m,x,y,[(z-.21,.1,IRON),(z-.196,.112,IRON),(z-.145,.055,IRON),(z-.12,.05,BRASS),(z-.105,.02,IRON)],8)
    turned(m,x,y,[(z-.43,.075,IRON),(z-.418,.098,IRON),(z-.4,.094,BRASS),(z-.39,.07,IRON)],8)
    for i in range(4):
        a = pi/4+i*pi/2
        m.pole((x+.086*cos(a),y+.086*sin(a),z-.41),(x+.086*cos(a),y+.086*sin(a),z-.195),.008,IRON,4)
    first = len(m.f)
    turned(m,x,y,[(z-.4,.062,'ff8424'),(z-.35,.074,'ff902c'),(z-.27,.074,'ffb04c'),(z-.2,.06,'ff902c')],8)
    return range(first,len(m.f))


def wire(u):
    """The resting curve between the posts, for u from 0 to 1."""
    a,b = [p+Vector((-s*.09,0,-.075)) for p,s in zip(POSTS,(-1,1))]
    return a.lerp(b,u)-UP*(.68*u*(1-u))


def bulb(i):
    """Where a bulb hangs from the cable."""
    return wire((i+.5)/len(BULBS))


def strand(m):
    """Colored bulbs on a sagging cable. Returns the faces that glow."""
    n = 30
    tube(m,[wire(i/n) for i in range(n+1)],[.0085]*(n+1),['2f2a33']*n,4,side=(0,1,0),vary=0)
    glow = []
    for i,(glass,_) in enumerate(BULBS):
        x,y,z = bulb(i)
        turned(m,x,y,[(z-.062,.021,IRON),(z-.05,.024,BRASS),(z-.012,.018,IRON),(z+.012,.011,IRON)],7)
        first = len(m.f)
        turned(m,x,y,[(z-.148,.013,glass),(z-.132,.034,glass),(z-.102,.042,blend(glass,CREAM,.12)),(z-.062,.02,glass)],8)
        glow += range(first,len(m.f))
    return glow


def breeze(t,points):
    """The cable billows between its ends and the bulbs swing below it."""
    a,b = wire(0),wire(1)
    result = []
    for p in points:
        u = clamp((p.x-a.x)/(b.x-a.x))
        hang = max(0,wire(u).z-p.z)
        belly = sin(pi*u)
        y = belly*(.035*wave(t,2,.5)+.02*wave(t,3,2.2*u))+hang*(.3*wave(t,5,5*u)+.2*wave(t,2,.2))*belly
        z = belly*.012*wave(t,3,1.1)
        result.append(p+Vector((0,y,z)))
    return result


def sway(t):
    return about(HOOK,0,.085*wave(t,5,.7)*(1+.5*wave(t,1)),.07*wave(t,4,2))


# The cat
def during(t,a,b,ease):
    return smooth(a,a+ease,t)-smooth(b,b+ease,t)


GINGER,STRIPE,CHEST = 'dd8231','a9501c','fff0d8'
NAPE = Vector((0,.05,.36))


def gaze(t):
    """Watching the water, with a look along the bench and one at the visitor."""
    yaw = .1*wave(t,1,.8)+.5*during(t,.8,2.1,.35)-1.05*during(t,3.6,6.2,.45)-1.0*during(t,4.4,5.7,.4)
    pitch = -.05+.04*wave(t,2,.4)-.08*during(t,.8,2.1,.35)
    return CAT @ about(NAPE,yaw,pitch,.09*during(t,4.5,5.7,.4)) @ CAT.inverted()


def breathe(t,points):
    k = 1+.02*wave(t,4)
    core = CAT@Vector((0,-.02,.12))
    result = []
    for p in points:
        d = p-core
        f = smooth(-.12,.03,d.z)*smooth(.27,.12,d.z)
        result.append(core+Vector((d.x*(1+(k-1)*f),d.y*(1+(k-1)*f),d.z)))
    return result


def flick(s,times):
    """One ear turns to a sound."""
    def motion(t,points):
        k = max(pulse(t,c,.34) for c in times)
        turn = gaze(t) @ CAT @ about((s*.052,.06,.5),s*-.5*k,-.35*k) @ CAT.inverted()
        return [turn@p for p in points]
    return motion


def swish(t,points):
    """The tail hangs off the arm and curls out at the tip."""
    root = CAT@Vector((0,-.13,.03))
    result = []
    for p in points:
        k = smooth(0,.4,root.z-p.z)
        lazy = .5+.5*wave(t,3,-1.6*k)+.35*pulse(t,7.6,1.4)
        result.append(p+Vector((-.13*k*lazy,.1*k*wave(t,2,1-1.2*k),.05*k*k*lazy)))
    return result


def cat(live,begin):
    """A ginger tabby sitting on the arm. Modelled looking towards +Y."""
    m = live.m
    c,dark,white = tint(GINGER),tint(STRIPE),tint(CHEST)
    n = 14
    with live.part(breathe), within(m,CAT):
        rows = [(0,-.015,.092,.145),(.03,-.02,.112,.16),(.075,-.022,.12,.158),(.105,-.018,.119,.148),
                (.15,-.008,.112,.13),(.175,.0,.106,.118),(.22,.014,.094,.1),(.245,.021,.087,.09),
                (.285,.032,.079,.08),(.31,.038,.075,.076),(.375,.055,.07,.07),(.4,.06,.05,.05)]
        prev = None
        for k,(z,y,a,b) in enumerate(rows):
            ring = [m.point((a*cos(i*tau/n),y+b*sin(i*tau/n),z)) for i in range(n)]
            if prev:
                for i in range(n):
                    side = sin((i-.5)*tau/n)
                    # Bands across the back, plain flanks and a white bib.
                    paint = white if side>.72 and k>4 else dark if k in (3,5,7,9) and side<.35 else c
                    m.face((prev[i-1],prev[i],ring[i],ring[i-1]),paint*m.rng.uniform(.95,1.05))
            else:
                m.face(ring[::-1],dark)
            prev = ring
        m.face(ring,c)
        for s in (-1,1):
            orb(m,(s*.088,-.01,.07),(.045,.1,.07),c*1.03,9)
            orb(m,(s*.086,.105,.018),(.026,.045,.018),white,7)
            tube(m,[(s*.042,.075,.23),(s*.045,.112,.12),(s*.045,.118,.02)],[.036,.027,.023],[c,c*1.04],7)
            orb(m,(s*.045,.13,.018),(.028,.038,.02),white,7)
    with live.part(rigid(gaze)), within(m,CAT):
        orb(m,(0,.068,.425),(.092,.085,.08),c,12)
        # Stripes over the crown, seen from the path.
        for x in (-.03,0,.03):
            tube(m,[(x*1.2,.002,.449),(x*1.1,.022,.477),(x*.9,.072,.4995),(x*.75,.104,.486)],[.005,.008,.008,.004],[STRIPE]*3,4)
        for s in (-1,1):
            orb(m,(s*.047,.095,.4),(.046,.05,.04),blend(GINGER,CHEST,.35),8)
            orb(m,(s*.02,.147,.398),(.026,.022,.021),white,7)
            orb(m,(s*.04,.136,.436),(.018,.013,.019),'c9d24e',8)
            orb(m,(s*.041,.147,.436),(.0065,.005,.015),'17131c',6)
            for h in (-.004,.008):  # Whiskers
                m.pole((s*.034,.157,.398+h),(s*.112,.15,.398+3.2*h),.0016,WOOL,3)
        orb(m,(0,.168,.411),(.0115,.008,.008),'d9727a',6)
        orb(m,(0,.14,.377),(.022,.02,.013),white,6)
    for s,times in ((-1,(2.6,8.4)),(1,(3.3,6.9,8.75))):
        with live.part(flick(s,times)), within(m,CAT):
            for k,y,color in ((1,0,GINGER),(.62,.013,'f2a58c')):
                ring = [Vector((s*(.052+k*u),.06+y+v,.478+w)) for u,v,w in ((-.034,.012,.018),(.038,-.004,-.02),(.008,-.03,0))]
                tip = Vector((s*(.064),.052+y*.4,.478+.098*k))
                ids = [m.point(p) for p in ring][::-s]
                top = m.point(tip)
                m.face(ids[::-1],color)
                for i in range(3):
                    m.face((ids[i-1],ids[i],top),color)
    begin('tail')
    with live.part(swish), within(m,CAT):
        path = [(-.02,-.12,.035),(-.085,-.165,.034),(-.14,-.178,.012),(-.172,-.178,-.05),(-.18,-.174,-.12),
                (-.18,-.168,-.19),(-.182,-.16,-.255),(-.196,-.148,-.31),(-.222,-.135,-.345),(-.254,-.125,-.352)]
        tube(m,path,[.03,.031,.03,.029,.029,.028,.028,.027,.024,.01],
             [c,c,dark,c,dark,c,dark,white,white],8,side=(0,0,1))


# Steam and fireflies
def steam(i):
    """A thin wisp curls up from the cup. Modelled upright, one unit tall."""
    def motion(t,points):
        height = .27+.05*wave(t,2,2.1*i)
        result = []
        for q in points:
            s = q.z
            curl = tau*(1.15*s-6*t/PERIOD)+2.6*i
            result.append(CUP+Vector((q.x+.014*(2*i-1)*(1-s)+.034*s*sin(curl)+.05*s*s,
                                      q.y+.022*s*cos(curl+.6),.108+height*s)))
        return result
    return motion


# Home, reach, whole turns in each loop and phase
FIREFLIES = [
    ((-1.62,-.95,.62),(.22,.25,.2),(1,2,3),.3),((-2.05,-.35,1.15),(.13,.2,.25),(2,1,1),1.9),
    ((1.75,-1.02,.7),(.3,.2,.22),(1,2,1),3.4),((2.35,-.5,1.2),(.25,.25,.2),(1,1,2),5),
    ((.35,1.15,.85),(.5,.15,.2),(1,2,3),2.4),((-1.1,1.05,.95),(.3,.15,.25),(2,1,2),4.2),
    ((1.6,1.05,1.15),(.3,.18,.25),(1,2,1),.9),((2.75,.0,.75),(.18,.3,.2),(2,1,2),2.9),
]


def hover(i):
    home,reach,turns,phase = FIREFLIES[i]
    def motion(t,points):
        p = Vector(h+r*wave(t,k,phase+1.3*j) for j,(h,r,k) in enumerate(zip(home,reach,turns)))
        size = .25+.75*(.5+.5*wave(t,2+i%3,1.7*i))**1.5
        return [p+q*size for q in points]
    return motion


def bustle():
    """Everything that moves. Returns the parts, the glowing faces and the
    vertices where each kind begins."""
    live = Herd()
    m = live.m
    m.rng = Random(361)
    starts = {}
    def begin(name):
        starts[name] = len(m.v)
    begin('cat')
    cat(live,begin)
    m.rim_from(starts['cat'],.72)
    begin('lights')
    with live.part(breeze):
        glow = strand(m)
    begin('lantern')
    with live.part(rigid(sway)):
        glow += lantern(m)
    begin('steam')
    for i in range(2):
        with live.part(steam(i)):
            tube(m,[(0,0,k/12) for k in range(13)],[.0015+.0095*sin(pi*(k+.4)/13)*(1-.45*k/12) for k in range(13)],
                 [blend('fff6ea','e6e4ea',k/11) for k in range(12)],5,vary=.02)
    begin('fireflies')
    for i in range(len(FIREFLIES)):
        with live.part(hover(i)):
            first = len(m.f)
            orb(m,(0,0,0),(.019,.019,.019),'ffd84a',5)
            glow += range(first,len(m.f))
    return live,glow,starts


def release(scene,group,mats,site):
    live,glow,_ = bustle()
    rest = live.m.v
    live.m.v = live.at(0)
    obj = live.m.emit(group,'Lakeview | cat, lights & fireflies',mats['coat'],Vector(site)+UP*.003)
    live.m.v = rest
    obj.data.materials.append(mats['light'])
    for i in glow:
        obj.data.polygons[i].material_index = 1
    lamps = source(HOOK-UP*.3,1.2)
    for i,(_,color) in enumerate(BULBS):
        lamps += source(bulb(i)-UP*.1,2.7,color,24)
    obj.data['Lamps'] = lamps
    step = STEP/scene.render.fps
    cycle(obj,'Evening',[live.at(i*step%PERIOD) for i in range(1,round(PERIOD/step)+1)],STEP)


def nook(m,basin):
    def ground(x,y):
        return basin.ground(BENCH[0]+x,BENCH[1]+y)[0]-BENCH[2]

    m.rng = rng
    terrace(m,ground)
    ends(m)
    seat(m)
    backrest(m)
    cushions(m)
    throw(m)
    book(m)
    stump(m)
    tea(m)
    basket(m)
    for top in POSTS:
        light_post(m,top)
    bracket(m)


def pier(group,basin,mats):
    """An empty berth running west. All heights relative to the walking surface."""
    m = LitMesh()
    m.rng = r = Random(3906)
    pitch = .244
    length = 25*pitch
    for i in range(25):
        x = -(i+.5)*pitch
        a,b = (pitch-.009)*.5,r.uniform(.789,.81)
        c = r.choice(['ba7540','d7904d','c68249','d99c5e','c47d46'])
        # Ease the top edges, leaving narrow drainage gaps between boards.
        def rim(inset,z):
            return [(x+s*(a-inset),t*(b-inset),z) for s,t in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        shell(m,[rim(0,-.084),rim(0,-.009),rim(.009,0)],
              [blend(c,BARK,.32),blend(c,EDGE,.48)])
        m.colors[-1] = tint(c)
        for y in (-.59,.59):
            m.pole((x,y,-.008),(x,y,.003),.014,IRON,6)
    for y in (-.59,0,.59):
        m.box((-length/2,y,-.168),(length-.09,.135,.17),BARK if not y else WOOD)

    # Crossheads, diagonal braces and driven piles. Sink each foot well into
    # the sampled bed, including on the deeper, lake-facing side.
    for row,(x,top) in enumerate([(-length+.23,.53),(-3.52,.32),(-1.18,.16)]):
        m.box((x,0,-.321),(.18,1.86,.146),WOOD)
        for s in (-1,1):
            y = s*.899
            bottom = basin.ground(LANDING[0]+x,LANDING[1]+y)[0]-LANDING[2]-.65
            m.pole((x,y,bottom),(x,y,-.46),.112,'59372d')
            m.pole((x,y,-.465),(x,y,top),.109,WOOD,8,.101)
            m.pole((x,y,top-.115),(x,y,top-.048),.112,IRON)
            m.pole((x,y,top-.004),(x,y,top+.016),.101,OAK,8,.084)
            m.pole((x,y,top+.014),(x,y,top+.018),.064,EDGE)
            # One at each end, on opposite sides.
            if (row,s) in ((0,1),(2,-1)):
                m.lantern(x,y,top+.018,1.6)
            m.pole((x,y,-.321),(x,y+s*.124,-.321),.031,IRON,6)
            if top>.2:
                m.beam((x,s*.823,-.81),(x+.68,s*.632,-.212),.105,WOOD)
                for j in range(3):
                    z = top-.17-.025*j
                    m.pole((x,y,z),(x,y,z+.023),.117,'d7a867')
    m.emit_lit(group,'Lakeview Landing | planks & mooring posts',mats,LANDING)


def garden(group,basin,grass):
    """Lavender and daisies around the terrace, open to the path and the lake."""
    mesh = bpy.data.meshes
    purple = [mesh['Meadow | lavender 1'],mesh['Meadow | lavender 2']]
    white,yellow,pink = [mesh['Meadow | '+n] for n in ('daisies','buttercups','foxglove')]
    route = [p-Vector(BENCH).xy for p in samples(FOOT,.25)]
    planted = []
    def plant(x,y,data,h,gap=.2):
        if min(hypot(x-p.x,y-p.y) for p in route)<.55+.2*h:
            return
        if ((x-.17)/2.26)**2+((y-.15)/1.25)**2<1 or any(hypot(x-u,y-v)<gap*(h+k) for u,v,k in planted):
            return
        z,n = basin.ground(BENCH[0]+x,BENCH[1]+y)
        if n>.76:
            planted.append((x,y,h))
            place(group,data,(BENCH[0]+x,BENCH[1]+y,z-.03*h),h,rand(0,tau))

    for x,y,h in [(2.95,.62,1.05),(3.2,.25,.86),(2.75,1.05,.9),(-1.98,-.82,.78),(3.4,.85,1.0)]:
        plant(x,y,pink,h)
    for x,y,h in [(-1.35,-1.02,.56),(-1.72,-.72,.6),(-1.08,-1.32,.46),(-1.6,-1.2,.52),(1.35,-1.02,.5),(1.72,-.86,.58),
                  (2.1,-.72,.62),(1.62,-1.3,.5),(2.05,-1.12,.56),(2.42,-.42,.62),(2.5,-.85,.56),(1.15,-1.36,.42),
                  (2.72,.1,.6),(1.5,1.28,.42),(1.95,1.12,.5),(-1.7,1.05,.4),(2.35,.95,.55)]:
        plant(x,y,pick(purple),h,.17)
    for _ in range(330):
        a,d = rand(0,tau),rng.random()
        x,y = .25+(2.3+2.3*d)*cos(a),.1+(1.35+2.6*d)*sin(a)
        if y>1.9 or rng.random()<.55*d:
            continue
        drift = sin(1.6*x+.5)+.7*sin(2.1*y-.9*x)
        plant(x,y,pick([white,white,yellow,grass[0]] if drift>-.2 else [grass[0],grass[1],yellow,purple[0]]),
              rand(.24,.42),.27+.2*d)
    # Tufts in the turf up to the edge of the stones.
    for _ in range(110):
        x,y = edge(rand(0,tau),rand(1.06,1.5))
        if min(hypot(x-p.x,y-p.y) for p in route)>.45 and y<1.7:
            z = basin.ground(BENCH[0]+x,BENCH[1]+y)[0]
            place(group,pick(grass[:2]),(BENCH[0]+x,BENCH[1]+y,z-.01),rand(.1,.22),rand(0,tau))

    # Broken shingle at the edge of the point. Draw the eye up from the
    # beach with the same grasses and small flowers as the bench garden.
    r = Random(344)
    for x,y,i,s in [(-9.77,32.93,4,.47),(-9.51,33.26,2,.26),(-9.99,32.47,1,.21),
                    (-10.1,31.54,5,.36),(-9.81,31.11,3,.57),(-9.39,30.79,1,.24)]:
        z = basin.ground(x,y)[0]
        place(group,mesh[f'Granite {i:02}'],(x,y,z-.06*s),(s,.78*s,.74*s),r.uniform(0,tau))
    for x,y,data,h in [(-9.28,32.97,grass[1],.39),(-9.18,32.75,white,.34),
                       (-8.96,32.62,grass[0],.27),(-5.2,34.16,yellow,.26),
                       (-5.46,34.1,grass[0],.21),(-4.54,35.78,white,.31),
                       (-9.46,31.76,mesh['Juniper 01'],.6),(-9.82,32.2,grass[1],.33),
                       (-9.33,31.28,yellow,.31)]:
        place(group,data,(x,y,basin.ground(x,y)[0]-.03*h),h,r.uniform(0,tau))
