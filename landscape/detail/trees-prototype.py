"""Build only the alternative conifer LODs for trees-prototype.mjs in memory."""
import base64
import json
import sys
from contextlib import contextmanager
from math import atan2, hypot
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'model'))
from valley import library
import export_web

original = library.boughs


def notched(m, h, rise, reach, count, low, high, droop, notch, x, far):
    first = len(m.v)
    original(m, h, rise, reach, count, low, high, droop, notch, x, far)
    if not far:
        return
    foot = first + 3 * count
    tip = foot + 1
    if h > .85:
        # Merge the tiny top cone into its neighbor. Spend its eight faces
        # where they affect the outline most, on the broad bottom tier.
        m.targets.update(dict.fromkeys(range(first, tip), tip))
        m.far[m.previous_peak] = m.v[tip]
        return
    m.previous_peak = tip
    if h > .22:
        return

    # The full tier alternates outer tips with higher, recessed gaps.
    # Keep four of each, with an underside meeting at the original foot.
    ring = [first + 3*j + k for j in range(count) for k in (0, 1)]
    m.thin(ring, 8)
    m.targets.pop(foot)
    phase = atan2(m.v[first].y, m.v[first].x - x)
    for i in range(8):
        k = m.targets[ring[round(i * count / 4)]]
        if i % 2:
            radius, z = .71 * reach, h + .22 * rise
        else:
            p = m.v[ring[2 * round(i * count / 8)]]
            radius, z = 1.09 * hypot(p.x - x, p.y), p.z - .05 * reach
        m.far[k] = library.radial(phase + i * library.tau / 8, radius, z) + library.Vector((x, 0, 0))


library.boughs = notched
crowns = {}
for mesh in library.library(bpy.data.materials.new('Preview'))[0]:
    if mesh.name.startswith(('Fir ', 'Larch ')):
        output = bytearray()
        count, distant = export_web.triangles(mesh, output)
        # Skip full geometry (nine floats and a packed color per face).
        crowns[mesh.name] = base64.b64encode(output[count * 40:]).decode()
print('CROWNS ' + json.dumps(crowns))


def layered(m, h, rise, reach, count, low, high, droop, notch, x, far):
    first = len(m.v)
    original(m, h, rise, reach, count, low, high, droop, notch, x, far)
    # Keep the small peak. Preserve the points and recesses of every
    # tier below it, merging the ridges into each tier's own apex.
    if h > .85:
        return
    tip = first + 3 * count + 1
    m.far.pop(tip, None)
    for j in range(first, tip):
        m.targets.pop(j, None)
    m.targets.update(dict.fromkeys(range(first + 2, tip - 1, 3), tip))


def rounded(m, *args, corners=None):
    base, (lower, waist, upper), tip = library.Mesh.lump(m, *args)
    # Retain the broad shoulder of each leaf cluster before it tapers.
    m.targets.update(dict.fromkeys(lower, base))
    m.thin(upper, corners or 4)
    return base, tip


limb = library.LodMesh.limb
fine = library.LodMesh.fine


@contextmanager
def fillers(m):
    start = len(m.v)
    with fine(m):
        yield
    # Small secondary lobes use the same three seven-sided rings as the
    # larger crowns. Keep their volume when the individual leaf sprays go.
    if len(m.v) - start == 23:
        peak = start + 22
        m.targets.update(dict.fromkeys(range(start + 15, peak + 1), peak))
        m.thin(list(range(start + 8, start + 15)), 5)


def trunk(m, *args, **kwargs):
    rows = limb(m, *args, **kwargs)
    if m.v[rows[0][0]].z < 0:
        for k in rows[0]:
            m.far.pop(k, None)
        # Straighten only the tiny bends between the bark markings.
        for row in rows[1:-1]:
            m.thin(row, 3)
    return rows


library.boughs = layered
library.LodMesh.lump = rounded
library.LodMesh.limb = trunk
library.LodMesh.fine = fillers
trees = library.library(bpy.data.materials.new('Middle'))[0]
middle = {}
for mesh in trees:
    output = bytearray()
    count, distant = export_web.triangles(mesh, output)
    middle[mesh.name.split('.')[0]] = base64.b64encode(output[count * 40:]).decode()
print('MIDDLE ' + json.dumps(middle))


def skyline(m, h, rise, reach, count, low, high, droop, notch, x, far):
    first = len(m.v)
    original(m, h, rise, reach, count, low, high, droop, notch, x, far)
    if h > .85:
        return
    # One four-face spray per tier costs the same as one eight-face
    # cone for every other tier. Keep the original twist of each layer.
    tips = list(range(first, first + 3 * count, 3))
    foot = first + 3 * count
    tip = foot + 1
    m.far.pop(tip, None)
    for i in range(first, tip):
        m.targets.pop(i, None)
    m.thin(tips, 3)
    for t in tips:
        m.targets[t + 1] = m.targets[t]
        m.targets[t + 2] = tip
    m.targets[foot] = tips[0]
    phase = atan2(m.v[first].y, m.v[first].x - x)
    for i in range(3):
        k = tips[round(i * count / 3)]
        p = m.v[k]
        radius = 1.2 * (.65 * reach + .35 * hypot(p.x - x, p.y))
        m.far[k] = library.radial(phase + i * library.tau / 3, radius, p.z) + library.Vector((x, 0, 0))


library.boughs = skyline
library.LodMesh.limb = limb
library.LodMesh.fine = fine
outline = {}
for mesh in library.library(bpy.data.materials.new('Skyline'))[0]:
    if mesh.name.startswith(('Fir ', 'Larch ')):
        output = bytearray()
        count, distant = export_web.triangles(mesh, output)
        outline[mesh.name.split('.')[0]] = base64.b64encode(output[count * 40:]).decode()
print('OUTLINE ' + json.dumps(outline))
