"""Submerged stone, driftwood and aquatic plants, in metres."""
from math import atan2, cos, sin, tau
from random import Random

from mathutils import Quaternion, Vector

from .geometry import Mesh, UP, blend, collection, place
from .terrain import ISLANDS, LANDING, bank_x, channel


def pondweed(r, blades, width, green):
    """Folded, tapering leaves growing from one root, swept by the current."""
    m = Mesh()
    for i in range(blades):
        angle = tau*(i+r.uniform(-.32,.32))/blades
        out = Vector((cos(angle),sin(angle),0))
        side = UP.cross(out)
        reach = r.uniform(.15,.62)
        height = r.uniform(.71,1.05)-reach*.42
        color = blend(green,'b0ed56',r.uniform(0,.38))
        root = m.point(out*.045-UP*.14)
        for t,w in [(.29,width),(.7,width*.74)]:
            p = out*(reach*t**1.4)+UP*(t*height)+Vector((.24*t*t,0,0))
            row = [m.point(p+d*w) for d in (-side,out*.36,side)]
            if t==.29:
                for j in range(3):
                    m.face((root,row[j],row[j-1]),color*.55)
            else:
                m.join(prev,row,color,.12)
            prev = row
        tip = m.point(out*reach+UP*height+Vector((.32,0,0)))
        for j in range(3):
            m.face((row[j-1],row[j],tip),blend(color,'d7e861',.34))
    return m


def driftwood(r, forks, bark):
    """A crooked trunk with splintered forks and pale broken ends."""
    m = Mesh()
    a = Vector((-1.24,0,.09))
    size = .135
    for i,side in enumerate(forks):
        b = a+Vector((r.uniform(.55,.82),r.uniform(-.23,.23),r.uniform(-.04,.12)))
        if i==1:
            # Seat the middle joint at the placement pivot, partly in the silt.
            b = Vector((0,0,.035))
        m.pole(a,b,size,bark,6,size*.74)
        if side:
            elbow = b+Vector((.27,side*r.uniform(.27,.55),r.uniform(.06,.23)))
            end = elbow+Vector((.42,side*.19,.12))
            m.pole(b,elbow,size*.57,bark,5,size*.39)
            m.pole(elbow,end,size*.39,blend(bark,'c19b75',.36),5,.015)
            m.pole(elbow,elbow+Vector((.08,side*.32,.16)),.028,bark,4,.012)
        size *= .74
        a = b
    m.pole(a,a+Vector((.44,.07,.07)),size,bark,5,.016)
    m.pole((-1.26,0,.09),(-1.23,0,.09),.112,'daac79',6)
    return m


def shallows(scene,basin,mat,rocks):
    group = collection('12  |  Riverbed & lake shallows',scene.collection)
    r = Random(902)
    plants = [pondweed(r,*args).data(f'Pondweed {i+1:02}',mat) for i,args in
              enumerate([(9,.065,'32a749'),(6,.11,'80b736')])]
    wood = [driftwood(r,*args).data(f'Driftwood {i+1:02}',mat) for i,args in
            enumerate([((1,-1,0),'633929'),((0,-1,1,-1),'875038')])]
    logs = []

    def settle(mesh,x,y,size,*,local=False):
        # Test the original slope before drawing sizes and rotations. Moving
        # a bed must not re-seed the next one, particularly at Mirror Island.
        u = x if local else bank_x(x,y)
        bed = basin.surface if local else basin.riverbed
        p,n,_,_ = bed.ray_cast((x,y,350),(0,0,-1))
        if p.z>-.24 or n.z<.62:
            return
        yaw = r.random()*tau
        if mesh in wood:
            yaw = r.choice((0,tau/2))+r.uniform(-.5,.5)
        elif mesh in rocks:
            scale = (size,size*r.uniform(.52,.93),size*r.uniform(.39,.8))
        if not local:
            p,n,_,_ = basin.surface.ray_cast((u,y,350),(0,0,-1))
            if p.z>-.24 or n.z<.62:
                return
        # Leave the berth and the first sweep of the oars clear.
        if LANDING[0]-8<u<LANDING[0] and -2<y-LANDING[1]<3.1:
            return
        if mesh in plants:
            # Keep the leaves upright even on sloping banks.
            size = min(size,-p.z-.08)
            rotation = Quaternion(UP,yaw)
            scale = (size,)*3
        else:
            if mesh in wood:
                # Most fallen limbs settle roughly along a depth contour.
                yaw += atan2(n.x,-n.y)
                scale = (size,)*3
            rotation = UP.rotation_difference(n) @ Quaternion(UP,yaw)
        # Leave room for the lowest trough, including the upslope end of a log.
        vertical = (rotation.inverted() @ UP)*Vector(scale)
        if p.z+max(vertical.dot(v.co) for v in mesh.vertices)>-.065:
            return
        if mesh in wood:
            if any((p-q).length<2.5 for q in logs):
                return
            logs.append(p)
        obj = place(group,mesh,p,scale)
        obj.rotation_euler = rotation.to_euler()

    def patch(x,y,s):
        # A few larger stones surrounded by smaller shingle and tufts.
        angle = r.random()*tau
        for i in range(r.randint(4,11)):
            dx,dy = r.gauss(0,s*1.45),r.gauss(0,s*.73)
            size = s*r.uniform(.59,1.1) if i<2 else s*r.uniform(.13,.48)
            settle(r.choice(rocks),x+dx*cos(angle)-dy*sin(angle),
                   y+dy*cos(angle)+dx*sin(angle),size)
        if r.random()<.68:
            for _ in range(r.randint(2,6)):
                settle(r.choice(plants),x+r.gauss(0,s),y+r.gauss(0,s),r.uniform(.39,1.14))
        if r.random()<.22:
            settle(r.choice(wood),x+r.uniform(-1,1),y+r.uniform(-1,1),r.uniform(.56,1.23))

    for _ in range(265):
        y = r.uniform(-198,204)
        x,w = channel(y)
        patch(x+r.choice((-1,1))*(w-r.uniform(.9,5.2)),y,r.uniform(.31,.94))
    for x,y,w,h in ISLANDS:
        for _ in range(24):
            a,d = r.random()*tau,r.uniform(1.1,5.4)
            patch(x+(w+d)*cos(a),y+(h+d)*sin(a),r.uniform(.36,.93))
    # Leave clear expanses in deeper water between occasional larger outcrops.
    for _ in range(85):
        y = r.choice((r.uniform(-186,-121),r.uniform(65,182)))
        x,w = channel(y)
        patch(x+r.uniform(-.8,.8)*w,y,r.uniform(.6,1.48))

    # Driftwood and beds of ribbon leaves near the crossing and the landing.
    for x,y in [(1.4,-6.7),(-1.6,4.7),(28.5,92.6),(28.8,101.7),(22.5,83),(15,139)]:
        settle(r.choice(wood),x,y,1)
        patch(x+.8,y-.75,.53)
    for x,y,size in [(27.8,94.1,.37),(29.5,95.2,.5),(27.5,90.2,.45),
                     (27.9,88.4,.35),(1.2,-8.7,.32),(-1.4,-6.6,.44)]:
        patch(x,y,size)
    for x,y,size in [(27.58,93.4,.41),(27.9,93.75,.58),(28.35,94.64,.69),
                     (28.54,94.97,.71),(28.83,95.19,.78),(28.2,91.35,.84)]:
        settle(r.choice(plants),x,y,size)

    # Gravel fans at the toe of the point and opposite the berth. Keep the
    # taller ribbon leaves out on the margins, clear of the turning water.
    r = Random(3602)
    for x,y,s in [(-10.98,32.16,.35),(-11.65,31.55,.42),(-10.23,37.86,.51),
                  (-28.6,34.15,.58),(-27.35,33.41,.48),(-28.07,31.45,.38)]:
        for dx,dy,k in [(0,0,1),(.57,-.22,.47),(-.33,.49,.34)]:
            settle(r.choice(rocks),x+dx,y+dy,k*s,local=True)
    for x,y,s in [(-11.3,32,.36),(-11.45,31.86,.41),(-10.07,37.6,.64),
                  (-9.88,37.96,.54),(-10.25,38.13,.46),(-28.82,34.72,.5),
                  (-28.26,34.56,.6),(-28.64,34.45,.45),(-27.86,31.75,.42)]:
        settle(r.choice(plants),x,y,s,local=True)
