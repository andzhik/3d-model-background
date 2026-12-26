"""Small discoveries along the lanes and in two off-trail clearings."""
from math import cos, hypot, sin, tau
from random import Random

import bpy
from mathutils.kdtree import KDTree

from . import apiary, campfire, geometry, meadow
from .geometry import Mesh, col, collection, place
from .homestead import BARK, CREAM, EDGE, IRON, OAK, TEAL, WOOD
from .terrain import BELL, BENCH, BEND, CART, EMBER, FOOT, HONEY, SITES, samples

rng = Random(238)
pick, rand = rng.choice, rng.uniform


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
    glow = campfire.camp(m)
    cup(m,2.12,-1.17,.565)
    return glow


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


def flowers(group,basin,mat):
    # The camp, the hives and the cattle have their own seeds. Skip the draws
    # they once took from this one to keep the flowers along the trails in place.
    rng.getrandbits(32*2074)
    grass = [bpy.data.meshes[f'Meadow {i:02}'] for i in range(1,6)]
    def plant(x,y,model,h):
        z,n = basin.ground(x,y)
        if n>.76:
            place(group,model,(x,y,z-.031*h),h,rand(0,tau))

    apiary.garden(group,basin,mat,grass)
    rng.getrandbits(32*2483)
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
    # Last, to thin the trail planting around the cattle.
    meadow.garden(group,basin,mat,grass)


def landmarks(scene,basin,mats):
    clear(basin)
    # Likewise the draws of the first cow, before the woodpile takes its turn.
    rng.getrandbits(32*610)
    geometry.rng.getrandbits(32*3420)
    for i,(name,site,details,build) in enumerate([
        ('Bell Meadow',BELL,'Highland cattle & trough',meadow.meadow),
        ("Woodcutter's Bend",BEND,'split logs, block & cart',woodlot),
        ('Lakeview Bench',BENCH,'split pine bench',bench),
        ('Ember Cove',EMBER,'kettle & fire ring',camp),
        ('Honey Hill',HONEY,'painted hives',apiary.apiary),
    ],15):
        group = collection(f'{i}  |  {name}',scene.collection)
        m = Mesh()
        glow = build(m)
        obj = m.emit(group,f'{name} | {details}',mats['land'],site)
        if site==BELL:
            meadow.release(scene,group,mats,site)
        if site==EMBER:
            obj.data.materials.append(mats['flame'])
            for j in glow:
                obj.data.polygons[j].material_index = 1
            campfire.ignite(scene,group,mats,site)
        if site==HONEY:
            obj.data.materials.append(mats['lamplight'])
            for j in glow:
                obj.data.polygons[j].material_index = 1
            apiary.release(scene,group,mats,site)
        if site==BENCH:
            for x,y,h in [(-6.32,37.2,4.25),(1.72,41.51,5.56)]:
                place(group,bpy.data.meshes['Fir 03'],(x,y,basin.ground(x,y)[0]),h,rand(0,tau))
    flowers(bpy.data.collections['06  |  Alpine flowers & sedges'],basin,mats['land'])
