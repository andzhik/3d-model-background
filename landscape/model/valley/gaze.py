"""Camera tracking over the yoga actions, using native drivers and Geometry Nodes."""
from math import exp, radians

import bpy

from .geometry import place

# Also packed with the web animation. Distances are metres, angles are radians.
GAZE = dict(near=8, far=20, eyeHeight=.156, share=.68,
            yaw=radians(30), pitch=radians(11), eyeYaw=radians(12), eyePitch=radians(9),
            headTime=.2, eyeTime=.065, turnSpeed=radians(55))


def follow_group():
    """Filter a pair of angles together, preserving the direction of each step.

    A simulation zone supplies the previous value without a Python frame handler.
    The single vertex carries the result back to ordinary transform drivers.
    """
    tree = bpy.data.node_groups.new('Gaze | ease toward target','GeometryNodeTree')
    for name,kind in [('Geometry','Geometry'),('Target','Object'),('Response','Float'),('Max step','Float')]:
        tree.interface.new_socket(name=name,in_out='INPUT',socket_type='NodeSocket'+kind)
    tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    link = tree.links.new

    def node(kind,x,y,op=None):
        n = tree.nodes.new(kind)
        n.location = x,y
        if op:
            n.operation = op
        return n

    def calc(op,a,b,x,y,vector=False):
        n = node('ShaderNodeVectorMath' if vector else 'ShaderNodeMath',x,y,op)
        link(a,n.inputs[0])
        link(b,n.inputs['Scale' if op=='SCALE' else 1])
        return n.outputs['Value' if op=='DISTANCE' else 0]

    source = node('NodeGroupInput',-1300,0).outputs
    info = node('GeometryNodeObjectInfo',-1100,0)
    link(source['Target'],info.inputs['Object'])
    target = info.outputs['Location']
    frame = node('GeometryNodeInputSceneTime',-1100,-320).outputs['Frame']
    start = node('GeometryNodeSimulationInput',-860,0)
    end = node('GeometryNodeSimulationOutput',500,0)
    start.pair_with_output(end)
    end.state_items.clear()
    end.state_items.new('VECTOR','Position')
    end.state_items.new('FLOAT','Frame')
    end.state_items.new('BOOLEAN','Playing')
    link(target,start.inputs['Position'])
    link(frame,start.inputs['Frame'])
    link(frame,end.inputs['Frame'])

    previous = start.outputs['Position']
    delta = calc('SUBTRACT',target,previous,-200,0,True)
    distance = calc('DISTANCE',target,previous,-640,-200,True)
    limit = calc('DIVIDE',source['Max step'],distance,-450,-200)
    fraction = calc('MINIMUM',source['Response'],limit,-200,-200)
    step = calc('SCALE',delta,fraction,0,0,True)
    advanced = calc('ADD',previous,step,180,0,True)

    # Only ease consecutive frames. Live camera edits between frames must
    # not bypass the simulation. A seek previews the settled pose directly.
    gap = calc('SUBTRACT',frame,start.outputs['Frame'],-200,-440)
    playing = node('FunctionNodeCompare',0,-440,'EQUAL')
    link(gap,playing.inputs[0])
    playing.inputs[1].default_value = 1
    link(playing.outputs[0],end.inputs['Playing'])

    def preview(test,smoothed,x):
        switch = node('GeometryNodeSwitch',x,-230)
        switch.input_type = 'VECTOR'
        link(test,switch.inputs['Switch'])
        link(target,switch.inputs['False'])
        link(smoothed,switch.inputs['True'])
        return switch.outputs[0]
    link(preview(playing.outputs[0],advanced,320),end.inputs['Position'])
    position = node('GeometryNodeSetPosition',950,0)
    link(source['Geometry'],position.inputs['Geometry'])
    link(preview(end.outputs['Playing'],end.outputs['Position'],730),position.inputs['Position'])
    link(position.outputs[0],node('NodeGroupOutput',1150,0).inputs['Geometry'])
    return tree


def tracking(scene,skin):
    rig = skin.parent
    group, = rig.users_collection
    def helper(name):
        obj = place(group,None,name='Gaze | '+name)
        obj.hide_select = True
        obj.empty_display_size = .01
        return obj

    camera = helper('active camera')
    direction = helper('head space')
    for i in range(3):
        driver = camera.driver_add('location',i).driver
        var = driver.variables.new()
        var.name = 'p'
        target = var.targets[0]
        target.id_type = 'SCENE'
        target.id = scene
        target.data_path = f'camera.matrix_world[3][{i}]'
        # Refresh after switching to a stationary scene camera as well.
        driver.expression = 'p+0*frame'

    # The untracked pose follows the stretch. Its +X is right, +Y up and
    # +Z forward. Measure the camera at eye height above the neck pivot.
    direction.location.y = -GAZE['eyeHeight']
    copy = direction.constraints.new('COPY_LOCATION')
    copy.target = camera
    copy.target_space = 'CUSTOM'
    copy.space_object = rig
    copy.space_subtarget = 'Head pose'
    copy.use_offset = True

    def aim(driver,expression):
        for axis in 'xyz':
            var = driver.variables.new()
            var.name = axis
            var.type = 'TRANSFORMS'
            target = var.targets[0]
            target.id = direction
            target.transform_type = 'LOC_'+axis.upper()
        driver.expression = expression
        assert driver.is_simple_expression, expression

    tree = follow_group()
    dt = scene.render.fps_base/scene.render.fps
    def follow(name,time,step):
        target = helper(name+' target')
        mesh = bpy.data.meshes.new('Gaze | '+name+' motion')
        mesh.from_pydata([(0,0,0)],[],[])
        motion = place(group,mesh)
        motion.hide_select = True
        motion.use_simulation_cache = False  # Keep only the previous frame, even on live camera moves.
        mod = motion.modifiers.new('Follow','NODES')
        mod.node_group = tree
        for key,value in [('Target',target),('Response',1-exp(-dt/time)),('Max step',step)]:
            getattr(mod.properties.inputs,tree.interface.items_tree[key].identifier).value = value
        result = helper(name)
        result.parent = motion
        result.parent_type = 'VERTEX'
        result.parent_vertices[0] = 0
        return target,result

    def drive(channel,path,i,result,axis,expression):
        driver = channel.driver_add(path,i).driver
        var = driver.variables.new()
        var.name = 'v'
        var.type = 'TRANSFORMS'
        var.targets[0].id = result
        var.targets[0].transform_type = 'LOC_'+axis
        driver.expression = expression
        return driver

    distance = 'sqrt(x*x+y*y+z*z)'
    weight = (f"(1-smoothstep({GAZE['near']},{GAZE['far']},{distance}))"
              f"*smoothstep(0,.5,z/max(.001,{distance}))")
    yaw = 'atan2(x,max(.001,z))'
    pitch = 'atan2(y,sqrt(x*x+z*z))'
    # Soft elliptical limit keeps combined yaw and pitch within the arc.
    radius2 = (f"pow({yaw}*{GAZE['share']/GAZE['yaw']:.7f},2)"
               f"+pow({pitch}*{GAZE['share']/GAZE['pitch']:.7f},2)")
    gain = f"{weight}*{GAZE['share']}/pow(1+pow({radius2},2),.25)"
    turn_target,turn_result = follow('head',GAZE['headTime'],GAZE['turnSpeed']*dt)
    aim(turn_target.driver_add('location',0).driver,f'{yaw}*{gain}')
    aim(turn_target.driver_add('location',1).driver,f'{pitch}*{gain}')
    head = rig.pose.bones['Head']
    head.rotation_mode = 'XYZ'
    drive(head,'rotation_euler',0,turn_result,'Y','-v')
    drive(head,'rotation_euler',1,turn_result,'X','v')

    # Let the pupils cover the remaining angle. Fold them straight back
    # under the lids as the Blink shape closes.
    keys = skin.data.shape_keys.key_blocks
    # An eye offset lives in [-1, 1] on each axis. The full diagonal is
    # below 3, so only the response time limits the speed of a glance.
    eye_target,eye_result = follow('eyes',GAZE['eyeTime'],3.0)
    for i,(name,axis,angle,limit) in enumerate([('Look sideways','X',yaw,GAZE['eyeYaw']),
                                               ('Look up','Y',pitch,GAZE['eyePitch'])]):
        driver = drive(eye_target,'location',i,turn_result,axis,'v')
        aim(driver,f'{weight}*clamp(({angle}-v)/{limit:.7f},-1,1)')
        driver = drive(keys[name],'value',-1,eye_result,axis,'(1-blink)*v')
        blink = driver.variables.new()
        blink.name = 'blink'
        target = blink.targets[0]
        target.id_type = 'KEY'
        target.id = skin.data.shape_keys
        target.data_path = keys['Blink'].path_from_id('value')
