"""A continuous, triangulated watershed. Metres, +Z up, water level 0."""
import json
from functools import cache
from math import cos, sin, atan2, ceil, floor, hypot, tau
from pathlib import Path
from random import Random

from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from mathutils.noise import noise

from .geometry import Mesh, blend, clamp, smooth

WATER = json.loads(Path(__file__).with_name('water.json').read_text())

# South tarn, narrows, footbridge, delta, north lake. Each section is
# (northing, easting of channel, half width), all in world space.
CHANNEL = [
    (-203,-22,0), (-188,-26,15), (-159,-32,31), (-132,-26,24),
    (-109,-13,12), (-93,6,8), (-78,20,6), (-63,17,7), (-47,-6,6),
    (-35,-12,5), (-21,-4,5.8), (-14,2,4.8), (-7,1,4.1), (0,0,4.1),
    (6,.4,4.4), (16,-4,5), (25,-13,6.3), (34,-16,7.2), (46,-7,9),
    (55,6,14), (68,9,27), (82,13,35), (97,2,42), (113,-9,51),
    (132,-12,46), (145,-7,34), (156,1,32), (170,6,25), (191,9,12), (211,17,0)
]
ISLANDS = [(16,97,11,15),(-27,130,9,6),(-41,-163,7,11),
           (-17,147,14,8),(30,149,9,12)]
POINT = Vector((10,110.5,.32))
WEST = [(-195,-104),(-155,-96),(-127,-68),(-116,-44),(-89,-40),(-73,-25),
        (-59,-27),(-43,-19),(-36,-9),(-24,-5),(-16,-.4),(-10,0),(-5.7,0)]
EAST = [(5.7,0),(8,0),(11,.9),(14,2.1),(16.9,4.6),(17.5,7.6)]
WELL = [(14,2.1),(17.6,2.1),(20,2.75),(22.5,3.15)]
LANES = [(WEST,1.05),(EAST,.96),(WELL,.56)]

# Centre lines from the existing lanes. The gate is centred on (27.3, 6.3).
CART = [(-43,-19),(-43.8,-16.8),(-46.3,-14.7),(-47,-11.8),(-48.9,-9.2)]
FOOT = [(18.3,2.22),(20,.76),(23.1,.31),(25.5,1.31),(26,4.6),(27.3,6.3),
        (30.6,7.25),(32,9.3),(31.6,13.6),(30,17.6),(29.5,20.4),(26,22.35),
        (20.3,21.9),(15,23.4),(10,22.7),(6,23.8),(2.6,26.8),(1.6,30.5),
        (-1.95,33.4),(-3.1,35.7),(-2.85,38.6)]
LANDING = (-7.95,34.35,.54)  # Landward end of the deck
FORK = [(-2.27,33.77),(-3.68,34.85),(-4.93,34.98),(-6.85,34.4),LANDING[:2]]
# Level ground for the feet, wheels, stumps and hive stands. The rim blends
# back into the hills before reaching the water or the original roads.
BELL = (35,11.5,2.85)
BEND = (-49,-7,8.8)
BENCH = (-2.8,39,1.62)
EMBER = (2,-124,1.46)
HONEY = (70,22,6.7)
SITES = [(BELL,3.42),(BEND,3.75),(BENCH,1.95),(EMBER,2.85),(HONEY,4.5)]


def cubic(a,b,c,d,t):
    return b + .5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)))


def samples(points, step):
    pts = [Vector(p) for p in points]
    for i,(b,c) in enumerate(zip(pts,pts[1:])):
        a, d = pts[max(i-1,0)], pts[min(i+2,len(pts)-1)]
        n = max(2,round((b-c).length/step))
        for j in range(n):
            yield cubic(a,b,c,d,j/n)
    yield pts[-1]


def trails(add,lanes):
    """Constrain both wheel ruts, the footpath and a strip of grazed turf."""
    r = Random(713)
    ends = {}
    cropped = [(33.6,10.83),(33.7,11.7),(34.4,12.72),(34.4,14.22)]
    for line,offset,width in [(CART,-.51,.21),(CART,.51,.21),(FOOT,0,.52),(cropped,0,.73)]:
        pts = list(samples(line,.83))
        left,right = [],[]
        for i,p in enumerate(pts):
            d = (pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            side = Vector((-d.y,d.x))
            w = width*(.46+.54*smooth(0,2.6,(pts[-1]-p).length))
            left.append(add(p+side*(offset+w*r.uniform(.78,1.18))))
            right.append(add(p+side*(offset-w*r.uniform(.78,1.18))))
        ends[len(lanes)] = pts[-1],line is cropped
        lanes.append(right+left[::-1])
    for (x,y,z),radius in SITES:
        for scale in (.64,1,1.35,1.85):
            for i in range(17):
                a = tau*(i+r.uniform(-.22,.22))/17
                add((x+scale*radius*cos(a),y+scale*radius*sin(a)))
    return ends


def landing_path(add,lanes):
    """Overlap the main path at the fork and fan out at the timber sill."""
    pts = list(samples(FORK,.56))
    left,right = [],[]
    for i,p in enumerate(pts):
        d = (pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        side = Vector((-d.y,d.x))
        w = .43+.23*smooth(1.45,0,(pts[-1]-p).length)
        left.append(add(p+side*(w+.044*sin(i*2))))
        right.append(add(p-side*(w+.037*cos(i*2.7))))
    lanes.append(right+left[::-1])
    # Hold both corners of the abutment even on the sloping beach.
    x,y,_ = LANDING
    for s in (-1,1):
        for dx in (-.17,.18):
            add((x+dx,y+s*.85))


def grade(x,y,*,original=False):
    dist = shore(x,y,original=original)
    if not original and x<0 and setback(y) and dist>3:
        # Rejoin the old hillside above the treeline of the cut.
        dist += (shore(x,y,original=True)-dist)*smooth(3,14,dist)
    z = altitude(x,y,dist)
    if dist>0:
        u,v,h = LANDING
        if not original and u-.85<x<u+5.8 and abs(y-v)<1.85:
            # A gentle descent from the fork, with a level seat just below
            # the last board. Feather the shoulders into the existing turf.
            dx = x-u
            fall = h-.038+.115*max(0,dx)
            weight = smooth(-.85,-.16,dx)*smooth(5.8,4.6,dx)
            z += (fall-z)*weight*smooth(1.85,.86,abs(y-v))*smooth(0,.36,dist)
        for site,radius in SITES:
            u,v,h = site
            d = hypot(x-u,y-v)/radius
            # More room to cut back into the steep east face above the trough.
            edge = 2+smooth(u,u+5,x) if site==BELL else 2
            if d<edge:
                return z+(h-z)*smooth(edge,1,d)*smooth(.2,1.3,dist)
    return z


def channel(y):
    """Original channel, also used to seed the valley's scatter."""
    if y <= CHANNEL[0][0] or y >= CHANNEL[-1][0]:
        return (CHANNEL[0 if y<0 else -1][1], -abs(y-(CHANNEL[0 if y<0 else -1][0])))
    for i, (y1,x1,w1) in enumerate(CHANNEL[1:]):
        if y <= y1:
            y0,x0,w0 = CHANNEL[i]
            _,xp,wp = CHANNEL[max(i-1,0)]
            _,xn,wn = CHANNEL[min(i+2,len(CHANNEL)-1)]
            t = (y-y0)/(y1-y0)
            x = cubic(xp,x0,x1,xn,t)
            w = cubic(wp,w0,w1,wn,t)
            ripple = (.41*sin(.74*y)+.58*sin(.31*y)+.22*cos(1.3*y))
            return x, w + ripple*smooth(2,14,abs(y))*clamp(w/5)


def setback(y):
    """Western bank cut, easing into the narrows and the mouth of the lake."""
    return 7.45*smooth(17,32,y)*smooth(65,35,y)


def river(y):
    center,width = channel(y)
    half = setback(y)*.5
    return center-half,width+half


def bank_x(x,y):
    """Carry the old shingle and treeline back with the bank, fading inland."""
    cut = setback(y)
    if not cut:
        return x
    center,width = channel(y)
    if x>=center:
        return x
    return x-cut*smooth(19,3,center-width-x)


def shore(x,y,*,original=False):
    center, width = channel(y) if original else river(y)
    dist = abs(x-center)-width
    for a,b,w,h in ISLANDS:
        dist = max(dist, (1-hypot((x-a)/w,(y-b)/h))*min(w,h))
    # Low shingle spit at the north end of Mirror Island.
    dist = max(dist, 3.4-hypot(x-POINT.x,(y-109)*.86))
    return dist


def ridges(x,y):
    # Two broken chains. The faces and backs share the same height field.
    u = x + 9*sin(y*.066) + 4*cos(x*.18+y*.09)
    v = y + 8*cos(x*.053) + 3*sin(y*.24-x*.12)
    high = 0
    for a,b,h,w,angle in PEAKS:
        dx,dy = (u-a)/w,(v-b)/w
        if abs(dx)>1.55 or abs(dy)>1.55:
            continue
        t = atan2(dy,dx)+angle
        radius = hypot(dx,dy)*(.99+.14*cos(t*5)+.085*sin(9*t))
        high = max(high,h*(1-radius))
    return high


def mountain_chain():
    r = Random(91)
    for j,(n,radius) in enumerate([(21,296),(29,434)]):
        for k in range(n):
            a = (k+r.uniform(-.31,.31))*tau/n
            d = radius+r.uniform(-32,29)
            h = r.uniform(42,109) if not j else r.uniform(76,164)
            # Low passes at the two ends of the watershed.
            h *= .49+.51*smooth(.035,.41,abs(cos(a)))
            yield cos(a)*d*1.08, sin(a)*d, h, r.uniform(82,146), a


PEAKS = tuple(mountain_chain())

# The north fork opens into a V-shaped pass. Stagger the spurs in depth
# so that the silhouettes separate when flying over the island.
SPURS = [
    (-61,248,30,42),(-30,240,23,29),(-24,292,26,35),(-3,345,23,28),
    (-74,384,59,52),(-42,377,39,49),(-11,441,26,42),(8,485,21,31),
    (65,233,21,34),(54,277,21,37),(39,307,15,21),(53,368,33,23),
    (103,390,60,55),(125,405,55,61),(82,409,41,39),(65,480,39,37),
    (18,493,24,32),(-16,396,33,40),(7,302,13,18),
]


def pass_height(x,y):
    d = y-102
    lateral = abs(x-10-.072*d)
    z = .011*d + min(.23*d,.29*lateral)*(.67+.18*cos(.09*y+.05*x))
    for a,b,h,w in SPURS:
        u,v = x-a,(y-b)*.79
        t = atan2(v,u)
        slope = hypot(u,v)*(1+.16*sin(5*t+b)+.1*cos(8*t+a))
        z = max(z,h*(1-slope/w))
    return z*(1+.055*sin(x*1.4+y*.29)+.052*sin(y*.48-x*.55))*(
        .37+.63*smooth(.004,.084,lateral/d))


def altitude(x,y,dist):
    r = hypot(x*.91,y)
    # A graded building site and shallow approaches at both bridgeheads.
    pad = smooth(27,10,hypot(x-19,y-9))
    bank = .91 + .11*sin(x*.65+y*.23) + .14*cos(y*.32)
    waves = (2.8*sin(x*.062+y*.039) + 2*cos(y*.104-.024*x)
             + 1.12*cos(x*.17-y*.08)+.6*sin(x*.22+y*.2))
    upland = 3.5 + .047*r + waves + smooth(56,197,r)*(
        8+6*sin(.05*x-.02*y)+5*cos(.033*y+.03*x)+3*sin(.16*y-.13*x))
    peak = 0
    if r>122:
        peak = ridges(x,y)*smooth(122,205,r)*smooth(2,59,dist)
    z = bank + max(.4, upland)*smooth(2,36,dist) + peak
    if y>138:
        saddle = smooth(138,181,y)*smooth(.88,.46,abs(x-10)/(y-102))
        z += (bank+pass_height(x,y)*smooth(1,18,dist)-z)*saddle
    z += .22*sin(x*.72+y*.8)*smooth(22,53,r)
    z = z*(1-pad) + 1.32*pad
    z += (1.02-z)*smooth(11,6,abs(x))*smooth(5,1,abs(y))
    z += (.19-z)*smooth(6,2.8,hypot(x-POINT.x,y-POINT.y))
    if dist < 0:
        return max(-4,.54*dist)
    return z * min(1, .49*dist**.77 + .06*dist)


def summit_colors(vertices,faces):
    """Sample snow and ridge exposure at shared vertices, for flat face tints."""
    slopes = [Vector() for _ in vertices]
    for i,j,k in faces:
        # Area weighting keeps narrow slivers from tipping a whole slope.
        a,b,c = vertices[i],vertices[j],vertices[k]
        normal = (b-a).cross(c-a)
        for index in (i,j,k):
            slopes[index] += normal

    for (x,y,z),normal in zip(vertices,slopes):
        normal.normalize()
        line = z+11*sin(x*.052-y*.043)+14*normal.z
        snow = smooth(76,100,line)
        frost = rose = 0
        if y>173:
            # The lower spurs above the north fork catch snow and the
            # last light on their east faces. Fade into the outer chain.
            flank = abs(x-10)/(y-102)
            frost = smooth(.76,.52,flank)*smooth(29,48,z+7*normal.z+4*sin(x*.12-y*.08))
            rim = smooth(.09,.165,z/(y-102))
            east = smooth(.05,.7,normal.x+.22*normal.z)
            rose = smooth(.61,.44,flank)*rim*east*smooth(17,35,z)
        yield Vector((snow,frost,rose))


def pasture(x,y,z,n,dist,r,snow,frost):
    if y>173 and abs(x-10)<.68*(y-102):
        stone = blend('394775','90869a',.38+.26*sin(x*.17+y*.06+z*.31)+r.uniform(-.2,.2))
        granite = blend(stone,'ffcfbe',frost)
        forest = blend('4c6640','384e69',smooth(183,229,y))
        return blend(forest,granite,max(smooth(3,10,z),smooth(.9,.45,n)))
    edge = hypot(x-POINT.x,y-POINT.y)
    if edge<3.6:
        gravel = blend('887c80','b09686',r.random())
        return blend(gravel,'dac396',smooth(2.15,3.6,edge))
    if dist<.86:
        return blend('bea683','f1d196',r.random())
    if z>23 or n<.76:
        rock = blend('515674','9991a1',.42+.27*sin(x*.1+y*.1+z*.18)+r.uniform(-.18,.2))
        stone = blend('627570',rock,max(smooth(21,43,z),smooth(.79,.63,n)))
        ice = blend('b6c7e0','fff3e5',smooth(72,99,z)+r.uniform(-.08,.08))
        return blend(stone,ice,snow)
    patches = (.45*sin(x*.11+y*.064)+.28*sin(.20*y-.185*x)+.17*sin(y*.51+x*.32))
    summer = blend('60924a','c3ce54',.42+patches)
    green = blend(summer,'467858',.8*smooth(4,23,z))
    grass = blend(green,'d7c675',.52*smooth(4,1,dist))
    return blend(grass,'dac396',smooth(5,3.6,edge)) if edge<5 else grass


def ground_mesh(points,lanes,ends,r,base=None):
    """Re-use pigments on unchanged triangles, even when the CDT renumbers them."""
    verts,_,faces,_,_,origins = delaunay_2d_cdt(points,[],lanes,0,.0005)
    original = base is None
    m = Mesh()
    for x,y in verts:
        m.point((x,y,grade(x,y,original=original)))

    def key(mesh,f):
        return tuple(sorted(tuple(mesh.v[i]) for i in f))

    saved = {} if original else {key(base,f):(base.v[f[0]],c) for f,c in zip(base.f,base.colors)}
    summits = list(summit_colors(m.v,faces))
    glow = []
    for f,ids in zip(faces,origins):
        x,y,z = sum((m.v[i] for i in f),Vector())/3
        snow,frost,rose = sum((summits[i] for i in f),Vector())/3
        if rose>0:
            glow.append((len(m.f),rose))
        if not original and (match := saved.get(key(m,f))):
            # Keep the original first corner too, so ray casts for the
            # plants and stepping stones round to the same heights.
            first,color = match
            i = next(j for j,v in enumerate(f) if m.v[v]==first)
            m.face(f[i:]+f[:i],color)
            continue
        n = m.normal(f).z
        color = (blend('dbad6a','f2cc89',r.random()) if ids else
                 pasture(x,y,z,n,shore(x,y,original=original),r,snow,frost))
        if ids and min(ids) in ends:
            end,cropped = ends[min(ids)]
            wear = smooth(0,3.5,hypot(x-end.x,y-end.y))
            color = blend('7ba04a','82a74b',wear) if cropped else blend('b5be60',color,wear)
        if rose>0:
            warmth = blend('bc736e','ffd39f',smooth(.105,.215,z/(y-102)))
            color = blend(color,warmth,rose)
        m.face(f,color*r.uniform(.937,1.055))
    return m,verts,glow


class Basin:
    def __init__(self, group, mats):
        r = Random(59)
        points, lanes = [], []

        def add(p):
            points.append(Vector(p))
            return len(points)-1

        # Constraining the path as polygon faces keeps it exactly flush,
        # including slopes, junctions and the approach to the porch steps.
        self.paths = []
        for line, width in LANES:
            pts = list(samples(line,1.35))
            left, right = [], []
            for i,p in enumerate(pts):
                d = (pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
                side = Vector((-d.y,d.x))*width
                left.append(add(p+side*r.uniform(.86,1.09)))
                right.append(add(p-side*r.uniform(.87,1.12)))
            lanes.append(right+left[::-1])
            self.paths.extend(zip(pts[::2],pts[2::2]))
            if len(pts)%2==0:
                self.paths.append((pts[-2],pts[-1]))

        # Jittered samples in successively coarser belts, independent of view.
        for low,high,step in [(0,34,1.38),(34,99,3.3),(99,222,5.3),
                              (222,372,7.3),(372,560,11)]:
            count = int(high*1.13/step)+2
            for i in range(-count,count+1):
                for j in range(-count,count+1):
                    x = step*(i+r.uniform(-.43,.43))
                    y = step*(j+r.uniform(-.43,.43))
                    if low <= hypot(.91*x,y) < high:
                        add((x,y))
        for k in range(201):
            a = k*tau/201
            add((635*cos(a),578*sin(a)))
        west = []
        for j in range(-202,211):
            for side in (-1,1):
                for dx in (-.48,.27,1.04,2.7):
                    y = j+r.uniform(-.37,.37)
                    center,width = channel(y)
                    if side<0 and setback(y):
                        west.append(len(points))
                    add((center+side*(width+dx+r.uniform(-.14,.14)), y))
        for x,y,a,b in ISLANDS:
            for j in range(52):
                t = j*tau/52
                for d in (-.55,.35,1.8):
                    add((x+(a-d)*cos(t), y+(b-d)*sin(t)))
        for j in range(43):
            t = j*tau/43
            for d in (.65,1.5,2.25,2.8,3.3,3.6):
                t += .043
                add((POINT.x+d*cos(t),109+d*sin(t)/.86))
        for a,b,h,w in SPURS:
            add((a,b))
            for i in range(120):
                t = r.random()*tau
                d = r.uniform(.04,.99)*w
                add((a+cos(t)*d,b+sin(t)*d))
        # Planting rejects sites based on slope and elevation. Decide which
        # seedlings survive on the original hillside so that grading a single
        # clearing doesn't shift every subsequent random draw in the valley.
        verts,_,faces,*_ = delaunay_2d_cdt(points,[],lanes,0,.0005)
        original = [(x,y,altitude(x,y,shore(x,y,original=True))) for x,y in verts]
        self.hillside = BVHTree.FromPolygons(original,faces,all_triangles=True)
        ends = trails(add,lanes)
        # The riverbed seeds the underwater scatter and the original faces
        # supply their tints. Only the new facets draw from the landing seed.
        base,_,_ = ground_mesh(points,lanes,ends,r)
        self.riverbed = BVHTree.FromPolygons(base.v,base.f,all_triangles=True)
        for i in west:
            points[i].x -= setback(points[i].y)
        landing_path(add,lanes)
        m,verts,glow = ground_mesh(points,lanes,ends,Random(397),base)
        self.surface = BVHTree.FromPolygons(m.v,m.f,all_triangles=True)
        # Close the underside at the outer horizon, outside the flying area.
        rim = sorted((i for i,(x,y) in enumerate(verts) if hypot(.91*x,y)>571),
                     key=lambda i: atan2(verts[i].y,verts[i].x))
        base = [m.point((*verts[i],-9)) for i in rim]
        m.join(base,rim,'545374')
        m.face(base[::-1],'423d56')
        self.land = land = m.emit(group,'Watershed | meadow, rock, snow & lane',mats['land'])
        land.data.materials.append(mats['peaks'])
        # Tint alpha carries the same emission weight in Cycles and Three.js.
        tint = land.data.color_attributes['Tint'].data
        for i,weight in glow:
            face = land.data.polygons[i]
            face.material_index = 1
            for loop in face.loop_indices:
                tint[loop].color_srgb[3] = weight
        self.water(group,mats['water'])

    def ground(self,x,y,*,original=False):
        surface = self.hillside if original else self.surface
        p,n,_,_ = surface.ray_cast((x,y,350),(0,0,-1))
        return p.z, n.z

    def path_dist(self,x,y):
        q = Vector((x,y))
        best = 100
        for a,b in self.paths:
            if abs(a.x-x)>best+4 or abs(a.y-y)>best+4:
                continue
            d = b-a
            best = min(best,(q-a-d*clamp((q-a).dot(d)/d.length_squared)).length)
        return best

    def water(self,group,water):
        r = Random(334)
        # Scatter a point per cell, then relax short and long edges. Retriangulate
        # each pass so the facets can change neighbours without forming rows.
        step = .84
        points = []
        for j in range(floor(CHANNEL[0][0]/step)-8,ceil(CHANNEL[-1][0]/step)+8):
            y = j*step
            # The original 13-cell apron already spans the cut. Keep its
            # samples fixed so the wave facets elsewhere do not change.
            center,width = channel(y)
            width = max(width,0)
            for i in range(floor((center-width)/step)-13,ceil((center+width)/step)+13):
                points.append(Vector(((i+r.random())*step,y+r.random()*step)))
        for _ in range(3):
            verts,edges,*_ = delaunay_2d_cdt(points,[],[],0,.00001)
            offsets = [Vector((0,0)) for p in verts]
            for a,b in edges:
                d = verts[a]-verts[b]
                if d.length<2:  # Ignore long chords across bends outside the channel.
                    push = d.normalized() * (1-d.length) * .21
                    offsets[a] += push
                    offsets[b] -= push
            points = [p+v for p,v in zip(verts,offsets)]
        verts,_,faces,*_ = delaunay_2d_cdt(points,[],[],0,.00001)
        wet = [shore(*p)<1.4 for p in verts]
        m = Mesh()

        @cache
        def vertex(i):
            return m.point((*verts[i],0))

        for f in faces:
            if any(wet[i] for i in f):
                m.face(tuple(vertex(i) for i in f),'117fa5')
        lake = m.emit(group,'Mirror Lake | river & southern tarn',water)
        lake.shape_key_add(name='Basis')
        # sin(phase - time) = sin(phase) cos(time) - cos(phase) sin(time).
        # Bake spatial variation once. Both renderers animate the same key pairs.
        fps = lake.users_scene[0].render.fps
        for i,wave in enumerate(WATER['waves'],1):
            period = fps*wave['period']
            sine,cosine = [lake.shape_key_add(name=f'Wave {i} | {fn}',from_mix=False)
                           for fn in ('sin','cos')]
            for a,b in zip(sine.data,cosine.data):
                x,y,_ = a.co
                # Wide, winding crests with shorter ripples and sheltered patches.
                bend = noise((x*.16,y*.16,i*7.1),noise_basis='PERLIN_NEW')
                chop = noise((x*.51,y*.51,i*4.3),noise_basis='PERLIN_NEW')
                wind = noise((x*.11,y*.11,i*9.7),noise_basis='PERLIN_NEW')
                phase = wave['kx']*x + wave['ky']*y + 7*bend + 2.4*chop
                height = wave['amplitude']*clamp(.79+.68*wind)
                a.co.z,b.co.z = height*sin(phase),height*cos(phase)
            for key,weight in [(sine,'cos'),(cosine,'-sin')]:
                key.slider_min = -1
                driver = key.driver_add('value').driver
                driver.expression = f'{weight}({tau} * (frame - 1) / {period})'
