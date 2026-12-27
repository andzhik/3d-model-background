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

    def stack(name,rows):
        # Image rows run from the bottom up.
        height,width,_ = rows[0].shape
        sheet = bpy.data.images.new(name,width,height*len(rows))
        sheet.pixels.foreach_set(np.concatenate(rows[::-1]).ravel())
        sheet.filepath_raw,sheet.file_format = bpy.path.abspath(f'//lemur-{name}.png'),'PNG'
        sheet.save()

    def capture(name,size,*view):
        render(name,size,*view)
        image = bpy.data.images.load(bpy.path.abspath(studio.render.filepath),check_existing=False)
        pixels = np.empty((size[1],size[0],4),np.float32)
        image.pixels.foreach_get(pixels.ravel())
        return pixels

    # Front and three-quarter views in Lotus with both ears at rest, the left one flicked,
    # the left one pricked and the right one turned back.
    def ears():
        flow = rig.animation_data.action
        rig.animation_data.action = bpy.data.actions['Yoga | Lotus']
        views = [(0,-9,1.2),(6.4,-6.4,1.6)]
        rows = [[] for _ in views]
        for frame in (1,27,120,70):
            figure = snapshot(frame)
            center = rig.pose.bones['Head'].tail+Vector((0,0,-.18))
            for row,eye in zip(rows,views):
                row.append(capture('ears',(560,480),1.02,center+Vector(eye),center))
            figure.hide_render = True
        rig.animation_data.action = flow
        stack('ears',[np.concatenate(row,1) for row in rows])

    if '--ears' in sys.argv:
        ears()
        return

    # Both hands, open in Mountain, closing on the way down and in the loop of Lotus.
    rows = []
    for frame in (POSES['Mountain'],400,POSES['Lotus']):
        figure = snapshot(frame)
        row = []
        for side,s in [('.R',-1),('.L',1)]:
            bone = rig.pose.bones['Hand'+side]
            center = bone.head.lerp(bone.tail,1.45)
            row.append(capture('hands',(800,600),.62,center+Vector((s*2.4,-9,2.6)),center))
        rows.append(np.concatenate(row,1))
        figure.hide_render = True
    stack('hands',rows)
    if '--hands' in sys.argv:
        return
    ears()

    # Two rows of the same scale, stacked into one lineup. Center each figure on its place.
    rows = [[('Mountain',-5.78,0),('Upward salute',-3.08,8),('Bend left',-.43,0),
             ('Bend right',2.35,-12),('Tree',5.05,0)],
            [('Chair',-5.5,0),('Lotus',-2.65,0),('Warrior I',.8,0),('Warrior II',4.75,0)]]
    assert [label for row in rows for label,_,_ in row]==list(POSES)
    pixels = []
    for row in rows:
        poses = [snapshot(POSES[label],x,yaw) for label,x,yaw in row]
        pixels.append(capture('poses',(2560,810),13.46,(0,-12,3.35),(0,0,1.62)))
        for obj in poses:
            obj.hide_render = True
    stack('poses',pixels)
    lotus = snapshot(POSES['Lotus'])
    render('overhead',(980,900),2.38,(0,-.4,10),(0,-.4,0))
    lotus.location.x = -.44
    snapshot(next(f for f in BLINKS if f>POSES['Lotus']),.44)
    render('blink',(1600,720),1.78,(0,-10,1.92),(0,0,1.5))


if __name__=='__main__':
    if not bpy.app.background:
        raise RuntimeError('Use a background Blender process to render the rig review.')
    review(bpy.context.scene)
