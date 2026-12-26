"""Trout, char and dace. Some circle at home, others tour the river and both lakes.

Each fish follows a closed route at a constant speed. Residents loop within the
70-second flight. Travelers share one tour of the whole valley, which takes far
longer, so they carry on from wherever the timeline or the browser clock is.
Schools swim in a cluster, and string out only to slip through a narrow gap.
"""
from collections import namedtuple
from heapq import heappop, heappush
from math import atan2, ceil, cos, hypot, sin, sqrt, tau
from random import Random

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.noise import noise

from .geometry import Mesh, UP, blend, collection, cycle, place, tint
from .terrain import CHANNEL, river, shore

FLIGHT = 70  # Seconds. Residents repeat within this.
STEP = 2     # Frames per tail key
CRUISE = 1.05  # Metres per second on the tour
SQUEEZE = .31  # Room for a traveler 16 cm to the side, with its sway and half its width
WIDE = 1.1    # Metres from the route to the edge of the widest school in open water
REACH = 3,3   # Half the length of the longest school there, and what a narrow gap adds
FUNNEL = .08  # Change of width per metre as a school draws in or spreads out
# Northbound travelers pass over the southbound ones, and both over the residents.
# Deeper lanes than these are blocked by boulders between the bridge and the tarn.
NORTH_DEPTH,SOUTH_DEPTH,HOME_DEPTH = .28,.5,.87
# Up the east side of the water and back down the west.
TOUR = [(-15,-152),(20,-78),(1.4,0),(12,55),(38.5,97),(17,133),(10,170),(1,178),
        (-6,168),(-1,142),(-22,121),(-43,122),(-48,115),(-41,108),(-25,100),(1,55),(17,-78),(-43,-140),
        (-41,-150),(-31,-159),(-33,-179),(-27,-183),(-20,-174)]

# Length in metres, seconds per tail beat and pigments for the back, flank,
# belly and fins. Pale backs stand out against the blue bed from above.
Kind = namedtuple('Kind','length beat back flank belly fins')
KINDS = {
    'golden trout': Kind((.68,.95),1,'ffb834','ff8a26','ffe2a0','f2542c'),
    'red char': Kind((.62,.88),1,'ff6a48','ff9a62','ffd9b8','fff1dc'),
    'rainbow trout': Kind((.62,.9),1,'d6dd8e','ffb0ae','f7efe2','eeb27a'),
    'silver dace': Kind((.38,.5),2/3,'e6f4f2','f4fbf5','ffffff','f0b06c'),
}
SHOALING = ('silver dace','silver dace','red char','golden trout')
# A school shares a phase. Ahead and string are fractions of the route, side is in metres.
Swimmer = namedtuple('Swimmer','kind phase ahead string side depth length sway period shift')
# Evenly spaced points, each with the share of WIDE that is free there, and seconds per lap.
Route = namedtuple('Route','line room period')


def bend(points,t):
    """A wave that grows from the gills to the tail. t runs from 0 to 1 per beat."""
    return [p+Vector((0,(.012+.13*(.5-p.x)**2)*sin(tau*t-4.6*(.5-p.x)),0)) for p in points]


def body(kind,seed):
    """One metre long, nose at +X. Diamond sections, a forked tail and swept fins."""
    m = Mesh()
    m.rng = r = Random(seed)
    small = kind.beat<1
    rows = ([(.33,.05,.062),(.06,.074,.092),(-.3,.02,.027)] if small else
            [(.35,.062,.07),(.12,.088,.112),(-.13,.066,.088),(-.35,.02,.032)])
    nose = m.point((.5,0,-.006))
    previous = None
    for i,(x,w,h) in enumerate(rows):
        row = [m.point(p) for p in ((x,0,h),(x,w,.004),(x,0,-h*.92),(x,-w,.004))]
        for j in range(4):
            back = j in (0,3)
            color = blend(kind.back if back else kind.flank,kind.flank if back else kind.belly,.18+.22*i)
            color = color*r.uniform(.94,1.04)
            a,b = row[j],row[(j+1)%4]
            if previous:
                c,d = previous[(j+1)%4],previous[j]
                m.face((d,b,a),color)
                m.face((d,c,b),color*.97)
            else:
                m.face((nose,b,a),color*.93)
        previous = row
    m.face(previous,kind.flank)

    def fin(front,back,tip,thickness):
        """A sliver with four faces, thickest at the back of its root."""
        front,back,tip = Vector(front),Vector(back),Vector(tip)
        side = (back-front).cross(tip-front).normalized()*thickness/2
        a,b,c,d = (m.point(p) for p in (front,tip,back+side,back-side))
        for f in ((a,c,b),(a,b,d),(a,d,c),(b,c,d)):
            m.face(f,tint(kind.fins)*r.uniform(.92,1.05))

    x = rows[-1][0]
    for s in (-1,1):
        fin((x+.04,0,s*.012),(x-.07,0,-s*.012),(-.5,0,s*.115),.016)
    if not small:
        fin((.1,0,.09),(-.1,0,.075),(-.06,0,.178),.016)
        for s in (-1,1):
            fin((.25,s*.055,-.03),(.16,s*.06,-.04),(.09,s*.185,-.062),.016)
    return m


def submerged(scene):
    """Everything solid that reaches below the water, as one surface."""
    bpy.context.view_layer.update()
    points,faces = [],[]
    for obj in scene.objects:
        if (obj.type!='MESH' or not obj.data.polygons or obj.find_armature()
                or obj.name.startswith(('Mirror Lake','Watershed','Fish |','Cumulus'))):
            continue
        matrix = obj.matrix_world
        corners = [matrix@Vector(c) for c in obj.bound_box]
        if min(c.z for c in corners)>-.05 or min(shore(c.x,c.y) for c in corners)>1:
            continue
        base = len(points)
        points.extend(matrix@v.co for v in obj.data.vertices)
        faces.extend(tuple(base+i for i in p.vertices) for p in obj.data.polygons)
    return BVHTree.FromPolygons(points,faces)


class Water:
    """Room to swim, away from the bed, rocks, piles and hulls."""
    def __init__(self,bed,props):
        self.solids = bed,props

    def gap(self,p):
        """Metres to the nearest of them, up to 1.5 in open water. Zero on land."""
        if shore(p.x,p.y)>=0:
            return 0
        return min((hit[3] for tree in self.solids if (hit := tree.find_nearest(p,1.5))[0]),default=1.5)


def resample(points,count):
    """Evenly spaced points around a closed line."""
    ends = points[1:]+points[:1]
    lengths = [(b-a).length for a,b in zip(points,ends)]
    total = sum(lengths)
    result,i,start = [],0,0
    for k in range(count):
        s = total*k/count
        while s>start+lengths[i]:
            start += lengths[i]
            i += 1
        result.append(points[i].lerp(ends[i],(s-start)/lengths[i]))
    return result,total


def tour(water,room):
    """The easiest way around TOUR on a half-metre grid, then relaxed into a smooth line."""
    gaps = {}

    def depth(north):
        return NORTH_DEPTH if north else SOUTH_DEPTH

    def cost(cell,north):
        x,y = cell[0]/2,cell[1]/2
        if (cell,north) not in gaps:
            gaps[cell,north] = water.gap(Vector((x,y,-depth(north))))
        gap = gaps[cell,north]
        if gap<SQUEEZE+.06:
            return None
        center,half = river(y)
        # Keep to the right where the two directions share the river.
        side = (x-center)/max(half,1)*(1 if north else -1)
        wander = noise((x*.07,y*.07,3.1 if north else 8.4),noise_basis='PERLIN_NEW')
        return 1+1.6*max(0,.28-side)+3/gap+1.1*max(0,wander)

    def leg(a,stop,north,within):
        """Cells from a to any within reach of the stop, which may itself be cut off."""
        best,came,todo = {a:0},{},[(0,a)]
        while todo:
            d,cell = heappop(todo)
            if hypot(cell[0]/2-stop[0],cell[1]/2-stop[1])<=within:
                line = [cell]
                while line[-1]!=a:
                    line.append(came[line[-1]])
                return line[::-1]
            if d>best[cell]:
                continue
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    near = cell[0]+dx,cell[1]+dy
                    if near==cell or (price := cost(near,north)) is None:
                        continue
                    e = d+price*hypot(dx,dy)
                    if e<best.get(near,1e9):
                        best[near],came[near] = e,cell
                        heappush(todo,(e,near))
        raise RuntimeError(f'No way through the water from {a} to {stop}')

    x,y = TOUR[0]
    cells = [(round(2*x)+i,round(2*y)+j) for i in range(-8,9) for j in range(-8,9)]
    start = cell = min((c for c in cells if cost(c,True) is not None),key=lambda c: hypot(c[0]/2-x,c[1]/2-y))
    line = []
    for (_,y),stop in zip(TOUR,TOUR[1:]+[None]):
        north = (stop or TOUR[0])[1]>y
        cells = leg(cell,stop or (start[0]/2,start[1]/2),north,3 if stop else 0)
        line += [Vector((u/2,v/2,-depth(north))) for u,v in cells[:-1]]
        cell = cells[-1]
    # Smooth the corners, but give up room only where there is plenty.
    nudges = [Vector((.05*cos(tau*i/8),.05*sin(tau*i/8),0)) for i in range(8)]
    room_at = [water.gap(p) for p in line]
    for _ in range(170):
        n = len(line)
        for i,p in enumerate(line):
            middle = (line[i-1]+line[(i+1)%n])/2
            for ease in (.6,.2):
                q = p.lerp(middle,ease)
                gap = water.gap(q)
                if gap>=min(room,room_at[i]):
                    line[i],room_at[i] = q,gap
                    break
            else:
                # Held up by a rock. Edge towards the middle of the passage.
                q = max((p+d for d in nudges),key=water.gap)
                if water.gap(q)>room_at[i]:
                    line[i],room_at[i] = q,water.gap(q)
    line,length = resample(line,round(length_of(line)/.6))
    # Cut corners shorten some steps. Even them out, since Blender goes by distance.
    for _ in range(5):
        line,length = resample(line,len(line))
    tight = [(round(p.x,1),round(p.y,1),round(water.gap(p),2)) for p in line if water.gap(p)<SQUEEZE]
    assert not tight, ('The tour is too tight',tight)
    return line,length


def home(r,water,room,radius,taken):
    """A wandering ring somewhere at random with room to swim."""
    for _ in range(6000):
        y = r.uniform(CHANNEL[0][0]+8,CHANNEL[-1][0]-10)
        center,half = river(y)
        # Accept in proportion to the width, for an even spread over the area.
        if r.random()*52>half:
            continue
        x = center+r.uniform(-1,1)*half
        size = r.uniform(*radius)
        if any(hypot(x-u,y-v)<1.45*(size+other)+1.2 for u,v,other in taken):
            continue
        a,b,turn = (r.uniform(0,tau) for _ in range(3))
        stretch = r.uniform(.62,.95)
        ring = []
        for i in range(90):
            t = tau*i/90
            d = size*(1+.13*sin(2*t+a)+.07*sin(3*t+b))
            u,v = d*cos(t),d*stretch*sin(t)
            ring.append(Vector((x+u*cos(turn)-v*sin(turn),y+u*sin(turn)+v*cos(turn),-HOME_DEPTH)))
        if r.random()<.5:
            ring.reverse()
        if min(water.gap(p) for p in ring)<room:
            continue
        taken.append((x,y,size))
        line,length = resample(ring,max(24,round(length_of(ring)/.35)))
        return line,length
    raise RuntimeError('No room left for a resident fish')


def length_of(points):
    return sum((a-b).length for a,b in zip(points,points[1:]+points[:1]))


def leeway(water,line,length):
    """The share of WIDE that a school may fill as its middle passes each point."""
    n,step = len(line),length/len(line)
    free = []
    for i,p in enumerate(line):
        a,b = p-line[i-2],line[(i+2)%n]-p
        side = UP.cross(a+b).normalized()
        # The inner fish would stall in a bend tighter than twice their offset.
        room = min(WIDE,.5*(a+b).length/2/max(a.angle(b),1e-6))
        for s in (-1,1):
            d = 0
            while d<room+.05 and water.gap(p+side*s*(d+.05))>.2:
                d += .05
            room = min(room,d-.05)
        free.append(max(0,room)/WIDE)
    # Everyone has to fit, from the first fish to the last.
    room = []
    for i in range(n):
        share = 1
        for k in range(ceil(sum(REACH)/step)+1):
            tight = min(free[i-k],free[(i+k)%n])
            if tight<share and k*step<=REACH[0]+REACH[1]*(1-share)**2:
                share = tight
        room.append(share)
    for _ in range(2):
        for i in range(n):
            room[i] = min(room[i],room[i-1]+FUNNEL*step)
        room.reverse()
        for i in range(n):
            room[i] = min(room[i],room[i-1]+FUNNEL*step)
        room.reverse()
    return room


def school(r,name,count,phase,route,deep):
    """A rounded cluster that turns into a staggered line as the room runs out."""
    size = r.uniform(*KINDS[name].length)
    apart,abreast = 1.08*size,.2+.28*size
    line = [(i-(count-1)/2)*.95*size for i in range(count)]
    best,spots = 0,None
    # Keep the arrangement with the most space between neighbors at any width.
    for _ in range(300):
        long,wide,tried = .27*size*count,min(WIDE,1.2*size),[]
        while len(tried)<count:
            a,q = r.uniform(0,tau),sqrt(r.random())
            s,side = long*q*cos(a),wide*q*sin(a)
            if any(((s-u)/apart)**2+((side-v)/abreast)**2<1 for u,v in tried):
                long *= 1.002
                continue
            tried.append((s,side))
        tried.sort()
        space = 9
        for share in (.18,.24,.3,.36,.42,.5,.6,.8,1):
            now = [(s+(t-s)*(1-share)**2,side*share) for (s,side),t in zip(tried,line)]
            space = min([space]+[hypot((a[0]-b[0])/apart,(a[1]-b[1])/abreast)
                                 for i,a in enumerate(now) for b in now[:i]])
        if space>best:
            best,spots = space,tried
    return [swimmer(r,name,phase%1,side,r.uniform(-deep,deep),size*r.uniform(.88,1.1),s/route,(t-s)/route)
            for (s,side),t in zip(spots,line)]


def swimmer(r,name,phase,side,z,length,ahead=0,string=0):
    return Swimmer(name,phase,ahead,string,side,z,length,r.uniform(.03,.07),r.choice((7,10,14)),r.random())


def shoals(water):
    """Every route by name, with the fish on it."""
    r = Random(2207)
    line,length = tour(water,.8)
    travelers = []
    # Four schools and ten solitary fish, spaced out so that none overlap.
    slots = [(i+r.uniform(-.22,.22))/14 for i in range(14)]
    for i,phase in enumerate(slots):
        if i%4==1:
            name = ('silver dace','golden trout','silver dace','red char')[i//4]
            travelers += school(r,name,r.randint(8,11),phase,length,.015)
        else:
            name = r.choice(('golden trout','red char','rainbow trout'))
            travelers.append(swimmer(r,name,phase%1,r.uniform(-.15,.15),r.uniform(-.015,.015),
                                     r.uniform(*KINDS[name].length)))
    routes = [('Tour',Route(line,leeway(water,line,length),length/CRUISE),travelers)]
    taken = []
    for i in range(36):
        together = i<13
        room = .74 if together else .42
        line,length = home(r,water,room,(2.6,5.2) if together else (1.4,4.2),taken)
        period = FLIGHT/max(1,round(FLIGHT*r.uniform(.42,.7)/length))
        phase = r.random()
        if together:
            name = SHOALING[i%len(SHOALING)]
            fish = school(r,name,r.randint(7,13),phase,length,.08)
        else:
            name = r.choice(('golden trout','red char','rainbow trout'))
            fish = [swimmer(r,name,phase,0,0,r.uniform(*KINDS[name].length))]
        routes.append((f'Home {i+1:02}',Route(line,leeway(water,line,length),period),fish))
    return routes


def locate(route,fish,seconds):
    """Position and heading of a fish. src/fish.js repeats this calculation."""
    line,room,period = route
    n = len(line)
    # The room around the middle of the school sets its shape.
    s = (seconds/period+fish.phase)%1*n
    i,mix = int(s)%n,s%1
    share = room[i]+(room[(i+1)%n]-room[i])*mix
    s = (seconds/period+fish.phase+fish.ahead+fish.string*(1-share)**2)%1*n
    i,mix = int(s)%n,s%1
    a,b = line[i],line[(i+1)%n]
    before,after = line[i-1],line[(i+2)%n]
    ahead = (b-before).normalized().lerp((after-a).normalized(),mix).normalized()
    side = fish.side*share+fish.sway*sin(tau*(seconds/fish.period+fish.shift))
    p = a.lerp(b,mix)+UP.cross(ahead)*side+UP*fish.depth
    return p,atan2(ahead.y,ahead.x)


def path(group,name,route):
    data = bpy.data.curves.new(f'Fish route | {name}','CURVE')
    data.dimensions,data.twist_mode,data.use_path = '3D','Z_UP',True
    spline = data.splines.new('POLY')
    spline.points.add(len(route.line)-1)
    for point,p,share in zip(spline.points,route.line,route.room):
        point.co,point.radius = (*p,1),share
    spline.use_cyclic_u = True
    data['Period'] = route.period
    obj = place(group,data)
    obj.hide_render = True
    return obj


def funnel(obj,name,route,phase,fps):
    """Key the room around a school as a property of its route, lap after lap."""
    n = len(route.line)
    first = ceil(phase*n)
    # Straight stretches need no keys between their ends.
    keys = [((k/n-phase)*route.period*fps+1,route.room[k%n]) for k in range(first,first+n+1)
            if k in (first,first+n) or abs(route.room[(k-1)%n]+route.room[(k+1)%n]-2*route.room[k%n])>1e-6]
    obj[name] = 1.0
    obj.keyframe_insert(f'["{name}"]',frame=keys[0][0])
    curve = next(c for c in obj.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
                 if c.data_path==f'["{name}"]')
    curve.keyframe_points.add(len(keys)-1)
    for point,key in zip(curve.keyframe_points,keys):
        point.co,point.interpolation = key,'LINEAR'
    curve.update()
    curve.modifiers.new('CYCLES')


def fish(scene,basin,mat):
    """Release the fish into the finished valley. They draw from their own seeds."""
    routes = shoals(Water(basin.surface,submerged(scene)))
    group = collection('20  |  Fish',scene.collection)
    fps = scene.render.fps
    meshes = {}
    for i,(name,kind) in enumerate(KINDS.items()):
        # Two copies half a beat apart keep a school from wagging in unison.
        for j in range(2):
            m = body(kind,70+i)
            keys = round(kind.beat*fps/STEP)
            rest = m.v
            m.v = bend(rest,j/2)
            data = m.data(f'Fish | {name} {j+1}',mat)
            host = bpy.data.objects.new(data.name,data)
            cycle(host,'Swim',[bend(rest,j/2+k/keys) for k in range(1,keys+1)],STEP)
            bpy.data.objects.remove(host)
            meshes[name,j] = data
    count = 0
    for name,lap,swimmers in routes:
        route,period = path(group,name,lap),lap.period
        phases = sorted({f.phase for f in swimmers})
        for i,phase in enumerate(phases):
            funnel(route,f'Room {i+1}',lap,phase,fps)
        for f in swimmers:
            obj = place(group,meshes[f.kind,count%2],(0,f.side,f.depth),f.length)
            count += 1
            follow = obj.constraints.new('FOLLOW_PATH')
            follow.target = route
            follow.use_fixed_location = follow.use_curve_follow = True
            follow.forward_axis,follow.up_axis = 'FORWARD_X','UP_Z'
            travel = follow.driver_add('offset_factor').driver
            travel.expression = f'((frame - 1) / {period*fps} + {f.phase+f.ahead} + {f.string} * (1 - room) * (1 - room)) % 1'
            sway = obj.driver_add('location',1).driver
            for driver in (travel,sway):
                room = driver.variables.new()
                room.name = 'room'
                room.targets[0].id = route
                room.targets[0].data_path = f'["Room {phases.index(f.phase)+1}"]'
            sway.expression = f'{f.side} * room + {f.sway} * sin({tau} * ((frame - 1) / {f.period*fps} + {f.shift}))'
            obj['Swim'] = [f.phase,f.ahead,f.string,f.side,f.depth,f.length,f.sway,f.period,f.shift]
    print(f'{count} fish on {len(routes)} routes. The {length_of(routes[0][1].line):.0f} m tour takes {routes[0][1].period/60:.0f} minutes.')


def released(scene):
    """Read the routes back from the scene, for the export and the checks."""
    routes = {o:Route([p.co.xyz for p in o.data.splines[0].points],[p.radius for p in o.data.splines[0].points],o.data['Period'])
              for o in scene.objects if o.name.startswith('Fish route |')}
    found = []
    for obj in scene.objects:
        if 'Swim' in obj:
            route = obj.constraints[0].target
            found.append((obj,route,routes[route],Swimmer(obj.data.name,*obj['Swim'])))
    return found
