"""Warm directional light, cool skylight and distance-dependent aerial perspective."""
import bpy
from math import radians
from mathutils import Vector

from .geometry import collection, place

SUN = Vector((-.64,-.55,.66)).normalized()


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
    links.new(color.outputs[0],shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value = .88
    shader.inputs['Specular IOR Level'].default_value = .15
    if kind=='water':
        shader.inputs['Roughness'].default_value = .135
        shader.inputs['Metallic'].default_value = .28
        shader.inputs['IOR'].default_value = 1.333
        shader.inputs['Specular IOR Level'].default_value = .52
    if kind in ('light','cloud','glitter'):
        links.new(color.outputs[0],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value = {
            'light':2.6,'cloud':.57,'glitter':.45}[kind]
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
                  [(d/650,grey(a)) for d,a in [(0,0),(34,.003),(95,.032),(205,.108),
                   (340,.26),(460,.54),(575,1)]],-315,480)
    mist = node(tree,'Emission',25,265)
    mist.inputs[0].default_value = (.47,.54,.82,1)
    mix = node(tree,'MixShader',315,45)
    links.new(factor,mix.inputs[0])
    links.new(shader.outputs[0],mix.inputs[1])
    links.new(mist.outputs[0],mix.inputs[2])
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
        (0,(1.38,.91,.64)),(.13,(1.13,.80,.70)),(.32,(.56,.74,1.09)),
        (.64,(.19,.50,.99)),(1,(.093,.29,.72))],-310,310)
    dot = node(tree,'VectorMath',-690,-90)
    dot.operation='DOT_PRODUCT'
    dot.inputs[1].default_value = -SUN
    links.new(coord.outputs['Normal'],dot.inputs[0])
    glow = ramp(tree,dot.outputs['Value'],[
        (.72,(0,0,0)),(.96,(.52,.20,.045)),(.998,(1.35,.72,.16)),
        (.9998,(1.8,1,.43)),(.9999,(12,9,5))],-295,-70)
    total = node(tree,'VectorMath',12,245)
    total.operation='ADD'
    links.new(sky,total.inputs[0])
    links.new(glow,total.inputs[1])
    bg = node(tree,'Background',212,240)
    links.new(total.outputs[0],bg.inputs[0])
    ambient = node(tree,'Background',205,-35)
    ambient.inputs[0].default_value = (.53,.69,1.0,1)
    ambient.inputs[1].default_value = .88
    rays = node(tree,'LightPath',-50,-275)
    mix = node(tree,'MixShader',465,200)
    links.new(rays.outputs['Is Diffuse Ray'],mix.inputs[0])
    links.new(bg.outputs[0],mix.inputs[1])
    links.new(ambient.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],node(tree,'OutputWorld',690,200).inputs[0])
    sun = bpy.data.lights.new('Honey light','SUN')
    sun.energy = 5.1
    sun.angle = radians(3.6)
    sun.color = (1,.77,.53)
    key = place(group,sun,SUN*141)
    key.rotation_euler = (-SUN).to_track_quat('-Z','Y').to_euler()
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
        ('cloud','Sunlit mist'),('light','Hearth'),('glitter','Ripple light')]}
