"""Snowmelt from a high basin beyond the western ridge. It tumbles down a gully,
winds over the meadow, drops off the upper fall and feeds the pool of the falls.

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

from .geometry import Mesh, UP, blend, collection, cycle, place, smooth
from .nature import dress, stone_kind
from .terrain import cubic
from .waterfall import BROOK, GRAVITY, SITE, PERIOD, fleck

# Easting, northing, water level and half width. The first six are a meltwater
# tarn behind the ridge. The map ends at x = -190, just above the last cascade.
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
CASCADE = 8,15  # Ledges between these two points
OUTLET = 6  # Where the tarn narrows to a stream
LIP = 24  # The upper fall drops from here to the next point
STEP = 2  # Frames per key
CENTER = Vector((-168,-164,0))
STRIDE = .25
RUN = 2.7  # Speed over the lip
UNDER,BANK = .55,.95  # How far the water and the top of the bank lie outside the edge
RISE,SLOPE = .6,.5  # Height of the banks, and their slope into the water and down to a lower meadow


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

        # Breaks in slope. The ground has a row of points at every one.
        breaks = [(marks[i],p[2]) for i,p in enumerate(COURSE)]
        first,last = CASCADE
        fine = np.interp(np.arange(len(plan)),*zip(*breaks))
        top,foot,ledges = COURSE[first][2],COURSE[last][2],8
        steps = []
        for k in range(ledges):
            a,b = (marks[first]+int(np.argmax(fine[marks[first]:]<=top+(foot-top)*(k+e)/ledges)) for e in (0,1))
            steps += [(a,top+(foot-top)*k/ledges),(a+round(.56*(b-a)),top+(foot-top)*(k+.16)/ledges)]
        breaks = breaks[:first]+steps+breaks[last:]
        self.outlet,self.lip = marks[OUTLET],marks[LIP]
        # Rock drops away under the lip and the water leaves it in an arc.
        high,low = COURSE[LIP][2],COURSE[LIP+1][2]
        at = next(i for i,b in enumerate(breaks) if b[0]==self.lip)
        breaks.insert(at+1,(self.lip+4,low))
        self.breaks = [i for i,_ in breaks]
        self.bed = np.interp(np.arange(len(plan)),*zip(*breaks))
        self.level = self.bed.copy()
        t = (self.s-self.s[self.lip])/RUN
        falling = (t>0)&(t<sqrt(2*(high-low)/GRAVITY))
        self.level[falling] = high-GRAVITY*t[falling]**2/2
        self.foot = int(np.nonzero(falling)[0][-1])+1
        self.falling = falling
        drop = np.maximum(0,-np.gradient(self.level,self.s))
        self.steep = np.convolve(drop,np.ones(7)/7,'same')
        # Slip below the surface of the pool instead of ending at an edge.
        end = self.s[-1]-self.s
        self.level -= .62*np.clip(1-end/3.4,0,1)
        speed = 2+2.6*np.sqrt(np.minimum(self.steep,1))
        speed[falling] = RUN
        self.time = np.append(0,np.cumsum(2*np.diff(self.s)/(speed[1:]+speed[:-1])))

        # The water reaches a little way under its banks.
        self.half = np.array([self.reach(np.arange(len(plan)),side,UNDER) for side in (-1,1)])

    def reach(self,i,side,out):
        """How far to go sideways to be this far outside the edge, also where the tarn widens."""
        far = self.width[i]+out
        wide = i<self.outlet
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


RADIUS,SPACING = 6.8,4.2  # Ground replaced on each side, and metres between its sections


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
    (x0,y0),(x1,y1) = line.plan.min(0)-45,line.plan.max(0)+45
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
    for v,e,i in zip(near,edges,at):
        if v not in strip and e<24:
            z = graded(line,*v.co,e,i)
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
    doomed = []
    for obj,edge in zip(objects,line.margin([o.location.xy for o in objects])[0]):
        if edge>36:
            continue
        tall = max(obj.dimensions)>4
        p = obj.location.xy
        # Leave a view of the upper fall from over the tarn.
        if edge<(2.6 if tall else .9) or tall and ((p-lip).length<11 or (p-pool).length<11):
            doomed.append(obj)
            continue
        change = basin.ground(*p)[0]-old(*p)[0]
        if abs(change)>1e-5:
            obj.location.z += change
    for obj in doomed:
        bpy.data.objects.remove(obj)
    return len(doomed)


def rows(line):
    """Closer sections where the water steepens."""
    result,i = [],0
    last = len(line.s)-1
    while i<last:
        result.append(i)
        gap = 2 if line.falling[i] else 4 if line.steep[i]>.45 else 6 if line.steep[i]>.12 else 8
        stop = min([b for b in (*line.breaks,line.foot,last) if b>i])
        i = stop if stop-i<1.5*gap else i+gap
    return result+[last]


def water(seconds,line,sections):
    """Rebuild just the vertex positions at each sample, in a fixed order."""
    m = Mesh()
    r = Random(812)
    phase = seconds/PERIOD
    columns = 11
    previous = None
    for i in sections:
        flow,left,up = line.axes(i)
        fall = line.falling[i]
        rough = min(1,1.4*line.steep[i])
        half = [line.width[i]+.03]*2 if fall else line.half[:,i].tolist()
        a = tau*(phase-line.time[i]/PERIOD)
        center = Vector((*line.plan[i],line.level[i]))-CENTER
        ring = []
        for j in range(columns):
            u = 2*j/(columns-1)-1
            calm = 1-u**4
            ripple = .034*sin(a+2.6*u)+.022*sin(2*a-5*u)+rough*(.075*sin(2*a+7*u)+.06*sin(9*u+.3*i))
            if i in (0,sections[-1]):
                calm,ripple = 1,-.4*u*u  # Both ends stay still, arched and out of sight.
            p = center+left*(half[u>0]*u)+up*ripple*calm
            if fall:
                p += up*(.11*cos(9*u)+.07*sin(22*u)-.24*u**4)+left*.09*u**3*sin(3*a+u)
            elif 0<i<sections[-1]:
                p += flow*r.uniform(-.2,.2)*calm
            ring.append(m.point(p))
        for e in (1,-1):
            ring.append(m.point(center+left*(half[e>0]*e)-up*.5))
        if previous:
            slope = smooth(.1,.9,line.steep[i])
            churn = .5*smooth(16,0,i-line.foot)*(i>=line.foot)+.16*smooth(12,2,sections[-1]-i)
            for j in range(len(ring)):
                q,s,t,v = ring[j-1],ring[j],previous[j],previous[j-1]
                foam = slope*(.46+.1*cos(1.9*j+.6)+.16*sin(.62*i+2.3*j))+churn
                base = blend('1c7a9e','38b0cc',.25+.75*slope)
                for f in ((q,s,t),(q,t,v)):
                    m.face(f,blend(base*r.uniform(.93,1.07),'e5fcff',foam+r.uniform(-.09,.14)*(1+slope)))
        else:
            m.face(ring,'277891')
        previous = ring
    m.face(ring[::-1],'277891')

    # White crests ride the current for one period, growing and shrinking
    # at the ends of their run. Most gather on the cascades and the fall.
    weight = np.cumsum(.05+np.minimum(line.steep,1.2)*(line.plan[:,0]>-214)+.16*(line.plan[:,0]>-190)+.7*line.falling)
    for k in range(240):
        start = line.time[int(np.searchsorted(weight,r.random()*weight[-1]))]
        t = (phase+r.random())%1
        i = min(int(np.searchsorted(line.time,start+PERIOD*t)),len(line.s)-10)
        flow,left,up = line.axes(i)
        white = min(1,1.3*line.steep[i])
        size = .16+.84*smooth(0,.2,t)*smooth(1,.8,t)  # The web export keeps 4 mm steps.
        p = line.point(i,r.uniform(-.86,.86),0)-CENTER+up*(.05+.12*white)
        fleck(m,p,flow*(r.uniform(.2,.4)+.3*white)*size,left*r.uniform(.07,.17)*size,up*.07*size,
              blend('8fdcec','ffffff',.35+.65*r.random()))

    foot = line.foot
    flow,left = Vector((*line.along[foot],0)),Vector((*line.left[foot],0))
    impact = line.point(foot)-CENTER
    impact.z = line.bed[foot]
    half = line.width[line.lip]
    for k in range(34):
        a = tau*(phase*3+r.random())
        p = impact+left*r.uniform(-1.04,1.04)*half+flow*r.uniform(-.7,.9)+UP*(.05+.09*sin(a))
        fleck(m,p,UP*(.3+.11*cos(a)),left*r.uniform(.34,.85),flow*r.uniform(.35,.8),
              blend('74d6e4','ffffff',r.random()))
    for k in range(44):
        t = (phase*2+r.random())%1
        p = impact+left*r.uniform(-1,1)*half
        p += (left*r.uniform(-1.1,1.1)+flow*r.uniform(-.4,2.2))*t
        p.z += 4*t*(1-t)*r.uniform(.5,1.1)-.1
        size = r.uniform(.036,.105)
        fleck(m,p,UP*size*1.38,left*size,flow*size,blend('b4edf5','ffffff',r.random()))
    for k in range(2):
        t = (phase+k/2)%1
        for j in range(11):
            a = (j-5)*.24+r.uniform(-.05,.05)
            out = flow*cos(a)+left*sin(a)
            p = impact+left*sin(a)*half*.8+out*(.6+3.2*t+r.uniform(-.17,.17))+UP*(-.13+.19*sin(tau*t/2))
            fleck(m,p,UP*.085,UP.cross(out)*r.uniform(.26,.8),out*r.uniform(.08,.21),
                  blend('56b4cd','c4eff3',r.random()))
    return m


def boulders(group,basin,line,rocks):
    """Worn stones along the banks and a broken cliff on both sides of the fall."""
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
        clear = not -10<i-line.lip<30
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

    lip,foot = line.lip,line.foot
    high,low = line.bed[lip],line.bed[foot]
    heading = float(np.arctan2(*line.along[lip][::-1]))
    for u,s in ((-.44,.78),(.6,.62)):
        x,y,z = line.point(lip-2,u)
        stone(x,y,z-.08,(s*1.1,s*1.2,s*1.05))
    for side in (-1,1):
        for k in range(3):
            for back in range(2 if k<2 else 1):
                z = low+(high-low)*(k+.12)/2.2
                out = line.width[lip]+1.3+2.4*back+r.uniform(-.05,.45)+.3*(2-k)
                x,y = line.plan[lip]+line.left[lip]*side*out+line.along[lip]*(.5-.55*k+r.uniform(-.4,.6)-.9*back)
                h = (high-low)/2*r.uniform(.62,.85)
                stone(x,y,min(z-.35*h,bedded(x,y,2)-.1*h if back else basin.ground(x,y)[0]+.5*h),(r.uniform(1.6,2.3),r.uniform(1.6,2.2),h),heading+r.uniform(-.4,.4))
        for _ in range(4):
            i = foot+r.randint(-2,24)
            x,y = line.plan[i]+line.left[i]*side*(line.width[i]+r.uniform(-.2,1.2))
            s = r.uniform(.6,1.35)
            stone(x,y,low+.1,(s*1.2,s,s*.9))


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
    print(f'{line.s[-1]:.0f} m river with a {line.bed[line.lip]-line.bed[line.foot]:.1f} m upper fall. '
          f'{cleared} plants and stones made way.')
