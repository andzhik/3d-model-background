"""The old well at Juniper Crossing, built by the hands that built the cottage.

Units are metres from the middle of the shaft, with the lane arriving from -X. The
well has its own seed, so a change here leaves the rest of the valley in place.
Every view in the browser counts these triangles, and South Tarn has few to spare.
"""
from math import cos, pi, sin, tau
from random import Random

from mathutils import Matrix, Vector

from .campfire import tube, turned
from .cottage import (HEART, MOSS, OLD_OAK, SILVERED, TEAL, Tiled, closed, knob,
                      loft, masonry, plate, rose, timber)
from .geometry import Mesh, blend, carve
from .homestead import EDGE, IRON, STONE, LitMesh
from .meadow import within

ORIGIN = (22.5,3.15,1.32)
SHAFT,CURB,RIM = .61,.86,1.0  # Inner and outer radius of the wall, and its height
WATER = -1.2  # Some 2.2 m below the coping, just above the level of the lake
POST,AXLE = 1.07,1.8
FLAGS = [(-1.42,-.72,.36),(-.86,-1.36,.33),(-.1,-1.5,.33),(.68,-1.28,.31)]
PAIL = Vector((.04,-.125,1.1))
LAMP = Vector((-POST,-.84,1.79))
HEMP = 'd6a256'
ROOF = Tiled((0,0,2.3),2.74,1.17,.9,sag=.075,wander=.05,seed=16)


def around(r,a,z):
    return Vector((r*cos(a),r*sin(a),z))


def dig(scene,group,mats):
    """Open the ground for the shaft. The wall hides the edge of the pit."""
    land = next(o for o in scene.objects if o.name.startswith('Watershed'))
    m = Mesh()
    m.rng = Random(403)
    m.solid([around(.78,tau*i/6,WATER-.1) for i in range(6)],(0,0,2),'5d5560')
    carve(land,m.emit(group,'Well pit',mats['land'],ORIGIN))


def curb(m):
    """Rubble laid in a ring, under a coping worn round by elbows and pails.
    The lining darkens on its way down to the water."""
    rand,pick = m.rng.uniform,m.rng.choice
    n = 10
    # The lining has its own seed. Skip its former draws to keep the stones in place.
    stones,m.rng = m.rng,Random(404)
    stones.getrandbits(64*40)
    with closed(m):
        rows = [[m.point(around(r,tau*i/n,z)) for i in range(n)]
                for r,z in ((CURB,WATER-.2),(CURB,.92),(SHAFT,.92),(SHAFT,.25),(SHAFT,-.45),(SHAFT,WATER))]
        for k,c in enumerate(('6e5c60','6e5c60','5d5560','4a4650','37363f')):
            m.join(rows[k],rows[k+1],c,.12)
        m.face(rows[0][::-1],'37363f')
        m.face(rows[-1],'2a5f6c')
    m.rng = stones
    def outside(u,z,d):
        return around(CURB+.07*(1-z)+d,u/CURB,z)
    masonry(m,outside,lambda z: (0,tau*CURB),-.1,.9,.36,.065,STONE)
    stones.getrandbits(64*8)
    a,n = .2,7
    for i in range(n):
        b = tau*(i+1)/n+.2+(rand(-.09,.09) if i<n-1 else 0)
        out,top = CURB+rand(.12,.18),RIM+rand(-.015,.02)
        rings = []
        for k in range(3):
            t = a+.012+(b-a-.024)*k/2
            rings.append([around(q,t,z) for q,z in (
                (SHAFT-.05,.89),(out,.89),(out,top-.04),(out-.06,top),(SHAFT-.03,top-.01))])
        loft(m,rings,[blend(pick(STONE),'b3a093',.45)*rand(.95,1.05)]*2)
        a = b
    for _ in range(3):  # Moss keeps to the shaded side
        t,r = rand(.3,pi-.3),rand(.09,.14)
        knob(m,around(rand(.76,.96),t,RIM),(r,r*rand(.6,1),.035),pick(MOSS))


def flags(m):
    """Flat stones keep feet out of the mud where the lane arrives."""
    rand = m.rng.uniform
    for x,y,r in FLAGS:
        turn,top = rand(0,tau),rand(.03,.05)
        ring = [(x+r*rand(.86,1.1)*cos(turn+tau*i/6),y+r*rand(.78,.98)*sin(turn+tau*i/6)) for i in range(6)]
        loft(m,[[(p,q,-.12) for p,q in ring],[(x+(p-x)*.92,y+(q-y)*.92,top) for p,q in ring]],
             [blend(m.rng.choice(STONE),'b3a093',.5)])


def frame(m):
    """Two crooked posts carry the cross ties, plates and boarded gables."""
    rand,pick = m.rng.uniform,m.rng.choice
    for s in (-1,1):
        foot,head = Vector((s*POST,0,-.14)),Vector((s*POST,0,2.16))
        bend = [foot.lerp(head,k)+Vector((rand(-.03,.03),rand(-.03,.03),0))*(0<k<1) for k in (0,.55,1)]
        tube(m,bend,[.13,.1,.11],
             [blend(pick(OLD_OAK),pick(SILVERED),.35) for _ in range(2)],6,side=(1,0,0))
        timber(m,(s*POST,-1.0,2.2),(s*POST,1.0,2.2),.16,.17)
        for t in (-1,1):
            tube(m,[(s*POST,t*.04,1.62),(s*POST,t*.24,1.92),(s*POST,t*.62,2.15)],
                 [.056,.05,.058],[pick(OLD_OAK)]*2,4)
        # Boards rise to the rafters, with a heart like the one over the dormer.
        def rake(u):
            return ROOF.on(1,s*POST,1-abs(u)/ROOF.span).z
        with within(m,Matrix.Rotation(s*tau/4,4,'Z')):
            for i in range(5):
                u = (i-2)*.36
                a,b = u-.173,u+.173
                top = [(b,rake(b)-.02),(a,rake(a)-.02)]
                if i==2:
                    top.insert(1,(0,rake(0)-.02))
                plate(m,[(a,2.24),(b,2.24)]+top,
                      -POST+.03,.07+.012*(i%2),blend(pick(SILVERED),'b0622f',rand(.1,.45)))
            if s<0:  # Faces the lane
                plate(m,[(x*1.25,z*1.25+2.68) for x,z in HEART],-POST-.03,.035,'5a372c')
    for t in (-1,1):
        m.beam((-1.3,t*.93,2.335),(1.3,t*.93,2.335),.12,pick(OLD_OAK),.13)


def windlass(m):
    """A worn log turns on an iron axle and lets the pail down."""
    tube(m,[(x,0,AXLE) for x in (-.96,-.1,.96)],[.09,.102,.09],
         [blend(m.rng.choice(SILVERED),'b0622f',.3) for _ in range(2)],7,side=(0,1,0))
    m.pole((-1.24,0,AXLE),(1.27,0,AXLE),.036,IRON,5)
    m.pole((-1.23,0,AXLE),(-1.18,0,AXLE),.08,IRON,6)
    tube(m,[(1.2,0,AXLE),(1.33,-.02,AXLE),(1.35,-.28,AXLE-.27),(1.43,-.315,AXLE-.305)],
         [.036,.036,.032,.028],[IRON]*3,4,side=(0,1,0))
    m.pole((1.41,-.315,AXLE-.305),(1.63,-.315,AXLE-.305),.036,'b0764a',5)
    # Turns of rope, drawn as one ribbed sleeve
    n = 6
    tube(m,[(-.22+.44*i/n,0,AXLE) for i in range(n+1)],[.128 if i%2 else .108 for i in range(n+1)],
         [blend(HEMP,'9c7038',.5*(i%2)) for i in range(n)],6,side=(0,1,0))
    # The pail hangs just clear of the coping, full to the brim.
    x,y,z = PAIL
    m.pole((x,y,z+.48),(x,y,AXLE),.017,HEMP,4)
    turned(m,x,y,[(z,.13,'8a5b3c'),(z+.31,.168,'9d6b45'),(z+.31,.143,'c29a78'),(z+.265,.138,'3b7f8c')],7)
    for h in (.05,.21):
        m.pole((x,y,z+h),(x,y,z+h+.04),.146+.11*h,IRON,7,.15+.11*h)
    arc = [(x+.166*cos(pi*k/5),y,z+.28+.21*sin(pi*k/5)) for k in range(6)]
    tube(m,arc,[.014]*6,[IRON]*5,3,side=(0,1,0))


def lantern(m):
    """The porch lantern again, on a hook under the front of the tie."""
    x,y,z = LAMP
    m.pole((x,y,z+.27),(x,y,2.15),.014,IRON,4)
    for h in (-.16,.16):
        m.box((x,y,z+h),(.23,.23,.045),IRON)
    m.glass((x,y,z),(.17,.17,.28),2.4,color='ffb844')
    for u in (-.09,.09):
        for v in (-.09,.09):
            m.box((x+u,y+v,z),(.02,.02,.3),IRON)
    m.pole((x,y,z+.18),(x,y,z+.28),.14,IRON,4,.03)


def lived_in(m):
    """A clay jug on the coping. A can waits to water the geraniums."""
    x,y = .08,-.83
    turned(m,x,y,[(RIM-.02,.07,'a95538'),(RIM+.09,.105,'bd6442'),(RIM+.24,.05,'d07c55'),
                  (RIM+.29,.066,'d07c55'),(RIM+.27,.045,'4a3029')],6)
    tube(m,[(x-.045,y-.03,RIM+.25),(x-.125,y-.085,RIM+.18),(x-.075,y-.05,RIM+.07)],
         [.017]*3,['bd6442']*2,3)
    x,y = FLAGS[-1][:2]
    teal = blend(TEAL[1],SILVERED[1],.15)
    turned(m,x,y,[(.03,.125,teal),(.27,.115,teal),(.31,.07,TEAL[2])],8)
    tube(m,[(x+.09,y-.03,.09),(x+.3,y-.105,.34)],[.03,.018],[teal],4)
    m.pole((x+.29,y-.1,.325),(x+.325,y-.113,.375),.02,EDGE,5,.05)
    tube(m,[(x-.1,y+.035,.12),(x-.2,y+.07,.26),(x-.1,y+.035,.41),(x+.05,y-.02,.3)],
         [.016]*4,[TEAL[2]]*3,3)


def climber(m):
    """A cutting from the porch rose has climbed the post and the gable."""
    rose(m,[(-1.2,.2,-.1),(-1.21,-.02,.8),(-1.2,.08,1.5),(-1.28,-.22,2.0),(-1.42,-.6,2.3)]+
         [ROOF.on(-1,-1.47,t,.12) for t in (.35,.65,.92)],36,13)


def well(scene,group,mats):
    dig(scene,group,mats)
    m = LitMesh()
    m.rng = Random(402)
    for step in (curb,flags,frame,windlass,lantern,lived_in):
        step(m)
    ROOF.build(m,4,.54,.12,bays=2)
    climber(m)
    return m.emit_lit(group,'Well | rubble curb, windlass & mossy roof',mats,ORIGIN)
