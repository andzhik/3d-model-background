"""Build the landscape in its own Blender scene. Run with Blender 5.2."""
import math
import random
import runpy
from math import cos, sin, pi, tau
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
NAME = "Alpenglow"
EYE = 3.3
SUN = Vector((0.095, 1, 0.063))
rng = random.Random(277)
rand = rng.uniform
pick = rng.choice


def rgb(hex_code):
    return Vector(tuple(int(hex_code[i:i+2], 16) / 255 for i in (0, 2, 4)))


def clamp(x):
    return max(0, min(1, x))


def mix(a, b, t):
    return a.lerp(b, clamp(t))


def linear(color):
    return tuple((max(0, min(c, 1)) / 12.92 if c < .04045
                  else ((min(c, 1) + .055) / 1.055) ** 2.4) for c in color) + (1,)


def group(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.parent = parent
    obj.empty_display_size = .3
    return obj


def material(name, luminous=False):
    mat = bpy.data.materials.new(name)
    nodes = mat.node_tree.nodes
    shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs["Roughness"].default_value = .93
    attr = nodes.new('ShaderNodeVertexColor')
    attr.layer_name = 'Tint'
    attr.location = (-500, 80)
    if luminous:
        # A direct color link exports as KHR_materials_unlit with COLOR_0.
        output = next(n for n in nodes if n.type == 'OUTPUT_MATERIAL')
        nodes.remove(shader)
        socket = output.inputs[0]
    else:
        socket = shader.inputs["Base Color"]
    mat.node_tree.links.new(attr.outputs[0], socket)
    return mat


class Mesh:
    """Shared topology with per-corner colors for crisp planes."""
    def __init__(self):
        self.verts, self.faces, self.colors = [], [], []

    def point(self, coords):
        self.verts.append(Vector(coords))
        return len(self.verts) - 1

    def normal(self, face):
        a, b, c = [self.verts[i] for i in face[:3]]
        return (b-a).cross(c-a).normalized()

    def face(self, face, color):
        self.faces.append(face)
        self.colors.extend(color if isinstance(color, list) else [color]*len(face))

    def join(self, a, b, shade, closed=True, flip=False):
        for i in range(len(a) if closed else len(a)-1):
            j = (i+1) % len(a)
            p, q, r, s = a[i], a[j], b[j], b[i]
            pair = ((p,q,r),(r,s,p)) if rng.random() < .5 else ((p,q,s),(q,r,s))
            for f in pair:
                if flip:
                    f = f[::-1]
                self.face(f, shade(f))

    def emit(self, name, parent, mat, at=(0,0,0)):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.verts, [], self.faces)
        data.materials.append(mat)
        attr = data.color_attributes.new(name='Tint', type='BYTE_COLOR', domain='CORNER')
        for item, color in zip(attr.data, self.colors, strict=True):
            item.color_srgb = (*color, 1)
        data.update()
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location = at
        if mat == glow:
            obj.visible_shadow = False
        return obj


def sky():
    air = group("Atmosphere")
    for name, radius, pos, bands, segments in [
        ("Firmament", 490, (0,0,EYE), 54, 64),
        ("SolarDisc", 3.92, SUN*400 + Vector((0,0,EYE)), 24, 48)
    ]:
        m = Mesh()
        rows = []
        def tint(f):
            if name == "SolarDisc":
                return rgb("fffce9")
            colors = []
            for i in f:
                v = m.verts[i].normalized()
                c = mix(rgb("ffddba"), rgb("91add7"), (v.z-.04)*3.5)
                colors.append(mix(c, rgb("ffe5ac"), 1-(v-SUN).length*3.9))
            return colors
        for k in range(1, bands):
            t = pi * (k/bands - .5)
            row = [m.point(Vector((cos(a)*cos(t), sin(a)*cos(t), sin(t)))*radius)
                   for a in (i*tau/segments for i in range(segments))]
            if rows:
                m.join(rows[-1], row, tint, flip=name=="Firmament")
            rows.append(row)
        for row, sign in [(rows[0], -1), (rows[-1], 1)]:
            pole = m.point((0,0,radius*sign))
            for i in range(segments):
                f = (row[i-1], row[i], pole)
                if (name=="Firmament") == (sign==1):
                    f = f[::-1]
                m.face(f, tint(f))
        m.emit(name, air, glow, pos)

    clouds = group("Clouds", air)
    # Elongated clouds with a low shelf and several asymmetric crests.
    for k, (x, z, w, h, d) in enumerate([
        (-.59,.286,.22,.039,241), (-.471,.33,.068,.018,247),
        (-.234,.235,.23,.064,252), (-.172,.226,.145,.026,240),
        (-.168,.14,.095,.021,261), (-.085,.15,.082,.019,285),
        (.084,.122,.156,.032,249), (.19,.15,.065,.011,295),
        (.329,.22,.201,.058,263), (.433,.269,.09,.018,252),
        (.05,.074,.138,.004,260), (.168,.092,.087,.005,253),
        (-.83,.19,.26,.042,248), (.81,.29,.32,.068,258)
    ]):
        m = Mesh()
        profile = [(-.5,.005),(-.39,.15),(-.31,.13),(-.235,.42),(-.14,.35),
                   (-.08,.8),(.016,1),(.115,.73),(.163,.35),(.26,.42),
                   (.33,.19),(.41,.13),(.5,.006)]
        prev = None
        for u, height in profile:
            height *= rand(.78,1.13)
            row = [m.point((d*(u*w+rand(-.024,.024)*w), d*v*h, d*t*h))
                   for v,t in [(-.12,rand(-.045,.025)),(-.39*height-.12,.44*height),
                               (0,height),(.39*height+.12,.4*height),(.12,0)]]
            def cloud_shade(f):
                n = m.normal(f)
                light = n.dot(Vector((.85,-.1,.5)))
                c = mix(rgb('d6a4a2'),rgb('ffe6c7'),.45+.57*light)
                return mix(c,rgb('fff0cd'), .52-z*1.18)*rand(.976,1.02)
            if prev:
                m.join(prev,row,cloud_shade,flip=True)
            else:
                m.face(row,rgb('ffdcb8'))
            prev = row
        m.face(prev[::-1],rgb('ffe4bd'))
        m.emit(f"Cirrus_{k:02}",clouds,glow,(x*d,d,EYE+z*d))


def massif(name, depth, crest, colors, haze, parent):
    # Irregular ridgelines. Each column follows a rock spur from the crest
    # down to the water, with projecting buttresses and recessed gullies.
    m = Mesh()
    palette = list(map(rgb, colors.split()))
    columns = []
    for (x,z),(xx,zz) in zip(crest,crest[1:]):
        count = max(1,round((xx-x)/.027))
        for i in range(count):
            t = i/count
            columns.append((x+(xx-x)*t, z+(zz-z)*t + (rand(-.013,.011) if i else 0)))
    columns.append(crest[-1])
    ridge = [(x,z,rand(.974,1.026),rand(.04,.12)*(1 if i%2 else -1))
             for i,(x,z) in enumerate(columns)]
    prev = None
    for k,(drop,run) in enumerate([(1,.27),(.46,.14),(0,0),(.14,-.04),
                                    (.29,-.08),(.46,-.12),(.64,-.16),(.82,-.21),(1,-.29)]):
        row = []
        for x,z,d,spur in ridge:
            # Lean the ridges into the valley while keeping the skyline sharp.
            t = drop + (rand(-.069,.069) if 0<drop<1 else 0)
            reach = d + run*(.48 if name.endswith("Foothills") else 1) + spur*sin(t*pi)*.28
            drift = (.09-x)*t*t*min(.26,.13/(abs(x)+.01)) if k>2 else 0
            u = x + drift + (rand(-.012,.012) if drop else 0)
            row.append(m.point((u*depth*reach,depth*reach,
                                (EYE+z*depth*reach)*(1-t)-t*1.3)))
        def shade(f):
            a = sum((m.verts[i] for i in f), Vector())/3
            n = m.normal(f)
            angle = a.x/a.y
            altitude = max(0,(a.z-EYE)/a.y)
            facing = n.x*(1 if angle<.095 else -1)
            light = clamp(.31+.31*facing+.25*n.z+rand(-.19,.16))
            base = mix(palette[0],palette[1],light)
            base = mix(base,palette[2],clamp((light-.47)*2.5)*clamp(altitude*5))
            edge = clamp((facing+.55*n.z-.71)*2.5)*clamp(altitude*5-.45)
            if k<=3:
                edge = max(edge,clamp(.45+facing)*clamp(altitude*4-.34))
            base = mix(base,palette[3],edge)
            base = mix(base,rgb("ffbc94"),haze*clamp(1.18-abs(angle-.095)*4))
            base = mix(base, rgb("436089"),.49*clamp(1-altitude*6))
            base = mix(base, rgb("ffab90"), .58*clamp(1-(a.normalized()-SUN).length*9))
            return base*rand(.91,1.065)
        if prev:
            m.join(prev,row,shade,False,True)
        prev = row
    m.emit(name,parent,glow)


def mountains():
    ranges = group("Ranges")
    massif("LastLight",218,[
        (-1,.16),(-.32,.182),(-.19,.11),(-.11,.126),(-.04,.093),(.032,.066),
        (.059,.049),(.083,.03),(.124,.058),(.17,.07),(.236,.135),(.32,.162),
        (.55,.18),(1,.16)],"a27e95 c58f98 ecabad ffd49d",.54,ranges)
    massif("HighPass",168,[
        (-1,.22),(-.34,.182),(-.23,.103),(-.137,.129),(-.102,.121),(-.047,.082),
        (-.027,.093),(.014,.033),(.068,.014),(.11,.012),(.145,.039),(.175,.106),
        (.23,.077),(.296,.163),(.36,.122),(.52,.24),(1,.19)],
        "655f8b 9381a7 d79591 ffd2ac",.42,ranges)
    massif("Saddle",149,[
        (-1,.28),(-.48,.24),(-.308,.162),(-.246,.212),(-.19,.113),(-.16,.125),
        (-.105,.049),(-.072,.053),(.018,.003),(.1,-.013),(.14,.004),(.186,.075),
        (.24,.15),(.275,.128),(.318,.172),(.446,.153),(.82,.25),(1,.18)],
        "3c4776 766e96 bf838a ffbd91",.32,ranges)
    massif("WestSpire",122,[
        (-1.65,.135),(-1,.28),(-.735,.24),(-.62,.32),(-.555,.265),(-.511,.28),
        (-.475,.24),(-.442,.29),(-.42,.298),(-.388,.334),(-.361,.312),
        (-.332,.238),(-.312,.218),(-.256,.121),(-.223,.095),(-.2,.064),
        (-.15,.04),(-.132,.024),(-.038,-.015)],
        "273a66 566294 b87987 ffdaa6",.18,ranges)
    massif("EastSpire",127,[
        (.08,-.02),(.18,.008),(.242,.06),(.28,.075),(.31,.108),(.354,.185),
        (.389,.24),(.421,.209),(.475,.28),(.504,.323),(.553,.29),(.61,.281),
        (.72,.36),(.9,.24),(1.6,.25)],
        "223664 4e5987 96728a e99a87",.14,ranges)
    massif("WestFoothills",115,[
        (-1.4,.22),(-.79,.24),(-.621,.265),(-.56,.173),(-.51,.156),(-.439,.092),
        (-.38,.082),(-.313,.05),(-.185,.016),(-.101,-.028)],
        "263b54 575363 ac7357 ffd596",.14,ranges)
    massif("EastFoothills",117,[
        (.12,-.023),(.25,.034),(.36,.054),(.45,.121),(.562,.171),(.68,.19),(1.45,.29)],
        "1a3454 334e73 576586 9688a3",.13,ranges)


def lake():
    # The growing triangles keep enough vertices near the eye for rolling waves.
    m = Mesh()
    for j in range(93):
        y = 5 * (204/5)**(j/92)
        row = []
        for i in range(-43,44):
            row.append(m.point(((i+rand(-.39,.39))*(.126+.026*y),
                                y*(1+rand(-.014,.014)), rand(-.012,.012))))
        if j:
            m.join(prev,row,lambda f: mix(rgb('31abc2'),rgb('45688a'),(y-10)/36)
                   *rand(.87,1.11),False)
        prev = row
    m.emit("Lake",group("Water"),glow)


def lighting():
    rig = group('LightRig')
    for name,direction,color,energy in [
        ("Sunset",(.86,.65,.54),"ffc784",7.1),
        ("SkyFill",(-.52,-.38,.94),"96b6ff",1.35)
    ]:
        data = bpy.data.lights.new(name,'SUN')
        data.color = linear(rgb(color))[:3]
        data.energy = energy
        obj = bpy.data.objects.new(name,data)
        scene.collection.objects.link(obj)
        obj.location = Vector(direction)*14
        obj.rotation_euler = (-Vector(direction)).to_track_quat('-Z','Y').to_euler()
        obj.parent = rig
    data = bpy.data.cameras.new('Vista')
    data.sensor_fit = 'VERTICAL'
    data.lens = data.sensor_height / (2*math.tan(math.radians(22)))
    data.clip_end = 650
    camera = bpy.data.objects.new('Vista',data)
    scene.collection.objects.link(camera)
    camera.location = (0,0,EYE)
    camera.rotation_euler.x = pi/2-.035
    scene.camera = camera
    world = bpy.data.worlds.new(NAME)
    bg = next(n for n in world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs['Color'].default_value = (.29,.35,.51,1)
    scene.world = world


def new_scene():
    if bpy.app.background:
        # The standalone builder owns this background process. Keep its
        # startup scene and UI data out of the interactive MCP session.
        bpy.ops.wm.read_factory_settings(use_empty=True)
        startup = bpy.context.scene
    previous = bpy.data.scenes.get(NAME)
    if previous and not previous.get('generated_alpenglow'):
        raise RuntimeError('Scene name already in use')
    current = bpy.data.scenes.new(NAME)
    current['generated_alpenglow'] = True
    bpy.context.window.scene = current
    if bpy.app.background:
        bpy.data.scenes.remove(startup)
    if previous:
        owned = set(previous.objects)
        data = {o.data for o in owned if o.data} | {previous.world}
        materials = {s.material for o in owned for s in o.material_slots}
        bpy.data.scenes.remove(previous)
        for ids in (owned,data,materials):
            bpy.data.batch_remove([item for item in ids if item and not item.users])
        current.name = NAME
    current.render.resolution_x = 1536
    current.render.resolution_y = 1024
    current.view_settings.view_transform = 'Standard'
    return current


def export():
    output = ROOT / 'public' / 'alpenglow.glb'
    output.parent.mkdir(exist_ok=True)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(output),use_active_scene=True,
                              export_vertex_color='ACTIVE', export_animations=False,
                              export_import_convert_lighting_mode='COMPAT',
                              export_cameras=True,export_lights=True,export_extras=True)
    for area in bpy.context.window.screen.areas:
        if area.type == 'VIEW_3D':
            view = area.spaces.active
            view.camera = scene.camera
            view.region_3d.view_perspective = 'CAMERA'
            view.region_3d.view_camera_zoom = 12
            view.overlay.show_overlays = False
            view.shading.color_type = 'VERTEX'
            view.shading.light = 'FLAT'
    # Save the full workspace only in a fresh background process. A live
    # session may contain other projects that don't belong in this file.
    if bpy.app.background:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'alpenglow.blend'),compress=True,copy=True)
    print(f'{len(scene.objects)} objects, {output.stat().st_size:,} bytes')


scene = new_scene()
glow = material('AlpineHaze', True)
matte = material('GraniteAndFir')
lighting()
sky()
mountains()
rng.seed(814)
lake()
runpy.run_path(str(Path(__file__).with_name("shore.py")), init_globals={
    "Mesh": Mesh, "group": group, "scene": scene, "matte": matte,
    "rgb": rgb, "mix": mix, "clamp": clamp, "rng": rng
})
export()
