"""Snowmelt from a high basin beyond the western ridge. It leaps down a gully from
pool to pool, winds over the meadow, drops over the two tiers of the upper fall
and feeds the pool of the falls.

Runs once everything has been planted, with its own seeds, so that only the
growth along its banks makes way.
"""
from math import cos, sin, sqrt, tau
from random import Random

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from mathutils.noise import noise

from .geometry import Mesh, UP, blend, collection, cycle, place, smooth
from .nature import BLOCK, BOULDER, MOSSY, SPLIT, dress, stone_kind
from .terrain import WEST, cubic, pasture, samples
from .waterfall import BROOK, GRAVITY, SITE, PERIOD, fleck

# Easting, northing, water level and half width. The first six are a meltwater
# tarn behind the ridge. The flying area ends beside the last cascade.
COURSE = [
    (-283,-228,66.6,1),(-278.5,-225.6,66.6,3.6),(-273,-222.8,66.6,6.6),
    (-266,-219,66.6,8.6),(-259,-214.8,66.6,6.8),(-252,-210,66.6,4.2),
    (-243,-204,66.3,2.9),(-232,-196,65.8,2.8),(-224,-188,64.4,2.9),(-216,-180,60.6,3),
    (-208.5,-171,55.6,3.1),(-204,-161,50.4,3.1),(-203,-150,44.4,3.1),(-199.5,-140,39,3.2),
    (-192.5,-132,32.6,3.2),(-184.5,-125.5,25.6,3.5),(-175,-122.6,23.9,3.6),(-165,-123,22.8,4),
    (-154,-124.5,21.6,4.8),(-143,-124,21.1,3.7),(-131,-127,20.6,3.3),(-118,-127.5,20.1,3.3),
    (-106,-123,19.4,3.4),(-96,-120.5,18.9,3.7),(-88,-119.5,18.6,3.8),(-82,-118.5,11.4,4.9),
    (-76,-116.5,11.2,4.2),(-71,-113,10.95,3.4),(-66.6,-109.2,10.85,3),(-61.6,-107.2,10.75,2.8),
    (-57.6,-108.8,10.6,2.8),(-55.9,-112.6,10.6,3.6),
]
CASCADE = 7,15  # A chain of falls and pools between these two points
LEDGES = .8,1.3,.7,1.5,.9,1.2,.65,1.1  # Their relative heights
OUTLET = 6  # Where the tarn narrows to a stream
LIP = 24  # The upper fall drops from here to the next point
TIER,SHELF = 4.4,2.1  # Height of its first tier, and the length of the shelf below
CLIFF = 4  # Samples from a lip to the foot of the rock behind the water
FAR = -207  # Falls west of here are only seen from a distance and need less detail
STEP = 2  # Frames per key
CENTER = Vector((-168,-164,0))
STRIDE = .25
RUN = 2.7  # Speed over the lip
UNDER,BANK = .55,.95  # How far the water and the top of the bank lie outside the edge
RISE,SLOPE = .6,.5  # Height of the banks, and their slope into the water and down to a lower meadow
# Metres down the west lane from the mine and the height of the lane there. It follows
# a shelf at least 1.4 m above the river, where a hollow used to lie 8 m below the water.
TERRACE = [(5,27.2),(9,26.7),(16,25.9),(24,25.2),(33,24.6),(41,24.1),(47,24.1),(53,24.6)]
VERGE,FLANK = 1.9,.58  # Level ground beside the middle of the lane, and the slope beyond it


class Course:
    """The centre line, sampled every STRIDE metres."""
    def __init__(self):
        plan,width,marks = [],[],[]
        for i,(b,c) in enumerate(zip(COURSE,COURSE[1:])):
            a,d = COURSE[max(i-1,0)],COURSE[min(i+2,len(COURSE)-1)]
            ends = [Vector(p[:2]) for p in (a,b,c,d)]
            n = round((ends[2]-ends[1]).length/STRIDE)
            marks.append(len(plan))
            for j in range(n):
                plan.append(cubic(*ends,j/n))
                width.append(b[3]+(c[3]-b[3])*smooth(0,1,j/n))
        marks.append(len(plan))
        plan.append(Vector(COURSE[-1][:2]))
        width.append(COURSE[-1][3])
        self.plan,self.width = np.array(plan),np.array(width)
        steps = np.hypot(*np.diff(self.plan,axis=0).T)
        self.s = np.append(0,np.cumsum(steps))
        along = np.gradient(self.plan,axis=0)
        self.along = along/np.hypot(*along.T)[:,None]
        self.left = np.column_stack((-self.along[:,1],self.along[:,0]))

        # Each fall is a lip, the level it leaves and the level where it lands.
        breaks = [(marks[i],p[2]) for i,p in enumerate(COURSE)]
        first,last = CASCADE
        slope = np.interp(np.arange(len(plan)),*zip(*breaks))
        top,foot = COURSE[first][2],COURSE[last][2]
        falls,high = [],top
        for h in LEDGES:
            low = high-(top-foot)*h/sum(LEDGES)
            # Halfway down, so that the pools cut into the hill as much as they stand out.
            lip = marks[first]+int(np.argmax(slope[marks[first]:]<=(high+low)/2))
            falls.append((lip,high-.1,low))
            high = low
        self.outlet,self.lip = marks[OUTLET],marks[LIP]
        high,low = COURSE[LIP][2],COURSE[LIP+1][2]
        shelf = RUN*sqrt(2*TIER/GRAVITY)+SHELF
        falls += [(self.lip,high,high-TIER),(self.lip+round(shelf/STRIDE),high-TIER-.06,low)]

        # Breaks in slope. The ground has a row of points at every one. Rock
        # drops away under each lip and the water leaves it in an arc.
        breaks = [b for i,b in enumerate(breaks) if not first<i<last]
        breaks += [b for lip,high,low in falls for b in ((lip,high),(lip+CLIFF,low))]
        breaks = sorted(dict(breaks).items())
        self.breaks = [i for i,_ in breaks]
        self.bed = np.interp(np.arange(len(plan)),*zip(*breaks))
        self.level = self.bed.copy()
        self.fall = np.full(len(plan),-1)  # Which fall a sample is in, if any
        self.falls = []
        for k,(lip,high,low) in enumerate(falls):
            t = (self.s-self.s[lip])/RUN
            falling = (t>0)&(t<sqrt(2*(high-low)/GRAVITY))
            self.level[falling] = high-GRAVITY*t[falling]**2/2
            self.fall[falling] = k
            self.falls.append((lip,int(np.nonzero(falling)[0][-1])+1,high,low))
        self.falling = self.fall>=0
        self.foot = self.falls[-1][1]
        # The gully pinches the water at each lip and opens into a pool below.
        ledges = self.falls[:len(LEDGES)]
        pinch = [(marks[first]-12,1)]+[b for lip,foot,*_ in ledges for b in ((lip,.84),(foot+5,1.22))]+[(marks[last]+8,1)]
        self.width *= np.convolve(np.pad(np.interp(np.arange(len(plan)),*zip(*pinch)),3,'edge'),np.ones(7)/7,'valid')
        drop = np.maximum(0,-np.gradient(self.level,self.s))
        self.steep = np.convolve(drop,np.ones(7)/7,'same')
        # Slip below the surface of the pool instead of ending at an edge.
        end = self.s[-1]-self.s
        self.level -= .62*np.clip(1-end/3.4,0,1)
        speed = 2+2.6*np.sqrt(np.minimum(self.steep,1))
        speed[self.falling] = RUN
        self.time = np.append(0,np.cumsum(2*np.diff(self.s)/(speed[1:]+speed[:-1])))
        self.wide = np.arange(len(plan))<marks[last]+8  # Where the edges aren't parallel to the course

        # The water reaches a little way under its banks.
        self.half = np.array([self.reach(np.arange(len(plan)),side,UNDER) for side in (-1,1)])

    def reach(self,i,side,out):
        """How far to go sideways to be this far outside the edge, also where the water widens."""
        far = self.width[i]+out
        wide = self.wide[i]
        for _ in range(12):
            p = self.plan[i[wide]]+self.left[i[wide]]*side*far[wide,None]
            far[wide] += out-self.margin(p)[0]
        return far

    def margin(self,points):
        """Metres outside the water's edge, negative within, and the nearest sample."""
        points = np.asarray(points,float).reshape(-1,2)
        edge,near = np.empty(len(points)),np.empty(len(points),int)
        for i in range(0,len(points),2000):
            away = points[i:i+2000,None]-self.plan[None]
            d = np.sqrt((away**2).sum(2))-self.width
            near[i:i+2000] = k = d.argmin(1)
            edge[i:i+2000] = d[np.arange(len(k)),k]
        return edge,near

    def point(self,i,u=0,z=0):
        x,y = self.plan[i]+self.left[i]*u*self.width[i]
        return Vector((x,y,self.level[i]+z))

    def ride(self,time,u):
        """Where the current has carried a point by this time, and the section it has passed."""
        i = min(int(np.searchsorted(self.time,time,'right'))-1,len(self.s)-10)
        part = (time-self.time[i])/(self.time[i+1]-self.time[i])
        return i,self.point(i,u).lerp(self.point(i+1,u),part)

    def axes(self,i):
        """Downstream along the surface, left and up from it."""
        a,b = max(i-1,0),min(i+1,len(self.s)-1)
        flow = Vector((*self.along[i],(self.level[b]-self.level[a])/(self.s[b]-self.s[a]))).normalized()
        left = Vector((*self.left[i],0))
        return flow,left,flow.cross(left)


def bank(x,y):
    """Uneven height above the water."""
    return RISE+.105*sin(x*1.7+y*.6)+.077*cos(y*2.3-x)


def graded(line,x,y,z,edge,i):
    """Cut the hillside back to the banks, or build up the low side of the meadow."""
    ahead = (Vector((x,y))-Vector(line.plan[i])).dot(Vector(line.along[i]))
    if i==len(line.s)-1 and ahead>.3:
        return z
    shore = line.bed[i]+bank(x,y)
    return min(max(z,shore-SLOPE*(edge-BANK)),shore+.95*(edge-BANK))


class Terrace:
    """High ground that keeps the river out of the hollow north of the lane to the mine."""
    def __init__(self,line):
        self.line = line
        lane = np.array([p[:] for p in samples(WEST,.5)])
        s = np.append(0,np.cumsum(np.hypot(*np.diff(lane,axis=0).T)))
        self.mouth = lane[0]
        keep = (s>=TERRACE[0][0])&(s<=TERRACE[-1][0])
        self.lane,self.height = lane[keep],np.interp(s[keep],*zip(*TERRACE))
        along = np.gradient(lane,axis=0)
        along /= np.hypot(*along.T)[:,None]
        self.out,self.along = along[0],along[keep]
        self.pool = COURSE[CASCADE[1]][2]  # The gully holds the water above this level

    def lift(self,x,y,z,edge,i):
        """Fill up to the shelf, sloping down to the river on one side and into the valley on the other."""
        p = np.array((x,y))
        if edge<0 or (p-self.line.plan[i])@self.line.left[i]<0:
            return z  # The far bank already stands above the water.
        def local(origin,along):
            """Metres along and to the left of the lane."""
            u,v = p-origin
            return along[0]*u+along[1]*v,along[0]*v-along[1]*u

        # Leave the ground that the portal was built into.
        ahead,side = local(self.mouth,self.out)
        weight = max(smooth(4.3,5.6,ahead),smooth(3.6,6.5,abs(side)))
        d = np.hypot(*(p-self.lane).T)
        k = int(d.argmin())
        top,out = self.height[k],max(0,d[k]-VERGE)
        ahead,side = local(self.lane[k],self.along[k])
        if side<0:
            # Past the last sample the lane climbs away from the river, over a natural ridge.
            shore,room = min(self.line.bed[i],self.pool)+bank(x,y),max(0,edge-BANK)
            level = shore+(top-shore)*room/(room+out+.01)-FLANK*max(0,ahead)
        else:
            level = top-FLANK*(sqrt(out*out+9)-3)*(1+.22*noise((x/11,y/11,2.7)))
        level += .35*noise((x/6,y/6,8.1))*smooth(0,4,out)
        return z+max(0,level-z)*weight


OVERLOOK = 6,-164  # Above the tarn, where both falls line up
RADIUS,SPACING = 6.8,4.2  # Ground replaced on each side, and metres between its sections
NEAR = 60  # The ground is left alone farther from the water than this


def dig(basin,line):
    """Replace the ground along the river. Every other triangle stays as it was."""
    land = basin.land
    mesh = land.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    tint = bm.loops.layers.color['Tint']
    before = BVHTree.FromBMesh(bm)
    pigments = [Vector(f.loops[0][tint][:3]) for f in bm.faces]
    (x0,y0),(x1,y1) = line.plan.min(0)-60,line.plan.max(0)+60
    near = [v for v in bm.verts if x0<v.co.x<x1 and y0<v.co.y<y1 and v.co.z>-6]
    edges,at = line.margin([v.co.xy for v in near])

    def old(x,y):
        p,_,i,_ = before.ray_cast((x,y,350),(0,0,-1))
        return p.z,pigments[i]

    # Raise or lower the slopes on both sides, then open a strip for the banks.
    # Dictionaries keep their order, so that every build draws the same tints.
    strip = dict.fromkeys(v for v,e in zip(near,edges) if e<RADIUS)
    gone = dict.fromkeys(f for v in strip for f in v.link_faces)
    rim = dict.fromkeys(e for f in gone for e in f.edges if sum(g in gone for g in e.link_faces)==1)
    kept = list(dict.fromkeys(v for f in gone for v in f.verts if v not in strip))
    index = {v:i for i,v in enumerate(kept)}
    opening = BVHTree.FromPolygons([(*v.co.xy,0) for v in bm.verts],[[v.index for v in f.verts] for f in gone])
    shifted = {}
    terrace = Terrace(line)
    for v,e,i in zip(near,edges,at):
        if v not in strip and e<NEAR:
            z = terrace.lift(*v.co,e,i)
            if e<24:
                z = graded(line,v.co.x,v.co.y,z,e,i)
            if abs(z-v.co.z)>.01:
                shifted[v] = z

    # Nothing shows through the water, so one line of points makes the bed.
    r = Random(4103)
    rows = set(line.breaks)
    for a,b in zip(line.breaks,line.breaks[1:]):
        n = max(1,round((line.s[b]-line.s[a])/SPACING))
        rows.update(round(a+(b-a)*k/n) for k in range(n))
    # Each point takes the level of its own section, also inside a steep bend.
    fresh = []
    for i in sorted(rows):
        fresh.append((Vector(line.plan[i]),line.bed[i]+RISE-SLOPE*(line.width[i]+BANK)))
        for side in (-1,1):
            loose = i not in line.breaks
            j = min(max(i+r.randint(-4,4)*loose,0),len(line.s)-1)
            w = line.reach(np.array([j]),side,BANK+r.uniform(0,.45)*loose)[0]
            p = Vector(line.plan[j]+line.left[j]*side*w)
            # Leave out banks that a bend folds back into the water.
            if line.margin(p)[0][0]>.65:
                fresh.append((p,line.bed[j]+bank(*p)))
    fresh.append((Vector(line.plan[0]-line.along[0]*2.4),line.bed[0]+RISE))
    fresh = [(p,z) for p,z in fresh if opening.ray_cast((*p,5),(0,0,-1))[0]]
    points = [v.co.xy for v in kept]+[p for p,_ in fresh]
    borders = [tuple(index[v] for v in e.verts) for e in rim]
    plan,_,faces,origins,_,_ = delaunay_2d_cdt(points,borders,[],0,.0005)
    verts = []
    for p,origin in zip(plan,origins):
        i = min(origin)
        verts.append(kept[i] if i<len(kept) else bm.verts.new((*p,fresh[i-len(kept)][1])))
    sloped = dict.fromkeys(f for v in shifted for f in v.link_faces if f not in gone)
    raised = {v for v,z in shifted.items() if z-v.co.z>1.5}
    # Rock is bluer than the turf and the lane.
    walls = [f for f in sloped if f.normal.z<.78 and all(v in raised for v in f.verts)
             and f.loops[0][tint][2]>.95*f.loops[0][tint][1]]
    for v,z in shifted.items():
        v.co.z = z
    bmesh.ops.delete(bm,geom=list(gone),context='FACES_ONLY')
    added = []
    for f in faces:
        x,y = (plan[f[0]]+plan[f[1]]+plan[f[2]])/3
        if opening.ray_cast((x,y,5),(0,0,-1))[0]:
            added.append(bm.faces.new([verts[i] for i in f]))
    centers = [f.calc_center_median() for f in added]
    for f,p,e in zip(added,centers,line.margin([p.xy for p in centers])[0]):
        f.normal_update()
        color = old(p.x,p.y)[1]
        if f.normal.z<.7:
            color = blend('524f70','938c9d',r.random())
        elif e<1.3:
            gravel = blend('8d8791','b9a997',r.random())
            color = blend(color,gravel,.8 if r.random()<.55 else .2)
        for loop in f.loops:
            loop[tint] = (*(color*r.uniform(.95,1.05)),1)
    for f in sloped:
        f.normal_update()
        if len(f.verts)<5 and f.normal.z<.66:
            color = blend('524f70','938c9d',r.random())
            for loop in f.loops:
                loop[tint] = (*color,1)
    # Turf covers the bare walls of the hollow where the shelf has filled it.
    r = Random(1409)
    for f in walls:
        if f.normal.z>.82:
            x,y,_ = f.calc_center_median()
            color = pasture(x,y,12,1,20,r,0,0)*r.uniform(.94,1.04)
            for loop in f.loops:
                loop[tint] = (*color,1)
    bmesh.ops.delete(bm,geom=[v for v in strip if not v.link_faces],context='VERTS')
    # The pool lies in its own bed of granite. Keep the hillside under it.
    local = SITE.inverted()
    for v in bm.verts:
        x,y,z = local@v.co
        if 2<y<20.5 and abs(x)<9:
            k = next(k for k,row in enumerate(BROOK[1:]) if row[0]<=y)
            (y0,x0,w0,z0),(y1,x1,w1,z1) = BROOK[k],BROOK[k+1]
            t = (y0-y)/(y0-y1)
            if abs(x-x0-(x1-x0)*t)<w0+(w1-w0)*t+.6:
                v.co.z = min(v.co.z,z0+(z1-z0)*t-.7)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    basin.surface = BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(p.vertices) for p in mesh.polygons])
    return old


def settle(scene,basin,line,old):
    """Clear the banks, then let the growth beside them follow the new ground."""
    objects = [o for o in scene.objects if o.type=='MESH' and o.data.users>1 and o.location.z>-.5]
    lip,pool = Vector(line.plan[line.lip]),Vector(line.plan[line.foot+22])
    sides = [Vector(line.plan[i]) for lip_,foot,*_ in line.falls for i in (lip_,foot)]
    sight = (Vector(OVERLOOK)-lip).normalized()
    doomed = []
    for obj,edge in zip(objects,line.margin([o.location.xy for o in objects])[0]):
        if edge>NEAR:
            continue
        tall = max(obj.dimensions)>4
        p = obj.location.xy
        # Leave room for the crags beside each fall and a view of the upper one from over the tarn.
        crag = min((p-q).length for q in sides)<7.5
        ahead = (p-lip).dot(sight)
        view = 0<ahead<34 and abs((p-lip).cross(sight))<6.5
        if edge<(2.6 if tall else .9) or tall and edge<36 and (crag or view or (p-lip).length<11 or (p-pool).length<11):
            doomed.append(obj)
            continue
        def rise(x,y):
            return basin.ground(x,y)[0]-old(x,y)[0]
        change = rise(*p)
        if change>2 and obj.data.name.startswith('Granite') and max(obj.scale)>1.5:
            # Bed boulders into the downhill side of the shelf.
            s = .7*max(obj.scale[:2])
            change = min(change,*(rise(p.x+u,p.y+v) for u,v in ((s,0),(-s,0),(0,s),(0,-s))))
        if abs(change)>1e-5:
            obj.location.z += change
    for obj in doomed:
        bpy.data.objects.remove(obj)
    return len(doomed)


def rows(line):
    """Closer sections where the water steepens."""
    result,i = [],0
    last = len(line.s)-1
    stops = [*line.breaks,*(foot for _,foot,*_ in line.falls),last]
    while i<last:
        result.append(i)
        gap = 1 if line.falling[i] else 4 if line.steep[i]>.45 else 6 if line.steep[i]>.12 else 8
        stop = min(b for b in stops if b>i)
        i = stop if stop-i<1.5*gap else i+gap
    return result+[last]


def columns(line,i):
    """Points across the surface. The nearer falls have a finer sheet from lip to foot."""
    return 21 if any(lip<=i<=foot and line.plan[lip][0]>FAR for lip,foot,*_ in line.falls) else 11


def folds(k,u):
    """Uneven rock at the lip shapes each curtain differently."""
    return .06+.15*cos(12*u+2.1*k)+.085*sin(27*u+1.3*k)-.22*u**4


def brink(k,u):
    """How far the water carries past the lip before it drops, over broken rock."""
    return .24+.15*cos(5*u+1.7*k)+.1*cos(14*u+2.9*k)


def notch(k,u):
    """How deep the water has worn the lip."""
    return .13+.09*cos(6*u+2.3*k)+.05*cos(17*u+k)


def lane(k,j,drop):
    """How white a curtain is at one column and depth. Some lanes fade and others grow."""
    return .24+.25*cos(1.65*j+1.9*k)+.15*cos(.73*j+.8*k+1.7*drop)


def strip(upper,lower):
    """Triangles between two rows of points, halving or doubling the columns."""
    a,b = len(upper)-1,len(lower)-1
    if a==b:
        for j in range(b):
            yield j,(lower[j],lower[j+1],upper[j+1])
            yield j,(lower[j],upper[j+1],upper[j])
    elif b>a:
        for j in range(a):
            p,q,(c,d,e) = upper[j],upper[j+1],lower[2*j:2*j+3]
            yield 2*j,(c,d,p)
            yield 2*j,(d,q,p)
            yield 2*j+1,(d,e,q)
    else:
        for j in range(b):
            p,q,(c,d,e) = lower[j],lower[j+1],upper[2*j:2*j+3]
            yield 2*j,(p,d,c)
            yield 2*j,(p,q,d)
            yield 2*j+1,(q,e,d)


def water(seconds,line,sections):
    """Rebuild just the vertex positions at each sample, in a fixed order."""
    m = Mesh()
    r = Random(812)
    phase = seconds/PERIOD
    previous = None
    for i in sections:
        flow,left,up = line.axes(i)
        k,n = line.fall[i],columns(line,i)
        rough = min(1,1.4*line.steep[i])
        half = [line.width[i]+.03]*2 if k>=0 else line.half[:,i].tolist()
        a = tau*(phase-line.time[i]/PERIOD)
        center = Vector((*line.plan[i],line.level[i]))-CENTER
        shelf = next((f for f,b in enumerate(line.falls) if b[0]==i),k)
        if k>=0:
            lip,foot,high,low = line.falls[k]
            # Smooth where it leaves the rock and where it lands.
            loose = smooth(0,.8,line.s[i]-line.s[lip])*smooth(0,.7,line.s[foot]-line.s[i])
        ring = []
        for j in range(n):
            u = 2*j/(n-1)-1
            calm = 1-u**4
            ripple = .034*sin(a+2.6*u)+.022*sin(2*a-5*u)
            if k<0:
                ripple += .5*rough*(.075*sin(2*a+7*u)+.06*sin(9*u+.3*i))
            if i in (0,sections[-1]):
                calm,ripple = 1,-.4*u*u  # Both ends stay still, arched and out of sight.
            p = center+left*(half[u>0]*u)+up*ripple*calm
            if k>=0:
                p += up*loose*(folds(k,u)+.07*sin(3*a+7*u)+.04*sin(5*a-11*u))+left*.09*u**3*sin(3*a+u)
            elif 0<i<sections[-1] and not any(lip<=i<=foot for lip,foot,*_ in line.falls):
                p += flow*r.uniform(-.2,.2)*calm
            if shelf>=0:
                lip,foot,*_ = line.falls[shelf]
                spill = calm*smooth(0,1.2,line.s[foot]-line.s[i])
                p += (Vector((*line.along[i],0))*brink(shelf,u)-UP*notch(shelf,u))*spill
            ring.append(m.point(p))
        for e in (1,-1):
            ring.append(m.point(center+left*(half[e>0]*e)-up*.5))
        if previous:
            churn = .16*smooth(12,2,sections[-1]-i)
            for lip,foot,high,low in line.falls:
                if i>=foot:
                    # Foam from each plunge drifts across the pool.
                    churn += min(.95,.45+.12*(high-low))*smooth(5.6,-.6,line.s[i]-line.s[foot])
            slope = 0 if k>=0 else smooth(.1,.9,line.steep[i])
            if k>=0:
                lip,foot,high,low = line.falls[k]
                base = blend('2191b6','3bb3ce',smooth(0,1.4,high-line.level[i]))
                drop = (high-line.level[i])/(high-low)
            else:
                base = blend('1c7a9e','38b0cc',.25+.6*slope)
            surface,upper = ring[:n],previous[:-2]
            shades = [r.uniform(-.06,.09) for _ in range(20)]
            for j,f in strip(upper,surface):
                j *= 20//max(len(surface)-1,len(upper)-1)
                if k>=0:
                    # Lanes run the whole height of the curtain and whiten toward the pool.
                    white = .5*smooth(.5+.2*cos(2.3*j+k)+.12*cos(5.1*j),1.05,drop)
                    foam = lane(k,j,drop)*smooth(-.1,.8,high-line.level[i])+white+shades[j]+r.uniform(-.025,.025)
                else:
                    foam = churn*(.78+.3*cos(1.9*j+.7*i))+.3*slope+r.uniform(-.09,.14)
                m.face(f,blend(base*r.uniform(.96,1.04),'e5fcff',foam))
            under = blend(base,'e5fcff',.2)
            edge = [surface[-1],*ring[-2:],surface[0]]
            above = [upper[-1],*previous[-2:],upper[0]]
            for j in range(3):
                q,s,t,v = edge[j],edge[j+1],above[j+1],above[j]
                m.face((q,s,t),under)
                m.face((q,t,v),under)
        else:
            m.face(ring,'277891')
        previous = ring
    m.face(ring[::-1],'277891')

    # White crests ride the current for one period, growing and shrinking at the
    # ends of their run. Most of them stream down the falls and stretch as they go.
    near = line.plan[:,0]
    weight = np.cumsum(.05+.5*np.minimum(line.steep,1.2)*(near>FAR)+.12*(near>-190)
                       +line.falling*(.25+.75*(near>FAR)+1.6*(near>-100)))
    for n in range(300):
        start = line.time[int(np.searchsorted(weight,r.random()*weight[-1]))]-.45*PERIOD
        t = (phase+r.random())%1
        u = r.uniform(-.9,.9)
        i,p = line.ride(max(start,1)+PERIOD*t,u)
        flow,left,up = line.axes(i)
        k = line.fall[i]
        size = .16+.84*smooth(0,.2,t)*smooth(1,.8,t)  # The web export keeps 4 mm steps.
        length,width,front = r.uniform(.2,.4),r.uniform(.06,.15),r.uniform(.04,.16)
        if k>=0:
            lip,foot,high,low = line.falls[k]
            speed = sqrt(RUN**2+2*GRAVITY*(high-line.level[i]))
            loose = smooth(0,.8,line.s[i]-line.s[lip])*smooth(0,.7,line.s[foot]-line.s[i])
            front += loose*folds(k,u)
            length *= .6+.3*speed
            spill = (1-u**4)*smooth(0,1.2,line.s[foot]-line.s[i])
            p += (Vector((*line.along[i],0))*brink(k,u)-UP*notch(k,u))*spill
        p += up*(.03+front)-CENTER
        fleck(m,p,flow*length*size,left*width*size,up*.07*size,blend('8fdcec','ffffff',.4+.6*r.random()))

    for lip,foot,high,low in line.falls:
        plunge(m,r,line,phase,lip,foot,high-low)
    return m


def plunge(m,r,line,phase,lip,foot,height):
    """Boiling foam, spray and spreading waves where a fall lands."""
    near,far = line.plan[foot][0]>-100,line.plan[lip][0]<FAR
    flow,left = Vector((*line.along[foot],0)),Vector((*line.left[foot],0))
    impact = line.point(foot)-CENTER
    impact.z = line.bed[foot]
    half = line.width[lip]
    power = min(1.2,.7+.08*height)
    for n in range(round(half*(8 if near else 3.5 if far else 7))):
        a = tau*(phase*3+r.random())
        p = impact+left*r.uniform(-1.04,1.04)*half+flow*(1.9*r.random()**1.6-.75)+UP*(.06+.1*sin(a))
        fleck(m,p,UP*(.36+.13*cos(a))*power,left*r.uniform(.34,.9)*power,flow*r.uniform(.35,.85)*power,
              blend('8adcec','effcff',r.random()))
    for n in range(0 if far else round(half*(11 if near else 5))):
        t = (phase*2+r.random())%1
        p = impact+left*r.uniform(-1,1)*half
        p += (left*r.uniform(-1.2,1.2)+flow*r.uniform(-.4,2.3))*t
        p.z += 4*t*(1-t)*r.uniform(.5,1.35)*power-.1
        size = r.uniform(.04,.115)*(1 if near else 1.35)
        fleck(m,p,UP*size*1.38,left*size,flow*size,blend('b4edf5','ffffff',r.random()))
    if foot!=line.foot:
        return
    for n in range(2):
        t = (phase+n/2)%1
        for j in range(11):
            a = (j-5)*.24+r.uniform(-.05,.05)
            out = flow*cos(a)+left*sin(a)
            p = impact+left*sin(a)*half*.8+out*(.6+3.2*t+r.uniform(-.17,.17))+UP*(-.13+.19*sin(tau*t/2))
            fleck(m,p,UP*.085,UP.cross(out)*r.uniform(.26,.8),out*r.uniform(.08,.21),
                  blend('56b4cd','c4eff3',r.random()))


def boulders(group,basin,line,rocks):
    """Worn stones along the banks and broken crags on both sides of each fall."""
    r = Random(7307)

    def stone(x,y,z,size,yaw=None,kind=None):
        ground,slope = basin.ground(x,y)
        kind = stone_kind(r.randrange(len(rocks)),x,y,ground,slope,3) if kind is None else kind
        dress(place(group,rocks[kind],(x,y,z),size,r.uniform(-3,3) if yaw is None else yaw),x,y)

    def bedded(x,y,s):
        """Low enough to rest on the downhill side."""
        return min(basin.ground(x+u*s,y+v*s)[0] for u,v in ((0,0),(.7,0),(-.7,0),(0,.7),(0,-.7)))+.22*s

    i = 150
    while i<len(line.s)-24:
        clear = not any(lip-10<i<foot+10 for lip,foot,*_ in line.falls)
        for side in (-1,1):
            # Fewer up in the gully, which can only be seen from a distance.
            if clear and r.random()<(.5 if line.plan[i][0]>-190 else .3):
                x,y = line.plan[i]+line.left[i]*side*(line.width[i]+r.uniform(.2,1.4))
                s = r.uniform(.5,1.45)
                stone(x,y,bedded(x,y,s),(s*r.uniform(.8,1.4),s*r.uniform(.8,1.4),s*r.uniform(.6,1)))
        if clear and line.plan[i][0]>-190 and r.random()<.2 and line.steep[i]<.15:
            x,y,z = line.point(i,r.uniform(-.6,.6))
            s = r.uniform(.45,.85)
            stone(x,y,z-.12,(s*1.25,s,s*.8))
        i += r.randint(11,24)

    crags = [(BLOCK,1.25,.35,1.12,1.75),(BOULDER,1.5,1.9,.62,1.45),(SPLIT,3.2,-.5,.96,1.95),(MOSSY,3.6,1.5,.55,1.6)]

    def beside(i,side,out,ahead):
        return line.plan[i]+line.left[i]*side*(line.width[i]+out)+line.along[i]*ahead

    for k,(lip,foot,high,low) in enumerate(line.falls):
        h = high-low
        yaw = float(np.arctan2(*line.along[lip][::-1]))
        upper = k>=len(LEDGES)
        for side in (-1,1):
            # A buttress beside the lip, a lower one toward the pool and one back in the slope.
            kinds = [c[0] for c in crags] if upper else r.sample((BLOCK,BOULDER,SPLIT),3)
            for kind,(_,out,ahead,rise,wide) in zip(kinds,crags):
                x,y = beside(lip,side,out+r.uniform(-.15,.35),ahead+r.uniform(-.3,.3))
                top = low+h*rise*r.uniform(.9,1.1)+.25
                bottom = min(low,basin.ground(x,y)[0])-.7
                wide *= r.uniform(.88,1.16)*(1 if h>4 else .85)
                stone(x,y,(top+bottom)/2,(wide,wide*r.uniform(.85,1.1),(top-bottom)/2),yaw+r.uniform(-.5,.5),kind)
            for _ in range(3 if upper else 2):
                x,y = beside(min(foot+r.randint(0,12),len(line.s)-1),side,r.uniform(-.25,.9),0)
                s = r.uniform(.55,1.15)
                stone(x,y,low+.1,(s*1.2,s,s*.9))
    # Boulders part the water above each brink. A rib of rock stands
    # in the lower pool and splits the second curtain from top to bottom.
    for (lip,*_,),spots in zip(line.falls[-2:],([(-.44,.85),(.55,.66)],[(-.5,.6)])):
        for u,s in spots:
            x,y,z = line.point(lip-2,u)
            stone(x,y,z-.08,(s*1.1,s*1.25,s*1.05),None,MOSSY)
    lip,foot,high,low = line.falls[-1]
    x,y,_ = line.point(lip+4,.3)
    stone(x,y,low+.2,(1.5,1.05,high-low+.35),float(np.arctan2(*line.along[lip][::-1])),MOSSY)


def river(scene,basin,mats,rocks):
    group = collection('14  |  South Tarn falls',scene.collection)
    line = Course()
    old = dig(basin,line)
    cleared = settle(scene,basin,line,old)
    boulders(group,basin,line,rocks)
    sections = rows(line)
    stream = water(0,line,sections).emit(group,'River | snowmelt & upper fall',mats['foam'],CENTER)
    stream.visible_shadow = False
    count = round(PERIOD*scene.render.fps)//STEP
    cycle(stream,'Flow',[water(i*STEP/scene.render.fps,line,sections).v for i in range(1,count+1)],STEP)
    print(f'{line.s[-1]:.0f} m river with {len(LEDGES)} falls in the gully and a {line.bed[line.lip]-line.bed[line.foot]:.1f} m '
          f'upper fall. {cleared} plants and stones made way.')
