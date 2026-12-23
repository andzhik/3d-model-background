"""Carpentry for the crossing and the little plaster-and-larch chalet."""
from math import cos, sin, tau
from random import Random

from mathutils import Vector

from .geometry import Mesh, collection

WOOD, OAK, EDGE, BARK = '884728','be7840','eab562','52302b'
IRON, CREAM, TEAL = '323344','ffdfa2','206265'
TILES = ['b33623','c64a27','d95329','ba3d23','df5b2b','c04125']
STONE = ['928083','847377','ae9482','c3ae99','948784']
rng = Random(127)
pick, rand = rng.choice, rng.uniform


def roof(m, center, length, span, rise, rows, width, cross=False):
    """A gabled roof with staggered courses, bargeboards and ridge cap."""
    x,y,z = center
    def p(u,v,h):
        return (x+v,y+u,z+h) if cross else (x+u,y+v,z+h)
    half = length/2
    trim = min(.17,span*.093)
    for sign in (-1,1):
        a,b = p(-half,sign*span,0),p(half,sign*span,0)
        c,d = p(half,0,rise),p(-half,0,rise)
        ring = [a,b,c,d]
        if (sign>0) != cross:
            ring.reverse()
        m.solid(ring,(0,0,trim*.57),BARK)
        m.beam(a,b,trim,BARK,trim*1.21)
        for i in range(rows):
            start,end = i/rows,(i+1)/rows
            left = -half
            while left < half-.0001:
                right = min(half,left+width*(.5 if i%2 and left==-half else 1))
                lo = start-rand(.035,.12)/rows
                skirt = trim*(.82+rand(-.05,.05))
                def corner(u,t,h):
                    return p(u,sign*span*(1-t),rise*t+h)
                tile = [corner(left,lo,skirt),corner(right,lo,skirt),
                        corner(right,end,trim*.46),corner(left,end,trim*.46)]
                if (sign>0) != cross:
                    tile.reverse()
                m.solid(tile,(0,0,trim*.39),pick(TILES))
                left = right
        for u in (-half,half):
            m.beam(p(u,sign*span,-.03),p(u,0,rise-.03),trim,OAK,trim*1.46)
    m.beam(p(-half-trim,0,rise+trim),p(half+trim,0,rise+trim),trim*1.62,'9f3423',trim)
    for i in (-1,1):
        m.beam(p(i*half,0,rise-.08),p(i*half,0,rise+trim*1.75),trim*1.1,EDGE)


def window(m,lights,center,angle=0,scale=1,box=True):
    """Window assembly, facing local -Y."""
    x,y,z = center
    def at(u,v,h):
        return (x+scale*(u*cos(angle)-v*sin(angle)),
                y+scale*(u*sin(angle)+v*cos(angle)),z+scale*h)
    def board(a,b,c,w,d,h,color,mesh=m):
        mesh.box(at(a,b,c),(scale*w,scale*d,scale*h),color,angle)
    board(0,-.035,0,1.31,.12,1.49,BARK)
    board(0,-.106,0,1.09,.041,1.26,'ffb844',lights)
    for u in (-.57,0,.57):
        board(u,-.14,0,.068,.07,1.34,CREAM)
    for h in (-.65,.09,.65):
        board(0,-.14,h,1.19,.07,.068,CREAM)
    board(0,-.16,-.8,1.54,.38,.115,OAK)
    board(0,-.12,.785,1.48,.24,.102,WOOD)
    for s in (-1,1):
        for j in range(3):
            board(s*(.769+.146*j),-.08,0,.139,.093,1.36,pick([TEAL,'327273','39847b']))
        for h in (-.47,.47):
            board(s*.91,-.15,h,.5,.07,.082,'193f45')
    if box:
        board(0,-.33,-.74,1.41,.4,.285,TEAL)
        board(0,-.33,-.60,1.46,.43,.069,'5a9c8b')
        for j in range(10):
            u = -.58+j*.13
            m.lump(at(u,-.35,-.57),(.15*scale,)*3,pick(['608836','426c44']),5)
            m.lump(at(u,-.47,rand(-.57,-.39)),(.093*scale,)*3,
                   pick(['f44c38','ffbd31','fd674d','fff3bb']),5)


def chalet(parent,mats):
    group = collection('Chalet | plaster & larch',parent)
    origin = (17.5,10.55,1.32)
    def finish(m,name,material='land'):
        m.emit(group,name,mats[material],origin)
    m,lights = Mesh(),Mesh()
    m.box((0,0,.18),(8.18,5.84,.55),'6e5c60')
    m.box((0,0,1.88),(8,5.6,2.98),CREAM)
    m.solid([(-4,-2.8,3.34),(-4,2.8,3.34),(-4,0,5.47)],(8,0,0),'e6ac66')
    for s in (-1,1):
        for i in range(10):
            m.box((-3.65+.81*i,s*2.92,.19),(.79,.14,rand(.39,.54)),pick(STONE))
        for i in range(7):
            m.box((s*4.09,-2.45+.82*i,.19),(.14,.80,rand(.42,.56)),pick(STONE))
        for z in (.5,3.27):
            m.box((0,s*2.817,z),(8.35,.2,.21),WOOD)
            m.box((s*4.03,0,z),(.22,5.95,.21),WOOD)
        for x in (-3.93,-1.19,1.19,3.93):
            m.box((x,s*2.84,1.92),(.18,.18,2.99),WOOD)
        for y in (-2.7,0,2.7):
            m.box((s*4.042,y,1.89),(.18,.18,2.88),WOOD)
        for j in range(-4,5):
            y = j*.55
            h = 2.04-abs(y)*.756
            m.box((s*4.04,y,3.35+h/2),(.12,.52,h),pick(['98502b',OAK,'bb6a35']))
        for y in (-2.69,-1.52,0,1.52,2.69):
            m.box((s*4.29,y,5.33-abs(y)*.755),(.77,.18,.19),BARK)
        for i in range(11):
            x = i*.77-3.85
            m.beam((x,s*2.65,3.41),(x,s*3.39,2.85),.112,WOOD,.16)
    finish(m,'Fieldstone foundation & timber frame')

    m = Mesh()
    roof(m,(0,0,2.83),9.44,3.56,2.81,9,.59)
    # Masonry stack and a raised rain cap
    m.box((2.65,.84,5.49),(.8,.78,2.82),'9e7160')
    for i in range(7):
        for s in (-1,1):
            m.box((2.65+s*.201,.84,5.22+i*.246),(.388,.82,.228),pick(STONE))
    m.box((2.65,.84,6.93),(.99,1,.18),'733e32')
    m.box((2.65,.84,7.05),(.72,.69,.14),IRON)
    for a in (-.31,.31):
        for b in (-.31,.31):
            m.box((2.65+a,.84+b,7.19),(.082,.083,.36),IRON)
    m.box((2.65,.84,7.39),(1.06,.99,.112),'9f3823')
    finish(m,'Fired clay roof & chimney')

    m = Mesh()
    for s in (-1,1):
        for x in (-2.55,2.55):
            window(m,lights,(x,s*2.8,1.91),0 if s<0 else tau/2,1,s<0)
        for y in (-1.32,1.32):
            window(m,lights,(s*4,y,1.91),s*tau/4,.89,y<0)
        window(m,lights,(s*4.11,0,4.07),s*tau/4,.63,False)
    window(m,lights,(0,2.8,1.91),tau/2,.8,False)
    finish(m,'Shutters, flower boxes & attic windows')

    m = Mesh()
    m.box((0,-2.91,1.57),(1.52,.23,2.45),BARK)
    for i in range(7):
        m.box((.174*(i-3),-3.043,1.52),(.169,.12,2.21),pick([TEAL,'296267','316d69']))
    for h in (.67,1.57,2.33):
        m.box((0,-3.119,h),(1.26,.062,.093),'19474c')
    lights.box((0,-3.143,1.96),(.77,.045,.54),'ffbf52')
    for x in (-.388,0,.388):
        m.box((x,-3.18,1.96),(.049,.04,.57),WOOD)
    m.pole((.39,-3.1,1.33),(.39,-3.26,1.33),.08,'ffc467')
    m.box((0,-3.74,.20),(2.99,1.61,.44),WOOD)
    for j in range(7):
        m.box((0,-3.03-j*.238,.43),(3.06,.226,.095),pick([OAK,'c2834f']))
    for i in range(2):
        m.box((0,-5.07+i*.36,.073+i*.076),(2.36-i*.24,.43,.18+i*.14),pick(STONE))
    for s in (-1,1):
        for y in (-3.07,-4.37):
            m.box((s*1.31,y,1.57),(.167,.167,2.46),WOOD)
            m.beam((s*1.31,y,2.16),(s*.69,y,2.8),.117,OAK)
        m.box((s*1.31,-3.72,1.17),(.168,1.4,.123),OAK)
        m.box((s*1.31,-3.85,2.78),(.18,2.11,.16),BARK)
        for j in range(4):
            m.box((s*1.31,-3.29-.28*j,.825),(.072,.081,.69),WOOD)
        for z in (1.87,2.21):
            m.box((s*.96,-3.142,z),(.24,.232,.072),IRON)
        lights.box((s*.96,-3.142,2.04),(.19,.187,.31),'ffa437')
        m.beam((s*1.31,-4.68,2.69),(0,-4.68,3.49),.135,WOOD)
    m.box((0,-4.67,2.75),(2.81,.138,.136),WOOD)
    m.box((0,-4.67,3.12),(.113,.12,.74),OAK)
    roof(m,(0,-3.84,2.61),2.41,1.68,1,5,.4,True)
    finish(m,'Porch, brass lamps & front door')
    finish(lights,'Amber glass','light')
    m = Mesh()
    for layer in range(3):
        for j in range(6-layer):
            x = -3.38+layer*.17+j*.337
            z = .175+.285*layer
            y = rand(3.81,4.03)
            m.pole((x,3.02,z),(x,y,z),.17,BARK,9)
            m.pole((x,y,z),(x,y+.014,z),.137,EDGE,9)
    finish(m,'Winter woodpile')


def well(group,mat):
    m = Mesh()
    for row in range(4):
        radius = .95 if row==3 else .872
        for j in range(12):
            a = tau*(j+.5*(row%2))/12
            b = a+tau/12-.012
            foot = [(rad*cos(t),rad*sin(t),.243*row-.04)
                    for rad,t in [(.62,a),(radius,a),(radius,b),(.62,b)]]
            m.solid(foot,(0,0,.236),pick(STONE))
    m.pole((0,0,-.13),(0,0,.22),.68,'1a464a',16)
    for s in (-1,1):
        m.box((s*.98,0,1.22),(.184,.2,2.62),WOOD)
        m.box((s*.98,0,.21),(.31,.34,.46),'64504a')
        for t in (-1,1):
            m.beam((s*.98,0,1.97),(s*.98,.61*t,2.4),.102,OAK)
        m.box((s*.98,0,2.4),(.167,1.79,.16),BARK)
        m.pole((s*1.06,0,1.83),(s*1.16,0,1.83),.15,IRON)
    m.pole((-1.21,0,1.83),(1.23,0,1.83),.108,OAK)
    m.beam((1.19,0,1.83),(1.19,-.26,1.57),.08,IRON)
    m.pole((1.19,-.26,1.57),(1.49,-.26,1.57),.064,OAK)
    for i in range(-4,5):
        m.pole((i*.052,0,1.83),(i*.052+.048,0,1.83),.143,'d6a256',10)
    m.pole((0,-.113,.54),(0,-.113,1.83),.026,'e6bd83')
    # A hooped bucket on the stone rim.
    for i in range(9):
        a = tau*i/9
        m.box((.31+.17*cos(a),-.71+.17*sin(a),1.07),(.06,.127,.38),OAK,a)
    for h in (.974,1.19):
        m.pole((.31,-.71,h),(.31,-.71,h+.036),.216,IRON,9)
    m.pole((.31,-.71,1.21),(.31,-.71,1.256),.14,'462927',9)
    roof(m,(0,0,2.28),2.83,1.09,.73,4,.354)
    m.emit(group,'Well | stone courses, windlass & pail',mat,(22.5,3.15,1.32))


def crossing(group,mat):
    m = Mesh()
    def height(x):
        return 1.079+.63*(1-(x/6.34)**2)
    for j in range(39):
        x = (j-19)*.33
        m.beam((x-.158,0,height(x-.158)),(x+.158,0,height(x+.158)),
               rand(2.63,2.79),pick(['bb7142','cb8951','dc9355','af6939']),.144)
        if j%2==0:
            for y in (-.9,.9):
                m.pole((x,y,height(x)+.064),(x,y,height(x)+.089),.038,IRON,6)
    for side in (-1,1):
        y = 1.142*side
        for i in range(-3,4):
            x = i*2.05
            z = height(x)
            m.box((x,y,z+.324),(.193,.195,1.81),WOOD)
            m.box((x,y,z+1.13),(.228,.233,.121),IRON)
            m.box((x,y,z+1.235),(.263,.264,.1),EDGE)
            if i>-3:
                for rise,w,c in ((-.192,.245,BARK),(.53,.091,WOOD),(1.016,.145,OAK)):
                    t = y*.83 if rise<0 else y
                    m.beam((x-2.05,t,height(x-2.05)+rise),(x,t,z+rise),w,c)
            if abs(i)==2:
                m.pole((x,y,-1.04),(x,y,z-.1),.183,BARK)
                m.beam((x,y,.15),(x*.63,y,height(x*.63)-.29),.167,WOOD)
                m.beam((x,y,.15),(x*1.34,y,height(x*1.34)-.24),.167,WOOD)
                m.beam((x,-1.34,z-.36),(x,1.34,z-.36),.204,WOOD)
    m.emit(group,'Juniper crossing | cambered timber footbridge',mat)


def fences(group,mat,basin):
    m = Mesh()
    posts = set()
    def rail(a,b):
        a,b = Vector(a),Vector(b)
        steps = round((a-b).length/1.91)
        prev = None
        for i in range(steps+1):
            x,y = a.lerp(b,i/steps)
            z = basin.ground(x,y)[0]
            p = Vector((x,y,z))
            site = round(x,3),round(y,3)
            if site not in posts:
                posts.add(site)
                m.box((x,y,z+.52),(.152,.152,1.24),WOOD)
                m.box((x,y,z+1.14),(.185,.185,.067),OAK)
            if prev is not None:
                for h in (.434,.898):
                    rise = Vector((0,0,h))
                    m.beam(prev+rise,p+rise,.081,pick(['bb7a40','d4944c','c68a52']),.139)
            prev = p
    rail((10.5,2.48),(10.5,15.6))
    rail((10.5,15.6),(27.3,15.6))
    rail((27.3,15.6),(27.3,8.16))
    # Open inward over the level yard, clear of the rising meadow.
    hinge = Vector((27.19,8.09,basin.ground(27.3,8.16)[0]))
    latch = hinge+Vector((-3.17,-1.62,0))
    for p in (hinge,latch):
        m.box(p+Vector((0,0,.74)),(.14,.14,1.12),WOOD)
    for a,b in [(.31,.31),(.72,.72),(1.13,1.13),(.31,1.13)]:
        m.beam(hinge+Vector((0,0,a)),latch+Vector((0,0,b)),.09,
               pick(['bb7a40','d4944c','c68a52']),.134)
    for a,b in [((27.3,4.44),(27.3,-1.14)),
                ((27.3,-1.14),(11.1,-1.14)),
                ((-10,2.4),(-16,1.87)),((-16,1.87),(-22,-.9))]:
        rail(a,b)
    m.emit(group,'Split rail paddock & west fence',mat)
    m = Mesh()
    m.box((0,0,.92),(.169,.165,2.02),BARK)
    for s,z in ((1,1.62),(-1,1.21)):
        m.box((s*.21,-.128,z),(1.33,.129,.288),OAK)
        for k in (-1,1):
            m.beam((s*.57,-.212,z+k*.072),(s*.73,-.212,z),.029,CREAM)
    m.emit(group,'Trail marker',mat,(-7.95,-1.88,basin.ground(-7.95,-1.88)[0]))


def hamlet(scene,mats,basin):
    group = collection('02  |  Juniper crossing',scene.collection)
    chalet(group,mats)
    well(group,mats['land'])
    crossing(group,mats['land'])
    fences(group,mats['land'],basin)
    landing(group,mats['land'])


def landing(group,mat):
    """An island landing to pick out on the long leg over the lake."""
    m = Mesh()
    for i in range(29):
        m.box((.317*i,0,.91),(.308,rand(2.04,2.18),.135),pick(['ae714a','cc9764',OAK]))
    for s in (-1,1):
        m.box((4.5,s*.78,.755),(9.1,.16,.2),BARK)
        for j in range(4):
            x = .33+2.75*j
            m.pole((x,.89*s,-3.6),(x,.89*s,1.32),.137,WOOD)
            m.pole((x,.89*s,1.15),(x,.89*s,1.25),.144,'ddb463')
    m.emit(group,'East jetty | Mirror Island',mat,(25.45,97,0))
    m = Mesh()
    hull = [(-2.04,-.21),(-1.4,-.57),(.07,-.72),(1.31,-.49),(2.27,0),
            (1.31,.49),(.07,.72),(-1.4,.57),(-2.04,.21)]
    for k,(w,h,c) in enumerate([(.79,-.24,BARK),(1,.34,'ad3422'),(1.01,.414,CREAM),
                                (.905,.417,OAK),(.736,.045,'a7653d')]):
        row = [m.point((w*x,w*y,h+.18*(x/2.27)**2)) for x,y in hull]
        if not k:
            m.face(row[::-1],BARK)
        else:
            m.join(prev,row,c,.055,True)
        prev = row
    m.face(prev,WOOD)
    for x,d in [(-1.28,1.11),(-.16,1.32),(.87,1.07)]:
        m.box((x,0,.298),(.27,d,.082),EDGE)
    for s in (-1,1):
        m.pole((-1.02,.28*s,.425),(.97,.22*s,.425),.045,BARK)
        m.box((1.13,.22*s,.43),(.49,.16,.06),OAK)
    m.emit(group,'Rowboat & oars',mat,(31.7,95.04,0))
