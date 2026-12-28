"""Small discoveries along the lanes and in two off-trail clearings."""
from math import hypot, tau
from random import Random

import bpy
from mathutils.kdtree import KDTree

from . import apiary, campfire, geometry, lakeview, meadow, woodlot
from .geometry import Mesh, collection, place
from .homestead import BARK, CREAM, TEAL
from .library import TREES
from .terrain import BELL, BENCH, BEND, CART, EMBER, FOOT, FORK, HONEY, SITES, samples

rng = Random(238)
pick, rand = rng.choice, rng.uniform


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
    route = [p for line in (CART,FOOT,FORK) for p in samples(line,.35)]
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
            tree = obj.data.name.startswith(TREES)
            size = obj.scale.z if tree else max(obj.scale)
            if tree:
                # A tall crown also raises the web clearance grid to either
                # side. Keep smaller trees on the verge where there is room.
                height = min(size,(d-.76)*1.16+basin.ground(*route[i])[0]-z,(gap-.65)*1.15)
                if height>3.15:
                    obj.scale *= height/size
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
    fork = list(samples(FORK,.3))
    def plant(x,y,model,h):
        z,n = basin.ground(x,y)
        if n>.76:
            yaw = rand(0,tau)
            if all(hypot(x-p.x,y-p.y)>.56+.3*h for p in fork):
                place(group,model,(x,y,z-.031*h),h,yaw)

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
    lakeview.garden(bpy.data.collections['17  |  Lakeview Bench'],basin,grass)


def landmarks(scene,basin,mats):
    clear(basin)
    # The cow, the woodlot and the bench now have their own seeds. Preserve the
    # draws that set the two firs and the plants along the trails.
    rng.getrandbits(32*(610+1435+88))
    geometry.rng.getrandbits(32*(3420+2740+520))
    for i,(name,site,details,build) in enumerate([
        ('Bell Meadow',BELL,'Highland cattle & trough',meadow.meadow),
        ("Woodcutter's Bend",BEND,'split logs, block & cart',woodlot.yard),
        ('Lakeview Bench',BENCH,'carved pine bench & tea table',lambda m: lakeview.nook(m,basin)),
        ('Ember Cove',EMBER,'kettle & fire ring',camp),
        ('Honey Hill',HONEY,'painted hives',apiary.apiary),
    ],15):
        group = collection(f'{i}  |  {name}',scene.collection)
        m = Mesh()
        glow = build(m)
        material = {BELL:'coat', EMBER:'fire rim'}.get(site,'land')
        obj = m.emit(group,f'{name} | {details}',mats[material],site)
        if site==BELL:
            meadow.release(scene,group,mats,site)
        if site==BEND:
            woodlot.release(scene,group,mats,site)
            woodlot.track_lamps(group,basin,mats)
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
            lakeview.pier(group,basin,mats)
            lakeview.release(scene,group,mats,site)
            for x,y,h in [(-6.32,37.2,4.25),(1.72,41.51,5.56)]:
                place(group,bpy.data.meshes['Fir 03'],(x,y,basin.ground(x,y)[0]),h,rand(0,tau))
    flowers(bpy.data.collections['06  |  Alpine flowers & sedges'],basin,mats['land'])
