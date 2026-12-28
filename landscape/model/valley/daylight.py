"""Warm directional light, cool skylight and distance-dependent aerial perspective."""
import json
from pathlib import Path

import bpy
from mathutils import Vector

from .geometry import collection, place
from .terrain import EMBER, WATER

# World-space direction toward the disc, shared with the web renderer.
SUN = Vector(json.loads(Path(__file__).with_name('daylight.json').read_text())['sunDirection']).normalized()


def node(tree, kind, x, y):
    item = tree.nodes.new('ShaderNode'+kind)
    item.location = x,y
    return item


def ramp(tree, socket, stops, x, y):
    n = node(tree,'ValToRGB',x,y)
    tree.links.new(socket,n.inputs[0])
    cr = n.color_ramp
    cr.elements.remove(cr.elements[1])
    for i,(fraction,rgb) in enumerate(stops):
        e = cr.elements.new(fraction) if i else cr.elements[0]
        e.position, e.color = fraction, (*rgb,1)
    return n.outputs[0]


def rim_normals(scene):
    """Average normals after posing, keeping the original flat shading intact."""
    tree = bpy.data.node_groups.new('Rim | posed normals','GeometryNodeTree')
    for direction in ('INPUT','OUTPUT'):
        tree.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    source = tree.nodes.new('NodeGroupInput')
    source.location = (-250,0)
    normal = tree.nodes.new('GeometryNodeInputNormal')
    normal.location = (-250,-160)
    store = tree.nodes.new('GeometryNodeStoreNamedAttribute')
    store.domain,store.data_type = 'POINT','FLOAT_VECTOR'
    store.inputs['Name'].default_value = 'Rim normal'
    target = tree.nodes.new('NodeGroupOutput')
    target.location = (250,0)
    tree.links.new(source.outputs[0],store.inputs['Geometry'])
    tree.links.new(normal.outputs[0],store.inputs['Value'])
    tree.links.new(store.outputs[0],target.inputs[0])
    for obj in scene.objects:
        if obj.type=='MESH' and 'Rim weight' in obj.data.attributes:
            obj.modifiers.new('Rim | posed normals','NODES').node_group = tree


def rim_light(tree,kind,base,alpha):
    """Edge light for camera and reflections before haze. See shaders.js."""
    def attribute(name,output,y):
        a = node(tree,'Attribute',-2060,y)
        a.attribute_name = name
        return a.outputs[output]

    def op(x,y,operation,*args,vector=False):
        n = node(tree,'VectorMath' if vector else 'Math',x,y)
        n.operation = operation
        for socket,value in zip(n.inputs,args):
            if isinstance(value,bpy.types.NodeSocket):
                tree.links.new(value,socket)
            else:
                socket.default_value = value
        return n.outputs['Value' if operation=='DOT_PRODUCT' else 0]

    geo = node(tree,'NewGeometry',-2060,-960).outputs
    normal = geo['Normal']
    weight = alpha
    if kind!='peaks':
        normal = op(-1850,-620,'NORMALIZE',attribute('Rim normal','Vector',-620),vector=True)
        weight = attribute('Rim weight','Fac',-1480)
    view = geo['Incoming']
    facing = op(-1630,-610,'DOT_PRODUCT',normal,view,vector=True)
    cosine = op(-1430,-610,'ABSOLUTE',facing)
    edge = op(-1230,-610,'SUBTRACT',1,cosine)
    edge.node.use_clamp = True
    rim = op(-1030,-610,'POWER',edge,5 if kind=='coat' else 3)
    if kind=='fire rim':
        # Broad coal bed below the flame tips. Wrap some light onto the
        # kettle sides even where the centre lies under the pot.
        center = Vector(EMBER)+Vector((0,0,.37))
        delta = op(-1850,-1070,'SUBTRACT',center,geo['Position'],vector=True)
        light = op(-1640,-1070,'NORMALIZE',delta,vector=True)
        bias = op(-1430,-1070,'DOT_PRODUCT',normal,light,vector=True)
        wrap = op(-1230,-1070,'MULTIPLY_ADD',bias,.65,.65)
        wrap.node.use_clamp = True
        direction = op(-1010,-1070,'MULTIPLY',wrap,1)
        direction.node.name = 'Fire flicker'
        color = (1,.23,.035)
    else:
        # Favor upward edges and the side toward the low sun.
        bias = op(-1630,-950,'DOT_PRODUCT',normal,SUN+Vector((0,0,.55)),vector=True)
        side = op(-1430,-950,'ADD',bias,.56)
        side.node.use_clamp = True
        angle = op(-1630,-1200,'DOT_PRODUCT',view,SUN,vector=True)
        back = op(-1430,-1200,'MULTIPLY_ADD',angle,-.4,.6)
        direction = op(-1200,-950,'MULTIPLY',side,back)
        color = (1.15,.495,.155) if kind=='coat' else (.68,.195,.26)
    lit = op(-810,-610,'MULTIPLY',rim,direction)
    strength = op(-600,-610,'MULTIPLY',lit,weight)
    rays = node(tree,'LightPath',-610,-850)
    camera = op(-390,-610,'ADD',rays.outputs['Is Camera Ray'],rays.outputs['Is Glossy Ray'])
    visible = op(-180,-610,'MULTIPLY',strength,camera)
    glow = node(tree,'Emission',20,-610)
    glow.inputs['Color'].default_value = (*color,1)
    tree.links.new(visible,glow.inputs['Strength'])
    add = node(tree,'AddShader',95,-110)
    tree.links.new(base,add.inputs[0])
    tree.links.new(glow.outputs[0],add.inputs[1])
    return add.outputs[0]


def pigment(name,kind='land'):
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    links = tree.links
    shader = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    out = next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    out.location = (570,10)
    shader.location = (-170,0)
    color = node(tree,'VertexColor',-440,0)
    color.layer_name='Tint'
    base = color.outputs[0]
    if kind in ('land','coat','fire rim'):
        # Object color tints each copy of a linked plant or stone. Bark and
        # berries are marked to keep their own color.
        copy = node(tree,'ObjectInfo',-1260,190)
        keep = node(tree,'Attribute',-1260,30)
        keep.attribute_name = 'Untinted'
        tinted = node(tree,'MixRGB',-835,120)
        tinted.blend_type = 'MULTIPLY'
        invert = node(tree,'Math',-1040,30)
        invert.operation = 'SUBTRACT'
        invert.inputs[0].default_value = 1
        links.new(keep.outputs['Fac'],invert.inputs[1])
        links.new(invert.outputs[0],tinted.inputs[0])
        links.new(base,tinted.inputs[1])
        links.new(copy.outputs['Color'],tinted.inputs[2])
        base = tinted.outputs[0]
        # Fade submerged surfaces by depth within each triangle. The lake
        # bed has much larger faces than the moving surface above it.
        position = node(tree,'NewGeometry',-1260,-205)
        axes = node(tree,'SeparateXYZ',-1040,-205)
        links.new(position.outputs['Position'],axes.inputs[0])
        depth = node(tree,'MapRange',-835,-205)
        links.new(axes.outputs['Z'],depth.inputs['Value'])
        depth.inputs['From Max'].default_value = -WATER['fadeDepth']
        bed = node(tree,'MixRGB',-595,-205)
        links.new(depth.outputs[0],bed.inputs[0])
        links.new(base,bed.inputs[1])
        bed.inputs[2].default_value = (.004,.085,.17,1)
        base = bed.outputs[0]
    links.new(base,shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value = .88
    shader.inputs['Specular IOR Level'].default_value = .15
    if kind=='peaks':
        links.new(color.outputs[0],shader.inputs['Emission Color'])
        strength = node(tree,'Math',-430,-190)
        strength.operation = 'MULTIPLY'
        strength.inputs[1].default_value = 1.55
        links.new(color.outputs['Alpha'],strength.inputs[0])
        links.new(strength.outputs[0],shader.inputs['Emission Strength'])
    if kind=='water':
        # Look through the surface from above, see reflections at grazing angles.
        fresnel = node(tree,'Fresnel',-900,-190)
        fresnel.inputs['IOR'].default_value = WATER['ior']
        opacity = node(tree,'MapRange',-670,-190)
        opacity.inputs['To Min'].default_value = WATER['opacity']
        links.new(fresnel.outputs[0],opacity.inputs['Value'])
        links.new(opacity.outputs[0],shader.inputs['Alpha'])
        shader.inputs['Roughness'].default_value = .052
        shader.inputs['Metallic'].default_value = .08
        shader.inputs['IOR'].default_value = WATER['ior']
        shader.inputs['Specular IOR Level'].default_value = .68
    if kind in ('light','flame','cloud','lamplight','foam'):
        links.new(color.outputs[0],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value = {
            'light':2.6,'flame':.8,'cloud':.88,'lamplight':.5,'foam':.36}[kind]
    if kind=='flame':
        # The lamp among the flames would bleach them. Leave only their own light.
        links.remove(shader.inputs['Base Color'].links[0])
        shader.inputs['Base Color'].default_value = (0,0,0,1)
        shader.inputs['Specular IOR Level'].default_value = 0
    if kind=='foam':
        shader.inputs['Roughness'].default_value = .28
    # Favor horizontal distance so an overhead plan stays readable.
    camera = node(tree,'CameraData',-980,560)
    incoming = node(tree,'NewGeometry',-1570,375)
    split = node(tree,'SeparateXYZ',-1375,375)
    links.new(incoming.outputs['Incoming'],split.inputs[0])
    squared = node(tree,'Math',-1180,375)
    squared.operation = 'MULTIPLY'
    for socket in squared.inputs[:2]:
        links.new(split.outputs['Z'],socket)
    weight = node(tree,'Math',-980,340)
    weight.operation = 'MULTIPLY_ADD'
    weight.inputs[1].default_value = -.84
    weight.inputs[2].default_value = 1
    links.new(squared.outputs[0],weight.inputs[0])
    reach = node(tree,'Math',-760,475)
    reach.operation = 'MULTIPLY'
    links.new(camera.outputs['View Distance'],reach.inputs[0])
    links.new(weight.outputs[0],reach.inputs[1])
    scale = node(tree,'Math',-545,475)
    scale.operation = 'DIVIDE'
    scale.inputs[1].default_value = 650
    links.new(reach.outputs[0],scale.inputs[0])
    def grey(k):
        return k,k,k
    factor = ramp(tree,scale.outputs[0],
                  [(d/650,grey(a)) for d,a in [(0,0),(34,.008),(95,.058),(205,.15),
                   (340,.36),(460,.62),(575,1)]],-315,480)
    mist = node(tree,'Emission',25,265)
    haze = ramp(tree,scale.outputs[0],[(0,(.08,.19,.42)),(.32,(.28,.42,.93)),
                (.53,(.92,.5,.74)),(.73,(2.6,1.05,.62)),(1,(1.7,1.01,.71))],-275,815)
    links.new(haze,mist.inputs[0])
    mix = node(tree,'MixShader',315,45)
    links.new(factor,mix.inputs[0])
    surface = shader.outputs[0]
    if kind in ('coat','fire rim','peaks'):
        surface = rim_light(tree,kind,surface,color.outputs['Alpha'])
    links.new(surface,mix.inputs[1])
    links.new(mist.outputs[0],mix.inputs[2])
    if kind=='water':
        # Sunlight reaching the bed loses more red than blue. Keep this
        # independent of the Fresnel opacity seen by the camera.
        rays = node(tree,'LightPath',310,-235)
        filtered = node(tree,'BsdfTransparent',525,-400)
        filtered.inputs[0].default_value = (.08,.46,.68,1)
        shadow = node(tree,'MixShader',750,45)
        links.new(rays.outputs['Is Shadow Ray'],shadow.inputs[0])
        links.new(mix.outputs[0],shadow.inputs[1])
        links.new(filtered.outputs[0],shadow.inputs[2])
        mix = shadow
        out.location = (990,10)
    links.new(mix.outputs[0],out.inputs[0])
    return mat


def daylight(scene):
    group = collection('08  |  Afternoon',scene.collection)
    world = bpy.data.worlds.new('Alpenglow | apricot sky')
    scene.world = world
    world.color = (.35,.56,.81)
    tree = world.node_tree
    tree.nodes.clear()
    links = tree.links
    coord = node(tree,'TexCoord',-940,0)
    split = node(tree,'SeparateXYZ',-710,240)
    links.new(coord.outputs['Normal'],split.inputs[0])
    height = node(tree,'Math',-520,240)
    height.operation='ABSOLUTE'
    links.new(split.outputs['Z'],height.inputs[0])
    sky = ramp(tree,height.outputs[0],[
        (0,(1.52,.84,.64)),(.08,(1.14,.72,.65)),(.222,(.24,.395,.88)),
        (.54,(.12,.35,.77)),(1,(.07,.24,.64))],-310,310)
    chord = node(tree,'VectorMath',-690,-90)
    chord.operation='DISTANCE'
    chord.inputs[1].default_value = -SUN
    links.new(coord.outputs['Normal'],chord.inputs[0])
    # A narrow solar disc with a much wider aureole. Use angular chord
    # distance to avoid precision loss at the very end of a color ramp.
    glow = ramp(tree,chord.outputs['Value'],[
        (0,(65,44,19)),(.006,(65,44,19)),(.0066,(6,3.34,.19)),
        (.06,(3.25,1.51,.035)),(.145,(.75,.25,.04)),(.29,(.12,.06,.01)),
        (.42,(0,0,0))],-295,-70)
    total = node(tree,'VectorMath',12,245)
    total.operation='ADD'
    links.new(sky,total.inputs[0])
    links.new(glow,total.inputs[1])
    bg = node(tree,'Background',212,240)
    links.new(total.outputs[0],bg.inputs[0])
    ambient = node(tree,'Background',205,-35)
    # Skylight keeps the valley and the backlit face readable below the ridges.
    ambient.inputs[0].default_value = (.78,.84,1.0,1)
    ambient.inputs[1].default_value = .9
    rays = node(tree,'LightPath',-50,-275)
    mix = node(tree,'MixShader',465,200)
    links.new(rays.outputs['Is Diffuse Ray'],mix.inputs[0])
    links.new(bg.outputs[0],mix.inputs[1])
    links.new(ambient.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],node(tree,'OutputWorld',690,200).inputs[0])
    sun = bpy.data.lights.new('Honey light','SUN')
    sun.energy = 9
    sun.angle = .0126  # Diameter of the disc at the midpoint of its soft edge.
    sun.color = (1,.69,.47)
    light = place(group,sun,SUN*141)
    light.rotation_euler = (-SUN).to_track_quat('-Z','Y').to_euler()
    # Solid viewport shadows use Y up, with north along -Z. Keep the
    # terminator below the low sun so horizontal faces still receive light.
    scene.display.light_direction = (SUN.x,SUN.z,-SUN.y)
    scene.display.shadow_shift = 0
    scene.display.shadow_focus = .95
    try:
        scene.render.engine = 'CYCLES'
    except TypeError as e:
        raise RuntimeError('Enable Cycles in Blender for the flyover') from e
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 1
    scene.cycles.sample_clamp_indirect = 3
    scene.cycles.preview_samples = 8
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.resolution_x, scene.render.resolution_y = 1920,1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.filepath = '//frames/alpenglow_'
    return {k:pigment(n,k) for k,n in [('land','Alpine pigments'),('water','Glacial water'),
        ('cloud','Sunlit mist'),('light','Hearth'),('flame','Campfire'),('lamplight','Lamplight | mine'),
        ('coat','Sunset | coat'),('fire rim','Ember | fire ring'),
        ('peaks','Rose light | summit faces'),('foam','Whitewater')]}
