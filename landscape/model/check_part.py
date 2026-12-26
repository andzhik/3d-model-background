"""Run part of check_flyover.py on the saved scene. landscape/verify.mjs calls this.

Arguments after --, as JSON: `checks` names site checks ('woodlot' runs
check_woodlot), or is 'sites' for all of them or 'rest' for everything else.
Together those two cover the whole of check_flyover.py. `points` lists [x, y]
where the flight floor is computed as the exporter does it.
"""
import inspect
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import check_flyover
import export_web as web


def site_checks(scene):
    """Checks that need only the scene. check() uses the result of check_lemur."""
    objects = [o for o in scene.objects if o.type=='MESH' and o.data.polygons]
    terrain = next(o for o in objects if o.name.startswith('Watershed'))
    given = dict(scene=scene,terrain=terrain,objects=objects)
    found = {}
    for name,check in inspect.getmembers(check_flyover,inspect.isfunction):
        names = inspect.signature(check).parameters
        if name.startswith('check_') and name!='check_lemur' and set(names)<=set(given):
            found[name.removeprefix('check_')] = check,[given[n] for n in names]
    return found


def run(scene,wanted):
    sites = site_checks(scene)
    if wanted=='rest':
        for name in sites:
            setattr(check_flyover,f'check_{name}',lambda *_: None)
        check_flyover.check(scene)
        return
    for name in sites if wanted=='sites' else wanted:
        if name not in sites:
            sys.exit(f'No check named {name}. Choose from: {", ".join(sorted(sites))}')
        check,args = sites[name]
        check(*args)


def floors(scene,points):
    """The four grid cells around each point and whatever sets the height there.
    The yoga flow is left out. It only matters close to the lemur."""
    bvh,parts = web.obstacles(web.linked(scene))
    parts += [(o.data.name,web.cascade(o)[2].astype(np.float32)) for o in web.moving(scene)]
    vertices = np.vstack([p for _,p in parts])
    ends = np.cumsum([len(p) for _,p in parts])
    cells = np.rint((vertices[:,:2]+web.RADIUS)/web.CELL).astype(int)
    size,edge = int(2*web.RADIUS/web.CELL)+1,web.REACH+1
    grid,causes = {},[]
    for x,y in points:
        i,j = (int((v+web.RADIUS)//web.CELL) for v in (x,y))
        columns,rows = (range(max(k-edge,0),min(k+edge+2,size)) for k in (i,j))
        floor = web.heights(bvh,vertices,columns,rows)
        for v in (j,j+1):
            for u in (i,i+1):
                grid[v*size+u] = int(floor[v-rows.start,u-columns.start])
        # The vertex that lifts the floor most, allowing for the slope down to here.
        gap = np.abs(cells-np.rint((np.array([x,y])+web.RADIUS)/web.CELL).astype(int))
        near,far = gap.min(1),gap.max(1)
        lift = vertices[:,2]-web.CELL*(web.SLOPES[1]*near+web.SLOPES[0]*(far-near))
        k = int(lift.argmax())
        where = ', '.join(f'{c:.2f}' for c in vertices[k])
        causes.append(f'{parts[np.searchsorted(ends,k,side="right")][0]} at ({where})')
    return dict(size=size,step=web.CELL,heights=grid,causes=causes)


if __name__=='__main__':
    options = json.loads(sys.argv[sys.argv.index('--')+1])
    scene = bpy.context.scene
    if options.get('points'):
        print('FLOORS',json.dumps(floors(scene,options['points'])))
    run(scene,options['checks'])
    print('PART PASSED')
