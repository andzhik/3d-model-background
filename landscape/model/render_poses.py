"""Render the yoga holds and close inspections in a temporary studio."""
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))

from valley.geometry import place
from valley.yoga import POSES, BLINKS


def review(scene):
    rig, = (o for o in scene.objects if o.type=='ARMATURE')
    skin, = rig.children
    studio = bpy.data.scenes.new('Lotus Point | rig review')
    studio.world = scene.world
    studio.collection.objects.link(next(o for o in scene.objects if o.type=='LIGHT'))
    def snapshot(frame,x=0,yaw=0):
        scene.frame_set(frame)
        mesh = bpy.data.meshes.new_from_object(
            skin.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        return place(studio.collection,mesh,(x,0,0),yaw=radians(yaw))
    floor = bpy.data.meshes.new('Seamless')
    floor.from_pydata([(-50,-50,0),(50,-50,0),(50,50,0),(-50,50,0)],[],[(0,1,2,3)])
    mat = bpy.data.materials.new('Dove grey')
    shader = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = (.27,.32,.43,1)
    floor.materials.append(mat)
    place(studio.collection,floor)
    camera = place(studio.collection,bpy.data.cameras.new('Poses'))
    camera.data.type = 'ORTHO'
    studio.camera = camera
    studio.render.engine = scene.render.engine
    studio.cycles.device = scene.cycles.device
    studio.cycles.samples = 10
    studio.cycles.use_denoising = True
    studio.cycles.max_bounces = 3
    studio.render.use_persistent_data = True
    studio.view_settings.look = scene.view_settings.look

    def render(name,size,width,eye,target):
        camera.location = eye
        camera.rotation_euler = (Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.ortho_scale = width
        studio.render.resolution_x,studio.render.resolution_y = size
        studio.render.filepath = '//lemur-'+name+studio.render.file_extension
        bpy.ops.render.render(scene=studio.name,write_still=True)

    if '--comparison' in sys.argv:
        # Render the same two orthographic views on either revision of the rig.
        # Keep the gaze neutral even when reviewing a different flight path.
        scene.camera = scene.objects['Atlas | orthographic']
        studio.render.image_settings.file_format = 'JPEG'
        studio.render.image_settings.quality = 96
        for label,left,right,height,size in [
                ('Mountain',-1.57,.86,1.49,(1320,1000)),
                ('Lotus',-1.02,.72,.87,(1560,840))]:
            front = snapshot(POSES[label],left)
            profile = snapshot(POSES[label],right,90)
            render(label.lower(),size,4.5 if label=='Mountain' else 4.16,
                   (0,-12,height+1.4),(0,0,height))
            front.hide_render = profile.hide_render = True
        return

    poses = [snapshot(frame,x,yaw) for frame,x,yaw in
             zip(POSES.values(),[-5.78,-3.08,-.43,2.49,5.46],[0,8,0,-12,0],strict=True)]
    render('poses',(2560,810),13.46,(0,-12,3.35),(0,0,1.62))
    for obj in poses:
        obj.hide_render = True
    lotus = snapshot(POSES['Lotus'])
    render('overhead',(980,900),2.38,(0,-.4,10),(0,-.4,0))
    render('hand',(960,720),.75,(3,-9,3.5),(.66,-.31,.56))
    lotus.location.x = -.44
    snapshot(BLINKS[-1],.44)
    render('blink',(1600,720),1.78,(0,-10,1.92),(0,0,1.5))


if __name__=='__main__':
    if not bpy.app.background:
        raise RuntimeError('Use a background Blender process to render the rig review.')
    review(bpy.context.scene)
