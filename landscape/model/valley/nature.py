"""Planting for the woods, the banks and the crags. The models are in library.py."""
from math import cos, sin, tau, hypot, floor
from random import Random

from mathutils import Vector
from mathutils.noise import noise

from . import geometry
from .clouds import sky
from .geometry import Mesh, clamp, collection, place
from .library import library
from .lotus import POCKETS, granite_top
from .terrain import bank_x, channel, shore, ISLANDS, POINT, WELL

rng = Random(813)
rand,pick = rng.uniform,rng.choice
# Proportions, leans and tints. Separate, so they never move a plant.
looks = Random(5120)
FIR,SPIRE,PINE,SWEPT,LARCH,YOUNG,ASPEN,MAPLE,WILLOW = 0,1,2,3,4,5,6,9,12
BOULDER,SPLIT,SLAB,CRAG,MOSSY,BLOCK = range(6)

# Three stops of red, green and blue multipliers across a grove, in display RGB.
TINTS = {
    'Fir':[(.84,.95,1.08),(1,1,1),(1.2,1.12,.86)],
    'Pine':[(.88,.96,1.04),(1,1,1),(1.15,1.08,.84)],
    'Larch':[(.86,1.07,.9),(1,1,1),(1.06,.83,.66)],
    'Aspen':[(.8,1.06,.9),(1,1,1),(1.03,.79,.6)],
    'Maple':[(1.02,.7,.74),(1,1,1),(1.04,1.3,.95)],
    'Maple 02':[(.88,1.02,.92),(1,1,1),(1.36,1.04,.62)],
    'Willow':[(.86,1,.95),(1,1,1),(1.16,1.04,.76)],
    'Juniper':[(.88,.98,1.1),(1,1,1),(1.16,1.06,.78)],
    'Juniper 03':[(1.03,.8,.86),(1,1,1),(1.03,1.2,.95)],
    'Granite':[(.9,.95,1.05),(1,.99,.98),(1.14,1.03,.94)],
    'Meadow':[(.9,1,.95),(1,1,1),(1.1,1.02,.88)],
}
# Wide crowns stay out of the views past slim trees to the falls at South
# Tarn and the woodshed at Woodcutter's Bend.
SLENDER = [(-32,-168,30),(-49,-7,34)]


def linear(c):
    return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4


def dress(obj,x,y,spread=.24):
    """Tint a copy. Neighbors share a tone, as a grove from one root turns
    together, with some variation from tree to tree."""
    name = obj.data.name
    kind = name.split()[0]
    low,middle,high = (Vector(c) for c in TINTS.get(name,TINTS[kind]))
    t = clamp(.5+.85*noise((x/27,y/27,len(kind)*3.1))+looks.uniform(-spread,spread))
    c = low.lerp(middle,2*t) if t<.5 else middle.lerp(high,2*t-1)
    c *= looks.uniform(.92,1.07)
    obj.color = (*(linear(v) for v in c),1)
    return obj


def species(i,x,y,z,h):
    """Keep the size and spot of each tree but choose its kind to suit the ground."""
    grove = noise((x/43,y/43,7.7))
    if i<ASPEN:
        if h<4.9 and i!=SPIRE:
            return YOUNG
        if i==PINE:
            # A few old pines together on the dry knolls, none toward the crags.
            view = any(hypot(x-u,y-v)<r for u,v,r in SLENDER)
            return SPIRE if z>16 or grove<-.05 or view else PINE
        if i==YOUNG and abs(grove)>.24:
            return LARCH if grove<0 else SWEPT
        return i
    if i>=MAPLE and z<2.8 and shore(x,y)<6.5:
        return WILLOW
    return i


def stone_kind(i,x,y,z,slope,damp):
    """Worn boulders by the water, moss in the woods, crags and slabs up high."""
    if z>21 or slope<.74:
        return {BOULDER:SLAB,MOSSY:CRAG,SPLIT:CRAG}.get(i,i)
    if damp<1.6:
        return {CRAG:BOULDER,BLOCK:SPLIT}.get(i,i)
    if noise((x/19,y/19,2.3))>.02:
        return {BOULDER:MOSSY,CRAG:MOSSY}.get(i,i)
    return i


def populate(scene,basin,mats):
    trees,rocks,bushes,herbs,_ = library(mats['land'])
    # The models have their own seeds. Skip the draws they once took from
    # these two to keep every tree, stone and landmark in place.
    rng.getrandbits(32*3835)
    geometry.rng.getrandbits(32*13834)
    forest = collection('03  |  Woodlands',scene.collection)
    grove = collection('04  |  Junipers',scene.collection)
    stone = collection('05  |  Granite & shingle',scene.collection)
    field = collection('06  |  Alpine flowers & sedges',scene.collection)
    bins = {}

    def plant(i,x,y,h,*,chosen=False):
        if 5<x<17 and 96<y<115 or 15<x<26 and 103<y<112:
            return
        if y>130 and abs(x-10)<.61*(y-102):
            if y>207 or basin.ground(x,y)[0]>7:
                return
            i = i%6
            h *= .24 if y>175 else .69
        z,n = basin.ground(x,y,original=True)
        if z<.42 or z>38 or n<.71:
            return
        a,b = floor(x/6),floor(y/6)
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                for u,v,s in bins.get((a+dx,b+dy),[]):
                    if hypot(x-u,y-v)<(h+s)*.153:
                        return
        bins.setdefault((a,b),[]).append((x,y,h))
        x = bank_x(x,y)
        z = basin.ground(x,y)[0]
        if not chosen:
            i = species(i,x,y,z,h)
        w = h*looks.uniform(.9,1.12)
        obj = place(forest,trees[i],(x,y,z),(w,w*looks.uniform(.93,1.07),h),rand(0,tau))
        obj.rotation_euler.x,obj.rotation_euler.y = looks.gauss(0,.018),looks.gauss(0,.018)
        dress(obj,x,y)

    def rock(x,y,s):
        if y>135 and abs(x-10)<.58*(y-102):
            s = min(s,1.25)
        if hypot(x-POINT.x,y-POINT.y)<4.4 or 5<x<15 and 97<y<109:
            return
        z,n = basin.ground(x,y,original=True)
        if z<-.61*s or n<.5:
            return
        x = bank_x(x,y)
        z,slope = basin.ground(x,y)
        kind = stone_kind(pick(range(len(rocks))),x,y,z,slope,shore(x,y))
        obj = place(stone,rocks[kind],(x,y,z-.062*s),(s,s*rand(.62,1.22),s*rand(.45,1.14)),rand(0,tau))
        # Settle each one at its own angle.
        obj.rotation_euler.x,obj.rotation_euler.y = looks.gauss(0,.07),looks.gauss(0,.07)
        dress(obj,x,y)

    def green(x,y,s,flowers=False):
        if y>158 and abs(x-10)<.68*(y-102) and not flowers:
            return
        if hypot(x-POINT.x,y-POINT.y)<4.4 or 5<x<15 and 97<y<109:
            return
        z,n = basin.ground(x,y,original=True)
        if z<.052 or z>27 or n<.67:
            return
        x = bank_x(x,y)
        z = basin.ground(x,y)[0]
        if flowers:
            mesh = pick(herbs)
        else:
            # Spreading juniper is the most common. The red one keeps to its own patches.
            mesh = bushes[(0,1,2 if noise((x/16,y/16,5.2))>-.05 else 1,0)[pick(range(4))]]
        yaw = rand(0,tau)
        if 15.8<x<19.2 and 5.1<y<8.2:
            return
        # Nothing grows in the well, and bushes stand back from its wall.
        away = Vector((x,y))-Vector(WELL[-1])
        if flowers and away.length<.95:
            return
        if not flowers and away.length<1.4:
            x,y = Vector(WELL[-1])+away.normalized()*1.65
            z = basin.ground(x,y)[0]
        dress(place(field if flowers else grove,mesh,(x,y,z-.043*s),s,yaw),x,y)

    # Place the orchard and the trees that frame the bridge by hand.
    for site in [(6,12.1,12.6,6.9),(9,24.78,12.89,5.9),(7,25.7,6.6,5.38),
                 (1,8.2,12,9.42),(3,6.8,14.2,6.52),(11,7.4,8.2,5.06),
                 (2,13.4,18.1,9.53),(7,16,18.3,7.01),(0,25.6,19.54,10.8),
                 (3,27.9,17.49,7.9),(3,31.1,6.1,9.49),(7,30.7,2.1,6.2),
                 (3,-9.8,5.2,9.5),(0,-12.3,6.2,6.6),(8,-8.2,6.9,5.3),
                 (1,-14.8,-6.2,8.2),(5,-17.4,-6.1,6.8),(6,-12,-9.8,4.5),
                 (4,12.6,-10.4,7.1),(6,10.76,-11.8,5.9),(3,15,-11.8,8.3)]:
        plant(*site,chosen=True)

    # Uneven stands and open glades, with the same range of scales on all sides.
    for _ in range(535):
        cx,cy = rand(-243,243),rand(-240,240)
        if hypot(.93*cx,cy)>242:
            continue
        deciduous = rng.random()<.155
        radius = rand(7,27)
        for j in range(rng.randint(9,33)):
            a = rand(0,tau)
            d = radius*rand(.12,1)
            x,y = cx+d*cos(a),cy+.71*d*sin(a)
            if -20<x<31 and -15<y<18 or shore(x,y,original=True)<1.34:
                continue
            if x<0 and y<5 and basin.path_dist(x,y)<3.12:
                continue
            index = rng.randrange(6,12) if (deciduous or rng.random()<.043) else rng.randrange(6)
            h = rand(4.12,12.41) if index<6 else rand(3.9,8.52)
            plant(index,x,y,h)
            if j%6==0:
                green(x+1.7,y,rand(.64,1.86))
    for x,y,w,h in ISLANDS:
        for i in range(29):
            plant(pick([0,1,2,3,6,7]),x+rand(-.77,.77)*w,y+rand(-.74,.74)*h,rand(4,10))

    for i in range(258):
        x,y = rand(-210,210),rand(-203,203)
        if hypot(x,y)<37 or shore(x,y,original=True)<1 or basin.path_dist(x,y)<5:
            continue
        size = rand(.93,4.25)
        for j in range(rng.randint(2,6)):
            rock(x+rand(-1.13,1.13)*size,y+rand(-.64,.64)*size,size*rand(.35,1))

    for i in range(442):
        y = rand(-195,193)
        center,width = channel(y)
        x = center+pick([-1,1])*(width+rand(-.42,1.46))
        if abs(y)<3.68:
            continue
        size = rand(.21,1.36)
        for j in range(rng.randint(2,6)):
            rock(x+rand(-1.2,1.2),y+rand(-1.44,1.44),size*rand(.25,1.07))
        if i%2:
            green(x,y,rand(.34,1.19))
    for i in range(215):
        y = rand(-34,37)
        x,w = channel(y)
        x += pick([-1,1])*(w+rand(.35,2.4))
        if abs(y)>1.67:
            green(x,y,rand(.23,.84),True)
            rock(x+.28,y,rand(.12,.38))

    # Informal beds run up to the house, with wildflowers by the fence.
    for x,y in [(12.5,6.65),(13.9,6.89),(15.3,6.64),(19.7,6.9),(21.18,6.88),
                (12.39,9.46),(12.28,12.5),(22.43,11.76),(21.8,4.38),(23.77,3.4),
                (25.5,.34),(9.33,3.1),(9.64,7.35),(10.3,-1.45),(-8.23,2.26)]:
        green(x,y,rand(.48,.93))
        for _ in range(11):
            a = rand(0,tau)
            green(x+rand(.53,1.52)*cos(a),y+rand(.52,1.03)*sin(a),rand(.22,.53),True)
    for _ in range(164):
        x,y = rand(-33,38),rand(-35,33)
        if shore(x,y,original=True)<2.4 or basin.path_dist(x,y)<2.3 or (11<x<26 and 3<y<15):
            continue
        for j in range(5):
            green(x+rand(-.97,.97),y+rand(-.67,.67),rand(.17,.58),True)
    for a,b in basin.paths:
        d = (b-a).normalized()
        for i in range(5):
            p = a.lerp(b,rng.random()) + pick([-1,1])*rand(1.15,1.66)*Vector((-d.y,d.x))
            x,y = p
            if 8<x<25:
                continue
            if i%2:
                green(x,y,rand(.17,.44),True)
            else:
                rock(x,y,rand(.06,.22))
    for x,y,w,h in ISLANDS:
        for i in range(63):
            a = rand(0,tau)
            d = rand(.83,1.04)
            if cos(a)>.82 and x==16:
                continue
            rock(x+d*w*cos(a),y+d*h*sin(a),rand(.37,1.83))
    for x,y,s in [(25.94,94.31,.81),(26.62,94.53,.46),(26.8,94.05,.65),
                  (26.34,99.12,.83),(26.51,100.2,.5),(27.23,99.59,.8)]:
        rock(x,y,s)
        green(x-.82,y,.61,True)
    # Firs growing right down to the water, framing the pass.
    for i in range(490):
        y = rand(148,205)
        x,w = channel(y)
        plant(pick([0,1,3]),x+pick([-1,1])*(w+rand(.9,6)),y,rand(5,12))
    for x,y,w,h in ISLANDS[-2:]:
        for i in range(100):
            plant(pick([0,1,2,3]),x+rand(-.93,.93)*w,y+rand(-.87,.87)*h,rand(4,10))
    lotus_point(scene,basin,mats['land'],rocks,herbs)
    sky(scene,mats['cloud'])
    geometry.rng.getrandbits(32*4242)
    return rocks


def lotus_point(scene, basin, mat, rocks, herbs):
    """A broad granite shelf, scree and little clumps of lakeside sedge."""
    group = collection('10  |  Lotus Point',scene.collection)
    m = Mesh()
    # The middle is level under the seat and tail. Break up the perimeter.
    rings = []
    for d,z in [(1.04,-.5),(1.1,-.16),(1,-.045),(.84,0),(.68,0)]:
        row = []
        for j in range(20):
            t = (j+rand(-.22,.22))*tau/20
            w = d*rand(.93,1.07)
            h = z+rand(-.048,.025) if z else 0
            if d==.84:
                h = rand(-.017,0)
            row.append(m.point((2.32*w*cos(t),2.18*w*sin(t)-.29,h)))
        if rings:
            c = '9d8c89' if not z else '8a7b7f' if z>-.15 else '645e6c'
            m.join(rings[-1],row,c,.065,True)
        else:
            m.face(row[::-1],'554959')
        rings.append(row)
    granite_top(m,row)
    m.emit(group,'Lotus Point | rose granite',mat,POINT)
    for s in (-1,1):
        for x,y,w,h in [(2.91,.75,.71,.82),(2.32,1.09,.52,.41),(3.12,-.51,.84,.53),
                        (2.5,-1.48,.65,.45),(1.95,1.75,.33,.25),(1.78,-1.68,.47,.26)]:
            p = POINT+Vector((s*x,y+rand(-.22,.22),-.21))
            dress(place(group,pick(rocks),p,(w,w*rand(.6,1.2),h*rand(.77,1.15)),rand(0,tau)),p.x,p.y)
        def pebble(x,y,size):
            z,_ = basin.ground(x,y)
            w = rand(.56,1)*size
            dress(place(group,pick(rocks),(x,y,z),(w,w*.81,w*rand(.42,.88)),rand(0,tau)),x,y,.5)
        for _ in range(31):
            pebble(POINT.x+s*rand(1.68,3.52),POINT.y+rand(-2.28,2.18),.18)
        # Split the island scatter evenly between the two passes.
        for u,v in POCKETS[0 if s<0 else 1::2]:
            for size in (.48,.29,.18):
                pebble(u+rand(-.54,.54),v+rand(-.47,.47),size)
        # Leave room for the tail on the southeast edge.
        front = 1.88 if s>0 else 1.56
        for x,y,h in [(2.49,-.1,.61),(1.85,1.34,.52),(2.23,-1.2,.65),
                      (front,-1.42,.33),(2.89,1.49,.57),(2.04,.33,.32)]:
            place(group,pick(herbs[:2]),POINT+Vector((s*x,y,-.105)),h*1.15,rand(0,tau))
