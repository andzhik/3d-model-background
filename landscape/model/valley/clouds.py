"""Fair-weather cumulus with flat, trailing bases, and thin wisps above the ridges."""
from math import cos, pi, sin, tau
from random import Random

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from .geometry import Mesh, blend, collection, place, smooth

SHADE, BLUSH, PEACH, CREAM = 'c98f9d', 'f2a78f', 'ffc6ab', 'ffeadb'
# Domes as (x, y, radius, height) on a base one unit long. Both ends taper off.
CUMULUS = [
    # A tall head with shoulders on either side.
    [(-.04,.02,.155,.36),(.1,.05,.13,.27),(-.17,-.02,.12,.21),(.04,-.09,.125,.22),(.23,-.01,.1,.15),(-.28,.02,.08,.09)],
    # A long bank that builds up toward one end.
    [(-.3,.01,.09,.09),(-.18,.03,.11,.15),(-.05,-.03,.12,.2),(.09,.02,.14,.29),(.21,-.03,.11,.21),(.31,.02,.08,.11)],
    # Two heads parting.
    [(-.19,.02,.14,.3),(-.08,-.05,.1,.17),(.03,.03,.09,.11),(.17,-.01,.13,.24),(.28,.03,.09,.13),(-.31,-.01,.08,.11)],
    # A broad, low raft.
    [(-.3,0,.1,.09),(-.16,.04,.12,.14),(-.01,-.03,.13,.17),(.14,.03,.12,.13),(.27,-.01,.1,.1)],
    # A leaning tower, the tallest of them.
    [(.07,.01,.13,.46),(-.03,.04,.13,.36),(-.14,-.02,.12,.23),(.17,-.03,.115,.28),(.01,-.09,.11,.21),(.29,.01,.08,.12),(-.26,.02,.08,.11)],
    # A ragged row of small tufts.
    [(-.34,.01,.07,.1),(-.19,-.02,.085,.16),(-.03,.02,.09,.12),(.13,-.01,.1,.19),(.3,.02,.075,.09)],
    # A single puff.
    [(-.08,.02,.15,.24),(.08,-.03,.13,.19),(.2,.02,.09,.1)],
]
# Rings around each dome, from its foot to the crown: the spacing on the base,
# the final radius, the share of the height and the corners in the ring. The
# second ring hangs out over the first.
RINGS = [(1.05,.86,.06,8),(.8,1.04,.42,7),(.46,.7,.86,5),(0,0,1,1)]


def cumulus(seed,domes):
    """One surface over all the domes, so no hidden faces are wasted inside."""
    m = Mesh()
    m.rng = Random(seed)
    r = m.rng.uniform
    peak = max(h for *_,h in domes)
    n = 22

    def reach(x,side,grow=1.12):
        # The outline of the billows at x, on one side.
        return max((side*v+((grow*w)**2-(x-u)**2)**.5 for u,v,w,h in domes if abs(x-u)<grow*w),default=0)

    west = min(u-1.1*w for u,v,w,h in domes)
    east = max(u+1.1*w for u,v,w,h in domes)
    flat,solid = [],[]
    for i in range(n):
        a = (i+.5+r(-.2,.2))*tau/n
        x = (west+east)/2+(east-west)/2*cos(a)
        side = 1 if sin(a)>0 else -1
        p = Vector((x,side*max(reach(x,side)*r(.95,1.05),.02)))
        flat.append(p)
        solid.append((*p,r(-.008,.014)))
    for i,(u,v,w,h) in enumerate(domes):
        phase = r(0,tau)
        for spacing,radius,share,count in RINGS:
            for j in range(count):
                a = phase+(j+r(-.15,.15)+.5*(count%2))*tau/count
                p = Vector((u+spacing*w*cos(a),v+spacing*w*sin(a)))
                # Leave out whatever is buried in a taller neighbour.
                if any((p-Vector((x,y))).length<.84*k and share*h<.95*t
                       for q,(x,y,k,t) in enumerate(domes) if q!=i):
                    continue
                side = 1 if p.y>0 else -1
                if abs(p.y)>.88*reach(p.x,side) or any((p-q).length<.026 for q in flat):
                    continue
                flat.append(p)
                d = radius*w*r(.92,1.08)
                solid.append((u+d*cos(a),v+d*sin(a),share*h*r(.94,1.05)))
    rim = [m.point(q) for q in solid[:n]]
    for corners in skin(flat,n,rim+[m.point(q) for q in solid[n:]]):
        z = sum(m.v[i].z for i in corners)/3
        up = m.normal(corners).z
        t = z/peak
        c = blend(blend(BLUSH,PEACH,smooth(.02,.4,t)),CREAM,smooth(.3,.9,t)*.75+.3*smooth(.4,.9,up)*t)
        m.face(corners,c*r(.95,1.04))
    # Most views are from below: the base sags a little under every dome, with
    # creases in between.
    sag = [(u,v,-.28*w*r(.8,1.2)) for u,v,w,h in domes]
    ranked = sorted(sag)
    sag += [((a[0]+b[0])/2,(a[1]+b[1])/2+side*r(.035,.06),r(-.012,-.002))
            for a,b in zip(ranked,ranked[1:]) for side in (-1,1)]
    kept = []
    for q in sag:
        p = Vector(q[:2])
        if all((p-Vector(k[:2])).length>.04 for k in kept) and abs(p.y)<.8*reach(p.x,1 if p.y>0 else -1):
            kept.append(q)
    for a,b,c in skin(flat[:n]+[Vector(q[:2]) for q in kept],n,rim+[m.point(q) for q in kept]):
        side = m.normal((c,b,a)).x
        m.face((c,b,a),blend(SHADE,BLUSH,r(.2,.5)-.6*side))
    return m


def skin(flat,n,points):
    """Triangles over the points, inside the outline made by the first n."""
    *_,faces,origins,_,_ = delaunay_2d_cdt(flat,[],[list(range(n))],1,.00001)
    return [tuple(points[origins[i][0]] for i in f) for f in faces]


def wisp(seed,curl):
    """A streak of high ice cloud, feathered downwind into separate strands."""
    m = Mesh()
    m.rng = Random(seed)
    r = m.rng.uniform
    for x,y,length,width in [(0,0,.5,.06),(.16,.09,.36,.04),(-.17,-.08,.33,.035),(.3,-.04,.24,.026)]:
        rows = []
        for t,w in [(-.6,.55),(-.1,1),(.5,.6)]:
            p = Vector((x+t*length,y+curl*(x+t*length)**2+r(-.012,.012),.05*t*length))
            k = width*w*r(.85,1.15)
            rows.append([m.point(p+Vector((0,-k,0))),m.point(p-Vector((0,0,k*.22))),
                         m.point(p+Vector((0,k,0))),m.point(p+Vector((0,0,k*.3)))])
        ends = [m.point((x+s*length,y+curl*(x+s*length)**2,.05*s*length)) for s in (-1,1)]
        c = blend(PEACH,CREAM,r(.2,.8))
        for a,b in zip(rows,rows[1:]):
            m.join(a,b,c,.04,True)
        for j in range(4):
            m.face((rows[0][j],rows[0][j-1],ends[0]),c*r(.95,1.03))
            m.face((rows[-1][j-1],rows[-1][j],ends[1]),c*r(.95,1.03))
    return m


def models(mat):
    built = [cumulus(f'Cumulus {i}',domes) for i,domes in enumerate(CUMULUS)]
    built += [wisp('Wisp 1',.5),wisp('Wisp 2',-.35)]
    data = [m.data(f'Cumulus {i:02}',mat) for i,m in enumerate(built,1)]
    return data[:len(CUMULUS)],data[len(CUMULUS):]


def sky(scene,mat):
    """An inner ring over the valley, a bank behind the ridges and wisps above."""
    group = collection('07  |  Cumulus',scene.collection)
    heaps,wisps = models(mat)
    rng = Random(8130)
    rand,pick = rng.uniform,rng.choice

    def drift(data,loc,scale,yaw):
        place(group,data,loc,scale,yaw).visible_shadow = False

    for i in range(23):
        # Mixed sizes, with a few small puffs trailing the larger clouds.
        a = (i+rand(-.3,.3))*tau/23
        d,z,w = rand(140,232),rand(88,126),rand(28,78)*(1 if i%3 else 1.2)
        drift(pick(heaps),(d*cos(a),d*sin(a),z),(w,w*rand(.85,1.2),w*rand(.72,1)),rand(-.8,.8)+(pi if i%2 else 0))
        if i%2:
            drift(heaps[pick((3,5,6))],(d*cos(a+.17),d*sin(a+.17),z+rand(-7,9)),rand(11,24),rand(-.8,.8))
    for i in range(37):
        a = (i+rand(-.4,.4))*tau/37
        d,w = rand(268,435),rand(55,122)
        drift(heaps[rng.randrange(6)],(d*cos(a),d*sin(a),rand(148,204)),(w,w*rand(.8,1.1),w*rand(.7,1.05)),rand(-.8,.8)+(pi if i%2 else 0))
    for i in range(15):
        # The wind aloft combs them all in about the same direction.
        a = (i+rand(-.35,.35))*tau/15
        d,w = rand(170,390),rand(90,175)
        drift(wisps[i%2],(d*cos(a),d*sin(a),rand(205,262)),(w,w*rand(.8,1.25),w),.38+rand(-.16,.16))
    # Low banks in the gap of North Pass, clear of the disc of the sun.
    for i,x,y,z,w in [(1,-15,281,29,31),(3,55,298,30,27),(2,23,301,18,17),
                      (3,4,322,23,13),(4,-63,287,42,14),(0,69,312,40,13),
                      (5,-32,309,21,19),(6,39,301,22,12)]:
        drift(heaps[i],(x,y,z),(w,.55*w,.72*w),-.08)
