"""Small, closed primitives and flat, per-face sRGB pigments."""
from contextlib import contextmanager
from functools import lru_cache
from math import cos, sin, tau
from random import Random

import bpy
from mathutils import Vector

UP = Vector((0, 0, 1))
rng = Random(502)


@lru_cache(None)
def col(code):
    return Vector(tuple(int(code[i:i+2], 16) / 255 for i in (0, 2, 4)))


def tint(c):
    return col(c) if isinstance(c, str) else c


def clamp(x):
    return max(0, min(x, 1))


def smooth(a, b, x):
    t = clamp((x-a)/(b-a))
    return t*t*(3-2*t)


def blend(a, b, t):
    return tint(a).lerp(tint(b), clamp(t))


def collection(name, parent):
    group = bpy.data.collections.new(name)
    parent.children.link(group)
    return group


def place(group, data, loc=(0, 0, 0), scale=1, yaw=0, name=None):
    obj = bpy.data.objects.new(name or data.name, data)
    group.objects.link(obj)
    obj.location = loc
    obj.rotation_euler.z = yaw
    obj.scale = scale if isinstance(scale, tuple) else (scale,)*3
    return obj


@contextmanager
def alone(*objects):
    """Leave out collections without these objects. Changing frames then skips the scenery."""
    layers = [c for c in bpy.context.view_layer.layer_collection.children
              if not c.exclude and not any(o.name in c.collection.all_objects for o in objects)]
    for layer in layers:
        layer.exclude = True
    try:
        yield
    finally:
        for layer in layers:
            layer.exclude = False


def cycle(obj, name, samples, step=1):
    """Loop through absolute shape keys, spaced by a step in frames. The last repeats the first."""
    obj.shape_key_add(name='Basis')
    keys = obj.data.shape_keys
    keys.use_relative = False
    for i, points in enumerate(samples, 1):
        key = obj.shape_key_add(name=f'{name} {i:02}', from_mix=False)
        # Setting vertices one by one refreshes the whole mesh every time.
        key.data.foreach_set('co', [c for p in points for c in p])
    for key in keys.key_blocks:
        key.interpolation = 'KEY_LINEAR'
    clock = keys.driver_add('eval_time').driver
    clock.expression = f'((frame-1) % {len(samples)*step}) * {keys.key_blocks[1].frame/step}'
    obj.data['Frames per key'] = step


def carve(land,cutter):
    """Subtract a closed cutter from the ground, leaving one closed surface."""
    cut = land.modifiers.new('Carve','BOOLEAN')
    cut.operation,cut.solver,cut.material_mode = 'DIFFERENCE','EXACT','INDEX'
    cut.object = cutter
    bpy.context.view_layer.update()
    solid = land.evaluated_get(bpy.context.evaluated_depsgraph_get())
    result = bpy.data.meshes.new_from_object(solid)
    land.modifiers.clear()
    old,land.data = land.data,result
    name = old.name
    tool = cutter.data
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(tool)
    bpy.data.meshes.remove(old)
    result.name = name


class Mesh:
    def __init__(self):
        self.v, self.f, self.colors = [], [], []
        self.rng = rng
        self.rim = {}

    def rim_from(self, start, weight):
        """Mark just the vertices built since start, including during animation."""
        self.rim.update(dict.fromkeys(range(start,len(self.v)),weight))

    def point(self, p):
        self.v.append(Vector(p))
        return len(self.v)-1

    def face(self, indices, color):
        self.f.append(indices)
        self.colors.append(tint(color))

    def normal(self, f):
        a, b, c = (self.v[i] for i in f[:3])
        return (b-a).cross(c-a).normalized()

    def join(self, lower, upper, color, vary=0, triangles=False):
        for i in range(len(lower)):
            a, b, c, d = lower[i-1], lower[i], upper[i], upper[i-1]
            for f in ([(a,b,c), (a,c,d)] if triangles else [(a,b,c,d)]):
                self.face(f, tint(color)*self.rng.uniform(1-vary, 1+vary))

    def solid(self, ring, offset, color, vary=.04):
        """Extrude a polygon wound counterclockwise as seen from its top."""
        low = [self.point(p) for p in ring]
        high = [self.point(Vector(p)+Vector(offset)) for p in ring]
        self.face(low[::-1], color)
        self.join(low, high, color, vary)
        self.face(high, color)

    def box(self, center, size, color, yaw=0):
        x, y, z = center
        a, b, h = size
        u = Vector((cos(yaw), sin(yaw), 0))*a*.5
        v = Vector((-sin(yaw), cos(yaw), 0))*b*.5
        p = Vector((x, y, z-h*.5))
        self.solid([p-u-v, p+u-v, p+u+v, p-u+v], UP*h, color)

    def beam(self, a, b, width, color, depth=None):
        """Timber with vertical sides, including on sloping rafters."""
        a, b = Vector(a), Vector(b)
        axis = (b-a).normalized()
        side = UP.cross(axis).normalized() if abs(axis.z)<.99999 else Vector((1,0,0))
        u, v = side*width*.5, axis.cross(side)*(depth or width)*.5
        self.solid([a-u-v, a+u-v, a+u+v, a-u+v], b-a, color)

    def pole(self, a, b, radius, color, sides=8, top=None):
        a, b = Vector(a), Vector(b)
        axis = (b-a).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        unit = [u*cos(i*tau/sides)+v*sin(i*tau/sides) for i in range(sides)]
        low = [self.point(a+d*radius) for d in unit]
        high = [self.point(b+d*(radius if top is None else top)) for d in unit]
        self.join(low, high, color, .07)
        self.face(low[::-1], tint(color)*.82)
        self.face(high, color)
        return low, high

    def lump(self, center, radii, color, n=8, jag=.15, flat=False):
        """Angular, asymmetric ellipsoid used for crowns, cumulus and stone."""
        x, y, z = center
        a, b, c = radii
        rng = self.rng
        phase = rng.random()*tau
        base = self.point((x,y,z-c))
        rows = []
        for k, (h,r) in enumerate([(-.88 if flat else -.61,.68),(-.19,1),(.58,.78)]):
            row = []
            for i in range(n):
                t = phase + (i+.28*k+rng.uniform(-.13,.13))*tau/n
                w = r*rng.uniform(1-jag,1+jag)
                dz = h+rng.uniform(-jag,jag)*(.25 if flat and not k else 1)
                row.append(self.point((x+a*w*cos(t),y+b*w*sin(t),z+c*dz)))
            if rows:
                self.join(rows[-1],row,tint(color)*(.86 if k==1 else 1),.083,True)
            else:
                for j in range(n):
                    self.face((base,row[j],row[j-1]),tint(color)*.72)
            rows.append(row)
        tip = self.point((x+a*rng.uniform(-.22,.22), y+b*rng.uniform(-.22,.22), z+c))
        for j in range(n):
            self.face((row[j-1],row[j],tip),tint(color)*rng.uniform(.99,1.1))
        return base, rows, tip

    def data(self, name, material):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.v, [], self.f)
        data.materials.append(material)
        if self.rim:
            mask = data.attributes.new('Rim weight','FLOAT','POINT')
            mask.data.foreach_set('value',[self.rim.get(i,0) for i in range(len(self.v))])
        attr = data.color_attributes.new(name='Tint', type='BYTE_COLOR', domain='CORNER')
        for face, color, poly in zip(self.f, self.colors, data.polygons, strict=True):
            rgba = (*color, 1)
            for i in range(poly.loop_start, poly.loop_start+len(face)):
                attr.data[i].color_srgb = rgba
        data.update()
        return data

    def emit(self, group, name, material, at=(0,0,0)):
        return place(group,self.data(name,material),at)
