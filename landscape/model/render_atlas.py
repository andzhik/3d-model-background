"""Render the shared map and minimap without changing the saved workspace."""
from pathlib import Path

import bpy


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Render the Atlas in a separate background process.')
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.camera = scene.objects['Atlas | orthographic']
    scene.collection.children['07  |  Cumulus'].hide_render = True
    scene.render.resolution_x,scene.render.resolution_y = 1600,1200
    scene.cycles.samples = 16
    scene.render.filepath = str(Path(__file__).resolve().parents[1]/'flyover-map.png')
    bpy.ops.render.render(write_still=True)
