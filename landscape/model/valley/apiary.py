"""The apiary on Honey Hill. Local -Y faces the path, +Y the windbreak."""
from contextlib import contextmanager
from math import atan2, cos, hypot, pi, sin, tau
from random import Random

from mathutils import Matrix, Vector

from .campfire import tube, turned
from .geometry import Mesh, UP, blend, cycle, place, smooth, tint
from .homestead import BARK, CREAM, EDGE, IRON, OAK, STONE, TEAL, WOOD, roof
from .terrain import HONEY, samples

rng = Random(907)
pick, rand = rng.choice, rng.uniform
PERIOD = 2.5  # 60 frames, 28 repetitions in the flight
ORANGE, BLUE, RED, GOLD = 'd9701f','416f9f','a93429','e9ae2e'
STRAW, WAX, AMBER = 'd9a645','ffe3a1','f09a16'
HALF = .46  # Half the width of a hive at the top of each lift
FLARE = .036
FLOOR = .43

# Position, yaw and lifts from the floor up. The front of each hive turns in
# towards the middle of the clearing.
HIVES = {
    'teal': (-2.72,.66,.34,[TEAL,CREAM,TEAL]),
    'orange': (-.98,1.52,.1,[ORANGE,CREAM,ORANGE,CREAM]),
    'blue': (.92,1.5,-.1,[BLUE,CREAM,BLUE]),
    'red': (2.68,.56,-.34,[RED,CREAM]),
}
SKEP = (-3.34,-1.24)
TABLE = (3.3,-1.52,-.62)


@contextmanager
def at(m,x,y,z=0,yaw=0,pitch=0):
    """Build around a local origin, then set the result down in the clearing."""
    start = len(m.v)
    yield
    turn = Matrix.Translation((x,y,z)) @ Matrix.Rotation(yaw,4,'Z') @ Matrix.Rotation(pitch,4,'X')
    m.v[start:] = [turn @ p for p in m.v[start:]]


def stack(m,rows,vary=.05):
    """Square rings of (height, half width, color), from the foot to the top."""
    prev = None
    for z,w,color in rows:
        ring = [m.point((x*w,y*w,z)) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
        if prev:
            m.join(prev,ring,color,vary)
        else:
            m.face(ring[::-1],color)
        prev = ring
    m.face(ring,color)


def plate(m,outline,y,depth,color):
    """Extrude (x, z) points towards the front, counterclockwise as seen from there."""
    m.solid([(x,y,z) for x,z in outline],(0,-depth,0),color)


def disc(x,z,r,n,turn=0):
    return [(x+r*cos(turn+i*tau/n),z+r*sin(turn+i*tau/n)) for i in range(n)]


# Painted marks help the bees tell the hives apart.
def honeycomb(m,z,y):
    r = .068
    for i,(u,v) in enumerate([(0,0),(1,0),(-1,0),(.5,1),(-.5,1),(.5,-1),(-.5,-1)]):
        plate(m,disc(u*r*1.9,z+v*r*1.65,r,6,pi/6),y,.05,ORANGE if i%3 else GOLD)


def tulip(m,z,y):
    plate(m,[(-.011,z-.12),(.011,z-.12),(.011,z+.02),(-.011,z+.02)],y,.044,TEAL)
    for s in (-1,1):
        leaf = [(0,z-.11),(s*.075,z-.075),(s*.115,z+.015),(s*.04,z-.03)]
        plate(m,leaf[::s],y,.048,TEAL)
        petal = [(0,z-.005),(s*.07,z+.02),(s*.08,z+.125),(s*.028,z+.075)]
        plate(m,petal[::s],y,.05,RED)
    plate(m,[(0,z),(.032,z+.055),(0,z+.13),(-.032,z+.055)],y,.054,ORANGE)


def sunburst(m,z,y):
    for i in range(10):
        a = i*tau/10
        ray = [(d*cos(a+t),z+d*sin(a+t)) for d,t in ((.082,-.2),(.137,0),(.082,.2))]
        plate(m,ray,y,.046,GOLD)
    plate(m,disc(0,z,.07,12),y,.05,ORANGE)


def daisy(m,z,y):
    for i in range(8):
        a = i*tau/8
        petal = [(d*cos(a+t),z+d*sin(a+t)) for d,t in ((.035,0),(.09,-.27),(.13,-.12),(.13,.12),(.09,.27))]
        plate(m,petal,y,.046,RED)
    plate(m,disc(0,z,.043,8),y,.052,GOLD)


def stand(m,trim):
    """Splayed legs on flat stones, a plank floor and a sloping landing board."""
    for s in (-1,1):
        for t in (-1,1):
            m.lump((s*.45,t*.42,-.015),(.13,.12,.06),pick(STONE),6,.12,True)
            foot = [(s*.45+a,t*.42+b,.015) for a,b in ((-.045,-.045),(.045,-.045),(.045,.045),(-.045,.045))]
            m.solid(foot,(-s*.07,-t*.05,.345),BARK)
        m.beam((s*.38,-.56,.35),(s*.38,.54,.35),.07,WOOD,.075)
        m.beam((s*.44,-.4,.14),(s*.4,.4,.29),.034,BARK,.05)
    for i in range(6):
        reach = rand(.56,.6)
        m.box((rand(-.008,.008),-.465+.186*i,.407),(2*reach,.176,.046),blend(WOOD,OAK,rand(0,.45)))
    m.beam((0,-.5,.435),(0,-.93,.35),.7,OAK,.036)
    m.beam((-.36,-.925,.357),(.36,-.925,.357),.045,trim,.05)
    for s in (-1,1):
        m.solid([(s*.27-.02,-.55,.39),(s*.27-.02,-.84,.35),(s*.27-.02,-.55,.2)],(.04,0,0),BARK)


def lift(m,z,h,color,trim):
    """Two painted boards a side, flared to shed rain over the lift below."""
    c = tint(color)
    stack(m,[(z,HALF+FLARE,c*.7),(z+h*.47,HALF+FLARE*.55,c*rand(.93,1)),
             (z+h*.485,HALF+FLARE*.3,c*.6),(z+h*.515,HALF+FLARE*.3,c*.6),
             (z+h*.53,HALF+FLARE*.5,c*.8),(z+h,HALF,c*rand(1,1.06))],.035)
    for s in (-1,1):
        for t in (-1,1):
            x,y = s*(HALF+FLARE-.02),t*(HALF+FLARE-.02)
            ring = [(x+a,y+b,z+.004) for a,b in ((-.034,-.034),(.034,-.034),(.034,.034),(-.034,.034))]
            m.solid(ring,(-s*FLARE,-t*FLARE,h-.004),trim)


def handles(m,z):
    """Hand holds cut in both sides."""
    for s in (-1,1):
        with at(m,0,0,0,s*pi/2):
            y = -HALF-FLARE*.5
            plate(m,[(-.11,z-.022),(.11,z-.022),(.11,z+.022),(-.11,z+.022)],y+.03,.036,'3a2228')
            m.beam((-.13,y-.012,z+.036),(.13,y-.012,z+.036),.036,WOOD,.026)


def doorway(m,trim):
    z,y = FLOOR,-HALF-FLARE
    arch = [(-.17,z),(.17,z),(.17,z+.07)]+[(.17*cos(a),z+.07+.062*sin(a)) for a in (.6,1.2,1.94,2.54)]+[(-.17,z+.07)]
    plate(m,arch,y+.03,.042,'22151d')
    m.beam((0,y+.03,z+.24),(0,y-.13,z+.2),.5,trim,.028)
    for s in (-1,1):
        m.solid([(s*.2-.014,y+.02,z+.22),(s*.2-.014,y-.1,z+.19),(s*.2-.014,y+.02,z+.12)],(.028,0,0),WOOD)


def gable(m,z,tiles,cap,rise):
    span = HALF+.23
    side = rise*(1-HALF/span)
    plate(m,[(-HALF,z),(HALF,z),(HALF,z+side),(0,z+rise),(-HALF,z+side)],HALF,2*HALF,CREAM)
    roof(m,(0,0,z),2*HALF+.4,span,rise,4,.27,True,rng,tiles,cap)
    plate(m,disc(0,z+rise*.46,.088,8,pi/8),-HALF+.01,.045,cap)
    plate(m,disc(0,z+rise*.46,.054,8,pi/8),-HALF+.01,.055,'22151d')


def pavilion(m,z):
    """Overlapping courses of gilded shingles rise to a turned finial."""
    rows = []
    n = 5
    for i in range(n):
        t,u = i/n,(i+1)/n
        c = blend('c98a1c','f0bd3c',rand(.1,.9))
        w = (HALF+.23)*(1-t)**1.12
        rows += [(z+.56*t,w+.035,c*.62),(z+.56*t+.03,w+.03,c*.9),
                 (z+.56*u,(HALF+.23)*(1-u)**1.12+.018 if i<n-1 else .035,c)]
    stack(m,rows,.07)
    turned(m,0,0,[(z+.53,.05,BARK),(z+.57,.066,GOLD),(z+.61,.036,GOLD),(z+.65,.07,'ffcf50'),
                  (z+.71,.062,'ffdc63'),(z+.79,.008,'ffdc63')],8)


def comb_frame(m):
    """A wooden frame of drawn comb, capped with wax along the top."""
    w,h = .37,.36
    m.box((0,0,h+.02),(2*w+.17,.052,.04),EDGE)
    m.box((0,0,.012),(2*w,.036,.024),OAK)
    for s in (-1,1):
        m.box((s*(w-.012),0,h/2+.01),(.026,.042,h),OAK)
    m.box((0,0,h/2+.01),(2*w-.03,.018,h-.02),'b86a14')
    r = .041
    for side in (0,pi):
        with at(m,0,0,0,side):
            for j in range(5):
                for i in range(9-j%2):
                    u,v = (i-4+.5*(j%2))*r*1.82,.052+j*r*1.58
                    honey = blend('b9600f',AMBER,rand(.2,1))
                    capped = smooth(1.7,3.6,j+rand(-.8,.8)+abs(i-4)*.22)
                    plate(m,disc(u,v,r*.93,6,pi/6),-.004,.014+.006*capped,blend(honey,WAX,capped))


def inspection(m,z):
    """The top is off. One frame is drawn up to check the honey."""
    wall,inner = HALF-.001,HALF-.055
    stack(m,[(z-.12,wall,WOOD),(z+.012,wall,OAK),(z+.012,inner,EDGE),(z-.1,inner,'5a3326')],.03)
    for i in range(8):
        y = -.33+.094*i
        if i==3:
            continue
        m.box((0,y,z-.012),(2*inner-.01,.04,.034),blend(EDGE,WAX,rand(0,.5)))
        m.box((0,y,z-.058),(2*inner-.09,.024,.07),pick([AMBER,'d9820f','ffbe45']))
    with at(m,.02,-.05,z-.09,0,-.13):
        comb_frame(m)
    for x,y,yaw in ((-.24,-.24,.5),(.28,.13,2.2),(.05,.31,4)):
        with at(m,x,y,z+.022,yaw):
            bee(m,.105)
    # The roof waits on the grass with its underside dry.
    with at(m,1.17,.72,.03,.5):
        for s in (-1,1):
            m.beam((-.62,s*.4,.04),(.62,s*.4,.04),.09,WOOD,.08)
        gable(m,.08,['1c5a60','2a7478','17505a'],GOLD,.42)


def hive(m,name):
    x,y,yaw,lifts = HIVES[name]
    trim,emblem = {'teal': (ORANGE,honeycomb),'orange': (TEAL,tulip),
                   'blue': (GOLD,sunburst),'red': (TEAL,daisy)}[name]
    with at(m,x,y,0,yaw):
        stand(m,trim)
        z,h = FLOOR,.32
        for i,color in enumerate(lifts):
            lift(m,z,h,color,trim)
            handles(m,z+h*.72)
            if i==1:
                emblem(m,z+h*.52,-HALF+.02)
            z += h-.004
        doorway(m,trim)
        if name=='teal':
            gable(m,z,['cf7a24','e58d2d','c26a1d','f0a03c'],TEAL,.46)
        elif name=='orange':
            gable(m,z,['1c5a60','2a7478','17505a','35807f'],ORANGE,.54)
        elif name=='blue':
            pavilion(m,z)
        else:
            inspection(m,z)
        for _ in range(3):  # Guards on the landing board
            u,v = rand(-.26,.26),rand(-.86,-.6)
            with at(m,u,v,.455+(v+.5)*.198,rand(0,tau)):
                bee(m,.1)


def skep(m):
    """A coiled straw hive on a sawn stump."""
    with at(m,*SKEP,0,.5):
        turned(m,0,0,[(-.09,.37,BARK),(.1,.33,BARK),(.4,.31,'6a3f30'),(.405,.27,EDGE),(.412,.14,OAK)],11)
        turned(m,0,0,[(.41,.47,WOOD),(.455,.49,OAK)],12)
        rows = [(.455,.36,'9c6c28')]
        n = 9
        for i in range(n):
            t = (i+.5)/n
            r = .41*(1-t**2.5)**.6
            z = .455+.72*t
            c = blend(STRAW,'b67f2d',.75*(i%2)+rand(0,.2))
            rows += [(z-.024,r+.012,c*.86),(z+.024,r+.008,c)]
            if i<n-1:
                q = .41*(1-((i+1)/n)**2.5)**.6
                rows.append((z+.04,q-.012,'8a5c22'))
        turned(m,0,0,rows+[(1.19,.05,STRAW)],14)
        loop = [(.075*cos(a),0,1.17+.105*sin(a)) for a in (i*pi/6 for i in range(7))]
        tube(m,loop,[.021]*7,['b67f2d']*6,6,None,(0,1,0))
        plate(m,[(-.085,.455),(.085,.455),(.085,.52),(.045,.575),(-.045,.575),(-.085,.52)],-.36,.08,'22151d')
        # Bramble binding, stitched down over the coils.
        for x,y,z,yaw in ((.12,-.43,.462,1.2),(-.2,-.39,.462,5.2)):
            with at(m,x,y,z,yaw):
                bee(m,.1)


def jar(m,glass,x,y,z,r,h,cloth):
    start = len(m.f)
    turned(m,x,y,[(z,r*.84,'d97a0c'),(z+h*.1,r,'e8890f'),(z+h*.72,r,'f7a51e'),(z+h*.88,r*.74,'ffc04a')],10)
    glass.extend(range(start,len(m.f)))
    turned(m,x,y,[(z+h*.8,r*1.12,cloth),(z+h*.88,r*.83,cloth),(z+h*1.02,r*.85,cloth),(z+h*1.06,r*.6,cloth)],10)
    turned(m,x,y,[(z+h*.87,r*.88,GOLD),(z+h*.92,r*.88,GOLD)],10)
    plate(m,[(x+a*r*.5,z+h*b) for a,b in ((-1,.24),(1,.24),(1,.6),(-1,.6))],y-r*.7,r*.34,CREAM)


def smoker(m):
    tin = '8f9dab'
    turned(m,0,0,[(0,.088,tin),(.012,.094,tin),(.19,.094,tin),(.2,.102,'c2ccd4'),(.222,.102,'c2ccd4'),
                  (.285,.055,tin),(.3,.05,tin)],11)
    tube(m,[(0,0,.27),(-.045,0,.325),(-.12,0,.345)],[.056,.044,.027],[tin,'c2ccd4'],8,[tin,'22151d'])
    m.solid([(.105,-.075,.03),(.15,-.075,.03),(.135,-.075,.25),(.105,-.075,.25)][::-1],(0,.15,0),WOOD)
    m.solid([(.15,-.066,.04),(.215,-.066,.035),(.15,-.066,.23)][::-1],(0,.132,0),'6d2c1e')
    m.beam((.222,0,.02),(.158,0,.255),.15,OAK,.02)


def hat(m):
    turned(m,0,0,[(0,.25,'b88a38'),(.016,.29,STRAW),(.03,.27,STRAW),(.036,.152,'e8bd62'),
                  (.045,.156,TEAL),(.09,.148,TEAL),(.092,.142,STRAW),(.155,.122,'e8bd62'),
                  (.185,.07,'f0ca74')],14)


def table(m,glass):
    x,y,yaw = TABLE
    top = .68
    with at(m,x,y,0,yaw):
        for i in range(4):
            m.box((rand(-.02,.02),-.27+.18*i,top-.025),(1.62+rand(-.04,.04),.172,.05),blend(OAK,EDGE,rand(0,.7)))
        for s in (-1,1):
            for t in (-1,1):
                m.beam((s*.62,t*.33,-.08),(s*.62,-t*.02,top-.05),.07,BARK,.06)
            m.beam((s*.62,-.23,.2),(s*.62,.23,.2),.05,WOOD,.06)
        m.beam((-.62,0,.27),(.62,0,.27),.05,WOOD,.08)
        # A runner over the middle boards sets off the amber jars.
        m.box((-.38,0,top+.004),(.62,.76,.012),CREAM)
        for u in (-.63,-.13):
            m.box((u,0,top+.008),(.045,.764,.012),RED)
        for s in (-1,1):
            m.box((-.38,s*.379,top-.07),(.62,.014,.15),CREAM)
            m.box((-.38,s*.381,top-.12),(.62,.017,.03),RED)
        jar(m,glass,-.55,-.13,top+.012,.082,.2,RED)
        jar(m,glass,-.35,-.19,top+.012,.07,.16,CREAM)
        jar(m,glass,-.38,.06,top+.012,.095,.25,TEAL)
        jar(m,glass,-.18,-.08,top+.012,.066,.15,RED)
        with at(m,.34,.13,top+.012,-.12,.1):
            for s in (-1,1):
                m.box((s*.27,0,-.003),(.05,.26,.03),BARK)
            comb_frame(m)
        with at(m,.18,-.2,top,.35):
            smoker(m)
        with at(m,.58,-.17,top,1.1):
            hat(m)
        with at(m,-.34,-.79,0,.16):  # Crate of jars for the path
            for s in (-1,1):
                for z in (.07,.18):
                    m.box((0,s*.21,z),(.62,.028,.085),OAK)
                    m.box((s*.3,0,z),(.028,.39,.085),EDGE)
                for t in (-1,1):
                    m.box((s*.275,t*.185,.115),(.045,.045,.27),BARK)
            m.box((0,0,.025),(.6,.4,.03),WOOD)
            for i in range(3):
                for j in (-1,1):
                    jar(m,glass,(i-1)*.18,j*.09,.04,.074,.19,pick([RED,CREAM,TEAL]))


def windbreak(m):
    """Woven hazel hurdles between split posts."""
    for x0,x1,yaw in ((-3.55,-1.7,.42),(-1.52,.12,.1),(.3,1.92,-.12),(2.06,3.62,-.5)):
        cx = (x0+x1)/2
        n = 6
        width = (x1-x0)/cos(yaw)*.98
        with at(m,cx,2.86-.135*cx*cx*.62,0,yaw):
            xs = [-width/2+width*i/n for i in range(n+1)]
            for i,x in enumerate(xs):
                end = i in (0,n)
                m.pole((x,0,-.12),(x+rand(-.02,.02),rand(-.015,.015),(1.16 if end else 1.04)+rand(-.05,.05)),
                       .042 if end else .027,BARK if end else '7a4a30',6,.03 if end else .02)
            for j in range(11):
                z = .1+.081*j
                c = blend('8b5a34','c08a4c',rand(0,1))
                side = -1 if j%2 else 1
                points = [(xs[0]-.05,-side*.03,z)]
                points += [(x,side*(-1)**i*.044,z+rand(-.012,.012)) for i,x in enumerate(xs)]
                points += [(xs[-1]+.05,side*(-1)**n*-.03,z)]
                r = rand(.026,.034)
                tube(m,points,[r*.8]+[r]*(n+1)+[r*.7],[c*rand(.9,1.1) for _ in range(n+2)],5,[c,EDGE],(0,0,1))


def ground(m):
    """Earth worn by the beekeeper, fraying into the turf, and stepping stones."""
    n = 22
    rows = []
    soil = [('b08c5c','a47f52'),('b3905d','a68352'),('ad8e59','a08a52'),('aa9355','9c9850'),('a3a14f','9aa84a')]
    for k,(d,z) in enumerate([(.2,.021),(.42,.024),(.62,.023),(.8,.02),(.93,.014),(1.06,-.05)]):
        row = []
        for i in range(n):
            # Stagger the corners so no seam runs straight out from the middle.
            a = (i+.5*(k%2)+rand(-.24,.24))*tau/n
            u = d*(1+rand(-.07,.07)+.09*sin(3*a+1)*smooth(.4,1,d))
            x,y = 3.25*u*cos(a),1.5*u*sin(a)
            # Bend with the row of hives and run out along the path.
            y += .5-.08*x*x-.6*max(0,-sin(a))**6*u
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
    m.join(low,rows[-1],'9aa84a')
    m.face(low[::-1],'9aa84a')
    for x,y,r in [(-.08,-1.02,.33),(.2,-1.62,.29),(-.16,-2.18,.34),(-.5,-2.76,.29),(-.62,-3.36,.33),(-1.04,-3.88,.28)]:
        turn,k = rand(0,tau),7
        shape = [r*rand(.84,1.12) for _ in range(k)]
        prev = None
        c = tint(pick(STONE))*.8  # Level faces catch the most sun
        for s,z in ((1.05,-.06),(1,.032),(.88,.05)):
            ring = [m.point((x+q*s*1.12*cos(turn+j*tau/k),y+q*s*.86*sin(turn+j*tau/k),z)) for j,q in enumerate(shape)]
            if prev:
                m.join(prev,ring,c*(.8 if s==1 else 1),.06)
            else:
                m.face(ring[::-1],c)
            prev = ring
        m.face(ring,c*1.04)


def sign(m):
    """A hexagon of painted board points the way up from the flowers."""
    with at(m,-2.05,-3.3,0,-.3):
        m.pole((0,.03,-.14),(.02,.03,1.12),.05,BARK,7,.04)
        plate(m,disc(.02,.86,.3,6,pi/6),-.01,.045,BARK)
        plate(m,disc(.02,.86,.255,6,pi/6),-.01,.06,GOLD)
        # A bee, wings first.
        for s in (-1,1):
            wing = [(.02+s*.02,.9),(.02+s*.1,.885),(.02+s*.155,.94),(.02+s*.12,.99),(.02+s*.05,.965)]
            plate(m,wing[::s],-.01,.072,'fff3cb')
        plate(m,[(.02+.075*cos(a),.835+.115*sin(a)) for a in (i*tau/10 for i in range(10))],-.01,.078,'3a2228')
        for z,w in ((.875,.068),(.815,.071)):
            plate(m,[(.02-w,z-.014),(.02+w,z-.014),(.02+w,z+.014),(.02-w,z+.014)],-.01,.084,ORANGE)
        plate(m,disc(.02,.955,.042,8),-.01,.078,'3a2228')


def apiary(m):
    """Returns the faces of honey that catch the light."""
    m.rng = rng
    glass = []
    ground(m)
    windbreak(m)
    for name in HIVES:
        hive(m,name)
    skep(m)
    table(m,glass)
    sign(m)
    return glass


def bee(m,size,wings=.35,turn=Matrix()):
    """Head towards +X. Wings lift from the thorax by an angle in radians."""
    body = [(-.56,.02,'2b1a20'),(-.45,.115,'2b1a20'),(-.31,.18,'ffb01f'),(-.17,.2,'2b1a20'),
            (-.04,.165,'ffb01f'),(.02,.13,'2b1a20'),(.14,.185,'d98a22'),(.27,.12,'b56c1c'),
            (.33,.125,'2b1a20'),(.47,.06,'2b1a20')]
    prev = None
    for x,r,color in body:
        ring = [m.point(turn@(Vector((x,r*cos(j*tau/6),.16+r*sin(j*tau/6)))*size)) for j in range(6)]
        if prev:
            m.join(prev,ring,color,.04)
        else:
            m.face(ring[::-1],color)
        prev = ring
    m.face(ring,color)
    for s in (-1,1):
        def wing(x,d,lift=0):
            return m.point(turn@(Vector((x,s*(.07+d*cos(wings)),.31+d*sin(wings)+lift))*size))
        ring = [wing(.17,0),wing(.1,.42),wing(-.17,.56),wing(-.3,.36),wing(-.02,0)][::s]
        top,low = wing(-.05,.3,.022),wing(-.05,.3,-.022)
        for j in range(5):
            m.face((ring[j-1],ring[j],top),'fff3cb')
            m.face((ring[j],ring[j-1],low),'e8dcc0')


def forage(stops,count):
    """A closed flight between (point, seconds of hovering) stops, at any phase 0-1."""
    legs = []
    for i,(p,hold) in enumerate(stops):
        q = stops[(i+1)%len(stops)][0]
        d = Vector(q)-Vector(p)
        legs.append((Vector(p),d,hold,.35+d.length/1.7,atan2(d.y,d.x)))
    total = sum(hold+travel for _,_,hold,travel,_ in legs)

    def pose(phase):
        t = phase%1*total
        for i,(p,d,hold,travel,yaw) in enumerate(legs):
            if t<hold+travel:
                break
            t -= hold+travel
        before = legs[i-1][4]
        turn = (yaw-before+pi)%tau-pi
        if t<hold:
            s = smooth(0,1,t/hold)
            wobble = sin(pi*s)
            swing = Vector((sin(9*s),cos(7*s),1.3*sin(11*s)))*.035*wobble
            return p+swing,before+turn*s,.12
        s = (t-hold)/travel
        u = s*s*(3-2*s)
        far = min(d.length,2.6)
        side = Vector((-d.y,d.x,0)).normalized() if d.xy.length>.01 else Vector()
        path = p+d*u+UP*far*.13*sin(pi*u)+side*far*.075*sin(tau*u)
        return path,yaw,-.28*sin(pi*u)*min(1,far)
    return pose,count,total


def door(name):
    """Inside the box, on the landing board and in the air in front."""
    x,y,yaw,_ = HIVES[name]
    def spot(u,v,z):
        return (x+u*cos(yaw)-v*sin(yaw),y+u*sin(yaw)+v*cos(yaw),z)
    return spot(0,-.2,.47),spot(.03,-.74,.45),spot(0,-1.15,.72)


def routes():
    """Hives to the beds in front, the sunflowers behind and home again."""
    result = []
    for name,beds,count in [
            ('teal',[(-1.5,-2.65,.85),(-2.5,-2.5,.9),(-2.95,-3.2,.88)],5),
            ('orange',[(.55,-3.5,.86),(1.25,-3.3,.9),(.95,-3.95,.75)],6),
            ('blue',[(2.05,-3.3,.86),(2.85,-3.05,.9),(1.7,-3.75,.8)],6),
            ('red',[(4.35,-1.0,.92),(3.9,-2.7,.88),(4.6,-1.9,.8)],5)]:
        inside,board,air = door(name)
        stops = [(inside,1.1),(board,.45),(air,.15),*((p,.95) for p in beds),(air,.3),(board,.6)]
        result.append(forage(stops,count))
    x,y = SKEP
    result.append(forage([((x,y,.5),.8),((x+.24,y-.45,.54),.5),((-3.95,-2.3,.86),1),((-3.3,-2.95,.92),1),
                          ((x+.35,y-.72,.8),.3)],4))
    x,y,*_ = HIVES['red']
    result.append(forage([((x-.45,y-.3,1.62),.7),((x+.5,y+.1,1.72),.6),((x+.1,y+.6,1.9),.4),
                          ((x-.65,y+.35,1.75),.5)],4))
    return result


def swarm(seconds):
    """Bees on a route follow one another, one period apart. Every period
    each has reached the place of the next, so the loop never jumps."""
    m = Mesh()
    m.rng = Random(17)
    for j,(pose,count,_) in enumerate(routes()):
        for i in range(count):
            p,yaw,pitch = pose((i+seconds/PERIOD+.37*j)/count)
            # Three frames to a wingbeat.
            beat = .42+.62*cos(tau*(20*seconds/PERIOD))
            turn = Matrix.Translation(p) @ Matrix.Rotation(yaw,4,'Z') @ Matrix.Rotation(pitch,4,'Y')
            bee(m,.125,beat,turn)
    return m


def release(scene,group,mats,site):
    bees = swarm(0).emit(group,'Bees | foraging',mats['land'],Vector(site)+UP*.02)
    frames = round(PERIOD*scene.render.fps)
    cycle(bees,'Flight',[swarm(i/scene.render.fps).v for i in range(1,frames+1)])


def tuft(m,n,reach,height,greens):
    for _ in range(n):
        a = rand(0,tau)
        d,h = reach*rand(.3,1),height*rand(.6,1)
        ids = [m.point((.35*d*cos(a)+.03*cos(a+i*tau/3),.35*d*sin(a)+.03*sin(a+i*tau/3),-.12)) for i in range(3)]
        tip = m.point((d*cos(a),d*sin(a),h))
        c = pick(greens)
        m.face(ids[::-1],c)
        for i in range(3):
            m.face((ids[i-1],ids[i],tip),c)


def blossom(m,p,r,petals,color,heart,facing,cup=.12,core=.34,depth=.1,calyx=None):
    """Pointed petals around a domed centre, with facing as the axis."""
    axis = Vector(facing).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    p = Vector(p)
    phase = rand(0,tau)
    ring = []
    for i in range(2*petals):
        a = phase+i*tau/(2*petals)
        d = r*(rand(.9,1.08) if i%2 else .56)
        ring.append(m.point(p+(u*cos(a)+v*sin(a))*d+axis*(cup*r if i%2 else 0)))
    top,back = m.point(p+axis*.02*r),m.point(p-axis*r*depth*2)
    shades = [tint(color)*rand(.9,1.06) for _ in range(petals)]
    for i in range(2*petals):
        c = shades[(i//2)%petals]
        m.face((ring[i-1],ring[i],top),c)
        m.face((ring[i],ring[i-1],back),tint(calyx) if calyx else c*.72)
    disk = [m.point(p+(u*cos(i*tau/7)+v*sin(i*tau/7))*r*core) for i in range(7)]
    peak,low = m.point(p+axis*r*core*.62),m.point(p-axis*r*.04)
    for i in range(7):
        m.face((disk[i-1],disk[i],peak),tint(heart)*rand(.9,1.08))
        m.face((disk[i],disk[i-1],low),heart)


def leaf(m,a,b,width,color):
    """A closed blade with a raised midrib."""
    a,b = Vector(a),Vector(b)
    side = UP.cross(b-a).normalized()*width/2
    mid = a.lerp(b,.42)
    ring = [m.point(q) for q in (a,mid-side,b,mid+side)]
    top,low = m.point(mid+UP*width*.16),m.point(mid-UP*width*.05)
    for i in range(4):
        m.face((ring[i-1],ring[i],top),tint(color)*(1.07 if i<2 else .93))
        m.face((ring[i],ring[i-1],low),tint(color)*.7)


GREENS = ['6d9a3c','84a238','5c8538']


def lavender(tone):
    m = Mesh()
    m.rng = rng
    tuft(m,9,.42,.42,['7f9a62','6b8a58','93a56a'])
    n = 18
    for i in range(n):
        a = i*2.4
        d = .4*((i+.5)/n)**.5
        root,tip = Vector((d*.35*cos(a),d*.35*sin(a),-.1)),Vector((d*1.25*cos(a),d*1.25*sin(a),rand(.8,1.05)-.35*d))
        neck = root.lerp(tip,.56)
        m.pole(root,neck,.011,'6f8d52',3)
        axis = tip-neck
        c = blend(tone,'b79af0',rand(0,.45))
        # Whorls of small blooms, opening towards the tip.
        tube(m,[neck,neck+axis*.16,neck+axis*.34,neck+axis*.5,neck+axis*.68,neck+axis*.82,tip],
             [.014,.037,.021,.036,.02,.028,.006],
             [c*.7,c*.86,c*.94,c*.98,blend(c,'cdb2ff',.25),blend(c,'d9c2ff',.45)],4,None,None,.1)
    return m


def daisies():
    m = Mesh()
    m.rng = rng
    tuft(m,10,.46,.5,GREENS)
    for i in range(7):
        a,d = i*2.4+rand(-.3,.3),.42*((i+.6)/7)**.5
        p = Vector((d*cos(a),d*sin(a),rand(.55,.98)))
        m.pole((p.x*.6,p.y*.6,-.1),p,.014,'5c8538',3)
        blossom(m,p,rand(.145,.18),8,'fff4de','ffb51f',(rand(-.4,.4),rand(-.75,.05),1))
    return m


def buttercups():
    m = Mesh()
    m.rng = rng
    tuft(m,11,.45,.46,GREENS)
    for i in range(8):
        a,d = i*2.4+rand(-.3,.3),.43*((i+.6)/8)**.5
        p = Vector((d*cos(a),d*sin(a),rand(.45,.95)))
        m.pole((p.x*.55,p.y*.55,-.1),p,.013,'5c8538',3)
        blossom(m,p,rand(.13,.165),5,pick(['ffc814','ffd83a','fbb70e']),'e89a10',
                (rand(-.35,.35),rand(-.5,.2),1),.36,.3,.16)
    return m


def foxglove():
    m = Mesh()
    m.rng = rng
    for i in range(7):
        a = i*tau/7+rand(-.2,.2)
        leaf(m,(0,0,.02),(.34*cos(a),.34*sin(a),rand(.1,.24)),.14,pick(GREENS))
    for x,y,h in ((0,0,1.02),(.14,.1,.78),(-.13,.08,.86)):
        m.pole((x*.5,y*.5,-.1),(x,y,h),.018,'5c8538',5,.007)
        for k in range(9):
            t = k/9
            z = h*(.38+.6*t)
            for j in range(3):
                a = j*tau/3+k*1.1
                r = .062*(1-.72*t)
                c = blend('d8488f','ffb3cf',.75*t+rand(-.1,.15))
                m.pole((x,y,z),(x+r*1.5*cos(a),y+r*1.5*sin(a),z-r*.75),r*.35,c,4,r*.72)
    return m


def sunflower():
    m = Mesh()
    m.rng = rng
    bend = [(0,0,-.05),(.012,.02,.34),(-.008,.022,.66),(0,-.004,.9),(0,-.04,.945)]
    tube(m,bend,[.02,.017,.014,.012,.012],['5c8538','6d9a3c','6d9a3c','7da544'],6)
    for i,(z,l) in enumerate([(.2,.2),(.34,.23),(.48,.21),(.62,.17),(.76,.12)]):
        a = i*2.4+.6
        leaf(m,(0,.02,z),(l*cos(a),l*sin(a),z+l*.12),l*.72,pick(GREENS))
    face = (0,-1,.32)
    blossom(m,(0,-.052,.95),.15,13,'f29a0c','5a2c17',face,.1,.5,.14,'7a9a36')
    blossom(m,(0,-.062,.953),.125,11,'ffc21c','6a3418',face,.16,.58,.02,'c98a1c')
    return m


def garden(group,basin,mat,grass):
    """Plant drifts by species: lavender by the path, sunflowers in the lee
    of the hurdles, daisies and buttercups thinning out down the hill."""
    tones = [lavender(c).data(f'Meadow | lavender {i}',mat) for i,c in enumerate(['6a4cc0','8a5ed0'],1)]
    white = daisies().data('Meadow | daisies',mat)
    yellow = buttercups().data('Meadow | buttercups',mat)
    pink = foxglove().data('Meadow | foxglove',mat)
    tall = sunflower().data('Sunflower',mat)
    planted = []
    def plant(x,y,mesh,h,yaw=None,gap=0):
        if any(hypot(x-u,y-v)<gap*(h+k) for u,v,k in planted):
            return
        planted.append((x,y,h))
        u,v = HONEY[0]+x,HONEY[1]+y
        z,n = basin.ground(u,v)
        if n>.76:
            place(group,mesh,(u,v,z-.03*h),h,rand(0,tau) if yaw is None else yaw)

    def path(y):
        return -.12-.27*max(0,-y-1.9)

    # The bed follows the clearing, open where the stepping stones come through.
    for _ in range(640):
        a,d = rand(pi*1.02,tau*.995),rand(0,1)
        r = 3.5+1.75*d+.22*sin(5*a)
        x,y = 1.13*r*cos(a),.92*r*sin(a)+.15
        if abs(x-path(y))<.72 or hypot(x+2.05,y+3.3)<.42 or hypot(x-TABLE[0],y-TABLE[1])<1.2:
            continue
        if hypot(x-SKEP[0],y-SKEP[1])<.72:
            continue
        drift = sin(1.7*x+.8)+.7*sin(2.3*y-1.1*x)
        if d<.46+.17*drift:
            plant(x,y,tones[drift>.35],rand(.6,.86),None,.21)
        else:
            plant(x,y,pick([white,white,yellow,grass[0]]),rand(.36,.66),None,.24+.25*d)
    for x,y,h in [(-3.5,2.45,2.0),(-2.95,2.95,2.35),(-2.35,3.02,2.12),(-1.9,3.5,2.5),(-.32,3.35,2.62),
                  (.12,3.72,2.3),(.42,3.28,2.45),(1.9,3.35,2.5),(2.3,2.95,2.2),(2.85,2.85,2.42),(3.3,2.25,1.95),
                  (-3.95,2.1,1.75)]:
        plant(x,y,tall,h,rand(-.42,.42))
    for x,y,h in [(-3.95,.95,1.02),(-4.2,.4,.84),(-3.75,1.6,1.1),(3.05,1.9,1.05),(3.5,1.72,.9),(4.85,1.5,1.12),(5.0,.95,.9),
                  (-1.86,2.3,.95),(1.85,2.2,.9),(-4.05,-1.5,.9),(-3.95,-.85,.75)]:
        plant(x,y,pink,h)
    # Long grass and self-sown flowers along the foot of the hurdles and stands.
    for _ in range(80):
        x = rand(-4,4)
        y = 2.7-.084*x*x+rand(-.28,.95)
        plant(x,y,pick([grass[0],grass[1],grass[0],white,yellow]),rand(.3,.52),None,.25)
    for x,y,yaw,_ in HIVES.values():
        for _ in range(7):
            a = rand(-.3,pi+.3)+yaw
            plant(x+.78*cos(a),y+.74*sin(a),pick([grass[0],grass[1],white]),rand(.2,.34),None,.2)

    # Down to the trail, in loose colonies either side of a wandering line.
    route = [Vector(p) for p in samples([(50,13),(53,16),(58,16.6),(62,15),(65.4,15.8),(68.2,17.6)],.3)]
    for i,p in enumerate(route):
        colony = .5+.5*sin(.31*i+1.3*sin(.12*i))
        for _ in range(1+round(4.6*colony)):
            spread = .55+.75*(1-colony)
            x,y = p.x+rng.gauss(0,spread)-HONEY[0],p.y+rng.gauss(0,spread)-HONEY[1]
            if hypot(x/1.13,y/.92)<4.85:
                continue
            species = [yellow,yellow,yellow,white] if sin(.17*i)>-.2 else [white,white,yellow,tones[1]]
            plant(x,y,pick([*species,grass[pick([0,1])]]),rand(.34,.68),None,.17)
