"""The ground itself: needles and fallen leaves under the trees, flowering turf,
banded rock, and the ferns, reeds, windfalls and toadstools that grow between.

Runs once everything else stands, with its own seed, and moves nothing.
"""
from math import atan2, cos, hypot, sin, tau
from random import Random

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.kdtree import KDTree
from mathutils.noise import noise

from .geometry import UP, blend, clamp, collection, place, smooth
from .library import TREES
from .nature import dress
from .waterfall import PLOT
from .terrain import CART, FOOT, FORK, ISLANDS, LANDING, POINT, SITES, river, samples, shore

NEEDLES, GOLD, RUST = '6d7440', 'd0a746', 'c07f41'
LITTER = {'Larch':'b39a45', 'Aspen':GOLD, 'Maple':RUST, 'Willow':'8f9a48'}


def forest():
    return [(o.location.copy(),o.scale.z,o.data.name.split()[0]) for o in bpy.data.objects
            if o.type=='MESH' and o.data.name.startswith(TREES)]


def index(points):
    tree = KDTree(len(points))
    for i,(x,y) in enumerate(points):
        tree.insert((x,y,0),i)
    tree.balance()
    return tree


def carpet(land,trees):
    """Tint the turf by what grows on it, and band the bare rock."""
    mesh = land.data
    near = index([p.xy for p,_,_ in trees])
    tint = mesh.color_attributes['Tint'].data
    normals = np.empty(3*len(mesh.polygons),np.float32)
    mesh.polygons.foreach_get('normal',normals)
    for face,slope in zip(mesh.polygons,normals[2::3]):
        x,y,z = face.center
        if face.material_index or z<.12 or hypot(x,y)>330:
            continue
        old = Vector(tint[face.loop_start].color_srgb[:3])
        r,g,b = old
        if g>r and g>b:
            # Turf. The lanes, the shingle and the rock are redder or bluer.
            litter,weight = Vector(),0
            for _,i,d in near.find_range((x,y,0),6.5):
                _,h,kind = trees[i]
                w = smooth(.62*h,.12*h,d)*min(1,h/7)
                litter += blend(LITTER.get(kind,NEEDLES),NEEDLES,.12)*w
                weight += w
            c = old
            meadow = smooth(.25,.7,noise((x/13,y/13,11.3)))*smooth(22,9,z)
            if meadow:
                # Drifts of small flowers, too far away to tell apart.
                c = blend(c,'d8c25e' if noise((x/37,y/37,4.1))>-.08 else 'b7a0c4',.3*meadow)
            if weight:
                c = blend(c,litter/weight,.46*clamp(weight*.8))
        elif (z>21 or slope<.76) and y<173:
            # Bedding planes tilt gently across the valley. Heath holds on
            # to the ledges until the snow.
            bed = z*.62+.05*x-.03*y+1.6*noise((x/21,y/21,z/21))
            c = old*(1+.085*sin(bed))
            if sin(bed*.37+1.2)>.72:
                c = blend(c,'a08a86',.3)
            ledge = smooth(.78,.93,slope)*smooth(62,38,z)*smooth(-.2,.35,noise((x/17,y/17,6.6)))
            c = blend(c,'7d8557',.5*ledge)
        else:
            continue
        for i in face.loop_indices:
            tint[i].color_srgb[:3] = c


def outcrops(basin,clear):
    """Break up the bare slopes with ledges and blocks bedded into the hillside."""
    r = Random(3390)
    group = bpy.data.collections['05  |  Granite & shingle']
    shapes = [bpy.data.meshes[f'Granite {i:02}'] for i in (3,4,6,3,1)]
    mesh = basin.land.data
    bare = [f for f in mesh.polygons if .42<f.normal.z<.77 and 1.5<f.center.z<34
            and hypot(f.center.x,f.center.y)<150 and not f.material_index]
    count = 0
    for face in r.choices(bare,[f.area for f in bare],k=420):
        corners = [mesh.vertices[i].co for i in face.vertices[:3]]
        a,b = sorted((r.random(),r.random()))
        x,y,_ = corners[0]*a+corners[1]*(b-a)+corners[2]*(1-b)
        if count==150 or shore(x,y)<2 or not clear.open(x,y,4.5):
            continue
        p,n,_,_ = basin.surface.ray_cast((x,y,350),(0,0,-1))
        s = r.uniform(.8,2.7)
        obj = place(group,r.choice(shapes),p-n*.3*s,(s*r.uniform(.9,1.5),s,s*r.uniform(.6,.95)))
        # Lie along the contour and lean partway back into the slope.
        lean = Quaternion().slerp(UP.rotation_difference(n),r.uniform(.35,.8))
        obj.rotation_euler = (lean@Quaternion(UP,atan2(n.x,-n.y)+r.gauss(0,.35))).to_euler()
        dress(obj,x,y)
        clear.add(x,y,s)
        count += 1


class Clearing:
    """Keeps new growth off the trails, the water, the landmarks and the stones."""
    def __init__(self,scene,basin):
        self.basin = basin
        self.route = index([p for line in (CART,FOOT,FORK) for p in samples(line,.4)])
        self.boxes,self.fresh,stones = list(PLOT),[],[]
        for obj in scene.objects:
            if obj.type!='MESH' or not obj.data.polygons or obj.data.name.startswith(('Watershed','Mirror Lake','Cumulus','Fish','Meadow',*TREES)):
                continue
            if obj.data.users>1:
                stones.append((obj.location.xy,max(obj.scale)))
                continue
            corners = [obj.matrix_world@Vector(c) for c in obj.bound_box]
            self.boxes.append((min(c.x for c in corners),max(c.x for c in corners),
                               min(c.y for c in corners),max(c.y for c in corners)))
        self.stones,self.sizes = index([p for p,_ in stones]),[s for _,s in stones]

    def add(self,x,y,size):
        self.fresh.append((x,y,size))

    def open(self,x,y,margin):
        if hypot(x-POINT.x,y-POINT.y)<9 or 5<x<33 and -2<y<17:
            return False
        if self.basin.path_dist(x,y)<1.35+margin or self.route.find((x,y,0))[2]<.95+margin:
            return False
        if any(hypot(x-u,y-v)<1.25*r+margin for (u,v,_),r in SITES):
            return False
        if any(a-margin-.3<x<b+margin+.3 and c-margin-.3<y<d+margin+.3 for a,b,c,d in self.boxes):
            return False
        if any(hypot(x-u,y-v)<.9*s+.4*margin for u,v,s in self.fresh):
            return False
        return all(d>.72*self.sizes[i]+.6*margin for _,i,d in self.stones.find_range((x,y,0),5))


def undergrowth(scene,basin):
    """Scatter the finds. Ferns gather in the shade and reeds in the shallows."""
    trees = forest()
    carpet(basin.land,trees)
    r = Random(6021)
    rand,pick = r.uniform,r.choice
    group = collection('21  |  Forest floor',scene.collection)
    clear = Clearing(scene,basin)
    outcrops(basin,clear)
    shade = index([p.xy for p,_,_ in trees])
    mesh = bpy.data.meshes
    tall = [t for t in trees if t[1]>4.5 and abs(t[0].y)<205 and abs(t[0].x)<215]
    taken = []

    def spot(low,high,margin,gap,top=24):
        """A place on open ground near a tree, not under another find."""
        for _ in range(60):
            p,h,_ = pick(tall)
            a,d = rand(0,tau),rand(low,high)*h**.5
            x,y = p.x+d*cos(a),p.y+d*sin(a)
            z,n = basin.ground(x,y)
            if not .4<z<top or n<.8 or shore(x,y)<1 or not clear.open(x,y,margin):
                continue
            if any(hypot(x-u,y-v)<gap+s for u,v,s in taken) or shade.find((x,y,0))[2]<.35+.5*margin:
                continue
            taken.append((x,y,gap))
            return x,y
        raise RuntimeError('No room left on the forest floor.')

    def lay(data,x,y,size,sink=.03,follow=0):
        # Follow the slope, all the way for a windfall and barely for a fern.
        p,n,_,_ = basin.surface.ray_cast((x,y,350),(0,0,-1))
        obj = place(group,data,p-UP*sink*size,size)
        lean = Quaternion().slerp(UP.rotation_difference(n),follow)
        obj.rotation_euler = (lean@Quaternion(UP,rand(0,tau))).to_euler()
        return obj

    log,stump,toadstools = (mesh['Woodland | '+n] for n in ('fallen log','stump','toadstools'))
    for _ in range(44):
        lay(log,*spot(.7,1.5,1.0,1.4),rand(.8,1.45),.02,1)
    for _ in range(56):
        lay(stump,*spot(.7,1.6,.6,.8),rand(.55,1.05),.02,.5)
    for _ in range(84):
        lay(toadstools,*spot(.25,.8,.2,.4),rand(.26,.5),.05,.3)
    fern = mesh['Meadow | fern']
    for _ in range(330):
        x,y = spot(.35,1.2,.35,.3)
        for j in range(pick((1,2,2,3))):
            u,v = x+(rand(-.95,.95) if j else 0),y+(rand(-.95,.95) if j else 0)
            if basin.ground(u,v)[1]>.8 and clear.open(u,v,.3):
                dress(lay(fern,u,v,rand(.42,.92),.04,.4),u,v)

    reeds = mesh['Meadow | reeds']
    for _ in range(420):
        # Beds along the quieter banks, with open shingle in between.
        y = rand(-188,190)
        side = pick((-1,1))
        center,half = river(y)
        if noise((side*3.3,y/9,1.9))<.08 or abs(y)<7 or hypot(center-LANDING[0]+half,y-LANDING[1])<11:
            continue
        for _ in range(r.randint(2,5)):
            v = y+rand(-1.3,1.3)
            center,half = river(v)
            u = center+side*(half+rand(.04,.5))
            z,_ = basin.ground(u,v)
            if .01<z<.24 and all(abs(hypot((u-a)/w,(v-b)/h)-1)>.12 for a,b,w,h in ISLANDS[:1]) and clear.open(u,v,.1):
                dress(lay(reeds,u,v,rand(.55,1.05),.03),u,v)
