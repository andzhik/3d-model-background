"""Generate a standalone Alpenglow Flyover workspace with Blender 5.2."""
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'model'))

from valley.daylight import daylight, rim_normals
from valley.terrain import Basin
from valley.geometry import collection
from valley.homestead import hamlet
from valley.cottage import cottage
from valley.well import well
from valley.nature import populate
from valley.flight import cameras
from valley.gaze import tracking
from valley.lemur import lemur
from valley.shallows import shallows
from valley.mine import mine
from valley.waterfall import clear, waterfall
from valley.river import river
from valley.landmarks import landmarks
from valley.lotus import garden
from valley.undergrowth import undergrowth
from valley.fish import fish


def workspace(scene):
    for area in bpy.context.window.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        view = area.spaces.active
        view.camera = scene.camera
        view.clip_start,view.clip_end = .05,2500
        view.lens = 48
        view.region_3d.view_distance = 41
        view.region_3d.view_location = (7,5,4)
        view.region_3d.view_rotation = scene.camera.rotation_euler.to_quaternion()
        view.region_3d.view_perspective = 'CAMERA'
        view.region_3d.view_camera_zoom = 12
        view.overlay.show_overlays = False
        view.shading.type = 'SOLID'
        view.shading.light = 'STUDIO'
        view.shading.studio_light = 'outdoor.sl'
        view.shading.color_type = 'VERTEX'
        view.shading.background_type = 'WORLD'
        view.shading.show_specular_highlight = False
        view.shading.show_cavity = True
        view.shading.cavity_type = 'WORLD'
        view.shading.curvature_ridge_factor = .35
        view.shading.show_shadows = True
        view.shading.shadow_intensity = .36


def build():
    if not bpy.app.background:
        raise RuntimeError('Run in a new background process to preserve open Blender projects.')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = 'Alpenglow Flyover'
    mats = daylight(scene)
    group = collection('01  |  Watershed',scene.collection)
    basin = Basin(group,mats)
    crossing = hamlet(scene,mats,basin)
    cottage(scene,crossing,mats)
    well(scene,crossing,mats)
    rocks = populate(scene,basin,mats)
    skin = lemur(scene,mats['coat'])
    shallows(scene,basin,mats['land'],rocks)
    mine(scene,basin,mats,rocks)
    clear(scene,8)  # The first outline, which the forest floor grew around
    landmarks(scene,basin,mats)
    garden(basin,mats['land'])
    undergrowth(scene,basin)
    river(scene,basin,mats,rocks)
    waterfall(scene,mats,rocks)
    fish(scene,basin,mats['land'])
    cameras(scene)
    tracking(scene,skin)
    rim_normals(scene)
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = scene.camera
    workspace(scene)
    print(f'Built {len(scene.objects)} objects',flush=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'flyover.blend'),compress=True)


if __name__ == '__main__':
    build()
