"""Editable keys for a level-horizon flight. No perspective-dependent geometry."""
from math import atan2, hypot, pi
from mathutils import Vector

import bpy

from .geometry import collection, place
from .terrain import cubic, POINT

PORTRAIT = (POINT+Vector((0,-7.8,1.6)), POINT+Vector((0,0,1.43)))

# (eye, aim) pairs separated by 2.5 seconds. The lens stays fixed.
ROUTE = [
    ((-17,-25,14), (7,3.75,2.81)),
    ((-10,-17,9.5), (9,4,2.94)),
    ((-2,-10.5,6.8), (12.5,5,3.42)),
    ((6,-7.7,5.8), (16,7.1,4.24)),
    ((14.5,-7.52,7.4), (17.5,8,4.49)),
    ((24,-7.1,11.2), (17.5,8,4.39)),
    ((33,.5,17.3), (16,7.4,3.42)),
    ((36,12,25), (14,7.5,2.8)),
    ((27,20.5,34), (8,5.3,2)),
    ((12,22,42), (-7,11,1.59)),
    ((-2,21,40), (-16,30,2.2)),
    ((-14,29,31), (-10,53,4)),
    ((-13.8,47,24), (6,82,6)),
    ((-1,63,19), (19,93,5.7)),
    ((17,75,13), (28,96,3.6)),
    ((33,83,9.3), (29,97,1.3)),
    ((34,90,14.5), (24,99,2.8)),
    ((25,93,16), (13,104,3.4)),
    ((14.8,96,11.8), (10,110.5,1.37)),
    ((10.1,98.8,5.7), (10,110.5,1.29)),
    ((9.55,101.55,2.54), (10,110.5,1.35)),
    PORTRAIT,
    ((10,102.83,1.92), (10,110.5,1.75)),
    ((10,102.97,1.92), (10,110.5,1.75)),
    ((10.3,103.4,2.28), (10,110.5,1.53)),
    ((11.2,105.2,5.8), (10,110.5,1.1)),
    ((12.2,110,10), (10,126,1.6)),
    ((14.1,122,14), (14,163,9)),
    ((16,140,17), (22,228,20)),
]
STEP = 60


def pose(eye,aim):
    x,y,z = Vector(aim)-Vector(eye)
    return (pi/2+atan2(z,hypot(x,y)),0,atan2(-x,y))


def cameras(scene):
    group = collection('09  |  Cameras',scene.collection)

    def camera(name,eye,aim):
        data = bpy.data.cameras.new(name)
        data.lens = 38
        data.clip_start, data.clip_end = .05,2500
        data.passepartout_alpha = 1
        obj = place(group,data,eye)
        obj.rotation_euler = pose(eye,aim)
        return obj

    shot = camera('Flight | crossing to Mirror Island',*ROUTE[0])
    scene.camera = shot
    scene.frame_start,scene.frame_end = 1,1+(len(ROUTE)-1)*STEP
    # Sample both curves before computing the heading, keeping the horizon
    # horizontal during the bank around the cottage and the island.
    for i in range(len(ROUTE)-1):
        for j in range(0,STEP+(1 if i==len(ROUTE)-2 else 0),6):
            eye,at = [cubic(*(Vector(ROUTE[k][part]) for k in
                        (max(0,i-1),i,i+1,min(i+2,len(ROUTE)-1))),j/STEP) for part in (0,1)]
            shot.location = eye
            shot.rotation_euler = pose(eye,at)
            for prop in ('location','rotation_euler'):
                shot.keyframe_insert(data_path=prop,frame=1+i*STEP+j)
    for i,name in [(0,'Juniper crossing'),(3,'The chalet'),(7,'East bank'),
                   (10,'The bends'),(13,'Mirror Lake'),(15,'Landing'),
                   (18,'Mirror Island'),(21,'Lotus Point'),(28,'North pass')]:
        scene.timeline_markers.new(name,frame=1+i*STEP)
    scene.frame_set(1)
    camera('Lotus Point | still',*PORTRAIT)
    free = camera('Scout | free flight',*ROUTE[0])
    free.data.lens = 43
    plan = camera('Atlas | orthographic', (0,0,311),(0,0,0))
    plan.data.type = 'ORTHO'
    plan.data.ortho_scale = 629
    plan.rotation_euler = (0,0,0)
