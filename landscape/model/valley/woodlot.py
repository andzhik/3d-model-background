"""Woodcutter's Bend. The cart track approaches the open face of the shed from -Y."""
from math import asin, atan2, cos, hypot, pi, radians, sin, tau
from random import Random

import bpy
from mathutils import Matrix, Vector

from .apiary import at, disc, leaf, plate
from .campfire import tube, turned
from .geometry import UP, blend, col, cycle, place, smooth
from .homestead import BARK, CREAM, EDGE, IRON, OAK, STONE, TEAL, WOOD, LitMesh, roof, source
from .meadow import PERIOD, STEP, Herd, flutter, orb, pulse, rigid, wave, wings
from .terrain import BEND, CART, samples

rng = Random(1743)
pick, rand = rng.choice, rng.uniform
PINE = ['633428','87432a','693429','4a2c29','774534']
END = ['cf8749','e7a75d','d5964f','bf7440','e1a45d']
SHAKES = ['25505b','285964','317278','366b70','2c6168','245360']
RUST, BRASS, HEMP = 'b43c28','e8a143','dbaf6d'
BLOCK = (1.36,-1.16)
WAGON = (-1.62,-1.05)
POSTS = (-2.63,.83,2.63)
SETBACK = .16  # Leave room to fly low right up to the end of the ruts.
HOOK = Vector((2.63,SETBACK+.103,2.065))
POST = Vector((WAGON[0]-.65,WAGON[1]-.791,1.351))  # Front corner of the cart
RAIL = Vector((WAGON[0]-.585,WAGON[1]-.36,1.285))
HIP,NECK,BEAK = Vector((0,0,.11)),Vector((.05,0,.27)),Vector((.311,0,.328))
STOOP = .6
TAPS = [(3.5,4.5),(5,6)]  # Three taps a second, on the keys

# Butterflies by the foxgloves and over the daisies, as in Bell Meadow.
FLIGHTS = [
    (('5b84e8','a9c4ff'),(3.18,-.62,.98),(.36,.3,.14),(1,2,3),.4),
    (('f08a1c','ffc04a'),(2.3,-2.05,.78),(.5,.3,.13),(2,1,3),2.2),
]
# Lamps in world space: two on the west lane, one at the turning, one by the ruts.
TRACK = [(-29.1,-4.8),(-35.7,-10.9),(-44.85,-17.5),(-45.3,-13.95)]
# Lights the cart, out of reach of the lantern on the shed. Stands to the left
# of the woodpecker as seen on arrival.
CART_LAMP = (BEND[0]-3.35,BEND[1]-2)
# Aspen leaves blow off the front of the roof. Start and landing (x, y). Keep
# clear of the ridge and the ruts, where they would raise the camera's floor.
LEAVES = [((.95,.22),(.5,-.5)),((-.95,.2),(-.3,-.78)),((1.4,.22),(.3,-1.62)),
          ((2.35,.22),(1.98,-.22)),((-1.1,.22),(-.35,-1.5))]


def timber(m,x,y,z,r,length,split=False):
    """A round or a pair of split billets. Keep the bark, cut and
    heartwood on the same rings so there are no overlapping end caps."""
    turn = rand(0,tau)
    bark = col(pick(PINE))
    for half in range(2 if split else 1):
        a = turn+half*pi
        arc = [a+i*pi/5 for i in range(6 if split else 10)]
        heart = col(pick(END))*rand(.88,1.02)
        outline = [(rand(.94,1.05)*cos(t),rand(.93,1.04)*sin(t)) for t in arc]
        def ring(k,depth):
            # Move the pith in from the split so the growth rings have
            # width across the flat side too.
            offset = .045+.21*(1-k) if split else 0
            return [m.point((x+r*(k*u-offset*sin(a)),y+depth,z+r*(k*v+offset*cos(a)))) for u,v in outline]
        back = ring(.97,length)
        end = half*.023
        front = ring(1,end)
        m.face(back[::-1],heart*.81)
        first = len(m.f)
        m.join(back,front,bark,.17)
        if split:
            m.colors[first] = heart*.76
        core = .47+.13*cos(3*a)
        for k,c in [(.84,bark*1.09),(core+.092,heart*1.1),(core,heart*.82),(.14,heart)]:
            inner = ring(k,end-.005*(1-k))
            m.join(front,inner,c)
            front = inner
        m.face(front,heart*.81)
        # A wedge-shaped drying check across a few of the growth rings.
        if rng.random()<.6:
            t = a+rand(.4,2.72)
            crack = [(x+r*d*cos(t+da),z+r*d*sin(t+da))
                     for d,da in ((.91,-.064),(.93,.049),(rand(.18,.49),.22))]
            plate(m,crack,y+end,.009,bark*.81)


def stacks(m):
    # Rest the firewood on sleepers. Vary the reach and stop short at the top.
    for y in (.82,1.65):
        m.box((-.9,y,.12),(3.42,.18,.2),BARK)
    for j in range(6):
        for i in range(10-j%2):
            if (j==5 and i>4) or (j==4 and i>=8):
                continue
            x = -.9+(i-4.5+.5*(j%2))*.328+rand(-.018,.018)
            timber(m,x,rand(.53,.77),.37+.274*j+rand(-.012,.012),
                   rand(.154,.177),rand(1.12,1.26),rng.random()<.51)
    # Short lengths below the tool rack.
    for y in (.92,1.67):
        m.box((1.73,y,.098),(1.68,.13,.16),WOOD)
    for j in range(3):
        for i in range(6-j):
            timber(m,1.105+(i+j*.5)*.25,rand(.79,.98),.29+.207*j,
                   rand(.119,.135),.87,True)


def badge(m):
    """Crossed axes in a brass-edged roundel on the king post."""
    with at(m,0,.26,2.52):
        for r,y,c in [(.422,.078,BARK),(.386,.103,BRASS),(.34,.115,TEAL)]:
            plate(m,disc(0,0,r,16),.025,y,c)
        for s in (-1,1):
            m.beam((s*.168,-.107,.195),(-s*.182,-.107,-.214),.047,EDGE)
            blade = [(s*x,z) for x,z in ((.098,.13),(.23,.012),(.296,.13),(.18,.18),(.138,.202))]
            plate(m,blade[::s],-.1,.044,CREAM)
        plate(m,disc(0,.207,.049,4),-.094,.026,BRASS)
        plate(m,disc(0,-.176,.034,4),-.094,.026,BRASS)
    for s in (-1,1):
        for i in range(3):
            x,h = s*(.612+.21*i),.104-.024*i
            plate(m,[(x-h*.64,2.302),(x,2.302-h),(x+h*.64,2.302),(x,2.302+h)],
                  .468,.025,CREAM if i==0 else EDGE)


def joinery(m):
    # Projecting ends of the tie beams, with iron pins. The back has a
    # pair of wind braces fastened to the same posts.
    for x in POSTS:
        for s in (-1,1):
            y = 1.35+s*1.047
            m.box((x,y,2.107),(.181,.063,.132),OAK)
            m.pole((x,y,2.107),(x,y+s*.047,2.107),.032,IRON,6)
    for x in POSTS[::2]:
        m.beam((x,2.154,.352),(.83,2.154,1.942),.104,OAK,.165)
        for u in (.05,.95):
            a = x+(.83-x)*u
            h = .352+1.59*u
            m.pole((a,2.21,h),(a,2.189,h),.038,IRON,6)


def frame(m):
    # Low stone footings, pegged uprights and knee braces.
    for x in POSTS:
        for y in (.68,2.02):
            m.box((x,y,.048),(.37,.29,.29),pick(STONE))
            m.box((x,y,1.13),(.206,.214,1.91),WOOD)
            for h in (.275,1.94):
                m.box((x,y,h),(.238,.24,.105),IRON)
                m.pole((x,y-.109,h),(x,y-.146,h),.029,BRASS,6)
            for s in (-1,1):
                if abs(x+s*.48)<2.66:
                    m.beam((x,y-.03,1.59),(x+s*.5,y-.03,2.09),.133,OAK,.163)
        m.box((x,1.35,2.105),(.21,2.06,.16),BARK)
    for j in range(9):
        z = .309+j*.209
        m.box((0,2.057,z),(5.12,.08,.199),pick(PINE))
        for s in (-1,1):
            m.box((s*2.606,1.35,z),(.079,1.23,.175),pick([WOOD,'a5552c','945230']))
    for s in (-1,1):
        m.beam((s*2.683,.69,.29),(s*2.683,2.01,1.94),.095,OAK,.164)
        for y,z in [(.74,.36),(1.96,1.88)]:
            m.pole((s*2.7,y,z),(s*2.76,y,z),.036,IRON,6)
    for s in (-1,1):
        y = 1.35+s*.85
        m.box((0,y,2.065),(5.68,.19,.218),WOOD)
        m.box((0,y,2.155),(5.74,.205,.057),EDGE)
        for x in POSTS:
            m.pole((x,y-.14,2.035),(x,y+.14,2.035),.047,IRON,7)
        for i in range(-11,12):
            x = i*.228
            h = 1.02-.386*abs(x)
            m.box((x,y,2.16+h/2),(.22,.091,h),pick(['9e532e','af6031','c17439']))
        m.box((0,y,2.66),(.18,.196,1.16),BARK)
        for side in (-1,1):
            m.beam((side*1.75,y,2.125),(side*.34,y,2.887),.16,WOOD,.12)
            m.beam((side*3.08,y+s*.267,1.966),(0,y+s*.267,3.187),.035,CREAM,.038)
    roof(m,(0,1.35,1.981),2.04,3.07,1.22,9,.34,True,rng,SHAKES,'193943')
    badge(m)
    joinery(m)


def rack(m):
    """A two-man crosscut saw on pegs and a coil on the end wall."""
    for z in (1.183,1.56):
        m.box((1.73,1.32,z),(1.68,.09,.34),'613523')
    for x in (1.05,2.41):
        m.box((x,1.39,1.46),(.091,.108,1.063),BARK)
        m.beam((x,1.4,1.78),(x,2.06,1.78),.106,BARK)
    for x in (1.22,2.24):
        m.pole((x,1.34,1.175),(x,1.11,1.175),.028,IRON,6)
        turned(m,x,1.16,[(1.12,.043,BARK),(1.17,.048,RUST),(1.21,.031,OAK),
                          (1.52,.031,OAK),(1.55,.044,RUST),(1.59,.039,RUST)],7)
    teeth = []
    for j in range(31):
        t = j/30
        teeth.append((1.24+.98*t,1.275-.084*sin(pi*t)-.057*(j%2)))
    plate(m,[*teeth,(2.22,1.428),(1.24,1.428)],1.19,.036,'94a2aa')
    plate(m,[(1.24,1.36),(2.22,1.36),(2.22,1.425),(1.24,1.425)],1.159,.012,'475569')
    with at(m,2.69,1.39,1.12,pi/2):
        m.pole((0,.045,.34),(0,-.24,.34),.046,BARK)
        for j in range(4):
            rope = [(.215*cos(a)+.018*j,-.08-.034*j,.38*sin(a)) for a in (i*tau/18 for i in range(19))]
            tube(m,rope,[.027]*19,[HEMP]*18,6,side=(0,1,0))
        tube(m,[(.12,-.175,.28),(.24,-.214,.19),(.24,-.232,-.265),(.29,-.19,-.424)],
             [.025]*4,[HEMP]*3,6)


def crook(m):
    """An iron arm to hold the lantern clear of the post."""
    with at(m,HOOK.x,HOOK.y,HOOK.z-.53):
        tube(m,[(0,.51,.322),(0,.27,.59),(0,.032,.59),(0,0,.545),(0,.012,.505)],
             [.027,.027,.027,.025,.02],[IRON]*4)


def lantern(m):
    """A caged lantern below its hook. Returns the panes that glow."""
    with at(m,HOOK.x,HOOK.y,HOOK.z-.53):
        m.pole((0,0,.34),(0,0,.545),.019,IRON,6)
        turned(m,0,0,[(-.25,.15,IRON),(-.218,.184,IRON),(-.182,.182,BRASS),(-.16,.139,IRON)],8)
        turned(m,0,0,[(.16,.161,IRON),(.182,.201,BRASS),(.216,.207,IRON),
                      (.31,.087,IRON),(.361,.075,BRASS)],8)
        for i in range(4):
            x,y = .151*cos(i*pi/2+pi/4),.151*sin(i*pi/2+pi/4)
            m.pole((x,y,-.19),(x,y,.19),.015,IRON,5)
        first = len(m.f)
        turned(m,0,0,[(-.18,.121,'ff9224'),(-.095,.15,'ff8a19'),(.071,.15,'ffca4b'),(.18,.12,'ff9124')],8)
        return range(first,len(m.f))


def sway(t):
    """The lantern swings harder in a gust and never quite settles."""
    gust = .032+.05*pulse(t,2.4,5)
    return (Matrix.Translation(HOOK) @ Matrix.Rotation(gust*wave(t,6),4,'Y')
            @ Matrix.Rotation(.45*gust*wave(t,5,1.2),4,'X') @ Matrix.Translation(-HOOK))


def wheel(m,x):
    """Turn the wooden felloe and iron tyre together around the axle."""
    n = 24
    rings = []
    profile = [(-.047,.43),(-.062,.51),(-.055,.525),(-.055,.552),
               (.055,.552),(.055,.525),(.062,.51),(.047,.43)]
    for u,r in profile:
        rings.append([m.point((x+u,r*cos(i*tau/n),.57+r*sin(i*tau/n))) for i in range(n)])
    for j,row in enumerate(rings):
        m.join(rings[j-1],row,[BARK,OAK,EDGE,IRON,'444153',IRON,EDGE,OAK][j],.085)
    for i in range(12):
        a = (2*i+1)*tau/n
        m.pole((x,0,.57),(x,.47*cos(a),.57+.47*sin(a)),.044,'bb6936',6,.026)
        if i%2==0:
            y,z = .47*cos(a),.57+.47*sin(a)
            m.pole((x-.07,y,z),(x+.07,y,z),.019,BRASS,6)
    for width,r,c in ((.132,.138,WOOD),(.148,.119,RUST),(.163,.094,IRON),(.18,.057,BRASS)):
        m.pole((x-width,0,.57),(x+width,0,.57),r,c,10)


def cart(m):
    """An iron-bound handcart, loaded from the back and lashed through the bed."""
    with at(m,*WAGON):
        m.pole((-.97,0,.57),(.97,0,.57),.072,IRON)
        for i in range(6):
            m.box((-.5+i*.2,0,.679),(.194,1.82,.09),pick([OAK,'d68b4b','c28244']))
        for s in (-1,1):
            wheel(m,s*.806)
            x = s*.453
            m.beam((x,.96,.571),(x,-1.99,.826),.104,WOOD,.124)
            m.beam((x,.93,.632),(x,-1.99,.887),.091,OAK,.018)
            m.beam((x,-.75,.663),(x,-.873,-.028),.112,WOOD)
            m.beam((x,-.369,.592),(x,-.833,.27),.084,OAK)
            m.box((x,-.864,.075),(.124,.129,.13),IRON)
            m.pole((x,-1.92,.82),(x,-2.36,.86),.057,BARK,9,.069)
            for j in range(6):
                y = -1.975-.066*j
                m.pole((x,y,.825+.006*j),(x,y-.052,.83+.006*j),.071,
                       BRASS if j in (0,5) else 'a3542d',9)
            # Red side boards, sun-bleached rails and iron straps at the corners.
            for i,c in enumerate(['862c23','b63525','c6462b']):
                m.box((s*.585,0,.794+i*.178),(.084,1.806,.156),c)
            m.box((s*.585,0,1.253),(.125,1.87,.064),EDGE)
            for y in (-.791,.791):
                m.box((s*.645,y,.964),(.084,.102,.743),BARK)
                m.box((s*.65,y,1.307),(.102,.129,.092),IRON)
                for z in (.79,.97,1.15):
                    m.pole((s*.668,y,z),(s*.702,y,z),.023,BRASS,6)
            for z in (.737,1.179):
                m.box((s*.629,0,z),(.01,1.795,.022),BRASS)
            with at(m,s*.626,0,1.116,s*pi/2):
                for i in range(-3,4):
                    plate(m,disc(.176*i,0,.047,4),0,.012,BRASS if i%2 else CREAM)
        for y,z in ((-.864,.615),(.85,.562)):
            m.box((0,y,z),(1.343,.13,.128),BARK)
        m.box((0,.858,.938),(1.11,.083,.431),WOOD)
        for j in range(3):
            for i in range(4-j):
                timber(m,(i-1.5+j*.5)*.263,rand(-.94,-.69),.848+j*.224,
                       rand(.121,.14),1.46,(i+j)%3!=1)
        for y in (-.39,.452):
            rope = [(-.557,y,.686),(-.521,y,1.035),(-.245,y,1.394),(-.112,y,1.43),
                    (.128,y,1.433),(.229,y,1.394),(.52,y,1.036),(.557,y,.686)]
            tube(m,rope,[.025]*8,[HEMP]*7,6,side=(0,1,0))


def during(t,a,b,ease=.17):
    return smooth(a,a+ease,t)-smooth(b,b+ease,t)


def perch(t):
    """Hop from the corner post to the rail to look for grubs, then back."""
    there,back = smooth(2.5,3,t),smooth(6.75,7.25,t)
    k = there-back
    p = POST.lerp(RAIL,k)+UP*(.15*(pulse(t,2.75,.5)+pulse(t,7,.5)))
    return Matrix.Translation(p) @ Matrix.Rotation(.47-1.93*k,4,'Z')


def crouch(t):
    pitch = STOOP*during(t,3.05,6.4,.33)+.035*wave(t,4)
    return perch(t) @ Matrix.Translation(HIP) @ Matrix.Rotation(pitch,4,'Y') @ Matrix.Translation(-HIP)


def peer(t):
    """Quick glances from the post. On the rail the beak comes down to the wood."""
    yaw = (.62*during(t,.5,1.25)-.7*during(t,1.45,2.3)+.5*during(t,4.55,4.8)
           +.45*during(t,7.6,8.3)-.75*during(t,8.5,9.4))
    pitch = .16*during(t,.8,1.25)-.14*during(t,8.8,9.4)
    # Bend the neck by the angle that brings the tip down to the rail.
    bill = BEAK-NECK
    height = HIP.z+(Matrix.Rotation(STOOP,3,'Y')@(NECK-HIP)).z
    strike = asin(height/bill.length)+atan2(bill.z,bill.x)-STOOP
    for a,b in TAPS:
        if a<=t<=b:
            pitch += strike*(.5-.5*cos(3*tau*(t-a)))
    return (crouch(t) @ Matrix.Translation(NECK) @ Matrix.Rotation(yaw,4,'Z')
            @ Matrix.Rotation(pitch,4,'Y') @ Matrix.Translation(-NECK))


def flap(s):
    shoulder = Vector((-.02,s*.055,.25))
    def motion(t):
        a = s*(1.15*(pulse(t,2.75,.58)+pulse(t,7,.58))+.22*pulse(t,9.65,.3))
        return crouch(t) @ Matrix.Translation(shoulder) @ Matrix.Rotation(a,4,'X') @ Matrix.Translation(-shoulder)
    return motion


def woodpecker(yard):
    """Spotted wings and a scarlet crown. Modelled around its feet, towards +X."""
    m = yard.m
    ink,white,red = '242332','fff3d7','d0281a'
    with yard.part(rigid(perch)):
        for s in (-1,1):
            m.pole((.01,s*.029,.129),(.018,s*.033,.009),.012,IRON,5)
            m.pole((-.024,s*.036,.01),(.054,s*.036,.005),.008,BARK,5)
    with yard.part(rigid(crouch)):
        tube(m,[(-.024,0,.138),(-.164,0,.076),(-.312,0,.024)],
             [.067,.039,.012],[ink,'353246'],7)
        orb(m,(-.075,0,.115),(.106,.083,.079),red)
        orb(m,(.004,0,.188),(.116,.107,.152),ink,10)
        orb(m,(.043,0,.179),(.106,.098,.125),white,10)
    for s in (-1,1):
        with yard.part(rigid(flap(s))):
            orb(m,(-.056,s*.071,.189),(.139,.057,.079),ink)
            orb(m,(-.011,s*.109,.216),(.063,.026,.037),white,7)
            for i in range(3):
                orb(m,(-.074-i*.036,s*(.124-.012*i),.175),(.014,.008,.01),white,5)
    with yard.part(rigid(peer)):
        orb(m,(.072,0,.338),(.113,.103,.111),ink,10)
        orb(m,(.064,0,.404),(.097,.089,.057),red,10)
        m.pole((.164,0,.333),BEAK,.039,'423841',6,.004)
        for s in (-1,1):
            orb(m,(.106,s*.068,.33),(.077,.039,.056),white)
            orb(m,(.122,s*.101,.349),(.023,.015,.023),'181422',7)
            orb(m,(.131,s*.114,.358),(.007,.006,.007),white,5)


def drift(i):
    """Rock down from the roof, rest on the ground, then shrink out of sight."""
    (x,y),(u,v) = LEAVES[i]
    start = Vector((x,y,3.4-.397*abs(x)))
    end = Vector((u,v,.062))
    heading = Matrix.Rotation(2.4*i,3,'Z')
    def motion(t):
        age = (t+i*PERIOD/len(LEAVES))%PERIOD
        s = min(age/5.4,1)
        size = max(.004,smooth(0,.6,age)-smooth(8.4,9.4,age))
        loose = sin(pi*s)**.7 if 0<s<1 else 0
        p = start.lerp(end,s)
        p += heading @ Vector((.21*loose*sin(tau*2.5*s),0,.06*loose*cos(tau*5*s)))
        turn = Matrix.Rotation(2.4*i+1.9*s,4,'Z') @ Matrix.Rotation(-.75*loose*cos(tau*2.5*s),4,'Y')
        return Matrix.Translation(p) @ turn @ Matrix.Scale(size,4)
    return motion


def bustle():
    """Everything that moves. Returns the parts and the glowing faces."""
    yard = Herd()
    yard.m.rng = Random(451)  # Leave the other builders' draws alone.
    with yard.part(rigid(sway)):
        glow = lantern(yard.m)
    woodpecker(yard)
    for i,(colors,*_) in enumerate(FLIGHTS):
        with yard.part(flutter(i,FLIGHTS)):
            wings(yard.m,colors)
    for i in range(len(LEAVES)):
        with yard.part(rigid(drift(i))):
            leaf(yard.m,(-.095,0,0),(.095,0,0),.125,['ffc62e','f2a01f','ffd95a'][i%3])
    return yard,glow


def release(scene,group,mats,site):
    yard,glow = bustle()
    rest = yard.m.v
    yard.m.v = yard.at(0)
    obj = yard.m.emit(group,'Woodlot | woodpecker, lantern & leaves',mats['land'],Vector(site)+UP*.003)
    yard.m.v = rest
    obj.data.materials.append(mats['light'])
    for i in glow:
        obj.data.polygons[i].material_index = 1
    obj.data['Lamps'] = source(HOOK-UP*.53,4.4)
    step = STEP/scene.render.fps
    cycle(obj,'Breeze',[yard.at(i*step%PERIOD) for i in range(1,round(PERIOD/step)+1)],STEP)


def track_lamps(group,basin,mats):
    """Low lanterns up the west lane from the last fence post, then beside the ruts."""
    m = LitMesh()
    m.rng = Random(814)
    for x,y in TRACK:
        m.lamp_post(x,y,basin.ground(x,y)[0],.69)
    x,y = CART_LAMP
    m.lamp_post(x,y,basin.ground(x,y)[0],.95,3.2)
    m.emit_lit(group,"Cart track | Woodcutter's Bend lamps",mats)


def chopping_block(m):
    """Buttressed roots, lifted bark and eccentric rings on a worn chopping block."""
    n = 18
    angles = [(i+rand(-.13,.13))*tau/n for i in range(n)]
    ridges = [rand(.94,1.06) for _ in angles]
    previous = None
    shades = [col(pick(PINE)) for _ in angles]
    for z,r,swell in [(-.063,.569,.21),(.179,.553,.112),(.435,.512,.02),(.724,.507,0)]:
        row = []
        for i,a in enumerate(angles):
            d = r*ridges[i]+(swell if i%3==0 else 0)
            row.append(m.point((d*cos(a),d*sin(a),z+rand(-.018,.018))))
        if previous:
            for i,c in enumerate(shades):
                p,q,u,v = previous[i-1],previous[i],row[i],row[i-1]
                m.face((p,q,u),c*(.66+.42*z))
                m.face((p,u,v),c*(.78+.4*z))
        else:
            m.face(row[::-1],BARK)
        previous = row
    for r,c in [(.46,WOOD),(.383,'f4c179'),(.354,'bc753c'),(.271,'eeb05b'),
                (.252,OAK),(.164,'e7a252'),(.144,OAK),(.068,'d88941')]:
        row = []
        for i,a in enumerate(angles):
            d = r*ridges[i]
            row.append(m.point((d*cos(a)-(.46-r)*.12,d*sin(a)-(.46-r)*.2,.725)))
        m.join(previous,row,c,.034)
        previous = row
    m.face(row,WOOD)
    for a in (-.553,-2.062,2.292,.761):
        cut = [(r*cos(a+t),r*sin(a+t),.72) for r,t in ((.474,-.052),(.472,.038),(.321,.035),(.187,-.11))]
        m.solid(cut,(0,0,.009),BARK)
    for a in (-1.45,-2.36,-.55,.02,.56):
        with at(m,0,0,0,a):
            m.solid([(.523,.021,.678),(.562,.042,.166),(.516,-.041,.171)],(-.083,0,0),OAK)


def axe(m):
    """A felling axe, bit down in the block. The cutting edge runs parallel
    to the haft and the head sits square across its end."""
    tilt = radians(20)
    haft,bit = Vector((cos(tilt),0,sin(tilt))),Vector((sin(tilt),0,-cos(tilt)))
    eye = Vector((-.22,0,1.02))
    def spot(s,d,v):  # Along the haft, towards the edge and across the cheeks
        return m.point(eye+haft*s+bit*d+Vector((0,v,0)))

    # Oval hickory, bellied under the hand and swelling into a curled foot.
    previous = None
    for s,d,h,w,c in [(-.115,0,.044,.027,EDGE),(.1,0,.046,.03,EDGE),(.29,-.008,.039,.028,'e9ad59'),
                      (.55,.01,.037,.027,'e69f45'),(.8,.016,.039,.028,'e9ad59'),(.98,-.002,.042,.03,'de9446'),
                      (1.0,-.002,.043,.031,RUST),(1.09,.014,.058,.035,RUST),(1.145,.033,.05,.031,RUST)]:
        row = [spot(s,d+h*cos(a),w*sin(a)) for a in (i*tau/10 for i in range(10))]
        if previous:
            m.join(previous,row,c,.035)
        else:
            m.face(row[::-1],EDGE)
        previous = row
    m.face(row,'8f2d20')
    # Wedge driven into the end grain.
    m.solid([eye-haft*.112+bit*d+Vector((0,v,0)) for d,v in ((-.034,-.007),(-.034,.007),(.034,.007),(.034,-.007))],
            -haft*.014,IRON)

    # Cross sections from the poll to the edge: distance, toe, heel, half
    # thickness and the outward curve of the middle.
    paint,steel,bright = RUST,'56637a','e6edf2'
    previous = None
    for d,toe,heel,w,bow,c in [(-.142,-.07,.07,.058,0,paint),(-.12,-.086,.086,.068,0,paint),
                               (-.03,-.079,.079,.072,0,paint),(.055,-.077,.08,.065,0,paint),
                               (.13,-.088,.098,.045,.004,steel),(.21,-.114,.135,.027,.012,steel),
                               (.27,-.144,.17,.016,.022,steel),(.33,-.172,.193,.0025,.036,bright)]:
        side = [(toe+(heel-toe)*j/4,d+bow*(1-(j/2-1)**2)) for j in range(5)]
        row = [spot(s,q,w) for s,q in side]+[spot(s,q,-w) for s,q in side[::-1]]
        if previous:
            m.join(previous,row,c,.03)
        for j in range(4):
            cap = (row[j],row[j+1],row[8-j],row[9-j])
            if not previous:
                m.face(cap[::-1],col(paint)*.8)
            elif d==.33:
                m.face(cap,bright)
        previous = row
    # The split the bit has opened in the end grain.
    x = eye.x+.33*sin(tilt)
    m.solid([(x-.26,0,.721),(x-.08,-.021,.721),(x+.13,-.018,.721),(x+.25,0,.721),(x+.13,.018,.721),(x-.08,.021,.721)],(0,0,.009),'5d3220')


def kindling(m):
    with at(m,*BLOCK,0,.24):
        chopping_block(m)
        m.rng = Random(88)
        axe(m)
        m.rng = rng
    rng.getrandbits(32*320)  # Keep the chips in place when the axe changes.
    for _ in range(102):
        a = rand(0,tau)
        d = .565+.88*rng.random()**2
        x,y = BLOCK[0]+d*cos(a),BLOCK[1]+.81*d*sin(a)
        if y<-2.13 or x<.26 or x>2.62:
            continue
        with at(m,x,y,0,a+rand(-1.3,1.3)):
            w,h = rand(.012,.051),rand(.032,.134)
            c = pick(['ffcb77','f8c277',OAK,'e8a959',CREAM,'ab5a30'])
            m.solid([(-h,-w,.011),(.64*h,-w*.74,.017),(h,w*.88,.033),(-h*.67,w,.019)],(0,0,rand(.017,.05)),c)
    # Yesterday's cuts, beside the block.
    for x,y,a in [(2.45,-.684,.09),(2.801,-.76,.22),(.068,-.33,-.2)]:
        with at(m,x,y,0,a):
            timber(m,0,-.403,.155,.158,.864,True)


def clearing(m):
    """Worn earth beneath both work stations, narrowing onto the wheel tracks."""
    n = 36
    previous = None
    for j in range(1,12):
        t = j/11
        row = []
        for i in range(n):
            a = (i+.4*(j%2)+rand(-.15,.15))*tau/n
            r = t*(1+rand(-.037,.037)+.046*cos(5*a))
            x,y = 3.53*r*cos(a),2.726*r*sin(a)
            z = .024+rand(-.004,.005)-.078*smooth(.87,1,t)
            row.append(m.point((x,y,z)))
        if previous:
            for i in range(n):
                p,q,u,v = row[i-1],row[i],previous[i],previous[i-1]
                for tri in ((p,q,u),(p,u,v)):
                    x,y,_ = sum((m.v[k] for k in tri),Vector())/3
                    d = hypot(x-BLOCK[0],y-BLOCK[1])
                    c = blend('9d704d','c89560',rand(.18,.76))
                    c = blend(c,'dfa967',smooth(1.56,.68,d))
                    c = blend(c,'9aad50',smooth(.61,.99,t+rand(-.07,.074)))
                    # Occlusion at the roots, under the frame and between the wheels.
                    shadow = max(smooth(1.02,.52,d),smooth(.34,.81,y)*smooth(3.02,2.45,abs(x)),
                                 smooth(.651,.19,hypot(x-.07,y+.33))*.62,
                                 smooth(.73,.352,hypot(x-2.62,y+.72))*.77,
                                 smooth(1.33,.48,hypot(x-WAGON[0],y-WAGON[1])))
                    m.face(tri,c*(1-.38*shadow))
        else:
            m.face(row,'ac8052')
        previous = row
    low = [m.point((*m.v[i].xy,-.118)) for i in row]
    m.join(low,row,'9aad50')
    m.face(low[::-1],'9aad50')


def mushrooms(m):
    for x,y,h in [(-2.91,.02,.33),(-2.66,-.085,.22),(-3.02,-.24,.158),
                  (2.161,-1.512,.238),(2.016,-1.645,.174),(1.825,-1.695,.113),
                  (2.98,.402,.321),(2.82,.24,.214)]:
        with at(m,x,y,0,rand(0,tau)):
            m.pole((0,0,-.041),(0,0,.75*h),.204*h,'ffdfa3',7,.117*h)
            turned(m,0,0,[(.66*h,.19*h,CREAM),(.57*h,.531*h,'f9cc8c'),
                          (.68*h,.54*h,'b62d1d'),(.928*h,.326*h,'da3421'),(h,.149*h,'f04823')],9)
            for i in range(5):
                a = i*tau/5
                m.pole((.273*h*cos(a),.273*h*sin(a),.822*h),
                       (.283*h*cos(a),.283*h*sin(a),.956*h),.067*h,CREAM,5)
            m.pole((0,0,.961*h),(0,0,1.018*h),.102*h,CREAM,6)
        for j in range(6):
            a = j*tau/6
            leaf(m,(x,y,-.042),(x+.92*h*cos(a),y+.92*h*sin(a),rand(.15,.55)*h),.28*h,
                 pick(['48783e','69922e','85a636']))


def yard(m):
    m.rng = rng
    clearing(m)
    with at(m,0,SETBACK):
        frame(m)
        stacks(m)
        rack(m)
    cart(m)
    kindling(m)
    mushrooms(m)
    m.rng = Random(89)
    crook(m)
    # The woodpecker and lantern have their own seed. Skip the draws they
    # once took from this one to keep the planting in place.
    rng.getrandbits(32*(672+256))


def verge(group,basin,grass):
    """Young firs at the forest edge and low drifts of flowers beside the ruts."""
    def plant(x,y,data,h):
        u,v = BEND[0]+x,BEND[1]+y
        z,_ = basin.ground(u,v)
        place(group,data,(u,v,z),h,rand(0,tau))

    for x,y,h,i in [(-4.1,1.46,3.76,4),(-3.64,.65,1.85,3),(-2.66,4.21,4.44,2),
                    (1.84,4.48,3.5,1),(3.98,2.51,3.72,5),(4.14,1.18,2.36,6)]:
        plant(x,y,bpy.data.meshes[f'Fir {i:02}'],h)
    for x,y,h in [(-3.41,1.28,.73),(-3.8,-.42,.54),(-4.1,-1.27,.42),
                  (3.53,1.13,.87),(4.03,.05,.55),(3.75,-.62,.38),(2.24,3.11,.56)]:
        plant(x,y,bpy.data.meshes[pick(['Juniper 02','Juniper 04'])],h)

    for x,y,h,i in [(-3.89,-.77,.457,4),(-3.366,-.86,.269,2),(-4.1,-1.26,.185,6),
                    (3.593,-.71,.324,4),(3.834,-1.178,.216,1),(4.16,-.758,.455,6),
                    (-2.24,2.924,.47,2),(-1.68,2.86,.334,1),(-1.28,2.91,.246,4)]:
        plant(x,y,bpy.data.meshes[f'Granite {i:02}'],h)
    white,pink = [bpy.data.meshes['Meadow | '+n] for n in ('daisies','foxglove')]
    for x,y,h in [(-3.31,.25,1.05),(-3.63,.06,.87),(-3.08,1.29,1.18),(3.23,.17,.91),
                  (3.51,.38,1.18),(3.61,-.18,.78),(3.94,-.68,.59)]:
        plant(x,y,pink,h)
    route = [p-Vector(BEND).xy for p in samples(CART,.32)]
    planted = []
    for _ in range(480):
        a = rand(0,tau)
        d = rand(2.62,5.7)
        x,y = 1.16*d*cos(a),.9*d*sin(a)
        if min(hypot(x-p.x,y-p.y) for p in route)<.98 or (-2.6<x<-.65 and -3.5<y<0):
            continue
        if (abs(x)<3.1 and -1.28<y<2.59) or hypot(x-BLOCK[0],y-BLOCK[1])<1.19:
            continue
        bank = sin(1.89*x-.63*y)+.55*cos(3.5*y)
        if any(hypot(x-u,y-v)<.24 for u,v in planted) or bank<-.6 and rng.random()<.73:
            continue
        planted.append((x,y))
        bloom = white if bank>0 else grass[4]
        h = rand(.24,.5)*(.71 if y<-2 else 1)
        plant(x,y,pick([bloom,grass[2],bloom,grass[0],grass[0],grass[0]]),h)
    for _ in range(135):
        x,y = rand(-3.3,3.3),rand(-2.81,2.7)
        if (x/3.09)**2+(y/2.19)**2>1 and abs(x)>.92 and min(hypot(x-p.x,y-p.y) for p in route)>.84:
            plant(x,y,grass[0],rand(.12,.31))
    for x,y in [(-2.89,-1.73),(-2.78,-1.38),(-2.647,-2.13),(-1.31,-2.78),
                (-.84,-2.49),(2.338,-1.829),(2.654,-1.67),(3.247,-.568)]:
        plant(x,y,white,rand(.28,.48))
