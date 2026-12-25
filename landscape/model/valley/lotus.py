"""Lotus Point. Local XY from the seat, Z from the surface of Mirror Lake."""
from math import cos, hypot, sin, tau
from random import Random

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

from .geometry import Mesh, UP, blend, col, place
from .terrain import POINT

ORIGIN = Vector((*POINT.xy,0))

# Meadow openings, from the point down to the southern beach. World XY.
# The middle of the route between the steps and the jetty stays open.
POCKETS = [
    (8.3,107.5),(11.7,107.9),(14,109.6),(13.2,106.9),(8.35,105.8),
    (19.3,108.5),(15.8,105.6),(12.6,103.9),(8.5,102.9),(21.7,105.8),
    (6.7,100.2),(13.8,101.5),(18.1,102.4),(23.4,102.7),(25.3,99.1),
    (10.3,98.4),(15.8,98.5),(7.5,96.3),(20.9,99.4),(24.8,95.1),
    (12.1,95.4),(18.9,94.1),(8.5,92.2),(15.6,91.9),(22.2,92.5),
    (10.8,88.3),(7.9,89.4),(17.9,88.8),(21.8,87.5),(15.5,85.4),
]


def granite_top(m,rim):
    """Cut mineral seams into the level seat so they share its exact surface."""
    rand = Random(617).uniform
    points = [m.v[i].xy for i in rim]
    outlines = [list(range(len(rim)))]
    # Short, tapering quartz lenses follow the same bedding as the feldspar.
    for x,y,width,length in [(-1.24,-.99,.029,.78),(-.58,-.8,.012,.37),
                             (.28,-1.39,.026,.81),(.88,-1.17,.013,.3),
                             (.64,.28,.022,.51),(-1.28,.14,.015,.58)]:
        start = len(points)
        for t,w in [(0,0),(.36,-.7),(.68,-1),(1,0),(.69,.35),(.35,.6)]:
            points.append(Vector((x+t*length,y+t*length*.3+(w+.6*sin(6*t))*width)))
        outlines.append(list(range(start,len(points))))
    # Scatter the remaining corners with a minimum spacing. No spokes at
    # the feet, and no raised geometry to catch the tail as it slides.
    for _ in range(380):
        p = Vector((rand(-1.42,1.42),rand(-1.61,1.03)))
        if hypot(p.x,(p.y+.29)*1.06)<1.36 and all((p-q).length>.19 for q in points):
            points.append(p)
    verts,_,faces,origins,_,regions = delaunay_2d_cdt(points,[],outlines,1,.00001)
    indices = [rim[ids[0]] if ids and ids[0]<len(rim) else m.point((*p,0))
               for p,ids in zip(verts,origins)]
    for face,regions_here in zip(faces,regions):
        x,y = sum((verts[i] for i in face),Vector((0,0)))/3
        band = y-.3*x+.09*sin(3*x+y)
        warmth = .5+.23*sin(5*band)+.17*cos(12*band-x)
        c = blend('807989','b49a89',warmth)
        if len(regions_here)>1:
            c = blend(c,'edcfaf',.4)
        m.face(tuple(indices[i] for i in face),c*rand(.956,1.044))


def radial(angle):
    return Vector((cos(angle),sin(angle),0))


def stone(m,p,w,d,h,color):
    """Water-worn granite with a flat contact patch on both sides."""
    rand = m.rng.uniform
    phase = rand(0,tau)
    outline = [(i*tau/10+phase,rand(.9,1.1)) for i in range(10)]
    last = None
    for z,r,shade in [(0,.53,.6),(.18,.88,.72),(.48,1,.87),(.8,.91,1),(1,.61,1.08)]:
        ring = []
        for a,k in outline:
            t = z if z in (0,1) else z+rand(-.07,.07)
            ring.append(m.point(p+Vector((w*(r*k*cos(a)+.09*z),d*r*k*sin(a),h*t))))
        if last:
            m.join(last,ring,col(color)*shade,.06,True)
        else:
            m.face(ring[::-1],col(color)*.55)
        last = ring
    m.face(ring,col(color)*1.08)


def cairn(m):
    z = .13
    for x,y,w,d,h,c in [
        (-2.45,.12,.52,.42,.38,'686574'),(-2.51,.11,.4,.32,.24,'999193'),
        (-2.44,.1,.31,.28,.26,'52576b'),(-2.49,.11,.245,.19,.14,'c89c81'),
        (-2.45,.13,.175,.16,.19,'727589'),(-2.48,.12,.1,.09,.105,'dfc6a2')]:
        stone(m,Vector((x,y,z)),w,d,h,c)
        z += h-.003


def bloom(m,bud):
    """Overlapping whorls of boat-shaped petals around a golden receptacle."""
    rand = m.rng.uniform
    layers = [(7,.36,1.32,'dd3868'),(5,.23,1.48,'ff8ba1')] if bud else [
        (9,1,.36,'ed557c'),(8,.81,.64,'ff8da1'),(6,.5,.87,'ffbfbc')]
    for count,reach,height,tone in layers:
        phase = rand(0,tau)
        for i in range(count):
            u = radial(phase+i*tau/count)
            v = UP.cross(u)
            length,rise = reach*rand(.93,1.07),height*rand(.85,1.1)
            width = .19 if bud else .31
            # A low keel, flared shoulders and a pointed, upturned tip.
            def petal(x,y,z):
                return m.point(u*(x*length)+v*(y*width)+UP*(z*rise))
            rim = [petal(.05,0,0),petal(.48,-1,.31),petal(.81,-.71,.68),
                   petal(.42 if bud else 1,0,1),petal(.81,.71,.68),petal(.48,1,.31)]
            inner,outer = petal(.61,0,.24),petal(.66,0,.16)
            for j in range(6):
                a,b = rim[j-1],rim[j]
                top = blend('fff1c9',tone,[.24,.24,.58,1,1,.58][j])
                m.face((a,b,inner),top)
                m.face((b,a,outer),blend('b72860',tone,[.35,.35,.86,1,1,.86][j]))
    m.pole((0,0,-.09),(0,0,.08),.075,'759747',7,.23)
    if not bud:
        m.pole((0,0,.03),(0,0,.42),.11,'ffb120',10,.215)
        for j in range(12):
            p = radial(j*tau/12)*.24
            m.pole(p*.48+UP*.18,p+UP*rand(.38,.5),.037,'ffdb46',4)


def pad(m,tone):
    """Peltate lotus leaf, with folds radiating out to the scalloped edge."""
    rand = m.rng.uniform
    top,base = m.point((0,0,0)),m.point((0,0,-.05))
    rim = []
    for j in range(18):
        a = j*tau/18
        lift = .16+.075*cos(3*a)+.08*sin(a)+(.05 if j%2 else 0)
        rim.append(m.point(radial(a)*rand(.89,1.05)+UP*lift))
    for j in range(len(rim)):
        m.face((rim[j-1],rim[j],top),col(tone)*rand(.85,1.15))
        m.face((rim[j],rim[j-1],base),col(tone)*.66)


def shallows(group,mat,ground,rng):
    def model(name,build,arg):
        m = Mesh()
        m.rng = rng
        build(m,arg)
        return m.data('Lotus | '+name,mat)

    flower = model('blossom',bloom,False)
    bud = model('bud',bloom,True)
    leaves = [model(f'leaf {i}',pad,c) for i,c in enumerate(('398874','70a64c','529c68'),1)]
    stems = Mesh()
    stems.rng = Random(719)
    rand = rng.uniform

    def sprout(data,x,y,z,r):
        p = Vector((x,y,z))
        # Stalks bow in the shallows and turn upright at the surface.
        offset = radial(stems.rng.random()*tau)*min(.52,-ground(x,y)*.39)
        foot = p+offset
        foot.z = ground(foot.x,foot.y)-.06
        elbow = foot.lerp(p,.64)-offset*.31
        width = min(.018,r*.075)
        stems.pole(foot,elbow,width,'386958',5)
        stems.pole(elbow-UP*.004,p+UP*.006,width,'628c43',5,width*.8)
        obj = place(group,data,ORIGIN+p,r,rand(0,tau))
        if data==flower:
            obj.rotation_euler = (rand(.24,.56),rand(-.26,.26),rand(-.6,.6))

    # Two small colonies frame the reflection. A few outliers follow the
    # sheltered western shore towards the south beach.
    pads = []
    for x,y,z,r in [(-2.49,4.08,.39,.35),(-2.05,4.71,.5,.13),
                    (2.56,4.24,.43,.32),(3.6,5.68,.39,.23),(3.39,4.03,.58,.13),
                    (-4.16,-4.5,.33,.3),(-4.73,-5.1,.39,.12),
                    (-5.63,-10,.31,.27),(-5.46,-10.9,.25,.21),
                    (-3.5,-21.8,.29,.26),(-3.45,-22.5,.37,.11)]:
        sprout(bud if r<.2 else flower,x,y,z,r)
        for j in range(6):
            a,d = rand(0,tau),rand(.33,1.48)
            u,v,size = x+d*cos(a),y+d*sin(a),rand(.21,.48)
            # Leave a gap around the hands in the portrait.
            if abs(u)-size<.123*(7.8+v) or not -2.4<ground(u,v)<-.15:
                continue
            if any(hypot(u-i,v-k)<.92*(size+s) for i,k,s in pads):
                continue
            pads.append((u,v,size))
            sprout(rng.choice(leaves),u,v,rand(.067,.13),size)
    stems.emit(group,'Lotus | stems',mat,ORIGIN)


def fern(m):
    """Arched fronds with paired leaflets tapering towards the tip."""
    rand = m.rng.uniform
    for i in range(7):
        u = radial(i*2.4)
        v = UP.cross(u)
        length = rand(.61,1)
        lift = rand(.23,.7)
        def spine(t):
            return length*(u*t+UP*(t*(lift+1.35*(1-t))-.06))
        for j in range(4):
            m.pole(spine(j/4),spine((j+1)/4),.016,'99af43',3,.01)
        for j in range(7):
            t = .18+j*.11
            p = spine(t)
            size = length*(1-t)**.5
            for side in (-1,1):
                tip = p+size*(u*.22+side*v*.19+UP*(.19-.26*t))
                mid = p.lerp(tip,.41)
                wide = size*.068*u
                ring = [m.point(q) for q in (p,mid+wide,tip,mid-wide)][::side]
                top,base = m.point(mid+UP*.032),m.point(mid-UP*.009)
                c = blend('287457','a2c94d',t*.88+rand(-.12,.13))
                for k in range(4):
                    m.face((ring[k-1],ring[k],top),c)
                    m.face((ring[k],ring[k-1],base),c*.72)


def garden(basin,mat):
    group = bpy.data.collections['10  |  Lotus Point']
    shelf = bpy.data.objects['Lotus Point | rose granite'].data
    surface = BVHTree.FromPolygons([p.co for p in shelf.vertices],[p.vertices[:] for p in shelf.polygons])

    def ground(x,y):
        z = basin.ground(x+POINT.x,y+POINT.y)[0]
        p = surface.ray_cast((x,y,2),-UP)[0]
        return max(z,p.z+POINT.z) if p else z

    rng = Random(411)
    rand,pick = rng.uniform,rng.choice
    shallows(group,mat,ground,Random(411))
    m = Mesh()
    m.rng = rng
    cairn(m)
    m.emit(group,'Lotus Point | cairn',mat,ORIGIN)

    m = Mesh()
    m.rng = rng
    fern(m)
    fronds = m.data('Lotus Point | fern',mat)
    white,gold,violet,lilac = [bpy.data.meshes['Meadow | '+name]
                               for name in ('daisies','buttercups','lavender 1','lavender 2')]
    m = Mesh()
    m.rng = rng

    def plant(data,x,y,size):
        place(group,data,ORIGIN+Vector((x,y,ground(x,y)-.025*size)),size,rand(0,tau))

    # Low, uneven pockets leave exposed granite between the flowers.
    for x,y,r in [(-1.84,.74,.32),(-2.13,-.69,.46),(-1.54,-1.49,.33),
                  (1.83,1.07,.36),(2.21,-.28,.49),(1.81,-1.67,.35),
                  (-1.78,-2.44,.36),(1.19,-2.86,.34)]:
        for j in range(6):
            u,v = x+rand(-r,r),y+rand(-r,r)
            w = r*rand(.32,.72)
            m.lump((u,v,ground(u,v)-.035),(w,.8*w,.5*w),
                   pick(('507842','829a38','67893e','386952')),6,.14)
        plant(fronds,x,y,r*.91)
    for data,x,y,h in [(lilac,-2.34,-.78,.59),(white,-1.96,-.46,.34),
                       (gold,-1.52,-1.33,.26),(gold,-1.72,.73,.24),
                       (white,1.74,.59,.3),(violet,2.3,.34,.67),
                       (lilac,2.11,-.26,.44),(gold,1.94,-.62,.34),
                       (white,1.65,-1.63,.27),(white,-1.23,-2.39,.25)]:
        plant(data,x,y,h)

    # Let sedges and flowers gather around the scattered island stones.
    # Larger gaps away from the point keep the meadow and landing open.
    sedge = bpy.data.meshes['Meadow 02']
    for x,y in POCKETS:
        near = hypot(x-POINT.x,y-POINT.y)<6
        flower = pick((white,gold,white,lilac,violet))
        for j in range(7 if near else 4):
            a = j*2.4+rand(-.35,.35)
            d = rand(.42,1.12 if near else 1.49)
            u,v = x+d*cos(a),y+d*sin(a)
            z,slope = basin.ground(u,v)
            if z<.085 or slope<.8 or (u>23 and abs(v-97)<1.45):
                continue
            if (v>103 and abs(u-10)<.84) or hypot(u-POINT.x,v-POINT.y)<2.7:
                continue
            species = flower if j==0 or (near and j==3) else pick((sedge,sedge,fronds))
            size = rand(.27,.55) if near else rand(.37,.69)
            place(group,species,(u,v,z-.025),size,rand(0,tau))

    # A little juniper beneath the trees and along the windward shore.
    for x,y in [(17.8,108.2),(22.4,105.4),(7.3,100.6),(18.2,101.6),
                (9.2,94.8),(15.9,94.5),(20.6,91.8),(11.1,88.6),(17.7,85.7)]:
        for j in range(3):
            u,v = x+rand(-.65,.65),y+rand(-.53,.53)
            z,_ = basin.ground(u,v)
            data = bpy.data.meshes[pick(('Juniper 01','Juniper 02','Juniper 04'))]
            place(group,data,(u,v,z-.05),rand(.32,.74),rand(0,tau))

    # Small, sun-bleached chips at the foot of the ferns.
    for side in (-1,1):
        for x,y in [(1.66,.46),(1.89,-.57),(1.47,-1.78),(.94,-2.74)]:
            for j in range(4):
                u,v = side*(x+rand(-.15,.22)),y+rand(-.2,.22)
                r = rand(.022,.09)
                m.lump((u,v,ground(u,v)),(r,r*.73,r*.48),
                       pick(('cea697','797583','e1c1aa','a7928e')),5,.15,True)

    for x,y in [(-.08,-2.78),(.08,-3.39),(.07,-4.01),(-.13,-4.64),(-.18,-5.27),
                (.03,-5.9),(.34,-6.48),(.77,-7.03)]:
        stone(m,Vector((x,y,ground(x,y)-.15)),rand(.47,.6),.36,.235,pick(('a58b83','aa998c','887d81')))
    m.emit(group,'Lotus Point | moss & stepping stones',mat,ORIGIN)
