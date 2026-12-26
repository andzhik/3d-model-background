"""Small discoveries along the lanes and in two off-trail clearings."""
from math import cos, hypot, sin, tau
from random import Random

import bpy
from mathutils.kdtree import KDTree

from . import apiary, campfire, geometry, meadow, woodlot
from .geometry import Mesh, col, collection, place
from .homestead import BARK, CREAM, EDGE, IRON, OAK, TEAL
from .terrain import BELL, BENCH, BEND, CART, EMBER, FOOT, HONEY, SITES, samples

rng = Random(238)
pick, rand = rng.choice, rng.uniform


def stump(m,x,y,r,h):
    m.pole((x,y,-.089),(x,y,h),r*1.14,BARK,10,r)
    for scale,z,c in [(.89,0,EDGE),(.58,.006,OAK),(.51,.012,'e3a359'),(.21,.018,OAK)]:
        m.pole((x,y,h+z-.01),(x,y,h+z+.007),r*scale,c,10)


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
    # Thin the trail planting around the cattle before edging the woodlot.
    meadow.garden(group,basin,mat,grass)
    woodlot.verge(bpy.data.collections["16  |  Woodcutter's Bend"],basin,grass)


def landmarks(scene,basin,mats):
    clear(basin)
    # The cow and the woodlot now have their own seeds. Preserve the draws
    # that set the bench grain, the two firs and the plants along the trails.
    rng.getrandbits(32*(610+1435))
    geometry.rng.getrandbits(32*(3420+2740))
    for i,(name,site,details,build) in enumerate([
        ('Bell Meadow',BELL,'Highland cattle & trough',meadow.meadow),
        ("Woodcutter's Bend",BEND,'split logs, block & cart',woodlot.yard),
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
        if site==BEND:
            woodlot.release(scene,group,mats,site)
        if glow:
            material = {EMBER:'flame', HONEY:'lamplight'}[site]
            obj.data.materials.append(mats[material])
            for j in glow:
                obj.data.polygons[j].material_index = 1
        if site==EMBER:
            campfire.ignite(scene,group,mats,site)
        if site==HONEY:
            apiary.release(scene,group,mats,site)
        if site==BENCH:
            for x,y,h in [(-6.32,37.2,4.25),(1.72,41.51,5.56)]:
                place(group,bpy.data.meshes['Fir 03'],(x,y,basin.ground(x,y)[0]),h,rand(0,tau))
    flowers(bpy.data.collections['06  |  Alpine flowers & sedges'],basin,mats['land'])
