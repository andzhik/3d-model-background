"""Small discoveries along the lanes and in two off-trail clearings."""
from math import cos, hypot, sin, tau
from random import Random

import bpy
from mathutils.kdtree import KDTree

from .geometry import Mesh, col, collection, place
from .homestead import BARK, CREAM, EDGE, IRON, OAK, STONE, TEAL, WOOD
from .terrain import BELL, BENCH, BEND, CART, EMBER, FOOT, HONEY, SITES, samples

rng = Random(238)
pick, rand = rng.choice, rng.uniform
BRASS = 'ffb823'


def cow(m):
    """Highland cow, with the muzzle turned out of profile to graze."""
    coat = ['a9441e','c35821','dc7027','b84b1d']
    forelock = ['e77b2c','ed9136','d86522']
    hoof = '41292a'
    # Cross-sections from the withers to the rump. Longer locks fall
    # past the belly, with a shorter second layer over the shoulders.
    prev = None
    for x,w,h,r in [(-1.04,.27,1.13,.39),(-.78,.5,1.19,.59),(-.4,.57,1.14,.62),
                    (.17,.6,1.1,.61),(.72,.56,1.14,.6),(1,.48,1.16,.56),(1.19,.26,1.2,.37)]:
        row = [m.point((x,w*cos(i*tau/10),h+r*sin(i*tau/10))) for i in range(10)]
        if prev is None:
            m.face(row[::-1],coat[0])
        else:
            m.join(prev,row,'c45622',.098,True)
        prev = row
    m.face(row,coat[0])
    for side in (-1,1):
        for j in range(17):
            x = -.9+.124*j
            w = .57-.13*x*x
            z = rand(.43,.71)
            m.pole((x,w*side,1.13),(x+rand(-.04,.18),(w-.054)*side,z),
                   rand(.115,.165),pick(coat),5,.036)
            m.pole((x,w*side*.76,rand(1.29,1.51)),(x+rand(.045,.22),(w+.106)*side,rand(.68,1.02)),
                   .144,pick(coat),5,.022)
        for fore in (-1,1):
            x = fore*.74+side*(.16 if fore<0 else -.08)
            y = side*.32
            knee = (x-.065*fore,y,.43)
            m.pole((x,y,.95),knee,.205,pick(coat),7,.127)
            m.pole(knee,(x,y,.14),.117,'f4cc89',7,.094)
            for i in (-1,1):
                m.pole((x-.04,y+i*.057,-.025),(x,y+i*.057,.16),.09,hoof,6,.072)
    # Swishing tail with a dark brush.
    m.pole((1.04,0,1.51),(1.38,-.12,.89),.09,'b54a1c',7,.05)
    m.pole((1.38,-.12,.89),(1.53,-.34,.66),.055,WOOD,6,.048)
    m.pole((1.5,-.31,.7),(1.64,-.47,.36),.113,'793422',6,.028)

    m.pole((-.7,0,1.3),(-1.37,-.19,.81),.484,'ab4120',9,.34)
    m.pole((-.95,-.075,1.125),(-1.12,-.12,1.005),.493,'206562',10,.47)
    # Brass cowbell on the near side of the leather collar.
    m.beam((-1.05,-.56,1.11),(-1.02,-.565,.827),.09,'602b1c')
    m.pole((-1.04,-.606,1.03),(-1.04,-.63,1.03),.042,BRASS)
    m.pole((-1.02,-.585,.56),(-1.02,-.585,.825),.178,BRASS,8,.097)
    m.pole((-1.02,-.585,.532),(-1.02,-.585,.595),.21,'ffdc63',8,.163)
    m.pole((-1.02,-.585,.615),(-1.02,-.585,.648),.17,'a85416',8,.162)
    m.lump((-1.02,-.585,.522),(.068,.068,.085),BARK,6)

    # Local X spans the face, Y points back towards the neck.
    def face(x,y,z):
        return (-1.51+.6*x+.8*y,-.33-.8*x+.6*y,z)
    m.lump(face(0,0,.746),(.454,.434,.438),'c35821',9,.06)
    m.pole(face(0,-.085,.706),face(0,-.36,.272),.334,'df742e',8,.252)
    m.lump(face(0,-.408,.214),(.305,.288,.174),'f5be91',9,.045)
    for s in (-1,1):
        m.lump(face(s*.122,-.647,.219),(.052,.048,.039),'4a2723',6)
        m.lump(face(s*.293,-.254,.683),(.066,.068,.081),'261924',7,.02)
        m.lump(face(s*.297,-.307,.708),(.021,)*3,CREAM,5)
        m.pole(face(s*.255,0,.86),face(s*.676,.057,.799),.155,'9e3c18',6,.078)
        m.pole(face(s*.36,-.096,.872),face(s*.611,-.04,.816),.082,'ef9867',5,.043)
        horn = [(.248,0,1.015,.119),(.56,.03,1.098,.095),(.778,-.03,1.238,.062),
                (.88,-.139,1.49,.009)]
        for a,b in zip(horn,horn[1:]):
            m.pole(face(s*a[0],*a[1:3]),face(s*b[0],*b[1:3]),a[3],
                   '734133' if b==horn[-1] else 'ffebbe',7,b[3])
    for i in range(-4,5):
        x = i*.076
        m.pole(face(x,-.115,1.129-.12*abs(x)),face(x*.9-.043,-.437,.58+.69*abs(x)),
               .135,pick(forelock),5,.009)
    # A mouthful of grass.
    for i in range(6):
        m.pole(face(.04,-.51,.106),face(rand(-.33,.33),-.77,rand(.02,.16)),.018,'94b238',4,.003)


def meadow(m):
    cow(m)
    # Water below the inner lip, iron straps and a notched inlet.
    for s in (-1,1):
        m.box((-.6+s*.87,2.47,.168),(.24,.97,.42),BARK)
        m.box((-.6,2.47+s*.394,.53),(2.89,.098,.56),OAK)
        m.box((-.6+s*1.34,2.47,.53),(.126,.77,.56),WOOD)
        for i in (-1,1):
            m.box((-.6+s*1.15,2.47+i*.444,.52),(.101,.028,.57),IRON)
    m.box((-.6,2.47,.287),(2.83,.77,.14),WOOD)
    m.box((-.6,2.47,.617),(2.6,.71,.065),'4caeb5')
    m.pole((.47,3.077,-.05),(.47,3.077,1.374),.107,BARK)
    m.pole((.47,3.139,1.231),(.47,2.496,1.151),.067,EDGE)


def stump(m,x,y,r,h):
    m.pole((x,y,-.089),(x,y,h),r*1.14,BARK,10,r)
    for scale,z,c in [(.89,0,EDGE),(.58,.006,OAK),(.51,.012,'e3a359'),(.21,.018,OAK)]:
        m.pole((x,y,h+z-.01),(x,y,h+z+.007),r*scale,c,10)


def split_log(m,x,y,z,length,r):
    # A flat split face, bark on the arc and pale cut ends facing the trail.
    section = [(x+r*cos(i*tau/12),y,z+.85*r*sin(i*tau/12)) for i in range(7)]
    start = len(m.f)
    m.solid(section[::-1],(0,length,0),pick([BARK,'6a3929','824227']))
    m.colors[-1] = m.colors[start] = col(pick([EDGE,'f4c583','d9924b']))
    m.colors[start+1] = col(EDGE)


def woodlot(m):
    # Stacked billets fill the gap between the stakes.
    for s in (-1,1):
        for y in (.84,1.75):
            m.pole((s*2.48,y,-.17),(s*2.53,y,2.02),.114,WOOD,7,.092)
            m.pole((s*2.53,y,1.84),(s*2.53,y,1.94),.11,IRON)
    for j in range(9):
        for i in range(12):
            if j==8 and i in (0,2,9,10,11):
                continue
            x = (i-5.5)*.394+rand(-.014,.014)
            split_log(m,x,rand(.53,.78),-.012+j*.179,rand(1.21,1.42),.211)
    x,y = 1.56,-.76
    stump(m,x,y,.46,.64)
    m.beam((x-.09,y,.67),(x+.625,y+.04,1.73),.079,EDGE,.1)
    m.box((x-.077,y,.809),(.45,.126,.215),IRON)
    m.box((x-.225,y,.69),(.24,.077,.087),'bdcde2')
    for i in range(39):
        a,d = rand(0,tau),rand(.56,1.39)
        m.box((x+d*cos(a),y+d*sin(a),rand(.008,.023)),(rand(.072,.24),rand(.033,.089),.049),
              pick([CREAM,EDGE,'ffcf84']),a+rand(-.78,.78))

    # Cart with a plank bed, iron tyres, wooden spokes and resting legs.
    x,y = -1.51,-.91
    m.pole((x-.997,y,.517),(x+.997,y,.517),.067,IRON)
    for s in (-1,1):
        u = x+s*.797
        m.pole((u-.147,y,.517),(u+.147,y,.517),.127,WOOD)
        m.pole((u-.168,y,.517),(u+.168,y,.517),.063,IRON)
        for j in range(12):
            a,b = j*tau/12,(j+1)*tau/12
            def rim(t):
                return (u,y+.47*cos(t),.517+.47*sin(t))
            m.beam(rim(a),rim(b),.106,IRON,.103)
            m.pole((u,y,.517),rim(a),.034,OAK,5)
        m.beam((x+s*.48,y+.926,.614),(x+s*.48,y-2.17,.794),.095,WOOD)
        m.box((x+s*.48,y-.73,.343),(.094,.114,.73),BARK)
        for i in (-1,1):
            m.box((x+s*.637,y+i*.73,.955),(.099,.103,.812),BARK)
        for i in range(3):
            m.box((x+s*.575,y,.805+i*.19),(.101,1.72,.163),OAK)
    for i in range(6):
        m.box((x-.5+i*.2,y,.69),(.193,1.699,.11),EDGE)
    for j in range(2):
        for i in range(3-j):
            split_log(m,x-.32+i*.321+j*.16,y+rand(-.65,-.53),.742+j*.14,1.32,.168)


def bench(m):
    for s in (-1,1):
        stump(m,s*1.11,0,.284,.291)
        m.pole((s*1.19,-.26,.14),(s*1.19,-.445,1.11),.077,BARK,7)
    # A half trunk, flat face up, some bark left on the live edge.
    rings = []
    for x in (-1.862,-1.314,-.19,1.18,1.77):
        row = [m.point((x+rand(-.041,.041),-.36*cos(a*tau/14),
                        .532-.278*sin(a*tau/14))) for a in range(8)]
        if rings:
            top = len(m.f)
            m.join(rings[-1],row,BARK,.132,True)
            m.colors[top:top+2] = [col(EDGE)]*2
        else:
            m.face(row[::-1],EDGE)
        rings.append(row)
    m.face(row,EDGE)
    for i in range(4):
        m.beam((-1.44,.105*i-.153,.535),(rand(-.84,1.52),.105*i-.18,.535),.015,OAK,.006)
    m.beam((-1.73,-.348,.934),(1.71,-.348,.871),.139,OAK,.293)
    m.beam((-1.735,-.344,1.074),(1.73,-.344,1.013),.151,EDGE,.036)
    for s in (-1,1):
        m.pole((s*1.185,-.46,.9),(s*1.185,-.258,.9),.038,IRON)
    # An enamel cup like the one at the tarn.
    cup(m,1.44,.01,.538)


def cup(m,x,y,z):
    m.pole((x,y,z),(x,y,z+.176),.083,TEAL,9,.102)
    m.pole((x,y,z+.17),(x,y,z+.192),.11,CREAM,9)
    m.pole((x,y,z+.19),(x,y,z+.196),.09,BARK,9)
    for h in (.052,.143):
        m.pole((x+.07,y,z+h),(x+.159,y,z+h),.015,TEAL,5)
    m.pole((x+.152,y,z+.045),(x+.152,y,z+.15),.016,TEAL,5)


def camp(m):
    # West is open to the water. The seat looks past the fire to the falls.
    m.pole((1.61,-1.665,.218),(1.61,1.665,.218),.291,BARK,10)
    for s in (-1,1):
        m.pole((1.61,s*1.657,.218),(1.61,s*1.679,.218),.229,EDGE,9)
        m.pole((1.61,s*1.67,.218),(1.61,s*1.685,.218),.14,OAK,9)
    cup(m,1.61,-1.19,.49)
    m.pole((0,0,-.06),(0,0,.046),1.14,'473337',13)
    for i in range(13):
        a = i*tau/13
        m.lump((1.04*cos(a),1.04*sin(a),.116),(.297,.267,rand(.218,.339)),pick(STONE),6,.18,True)
    for a in (.2,1.48,2.46):
        x,y = .653*cos(a),.653*sin(a)
        m.pole((-x,-y,.174),(x,y,.151),.142,'33212a',7)
    for i in range(3):
        a = 1.13+i*tau/3
        m.pole((1.42*cos(a),1.42*sin(a),-.09),(-.09*cos(a),-.09*sin(a),1.876),
               .062,WOOD,7,.048)
    m.pole((0,0,1.58),(0,0,1.76),.124,'ccb178',8)
    m.pole((0,0,1.22),(0,0,1.643),.026,IRON,6)
    soot = '252332'
    m.pole((0,0,.416),(0,0,.55),.205,soot,10,.341)
    m.pole((0,0,.55),(0,0,.837),.341,'393747',10,.248)
    m.pole((0,0,.824),(0,0,.894),.271,soot,10,.144)
    m.pole((0,0,.889),(0,0,.958),.056,BRASS)
    m.pole((.207,0,.57),(.445,0,.675),.124,soot,8,.073)
    m.pole((.445,0,.667),(.496,0,.82),.078,IRON,8,.051)
    for s in (-1,1):
        m.pole((0,s*.271,.748),(0,s*.301,1.112),.025,IRON)
        m.pole((0,s*.301,1.112),(0,0,1.253),.026,IRON)
    first = len(m.f)
    for i in range(50):
        a,d = rand(0,tau),rand(.11,.731)
        m.lump((d*cos(a),d*sin(a),rand(.111,.246)),(.124,.104,.106),
               pick(['ff370c','ff7312','ffb922','cc230b']),5)
    return first


def apiary(m):
    for x,y,paint,trim in [(-2.7,.53,TEAL,'f09439'),(-.91,1.37,'e1802d',TEAL),
                           (1.08,1.22,'5687ac','ffce4e'),(2.74,.038,'bc4633',TEAL)]:
        for s in (-1,1):
            for t in (-1,1):
                m.box((x+s*.389,y+t*.384,.15),(.123,.12,.441),BARK)
        m.box((x,y-.135,.358),(1.134,1.391,.105),WOOD)
        m.box((x,y-.063,.424),(1,.871,.102),IRON)
        for i in range(3):
            z = .63+.339*i
            m.box((x,y,z),(1.034,1.031,.328),paint if i!=1 else CREAM)
            m.box((x,y-.53,z),(.327,.055,.058),WOOD)
            for s in (-1,1):
                m.box((x+s*.482,y-.533,z),(.052,.047,.328),trim)
        m.box((x,y-.645,.374),(.844,.436,.069),trim)
        m.solid([(x-.56,y-.523,1.462),(x,y-.523,1.825),(x+.56,y-.523,1.462)],
                (0,1.046,0),CREAM)
        for s in (-1,1):
            m.beam((x+s*.689,y,1.414),(x,y,1.858),1.365,trim,.107)
            m.beam((x+s*.689,y-.674,1.402),(x,y-.674,1.846),.076,BARK,.113)
        m.pole((x,y-.524,1.595),(x,y-.572,1.595),.09,trim,6)
        m.pole((x,y-.566,1.595),(x,y-.579,1.595),.054,IRON,6)
    # A few bees with a dark band and pale wings over the landing boards.
    for _ in range(12):
        x,y,z = rand(-3,3),rand(-1.75,-.61),rand(.48,1.26)
        m.pole((x-.07,y,z),(x+.07,y,z),.047,BRASS,6)
        m.pole((x-.036,y,z),(x+.007,y,z),.053,IRON,6)
        for s in (-1,1):
            m.pole((x,y,z),(x-.041,y+.09*s,z+.069),.033,'fff3cb',5,.019)


def clear(basin):
    """Thin the finished woodland locally, preserving the original scatter elsewhere."""
    route = [p for line in (CART,FOOT) for p in samples(line,.35)]
    line = KDTree(len(route))
    for i,p in enumerate(route):
        line.insert((*p,0),i)
    line.balance()
    removed = []
    for group in ('03  |  Woodlands','04  |  Junipers','05  |  Granite & shingle',
                  '06  |  Alpine flowers & sedges'):
        for obj in list(bpy.data.collections[group].objects):
            x,y,z = obj.location
            if not (-65<x<86 and -30<y<55 or -12<x<17 and -138<y<-110):
                continue
            _,i,d = line.find((x,y,0))
            gap = min(hypot(x-u,y-v)-r for (u,v,h),r in SITES)
            size = max(obj.scale)
            if obj.data.name.startswith(('Fir ','Maple ','Aspen ')):
                # A tall crown also raises the web clearance grid to either
                # side. Keep smaller trees on the verge where there is room.
                height = min(size,(d-.76)*1.16+basin.ground(*route[i])[0]-z,(gap-.65)*1.15)
                if height>3.15:
                    obj.scale = (height,)*3
                    continue
            elif gap>size and d>size+.74:
                continue
            removed.append(obj)
    bpy.data.batch_remove(removed)


def flowers(group,basin):
    grass = [bpy.data.meshes[f'Meadow {i:02}'] for i in range(1,6)]
    def plant(x,y,model,h):
        z,n = basin.ground(x,y)
        if n>.76:
            place(group,model,(x,y,z-.031*h),h,rand(0,tau))

    for _ in range(138):
        a,d = rand(0,tau),rand(1.68,5.8)
        x,y = d*cos(a),d*sin(a)
        if x< -2.39 or 1<y<3.35 and -2.25<x<1 or hypot(x+1.8,y+.6)<.72:
            continue
        plant(BELL[0]+x,BELL[1]+y,pick(grass),rand(.23,.57))
    for _ in range(52):
        plant(BELL[0]+rand(-1.5,.23),BELL[1]+rand(.7,2.09),pick(grass[:2]),rand(.08,.17))

    # Follow the slope with a winding, discontinuous band of buttercups.
    for p in samples([(50,13),(53,16),(58,16.6),(62,15),(66,16),(68,19),(73,20)],.32):
        for _ in range(3):
            plant(p.x+rand(-.76,.76),p.y+rand(-.77,.77),grass[2],rand(.28,.63))
    for _ in range(68):
        a = rand(0,tau)
        plant(HONEY[0]+4.3*cos(a),HONEY[1]+3.37*sin(a),pick(grass[:3]),rand(.32,.61))
    for line in (CART,FOOT):
        pts = list(samples(line,1.35))
        for a,b in zip(pts,pts[1:]):
            d = (b-a).normalized()
            if a.x>0 and a.y<6 or a.y>35:
                continue
            for _ in range(3):
                p = a.lerp(b,rng.random())
                scale = pick([-1,1])*rand(1.05,1.76)
                plant(p.x-d.y*scale,p.y+d.x*scale,pick(grass),rand(.14,.36))


def landmarks(scene,basin,mats):
    clear(basin)
    for i,(name,site,details,build) in enumerate([
        ('Bell Meadow',BELL,'Highland cow & trough',meadow),
        ("Woodcutter's Bend",BEND,'split logs, block & cart',woodlot),
        ('Lakeview Bench',BENCH,'split pine bench',bench),
        ('Ember Cove',EMBER,'kettle & fire ring',camp),
        ('Honey Hill',HONEY,'painted hives',apiary),
    ],15):
        group = collection(f'{i}  |  {name}',scene.collection)
        m = Mesh()
        embers = build(m)
        obj = m.emit(group,f'{name} | {details}',mats['land'],site)
        if embers is not None:
            obj.data.materials.append(mats['light'])
            for j in range(embers,len(m.f)):
                obj.data.polygons[j].material_index = 1
        if site==BENCH:
            for x,y,h in [(-6.32,37.2,4.25),(1.72,41.51,5.56)]:
                place(group,bpy.data.meshes['Fir 03'],(x,y,basin.ground(x,y)[0]),h,rand(0,tau))
    flowers(bpy.data.collections['06  |  Alpine flowers & sedges'],basin)
