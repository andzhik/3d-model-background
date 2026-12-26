"""A timbered mine adit where the west lane runs into the mountain.

Local axes: +X out along the lane, +Y north, +Z up from the tunnel floor.
Cut the finished watershed after planting, so the sites of the trees
and rocks, which depend on the order of random samples, stay the same.
"""
from math import atan2, cos, sin, tau
from random import Random

import bpy
from mathutils import Matrix, Vector

from .geometry import Mesh, UP, blend, collection, place, smooth, tint
from .homestead import BARK, IRON, STONE, LitMesh, source
from .terrain import WEST, samples

rng = Random(1871)
pick, rand = rng.choice, rng.uniform

# Weathered timber, greyer than the larch of the chalet.
POST, BEAM, END = '74543f','946b4c','cda271'
BOARDS = ['7d5b45','8b674c','6e5040']

LAMP = Vector((.55,.3,1.86))
PORCH_LAMP = Vector((2.28,0,2.74))
WARM = Vector((1,.76,.46))
# Half width and height of the timbered porch, then of the bare rock behind.
PORCH, ROCK = (1.45,2.95), (1.25,2.5)
BACK = -1.5


def site(basin):
    """Local to world, level with the lane where it reaches the threshold."""
    end,after = list(samples(WEST,1.35))[:2]
    out = (after-end).normalized()
    sill = end+out*2.6
    return (Matrix.Translation((*end,basin.ground(*sill)[0]))
            @ Matrix.Rotation(atan2(out.y,out.x),4,'Z'))


def lamplit(color,center,normal):
    """Bake lamplight and the daylight at the mouth. Neither renderer needs
    an extra light, and the far end falls away into darkness."""
    to = LAMP-center
    lamp = (.3+.7*max(0,normal.dot(to.normalized())))/(1+(to.length/2.3)**2)
    day = .3*smooth(-2.6,1.7,center.x)
    warm = Vector((1,1,1)).lerp(WARM,lamp/(lamp+day+.02))
    level = .045+day+1.15*lamp
    return Vector(min(1,c*w*level) for c,w in zip(tint(color),warm))


def excavation():
    """The closed volume to remove. Its faces become the walls of the tunnel."""
    m = Mesh()
    def ring(x,width,height,bend=0,jag=.1,arch=.76):
        profile = [(-1,0),(1,0),(1.04,.42),(.9,arch),(.06,1),(-.9,arch),(-1.04,.45)]
        return [m.point((x+rand(-jag,jag)*(h>0),
                         w*width+rand(-jag,jag)*(h>0)-bend,
                         h*height+rand(-jag,jag)*(h>0))) for w,h in profile]
    rings = [ring(-8.4,.9,2,3,.12),ring(-7,1.15,2.3,1.7,.15),ring(-5.7,1.2,2.4,.7,.15),
             ring(-4.4,1.22,2.4,.2,.13),ring(-3.3,1.2,2.5,0,.13),ring(-2.35,ROCK[0],ROCK[1]),
             ring(BACK-.06,*ROCK,jag=0),ring(BACK,*PORCH,jag=0,arch=1.01),
             ring(1.15,*PORCH,jag=0,arch=1.01),ring(1.24,2.02,3.4,jag=0,arch=1.01),
             ring(4.2,2.15,3.4,jag=0,arch=1.01)]
    m.face(rings[0][::-1],IRON)
    for a,b in zip(rings,rings[1:]):
        m.join(a,b,IRON,0,True)
    m.face(rings[-1],IRON)
    glow = []
    for i,f in enumerate(m.f):
        center = sum((m.v[j] for j in f),Vector())/len(f)
        normal = -m.normal(f)
        if normal.z>.9:
            color = blend('dbad6a','f2cc89',rng.random())
        else:
            color = blend('7b7288','a3979f',rng.random())
        if center.x<1.2:
            glow.append(i)
            color = lamplit(color,center,normal)
        m.colors[i] = color
    return m,glow


def excavate(scene,matrix,group,lamplight):
    """Cut the tunnel through the watershed, leaving one closed surface."""
    land = next(o for o in scene.objects if o.name.startswith('Watershed'))
    land.data.materials.append(lamplight)
    m,glow = excavation()
    cutter = m.emit(group,'Excavation',land.data.materials[0])
    cutter.matrix_world = matrix
    for mat in land.data.materials[1:]:
        cutter.data.materials.append(mat)
    for i in glow:
        cutter.data.polygons[i].material_index = len(land.data.materials)-1
    cut = land.modifiers.new('Mine','BOOLEAN')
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


def clear(scene,matrix):
    """Lift the verge stones and flowers that stood where the portal goes."""
    local = matrix.inverted()
    for obj in list(scene.objects):
        if obj.type=='MESH' and obj.data.users>1:
            x,y,z = local @ obj.matrix_world.translation
            if -3<x<3.3 and abs(y)<2.25 and abs(z)<6:
                bpy.data.objects.remove(obj)


def portal():
    m,glass = LitMesh(),Mesh()
    # Dry stone cheeks. The north side stands on lower ground.
    for s,low in ((-1,-.25),(1,-2.1)):
        z,row = low,0
        while z<2.72:
            h = min(rand(.34,.47),2.76-z)
            x = -2.1-(row%2)*.3
            while x<1.5:
                length = min(rand(.55,.95),1.56-x)
                if length>.12:
                    depth = rand(.44,.58)
                    m.box((x+length/2,s*(1.4+depth/2),z+h/2),
                          (length-.025,depth,h-.02),pick(STONE))
                x += length
            z += h
            row += 1
    # Squared timber sets: the portal, then two more receding into the rock.
    for x,w,h,t in [(1.74,1.42,2.46,.34),(BACK+.1,1.16,2.3,.27),(-3.75,1.1,2.15,.25)]:
        front = x>0
        for s in (-1,1):
            m.beam((x,s*(w+.07),-.05 if front else -.5),(x,s*w,h),t,POST if front else BEAM,t)
            m.beam((x,s*(w-.03),h-.62),(x,s*(w-.58),h+.05),t*.5,BEAM)
            if front:
                # Padstones. The north one reaches down to the falling ground.
                for top,height in ((.38,.42),(-.06,.5),(-.58,.6))[:1 if s<0 else 3]:
                    m.box((x,s*(w+.05),top-height/2),(t+rand(.18,.26),)*2+(height,),pick(STONE))
        reach = w+(.52 if front else .12)
        m.beam((x,-reach,h+t*.5),(x,reach,h+t*.5),t*1.08,BEAM,t)
        if front:
            for s in (-1,1):
                m.box((x,s*(reach+.02),h+t*.5),(t*.9,.06,t*.82),END)
                m.pole((x+.17,s*w,h+t*.5),(x+.23,s*w,h+t*.5),.065,IRON,6)
    # Lagging overhead keeps the hillside off the lamp.
    for i in range(11):
        m.box((BACK+.12+.295*i,0,2.79+rand(-.015,.015)),(.283,2.94,.085),pick(BOARDS))
    # Boarded gable and a plank roof that runs back under the slope.
    ridge,eave,half = 3.84,2.83,2.12
    for i in range(-5,6):
        y = i*.29
        top = ridge-(ridge-eave)*abs(y)/half-.1
        if top>2.86:
            m.box((1.68,y,(2.78+top)/2),(.1,.277,top-2.78),pick(BOARDS))
    for s in (-1,1):
        for i in range(14):
            x = -2.3+.335*i
            over = rand(-.05,.07)
            lift = .045*(i%2)
            ring = [(x-.175,0,ridge+lift),(x+.175,0,ridge+lift),
                    (x+.175,s*(half+over),eave+lift-.02),(x-.175,s*(half+over),eave+lift-.02)]
            m.solid(ring if s<0 else ring[::-1],(0,0,.085),pick(['6b4d43','7f5c4a','5f4641','8a6850']))
        m.beam((2.26,s*(half+.1),eave-.06),(2.26,0,ridge-.02),.13,BEAM,.25)
    m.beam((-2.3,0,ridge+.15),(2.4,0,ridge+.15),.25,BARK,.13)
    m.box((2.42,0,ridge+.02),(.07,.3,.42),END)
    # Crossed hammer and pick on the gable.
    for s in (-1,1):
        m.beam((1.8,-s*.33,2.97),(1.8,s*.33,3.45),.055,END)
        m.beam((1.83,s*.33-.14,3.45+s*.1),(1.83,s*.33+.14,3.45-s*.1),.085,IRON)
    # Worn threshold down to the lane.
    for x,y,w,d,z in [(2.33,-.62,.78,1.3,.05),(2.36,.69,.74,1.28,.035),
                      (3.0,-.3,.56,1.42,-.17),(2.97,.86,.5,.84,-.2)]:
        m.box((x,y,z-.26),(w,d,.52),pick(STONE),rand(-.05,.05))

    # Iron lantern, hung from the lagging just inside the portal.
    x,y,z = LAMP
    m.pole((x,y,z+.38),(x,y,2.76),.022,IRON,5)
    m.pole((x,y,z+.24),(x,y,z+.42),.25,IRON,6,.05)
    m.pole((x,y,z-.32),(x,y,z-.24),.22,IRON,6)
    for i in range(6):
        a = i*tau/6
        # Follow Mesh.pole so that the bars meet the corners of the glass.
        u = UP.orthogonal().normalized()
        v = UP.cross(u)
        p = LAMP+(u*cos(a)+v*sin(a))*.19
        m.beam(p-UP*.26,p+UP*.26,.034,IRON)
    glass.pole((x,y,z-.24),(x,y,z+.24),.17,'ff9238',6)
    # Its twin outside, on an arm from the lintel below the crossed tools.
    m.rng = Random(815)
    x,y,z = PORCH_LAMP
    for a,b in [((1.88,y,2.72),(2.05,y,3.0)),((2.05,y,3.0),(x,y,3.05)),((x,y,3.06),(x,y,z+.2))]:
        m.pole(a,b,.024,IRON,6)
    m.pole((x,y,z+.12),(x,y,z+.23),.19,IRON,6,.045)
    m.pole((x,y,z-.17),(x,y,z-.12),.135,IRON,6)
    for i in range(6):
        a = (i+.5)*tau/6
        p = PORCH_LAMP+Vector((cos(a),sin(a),0))*.117
        m.beam(p-UP*.13,p+UP*.13,.018,IRON)
    first = len(m.f)
    m.pole((x,y,z-.12),(x,y,z+.12),.1,'ffa437',6)
    m.glass_faces.extend(range(first,len(m.f)))
    m.lamps.extend(source(PORCH_LAMP,6))
    return m,glass


def mine(scene,basin,mats,rocks):
    group = collection('13  |  West adit',scene.collection)
    matrix = site(basin)
    clear(scene,matrix)
    excavate(scene,matrix,group,mats['lamplight'])
    m,glass = portal()
    inside = []
    for i,f in enumerate(m.f):
        center = sum((m.v[j] for j in f),Vector())/len(f)
        normal = m.normal(f)
        x,y,z = center
        if x<1.6 and abs(y)<1.43 and z<2.78:
            inside.append(i)
            m.colors[i] = lamplit(m.colors[i],center,normal)
    frame = m.emit(group,'Mine | timber portal & stone cheeks',mats['land'])
    frame.data.materials.append(mats['lamplight'])
    for i in inside:
        frame.data.polygons[i].material_index = 1
    frame.data.materials.append(mats['light'])
    for i in m.glass_faces:
        frame.data.polygons[i].material_index = 2
    frame.data['Lamps'] = m.lamps
    lantern = glass.emit(group,'Mine | lantern glass',mats['light'])
    for obj in (frame,lantern):
        obj.matrix_world = matrix
    # Spoil at the foot of the cheeks hides the seam with the meadow.
    for x,y,s in [(2.15,2.2,.52),(1.5,2.55,.74),(.6,2.45,.5),(2.75,2.0,.27),
                  (2.6,-2.5,.4),(3.3,-2.42,.24),(1.9,-2.55,.3)]:
        p = matrix @ Vector((x,y,0))
        p.z = basin.ground(p.x,p.y)[0]-.1*s
        place(group,pick(rocks),p,(s,s*rand(.7,1.2),s*rand(.7,1.1)),rand(0,tau))
