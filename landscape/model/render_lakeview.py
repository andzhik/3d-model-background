"""Three Cycles views of Lakeview Landing, without saving changes to the scene."""
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'model'))

from valley.flight import pose


# Look across the bridge, follow the fork, then look out from the left seat.
VIEWS = [
    ('aerial',(-25.1,-45.7,31.2),(-1.28,29.4,.74),39),
    ('landing',(-15.48,20.3,8.65),(-8.08,35.54,1.62),39.5),
    ('bench',(-4.02,39.57,2.94),(11.8,96,3.16),48),
]


def render(scene):
    if not bpy.app.background:
        raise RuntimeError('Render in a separate background process.')
    scene.frame_set(625)
    scene.camera = scout = scene.objects['Scout | free flight']
    settings = scene.render
    settings.resolution_x,settings.resolution_y = 2400,1350
    settings.resolution_percentage = 100
    settings.image_settings.file_format = 'JPEG'
    settings.image_settings.quality = 98
    settings.use_persistent_data = True
    scene.cycles.samples = 32
    for name,eye,aim,lens in VIEWS:
        scout.location = eye
        scout.rotation_euler = pose(eye,aim)
        scout.data.lens = lens
        settings.filepath = str(ROOT/'detail'/f'lakeview-{name}.jpg')
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    render(bpy.context.scene)
