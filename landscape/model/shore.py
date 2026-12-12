"""Shoreline, trees and stones. The generator supplies the scene and mesh helpers."""
import math
from math import cos, sin, tau

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from mathutils.bvhtree import BVHTree

rand = rng.uniform
pick = rng.choice


def block(m, pos, size, base):
    """Fractured granite with a broken rim, tilted top and dark foot."""
    x, y, z = pos
    sx, sy, sz = size
    n = rng.randint(6,9)
    phase = rand(0,tau)
    tiltx, tilty = rand(-.22,.22),rand(-.2,.2)
    ring = [(phase+tau*(j+rand(-.25,.25))/n, rand(.86,1.12)) for j in range(n)]
    prev = None
    for k,(rad,h) in enumerate([( .83,-.38),(1,.23),(.8,.72),(.52,.95),(.24,1)]):
        row = []
        for a,s in ring:
            angle = a+rand(-.14,.14)
            r = rad*s*rand(.94,1.06)
            u,v = r*cos(angle),r*sin(angle)
            t = h + rand(-.096,.096) + tiltx*u + tilty*v
            row.append(m.point((x+sx*u,y+sy*v,z+sz*t)))
        def shade(f):
            t = sum((m.verts[i].z-z)/sz for i in f)/3
            c = mix(base*.57,base*1.12,t+.13)
            c = mix(c, rgb("e1b298"),clamp(m.normal(f).z)*rand(.05,.32))
            return c*rand(.86,1.08)
        if prev:
            m.join(prev,row,shade)
        else:
            m.face(row[::-1],base*.48)
        prev = row
    center = m.point((x,y,z+sz*1.012))
    for j in range(n):
        f = (prev[j-1],prev[j],center)
        m.face(f,shade(f))


def tuft(m, x, y, z, height):
    for i in range(rng.randint(7,13)):
        angle = rand(0,tau)
        lean = rand(.08,.85)
        h = height*rand(.63,1.11)*(1.2-lean*.65)
        u = Vector((cos(angle),sin(angle),0))*height
        w = Vector((-sin(angle),cos(angle),0))*height*rand(.026,.064)
        foot = Vector((x,y,z)) + u*rand(0,.104)
        mid = foot + u*(lean*.34) + Vector((0,0,h*.48))
        tip = foot + u*lean + Vector((0,0,h))
        p,q = m.point(foot-w),m.point(foot+w)
        r,s = m.point(mid-w*.73),m.point(mid+w*.73)
        a,b = m.point(mid+u*.05),m.point(tip)
        c = rgb(pick(['9b9b32','b8a32c','718036','7b8a27','c3a33b']))*rand(.7,1.1)
        m.face((p,q,a),c*.37)
        m.face((p,a,r),c*.74)
        m.face((a,q,s),c*.54)
        m.face((r,a,b),c*1.12)
        m.face((a,s,b),c*.82)


def pine():
    m = Mesh()
    def ring(z, r, count, phase):
        return [m.point((r*cos(phase+tau*j/count), r*sin(phase+tau*j/count), z))
                for j in range(count)]
    trunk = ring(-.045,.021,7,0)
    crown = ring(.91,.006,7,0)
    m.join(trunk,crown,lambda f: rgb('734538')*rand(.68,1))
    m.face(trunk[::-1],rgb('412a23'))
    m.face(crown,rgb('412a23'))
    width = rand(.144,.201)
    phase = rand(0,tau)
    green = rgb(pick(['456431','37593a','305635','556625','34532e']))
    for k,(z,r,h) in enumerate([(.15,1,.37),(.315,.84,.325),(.465,.71,.31),
                                (.603,.54,.26),(.72,.385,.21),(.802,.20,.198)]):
        phase += rand(.28,.77)
        n = 10
        radius = width*r
        bottom, mid = [], []
        for j in range(n):
            angle = phase+tau*j/n
            ext = rand(.88,1.14) if j%2 else rand(.61,.86)
            t = z+(1-ext)*h*.48+rand(-.043,.043)*h
            bottom.append(m.point((radius*ext*cos(angle),radius*ext*sin(angle),t)))
            mid.append(m.point((radius*ext*.46*cos(angle+.12),
                                radius*ext*.46*sin(angle+.12), z+h*rand(.38,.55))))
        foot = m.point((0,0,z+h*.18))
        top = m.point((.004*cos(phase),.004*sin(phase),z+h))
        c = mix(green,rgb('9a992f'),k*.092)
        m.join(bottom,mid,lambda f: c*rand(.81,1.18))
        for j in range(n):
            m.face((bottom[j],bottom[j-1],foot),c*.52)
            m.face((mid[j-1],mid[j],top),c*rand(.74,1.01))
    return m


def shores():
    forest = group("Forest")
    banks = group("Banks")
    trees = []
    for sign, name, path in [
        (-1, "West", [(0,29),(24,30),(41,26),(49,20),(54,20.7),(58,24),
                      (67,22),(74,21),(83,15),(94,15.8),(111,11),(136,7),(157,3)]),
        (1, "East", [(0,28),(23,27),(36,20),(41,15.8),(46,13.8),(52,16),
                    (65,13.5),(73,14),(81,11.5),(94,13),(109,10),(131,12),(164,4)])
    ]:
        def edge(y):
            for (y0,x0),(y1,x1) in zip(path,path[1:]):
                if y<=y1:
                    return x0+(x1-x0)*(y-y0)/(y1-y0)
            return path[-1][1]
        m = Mesh()
        prev = None
        for k,(w,h,color) in enumerate([(-.65,-.9,'413939'),(.1,.2,'a57856'),
                                        (1,.51,'a58547'),(3,1,'908336'),(6,1.65,'697337'),
                                        (11,2.9,'485e35'),(19,5,'3c5336'),
                                        (32,9,'364d39'),(64,15,'334747')]):
            row = []
            for j in range(81):
                y = j*2 + rand(-.41,.41)
                ripple = (.12*sin(y*.43)+.09*cos(y*.22)+rand(-.095,.095))
                taper = 1-.92*clamp((y-83)/16)
                row.append(m.point((sign*(edge(y)+w+rand(-.32,.32)),y,h*(1+ripple)*taper)))
            if prev:
                m.join(prev,row,lambda f: rgb(color)*rand(.8,1.12),False,sign>0)
            prev = row
        m.emit(name+"Shore",banks,matte)
        ground = BVHTree.FromPolygons(m.verts, m.faces)
        stones = Mesh()
        for j in range(196):
            y = rand(28,131)
            w = rand(-.76,1.6)
            s = rand(.23,1.02)*(1.4 if j%8==0 else 1)
            block(stones,(sign*(edge(y)+w),y,.15*w),
                  (s*rand(.84,1.4),s*1.3,s*rand(.45,1.18)),
                  rgb(pick(['676675','827573','635e62','605d62'])))
        stones.emit(name+"Scree",banks,matte)

        stands = group(name+"Firs",forest)
        sites = ([(46,2.2,8.6),(46,4.6,8.1),(56,2.3,6.3),(63,3.3,5.3),
                  (68,1.7,5.8),(74,1.5,4.4),(80,2,5.1)] if sign<0 else
                 [(37,2,10.7),(39,2.65,6.1),(44,2.1,7.8),(50,2.25,6.8),
                  (53,1.25,5.6),(59,1.35,4.6),(68,1.12,5.5)])
        for j in range(255):
            y = rand(34,90)
            w = rand(1.3,17)
            if (y<69 and w<5.4) or (y<52 and w<9):
                continue
            sites.append((y,w,rand(2.2,5.7)*min(1,61/y)))
        for j,(y,w,h) in enumerate(sites):
            label = f"{name}Pine_{j:03}"
            if len(trees)<12:
                obj = pine().emit(label,stands,matte)
                trees.append(obj.data)
            else:
                obj = bpy.data.objects.new(label,pick(trees))
                scene.collection.objects.link(obj)
                obj.parent = stands
            x = sign*(edge(y)+w)
            root, *_ = ground.ray_cast((x,y,30),(0,0,-1))
            obj.location = root
            obj.scale = (h,h,h)
            obj.rotation_euler.z = rand(0,tau)


def lookout(near):
    m = Mesh()
    points = [Vector((4.11*cos(i*tau/22),6.3+4.1*sin(i*tau/22))) for i in range(22)]
    for _ in range(185):
        p = Vector((rand(-3.8,3.8),rand(2.5,10.1)))
        if (p-Vector((0,6.3))).length<3.69 and min((p-q).length for q in points)>.62:
            points.append(p)
    vertices,_,faces,*_ = delaunay_2d_cdt(points,[],[],0,1e-5)
    for x,y in vertices:
        distance = math.hypot(x,y-6.3)
        m.point((x,y,.68 - max(0,distance-2.5)**2*.139 + rand(-.076,.076)))
    for face in faces:
        y = sum(m.verts[i].y for i in face)/3
        c = mix(rgb('555675'),rgb('cba98c'),(y-6)/3.4)
        m.face(face,c*rand(.82,1.15))
    rim = [min(range(len(vertices)),key=lambda i: (vertices[i]-p).length) for p in points[:22]]
    foot = [m.point((p.x*1.08,6.3+(p.y-6.3)*1.08,-.3)) for p in points[:22]]
    m.join(foot,rim,lambda f: rgb('605369')*rand(.75,1))
    m.face(foot[::-1],rgb('504257'))
    m.emit("Lookout",near,matte)


def foreground():
    near = group('Overlook')
    floor = Mesh()
    for j in range(11):
        row = []
        for i in range(31):
            x = (i-15)*.64 + rand(-.25,.25)
            y = j*.94 + rand(-.29,.29) + .065*x*x
            z = min(.27, (9-y)*.13 + abs(x)*.056) + rand(-.059,.059)
            row.append(floor.point((x,y,z)))
        if j:
            floor.join(prev,row,lambda f: rgb('996e57')*rand(.83,1.15),False)
        prev = row
    floor.emit("Gravel",near,matte)
    lookout(near)
    stones = Mesh()
    for x,y,w,d,h in [
        (-6.1,10.8,1.6,1.31,1.59),(-4.11,11.1,.83,.81,.69),
        (-3.02,10.83,.39,.36,.43),(-4.34,9.14,.51,.38,.44),
        (6.14,10.2,1.84,1.36,1.63),(4.55,10.47,1.06,.68,.73),
        (4.19,9.18,.69,.69,.65),(3.44,10.53,.3,.41,.33),
        (-3.79,7.32,.61,.51,.69),(3.78,7.02,.85,.7,.58),
        (-2.36,6.24,.62,.38,.63),(2.61,6.37,.49,.42,.45)]:
        block(stones,(x,y,.09),(w,d,h),rgb(pick(['857879','776869','766d76'])))
    for i in range(195):
        x = pick([-1,1])*rand(2.17,6.22)
        y = rand(6,10.35)
        s = rand(.039,.24)
        foot = min(.22, (8.8-y+.065*x*x)*.13 + abs(x)*.056-.05)
        block(stones,(x,y,foot),(s,s*.8,s*rand(.46,1.23)),
              rgb(pick(['b98f73','856f63','675963','826760'])))
    stones.emit("Boulders",near,matte)
    grass = Mesh()
    for x,y,z,h in [(-4.52,8.67,.24,1.04),(-4.16,9.83,.26,1.17),
                    (-3.19,7.14,.32,.48),(3.1,9.61,.22,.79),
                    (4,8.21,.27,1.04),(4.3,8.55,.24,.57),(3.68,6.41,.47,.57)]:
        tuft(grass,x,y,z,h)
    grass.emit("Sedges",near,matte)


rng.seed(206)
shores()
rng.seed(19)
foreground()
