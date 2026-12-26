"""Carpentry for the crossing and the little plaster-and-larch chalet."""
from math import cos, sin, tau
from random import Random

from mathutils import Vector

from .geometry import Mesh, collection
from .terrain import BELL, EAST, FOOT, WELL, WEST, samples

WOOD, OAK, EDGE, BARK = '884728','be7840','eab562','52302b'
IRON, CREAM, TEAL = '323344','ffdfa2','206265'
TILES = ['b33623','c64a27','d95329','ba3d23','df5b2b','c04125']
STONE = ['928083','847377','ae9482','c3ae99','948784']
rng = Random(127)
pick, rand = rng.choice, rng.uniform


# Light sources for the web's night view: position, power, linear RGB color and
# focus. A focus above zero gathers the light into a pool below, tighter as it rises.
AMBER = (1,.45,.12)
PATH = 1.6  # Lamps beside a path stay dimmer than those at the places it reaches.


def source(p,power,color=AMBER,focus=0):
    return (*p,power,*color,focus)


class LitMesh(Mesh):
    """Pair emissive panes in Cycles with local light sources for the web."""
    def __init__(self):
        super().__init__()
        self.glass_faces = []
        self.lamps = []
        self.lamp_rng = Random(812)

    def glass(self,center,size,power,yaw=0,offset=(0,0,0),color='ffa437'):
        start = len(self.f)
        self.box(center,size,color,yaw)
        self.glass_faces.extend(range(start,len(self.f)))
        self.lamps.extend(source(Vector(center)+Vector(offset),power))

    def lantern(self,x,y,z,power=2.4):
        """Small iron lantern with brass trim, seated on a flat post cap."""
        original,self.rng = self.rng,self.lamp_rng
        self.box((x,y,z+.022),(.202,.202,.046),IRON)
        self.box((x,y,z+.05),(.177,.177,.018),EDGE)
        self.glass((x,y,z+.156),(.15,.15,.2),power)
        for u in (-.074,.074):
            for v in (-.074,.074):
                self.box((x+u,y+v,z+.157),(.018,.018,.21),IRON)
        self.box((x,y,z+.264),(.214,.214,.026),IRON)
        self.pole((x,y,z+.273),(x,y,z+.36),.148,IRON,4,.032)
        self.pole((x,y,z+.357),(x,y,z+.388),.032,EDGE,6,.018)
        self.rng = original

    def lamp_post(self,x,y,z,h,power=PATH):
        """A lantern on a short timber post, h above the ground at z."""
        z += h
        self.box((x,y,z-h/2-.08),(.13,.13,h+.16),WOOD)
        self.box((x,y,z-.1),(.143,.143,.046),IRON)
        self.box((x,y,z-.021),(.18,.18,.042),OAK)
        self.lantern(x,y,z,power)

    def emit_lit(self,group,name,mats,at=(0,0,0)):
        obj = self.emit(group,name,mats['land'],at)
        obj.data.materials.append(mats['light'])
        for face in self.glass_faces:
            obj.data.polygons[face].material_index = 1
        obj.data['Lamps'] = self.lamps
        return obj


def roof(m, center, length, span, rise, rows, width, cross=False, random=rng, tiles=TILES, cap='9f3423'):
    """A gabled roof with staggered courses, bargeboards and ridge cap."""
    x,y,z = center
    pick,rand = random.choice,random.uniform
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
                m.solid(tile,(0,0,trim*.39),pick(tiles))
                left = right
        for u in (-half,half):
            m.beam(p(u,sign*span,-.03),p(u,0,rise-.03),trim,OAK,trim*1.46)
    m.beam(p(-half-trim,0,rise+trim),p(half+trim,0,rise+trim),trim*1.62,cap,trim)
    for i in (-1,1):
        m.beam(p(i*half,0,rise-.08),p(i*half,0,rise+trim*1.75),trim*1.1,EDGE)


def window(m,lights,center,angle=0,scale=1,box=True):
    """Window assembly, facing local -Y."""
    x,y,z = center
    def at(u,v,h):
        return (x+scale*(u*cos(angle)-v*sin(angle)),
                y+scale*(u*sin(angle)+v*cos(angle)),z+scale*h)
    def board(a,b,c,w,d,h,color):
        m.box(at(a,b,c),(scale*w,scale*d,scale*h),color,angle)
    board(0,-.035,0,1.31,.12,1.49,BARK)
    # Place the source outside the frame to catch the shutters and flower box.
    lights.glass(at(0,-.106,0),(scale*1.09,scale*.041,scale*1.26),4.4*scale,
                 angle,(.46*sin(angle),-.46*cos(angle),0),'ffb844')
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


def dormer(m,lights):
    """A small projecting gable over the western flower box."""
    # Keep the added tile courses independent of the other roofs and planting.
    m.rng = Random(28)
    x,y = -2.49,-2.38
    m.box((x,y+.94,4.12),(1.72,1.88,1.24),OAK)
    m.solid([(x-.86,y,4.73),(x,y,5.43),(x+.86,y,4.73)],(0,2.16,0),WOOD)
    m.box((x,y-.06,4.34),(1.43,.14,.92),TEAL)
    original = lights.rng
    lights.rng = Random(29)
    lights.glass((x,y-.14,4.34),(1.19,.045,.69),2.6,offset=(0,-.35,0),color='ffb844')
    lights.rng = original
    for u in (-.61,0,.61):
        m.box((x+u,y-.18,4.34),(.055,.06,.73),CREAM)
    for z in (4,4.34,4.68):
        m.box((x,y-.18,z),(1.26,.06,.047),CREAM)
    m.box((x,y-.15,3.86),(1.91,.4,.13),BARK)
    m.box((x,y-.08,4.81),(1.86,.2,.105),EDGE)
    for s in (-1,1):
        m.box((x+s*.79,y-.06,4.32),(.117,.17,.95),WOOD)
        m.beam((x+s*.57,y-.14,4.86),(x,y-.14,5.27),.083,EDGE)
    roof(m,(x,-1.37,4.64),2.77,1.11,.92,5,.4,True,m.rng)


def chalet(parent,mats):
    group = collection('Chalet | plaster & larch',parent)
    origin = (17.5,10.55,1.32)
    def finish(m,name):
        m.emit(group,name,mats['land'],origin)
    m,lights = Mesh(),LitMesh()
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
    dormer(m,lights)
    m.box((2.65,.84,6.76),(.92,.91,.09),'cc9168')
    for s in (-1,1):
        m.box((0,s*3.56,2.76),(9.56,.15,.085),OAK)
        for i in range(11):
            x = i*.77-3.85
            m.beam((x,s*3.12,2.91),(x,s*3.63,2.59),.132,WOOD,.16)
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
    lights.glass((0,-3.143,1.96),(.77,.045,.54),1.5,offset=(0,-.3,0),color='ffbf52')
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
        lights.glass((s*.96,-3.142,2.04),(.19,.187,.31),1.7)
        m.beam((s*1.31,-4.68,2.69),(0,-4.68,3.49),.135,WOOD)
    m.box((0,-4.67,2.75),(2.81,.138,.136),WOOD)
    m.box((0,-4.67,3.12),(.113,.12,.74),OAK)
    roof(m,(0,-3.84,2.61),2.41,1.68,1,5,.4,True)
    m.rng = Random(30)
    for s in (-1,1):
        m.beam((s*1.31,-4.37,2.13),(s*1.31,-4.92,2.75),.12,OAK)
        m.box((s*1.31,-4.37,.64),(.244,.245,.32),BARK)
        m.box((s*1.31,-4.37,.83),(.26,.26,.071),EDGE)
        m.beam((0,-4.75,2.77),(s*.56,-4.75,3.16),.067,EDGE)
        for u in (-.52,.52):
            x = s*2.55+u
            m.beam((x,-2.9,.6),(x,-3.26,1.04),.09,WOOD)
            m.box((x,-3.34,1.17),(.068,.04,.26),OAK)
    m.box((0,-4.8,3.01),(.204,.204,.204),TEAL,tau/8)
    m.pole((0,-4.88,3.01),(0,-4.97,3.01),.062,EDGE,6)
    finish(m,'Porch, brass lamps & front door')
    lights.emit_lit(group,'Amber glass',mats,origin)
    m = Mesh()
    for layer in range(3):
        for j in range(6-layer):
            x = -3.38+layer*.17+j*.337
            z = .175+.285*layer
            y = rand(3.81,4.03)
            m.pole((x,3.02,z),(x,y,z),.17,BARK,9)
            m.pole((x,y,z),(x,y+.014,z),.137,EDGE,9)
    finish(m,'Winter woodpile')


def well(group,mats):
    m = LitMesh()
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
    m.lantern(-.44,-.64,.925)
    m.emit_lit(group,'Well | stone courses, windlass & pail',mats,(22.5,3.15,1.32))


def crossing(group,mats):
    m = LitMesh()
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
                m.beam((x-.1*side,-1.37,z-.36),(x-.1*side,1.37,z-.36),.193,WOOD)

    m.rng = Random(31)
    for side in (-1,1):
        y = 1.142*side
        for i in range(-3,4):
            x = i*2.05
            z = height(x)
            if i==0:
                m.lantern(x,y,z+1.285,3.6)
                m.rng.getrandbits(32*8)  # Four faces of the former cap.
            else:
                m.pole((x,y,z+1.28),(x,y,z+1.42),.18,WOOD,4,.042)
            m.box((x,y,z+.26),(.215,.22,.162),IRON)
            m.pole((x,y,z+.26),(x,y+side*.13,z+.26),.047,EDGE,6)
            if i>-3:
                # Mirrored diagonal braces, housed between the two rails.
                a,b = x-2.05,x
                for u,v in ((a,b),(b,a)):
                    t = y+(.04 if u<v else -.04)
                    m.beam((u,t,height(u)+.5),(v,t,height(v)+1.04),.067,WOOD,.084)
                m.beam((a,y,height(a)-.22),(b,y,z-.22),.23,WOOD,.29)
            if i==0 and side>0:
                m.box((x,0,z-.33),(.195,2.83,.22),BARK)
            if abs(i)==2:
                for h in (.19,z-.54):
                    m.pole((x,y,h),(x,y,h+.11),.198,IRON)
            if abs(i)==3:
                m.beam((x,y,z+1.37),(x,y,z+1.79),.115,WOOD)
                m.glass((x,y,z+1.67),(.24,.24,.28),4.6)
                m.box((x,y,z+1.51),(.29,.29,.067),IRON)
                for dx in (-.114,.114):
                    for dy in (-.114,.114):
                        m.box((x+dx,y+dy,z+1.67),(.028,.028,.305),IRON)
                m.pole((x,y,z+1.81),(x,y,z+1.98),.263,IRON,4,.051)
    m.emit_lit(group,'Juniper crossing | cambered timber footbridge',mats)


def fences(group,mats,basin):
    m = LitMesh()
    posts = set()
    lanes = [p for line in (WEST,EAST,WELL,FOOT) for p in samples(line,.5)]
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
                if i%4==0 or i==steps and steps%4>=2:
                    beside = min((p.xy-q).length for q in lanes)<3.5
                    m.lantern(x,y,z+1.173,1.2 if beside else 2.4)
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
    m.emit_lit(group,'Split rail paddock & west fence',mats)
    m = Mesh()
    m.box((0,0,.92),(.169,.165,2.02),BARK)
    for s,z in ((1,1.62),(-1,1.21)):
        m.box((s*.21,-.128,z),(1.33,.129,.288),OAK)
        for k in (-1,1):
            m.beam((s*.57,-.212,z+k*.072),(s*.73,-.212,z),.029,CREAM)
    m.emit(group,'Trail marker',mats['land'],(-7.95,-1.88,basin.ground(-7.95,-1.88)[0]))


def trail_lamps(group,mats,basin):
    m = LitMesh()
    m.rng = Random(813)
    def post(x,y,h,*power):
        m.lamp_post(x,y,basin.ground(x,y)[0],h,*power)

    # Alternate sides on the walk out of the meadow, leaving the fork clear.
    for i in range(9,len(FOOT)-1):
        side = 1 if i%2 else -1
        d = (Vector(FOOT[i+1])-Vector(FOOT[i-1])).normalized()
        x,y = Vector(FOOT[i])+Vector((-d.y,d.x))*side*1.14
        post(x,y,.69)
    # Leave both the approach to the cattle and the path past the sign open.
    for x,y,h in [(-1.05,-1.74,.69),(-2.08,3.14,1.03),(3.24,-.55,1.03)]:
        post(BELL[0]+x,BELL[1]+y,h,3.2)
    m.emit_lit(group,'Footpath | Bell Meadow & Lakeview lamps',mats)


def hamlet(scene,mats,basin):
    group = collection('02  |  Juniper crossing',scene.collection)
    chalet(group,mats)
    well(group,mats)
    crossing(group,mats)
    fences(group,mats,basin)
    trail_lamps(group,mats,basin)
    landing(group,mats)


def hawser(m,a,b,sag):
    """Short, slack lengths of hemp between the mooring posts."""
    prev = Vector(a)
    for i in range(1,9):
        t = i/8
        p = Vector(a).lerp(Vector(b),t)
        p.z -= 4*sag*t*(1-t)
        m.pole(prev,p,.037,'e4b06d',5)
        prev = p


def landing(group,mats):
    """An island landing to pick out on the long leg over the lake."""
    m = LitMesh()
    for i in range(29):
        m.box((.317*i,0,.91),(.308,rand(2.04,2.18),.135),pick(['ae714a','cc9764',OAK]))
    posts = []
    for s in (-1,1):
        m.box((4.5,s*.78,.755),(9.1,.16,.2),BARK)
        for j in range(4):
            x = .33+2.75*j
            y = .89*s
            top = 1.68 if s>0 else 1.32
            posts.append((j,x,y,top))
            m.pole((x,y,-3.6),(x,y,top),.137,WOOD)
            m.pole((x,y,top-.17),(x,y,top-.07),.15,'ddb463')
    m.rng = Random(32)
    for j,x,y,top in posts:
        m.pole((x,y,top-.01),(x,y,top+.019),.104,OAK)
        # One at each end, on opposite sides.
        if (j==0 and y<0) or (j==3 and y>0):
            m.lantern(x,y,top+.019,1.75)
        m.pole((x,y,.36),(x,y,.49),.155,IRON)
        if x>1:
            m.beam((x,y,.02),(x-.72,y,.78),.119,WOOD)
            if y>0:
                hawser(m,(x-2.75,y,1.57),(x,y,1.57),.32)
        if y>0:
            m.box((x,0,.61),(.19,2.22,.19),WOOD)
    # Bent iron handrails wrap over the last plank into the water.
    for s in (-1,1):
        y = s*.394
        for a,b in [((8.61,.95),(8.61,1.31)),((8.61,1.31),(8.74,1.44)),
                    ((8.74,1.44),(9.05,1.44)),((9.05,1.44),(9.2,1.29)),((9.2,1.29),(9.2,-.72))]:
            m.pole((a[0],y,a[1]),(b[0],y,b[1]),.043,IRON,6)
        m.pole((8.61,y,.967),(8.61,y,1.012),.103,IRON)
    for i in range(5):
        m.box((9.2,0,.79-i*.32),(.18,.85,.071),OAK)
    hawser(m,(8.58,-.98,1.21),(8.49,-1.96,.58),.15)
    hawser(m,(3.08,-.98,1.21),(4.23,-1.8,.56),.14)
    m.emit_lit(group,'East jetty | Mirror Island',mats,(25.45,97,0))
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
    for x,d in [(-1.28,1.02),(-.16,1.19),(.87,.95)]:
        m.box((x,0,.298),(.27,d,.082),EDGE)
    for s in (-1,1):
        m.pole((-1.02,.28*s,.425),(.97,.22*s,.425),.045,BARK)
        m.box((1.13,.22*s,.43),(.49,.16,.06),OAK)
    m.emit(group,'Rowboat & oars',mats['land'],(31.7,95.04,0))
