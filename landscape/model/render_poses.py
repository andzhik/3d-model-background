"""Render the yoga holds and close inspections in a temporary studio."""
import sys
from math import radians
from pathlib import Path

import bpy
import numpy as np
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

    # Two rows of the same scale, stacked into one lineup. Center each figure on its place.
    rows = [[('Mountain',-5.78,0),('Upward salute',-3.08,8),('Bend left',-.43,0),
             ('Bend right',2.35,-12),('Tree',5.05,0)],
            [('Chair',-5.5,0),('Lotus',-2.65,0),('Warrior I',.8,0),('Warrior II',4.75,0)]]
    assert [label for row in rows for label,_,_ in row]==list(POSES)
    size,pixels = (2560,810),[]
    for i,row in enumerate(rows):
        poses = [snapshot(POSES[label],x,yaw) for label,x,yaw in row]
        render('poses',size,13.46,(0,-12,3.35),(0,0,1.62))
        for obj in poses:
            obj.hide_render = True
        image = bpy.data.images.load(bpy.path.abspath(studio.render.filepath))
        pixels.append(np.empty(size[0]*size[1]*4,np.float32))
        image.pixels.foreach_get(pixels[-1])
    lineup = bpy.data.images.new('Lineup',size[0],size[1]*len(rows))
    # Image rows run from the bottom up.
    lineup.pixels.foreach_set(np.concatenate(pixels[::-1]))
    lineup.filepath_raw,lineup.file_format = bpy.path.abspath('//lemur-poses.png'),'PNG'
    lineup.save()
    lotus = snapshot(POSES['Lotus'])
    render('overhead',(980,900),2.38,(0,-.4,10),(0,-.4,0))
    render('hand',(960,720),.75,(3,-9,3.5),(.66,-.31,.56))
    lotus.location.x = -.44
    snapshot(next(f for f in BLINKS if f>POSES['Lotus']),.44)
    render('blink',(1600,720),1.78,(0,-10,1.92),(0,0,1.5))


if __name__=='__main__':
    if not bpy.app.background:
        raise RuntimeError('Use a background Blender process to render the rig review.')
    review(bpy.context.scene)
