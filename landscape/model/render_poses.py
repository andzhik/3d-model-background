"""Render three evaluated views of the flyover rig in a temporary studio."""
import sys
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))

from valley.geometry import place


def review(scene):
    rig, = (o for o in scene.objects if o.type=='ARMATURE')
    skin, = rig.children
    studio = bpy.data.scenes.new('Lotus Point | rig review')
    studio.world = scene.world
    studio.collection.objects.link(next(o for o in scene.objects if o.type=='LIGHT'))
    for state,x,yaw in [('REST',-2.65,0),('POSE',.06,27),('POSE',2.96,147)]:
        rig.data.pose_position = state
        bpy.context.view_layer.update()
        mesh = bpy.data.meshes.new_from_object(
            skin.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        place(studio.collection,mesh,(x,0,0),yaw=radians(yaw))
    floor = bpy.data.meshes.new('Seamless')
    floor.from_pydata([(-50,-50,0),(50,-50,0),(50,50,0),(-50,50,0)],[],[(0,1,2,3)])
    mat = bpy.data.materials.new('Dove grey')
    shader = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = (.27,.32,.43,1)
    floor.materials.append(mat)
    place(studio.collection,floor)
    camera = place(studio.collection,bpy.data.cameras.new('Poses'),(0,-12,4.6))
    camera.rotation_euler = (Vector((0,0,1.28))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 8.74
    studio.camera = camera
    studio.render.engine = scene.render.engine
    studio.cycles.device = scene.cycles.device
    studio.cycles.samples = 24
    studio.view_settings.look = scene.view_settings.look
    studio.render.resolution_x,studio.render.resolution_y = 1800,810
    studio.render.filepath = '//lemur-poses.png'
    bpy.ops.render.render(scene=studio.name,write_still=True)


if __name__=='__main__':
    if not bpy.app.background:
        raise RuntimeError('Use a background Blender process to render the rig review.')
    review(bpy.context.scene)
