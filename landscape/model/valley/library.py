"""Linked models for the woods: trees, shrubs, granite, grasses and finds on the forest floor.

Each model stands on its root at the origin and has its own seed, so a change to
one leaves the others and the planting in place. Trees are one unit tall.
"""
from contextlib import contextmanager
from math import atan2, cos, hypot, pi, sin, tau
from random import Random

from mathutils import Vector

from .geometry import Mesh, UP, blend, tint

BARK, PALE, MOSS = '694132', 'eadcc4', '7f9a3c'
TREES = ('Fir ','Pine ','Larch ','Aspen ','Maple ','Willow ')


def radial(a,r=1,z=0):
    return Vector((r*cos(a),r*sin(a),z))


class LodMesh(Mesh):
    """Keep the destination of each edge collapse with the linked Blender mesh.

    `targets` names the corner that stands for each vertex at a distance. `far`
    moves that corner, to fill the space left by the detail around it.
    Trees override some targets at middle distance, using the original positions."""
    def __init__(self,seed):
        super().__init__()
        self.rng = Random(seed)
        self.targets,self.far = {},{}
        self.middle = {}
        self.untinted = set()

    def thin(self,row,sides,targets=None):
        # Keep evenly spaced corners in winding order, including the first.
        if targets is None:
            targets = self.targets
        stride = len(row)/sides
        for j,index in enumerate(row):
            corner = round(j/stride)%sides
            targets[index] = row[round(corner*stride)]

    @contextmanager
    def fine(self):
        """Whatever is built inside shrinks to a point in the distant version."""
        first = len(self.v)
        yield
        self.targets.update(dict.fromkeys(range(first,len(self.v)),first))

    @contextmanager
    def pure(self):
        """Faces that keep their color when the foliage of a copy is tinted."""
        first = len(self.f)
        yield
        self.untinted.update(range(first,len(self.f)))

    def limb(self,points,radii,colors,sides=6):
        """A crooked, tapering trunk or bough. At a distance it becomes a
        straight spike, with its point hidden in the crown. The first ring is
        level, so a trunk meets the ground."""
        points = [Vector(p) for p in points]
        rows,side = [],None
        for i,(p,r) in enumerate(zip(points,radii)):
            axis = (points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
            if not i and axis.z>.8:
                axis = UP
            side = axis.orthogonal().normalized() if side is None else (side-axis*side.dot(axis)).normalized()
            other = axis.cross(side)
            rows.append([self.point(p+(side*cos(j*tau/sides)+other*sin(j*tau/sides))*r) for j in range(sides)])
        if isinstance(colors,str):
            colors = [colors]*(len(points)-1)
        with self.pure():
            for low,high,c in zip(rows[:-1],rows[1:],colors,strict=True):
                self.join(low,high,c,.08)
            self.face(rows[0][::-1],tint(colors[0])*.8)
            self.face(rows[-1],tint(colors[-1])*1.08)
        self.thin(rows[0],3)
        self.thin(rows[-1],1)
        if points[0].z<0:
            # Keep the bends and bark markings until the skyline.
            for row in rows[1:-1]:
                self.thin(row,3,self.middle)
            # Make up for the taper where the trunk is in view.
            for i in {self.targets[v] for v in rows[0]}:
                self.far[i] = points[0].lerp(self.v[i],1.2)
        for row in rows[1:-1]:
            self.targets.update((v,self.targets[root]) for v,root in zip(row,rows[0]))
        return rows

    def lump(self,*args,corners=None,filler=False):
        # Each lobe retains its own colour, waist, base and peak.
        base,(lower,waist,upper),tip = super().lump(*args)
        if filler:
            # Secondary lobes keep a small waist before disappearing entirely.
            self.targets.update(dict.fromkeys(range(base,tip+1),base))
            self.thin(waist,5,self.middle)
            self.middle.update(dict.fromkeys((*upper,tip),tip))
            return base,tip
        # The broad shoulder and full waist give the middle crown its volume.
        self.middle.update((v,v) for v in waist)
        self.thin(upper,corners or 4,self.middle)
        self.targets.update(dict.fromkeys(lower,base))
        self.targets.update(dict.fromkeys(upper,tip))
        self.thin(waist,corners or (4 if len(waist)<8 else 6))
        # A few corners cut inside the round lobe. Push them out to its outline.
        center,(a,b,c) = Vector(args[0]),args[1]
        for j in {self.targets[i] for i in waist}:
            d = self.v[j]-center
            self.far[j] = center+Vector((d.x*1.24,d.y*1.24,d.z))
        return base,tip

    def fleck(self,p,out,length,width,color):
        """A spray of leaves or a tuft of needles that breaks up the outline."""
        out = Vector(out).normalized()
        side = out.orthogonal().normalized()
        other = out.cross(side)
        turn = self.rng.uniform(0,tau)
        with self.fine():
            ring = [self.point(Vector(p)+(side*cos(turn+j*tau/3)+other*sin(turn+j*tau/3))*width) for j in range(3)]
            tip = self.point(Vector(p)+out*length)
            self.face(ring[::-1],tint(color)*.7)
            for j in range(3):
                self.face((ring[j-1],ring[j],tip),tint(color)*self.rng.uniform(.9,1.12))

    def data(self,name,material):
        data = super().data(name,material)
        ends = [self.targets.get(i,i) for i in range(len(self.v))]
        data.attributes.new('Distant vertex','INT','POINT').data.foreach_set('value',ends)
        spots = [c for i in ends for c in self.far.get(i,self.v[i])]
        data.attributes.new('Distant position','FLOAT_VECTOR','POINT').data.foreach_set('vector',spots)
        if name.startswith(TREES):
            middle = [self.middle.get(i,end) for i,end in enumerate(ends)]
            data.attributes.new('Middle vertex','INT','POINT').data.foreach_set('value',middle)
        if self.untinted:
            keep = data.attributes.new('Untinted','FLOAT','FACE')
            keep.data.foreach_set('value',[float(i in self.untinted) for i in range(len(self.f))])
        return data


# Conifers

def boughs(m,h,rise,reach,count,low,high,droop,notch,x,peak):
    """One tier of a conifer. Each bough has a ridge and a drooping tip, with
    a gap on either side of it that shows the shaded tier below."""
    r = m.rng.uniform
    phase = r(0,tau)
    tips,gaps,ridges = [],[],[]
    for j in range(count):
        a = phase+(j+r(-.17,.17))*tau/count
        d = reach*r(.83,1.13)
        tips.append(m.point(radial(a,d,h-droop*d)+Vector((x,0,0))))
        b = a+pi/count
        gaps.append(m.point(radial(b,reach*notch*r(.88,1.1),h+rise*r(.2,.3))+Vector((x,0,0))))
        ridges.append(m.point(radial(a+r(-.07,.07),d*.45,h+rise*r(.4,.5))+Vector((x,0,0))))
    foot = m.point((x,0,h+rise*.16))
    tip = m.point((x,0,h+rise))
    for j in range(count):
        c = blend(low,high,r(0,.42))
        light = blend(c,high,.5)
        m.face((gaps[j-1],tips[j],ridges[j]),c*r(.86,.98))
        m.face((tips[j],gaps[j],ridges[j]),light*r(.94,1.08))
        m.face((gaps[j-1],ridges[j],ridges[j-1]),tint(low)*r(.8,.92))
        m.face((ridges[j-1],ridges[j],tip),c*r(.92,1.08))
        m.face((tips[j],gaps[j-1],foot),tint(low)*.6)
        m.face((gaps[j],tips[j],foot),tint(low)*.6)
    # Both levels fold the ridges into the apex. Only the small top cone
    # loses its notches at middle distance.
    m.targets.update(dict.fromkeys(ridges,tip))
    m.thin(tips,min(count,5) if peak else 3)
    m.targets.update((g,m.targets[t]) for g,t in zip(gaps,tips))
    m.targets[foot] = tips[0]
    if peak:
        return
    m.middle.update((v,v) for v in (*tips,*gaps,foot))
    # One triangular spray per tier, with its original twist and a wider skirt.
    p = m.v[tips[0]]
    angle = atan2(p.y,p.x-x)
    for i in range(3):
        k = tips[round(i*count/3)]
        p = m.v[k]
        radius = 1.2*(.65*reach+.35*hypot(p.x-x,p.y))
        m.far[k] = radial(angle+i*tau/3,radius,p.z)+Vector((x,0,0))


def conifer(seed,width,tiers,count,start,low,high,droop=.3,notch=.58,overlap=2.6,sweep=0,bark=BARK,taper=.9,crown=.62):
    """A stack of overlapping boughs tapering to a small peak."""
    m = LodMesh(seed)
    r = m.rng.uniform
    m.limb([(0,0,-.068),(0,0,.025),(sweep*crown**2,0,crown)],[.034,.021,.007],[tint(bark)*.86,bark],5)
    for i in range(2):
        # Dead snags below the living skirt.
        a = r(0,tau)
        z = start*r(.62,.95)
        m.fleck(radial(a,.012,z),radial(a,1,r(-.1,.35)),r(.045,.075),.006,tint(bark)*1.15)
    step = (.9-start)/(tiers-1)
    for i in range(tiers):
        t = i/(tiers-1)
        h = start+(.9-start)*t**.94
        rise = 1-h if i==tiers-1 else min(1-h,overlap*step*(1-.2*t))
        reach = width*(.94*(1-t)**taper+.075)*r(.94,1.06)
        c = blend(low,high,.34*t+r(-.03,.05))
        boughs(m,h,rise,reach,count if t<.7 else max(5,count-1),c,blend(c,high,.45+.3*t),
               droop*(1-.55*t),notch,sweep*h*h if i<tiers-1 else sweep,
               i==tiers-1)
    return m


def pine():
    """An old Scots pine. Orange upper bark and a billowing crown of dense plates."""
    m = LodMesh('Pine 01')
    r = m.rng.uniform
    m.limb([(0,0,-.07),(0,0,.03),(.022,.006,.28),(-.012,-.012,.55),(.014,.004,.88)],
           [.038,.024,.02,.016,.008],['5a4038','74483a','a9623f','c67d4f'])
    for angle,reach,z,w,h,keep in [(.5,.12,.47,.115,.055,True),(2.6,.13,.54,.125,.06,True),(4.5,.125,.58,.12,.06,True),
                                   (1.4,.115,.66,.125,.065,True),(3.4,.105,.72,.12,.065,True),(5.5,.105,.74,.12,.065,True),
                                   (.7,.06,.8,.105,.06,False),(3.9,.05,.84,.105,.065,False),(0,.006,.92,.12,.08,True)]:
        p = radial(angle,reach,z)
        tone = blend('38693f','86a34a',(z-.45)*1.6+r(-.1,.1))
        if keep:
            m.lump(p,(w,w*r(.85,1),h),tone,7,.13,corners=5)
        else:
            m.lump(p,(w,w*.9,h),tone,7,.13,filler=True)
        if reach>.1:
            root = radial(angle,.012,z-r(.09,.12))
            with m.fine():
                m.limb([root,p-UP*.02],[.011,.005],'a9623f',4)
        for k in range(6):
            # Tufts of needles brush up around the edge of each plate.
            a = k*tau/6+r(-.35,.35)
            m.fleck(p+radial(a,w*r(.66,.84),h*r(-.1,.45)),radial(a,1,r(.35,1)),
                    r(.045,.066) if z<.9 else .034,.027,blend(tone,'b9c65c',r(.05,.5)))
    # Two bare stubs where the lower boughs broke off.
    for a,z in [(3.4,.3),(1.1,.38)]:
        m.fleck(radial(a,.01,z),radial(a,1,.2),.07,.008,'8d5a42')
    return m


# Broadleaf trees

def crown(m,lobes,low,high,flecks=0,sides=7,size=.05):
    """Overlapping lobes from the shaded skirt up to the sunlit top. Those with
    a final False fill in the crown nearby and vanish at a distance."""
    r = m.rng.uniform
    zs = [z for _,_,z,*_ in lobes]
    top = max(z+h for _,_,z,_,h,*_ in lobes)
    for x,y,z,w,h,*flags in lobes:
        t = (z-min(zs))/(max(zs)-min(zs))
        c = blend(low,high,t*.85+r(-.12,.12))
        args = (x,y,z),(w,w*r(.86,1.08),h),c,sides,.13
        m.lump(*args,corners=5 if w>.15 else 4,filler=flags==[False])
        for k in range(flecks):
            # Sprays of leaves, laid like shingles down the sides of the lobe.
            a,lift = k*2.4+r(-.5,.5),r(-.45,.8)
            flat = (1-lift*lift)**.5
            out = Vector((flat*cos(a),flat*sin(a),lift))
            p = Vector((x+.8*w*out.x,y+.8*w*out.y,z+.8*h*out.z))
            length = size*r(1.1,1.7)
            if p.z+.5*length<top-.015:
                m.fleck(p,out+Vector((r(-.4,.4),r(-.4,.4),r(-1.15,-.1))),length,size*r(.75,1.05),
                        blend(c,high,r(.1,.95))*r(.9,1.04))


def birch_trunk(m,points,radii,marks):
    """White bark with dark, uneven rings between the lower branches."""
    path,widths,colors = [Vector(points[0])],[radii[0]],[]
    count = len(points)-1
    for i in range(count):
        a,b = Vector(points[i]),Vector(points[i+1])
        for t in (marks if 0<i<count else ()):
            for k,c in ((t-.035,PALE),(t+.035,'54474a')):
                path.append(a.lerp(b,k))
                widths.append(radii[i]+(radii[i+1]-radii[i])*k)
                colors.append(c)
        path.append(b)
        widths.append(radii[i+1])
        colors.append('8b7b74' if not i else PALE)
    m.limb(path,widths,colors,6)


def fork(m,a,b,r,color):
    a,b = Vector(a),Vector(b)
    with m.fine():
        m.limb([a,a.lerp(b,.55)+UP*.012,b],[r,r*.75,r*.4],color,4)


def aspens():
    """A single birch, a pair from one root and a tall, narrow column."""
    m = LodMesh('Aspen 01')
    birch_trunk(m,[(0,0,-.08),(0,0,.02),(.012,.004,.4),(-.01,0,.78)],[.036,.024,.019,.008],(.28,.55,.86))
    fork(m,(.008,.003,.34),(.1,.03,.5),.012,PALE)
    fork(m,(0,0,.4),(-.09,-.05,.56),.012,PALE)
    crown(m,[(0,.005,.873,.105,.127),(.075,.05,.74,.112,.125),(-.085,.04,.71,.115,.125),(.015,-.095,.7,.112,.125),
             (.115,-.03,.58,.1,.11),(-.115,-.045,.55,.1,.1),(.01,.115,.57,.105,.11),(.03,.01,.5,.1,.1,False),
             (.055,-.115,.49,.075,.08,False)],'dc9321','ffd659',6,size=.046)
    yield m

    m = LodMesh('Aspen 02')
    birch_trunk(m,[(.018,0,-.08),(.022,0,.02),(.075,.02,.42),(.085,.03,.8)],[.033,.021,.017,.007],(.35,.74))
    birch_trunk(m,[(-.02,.004,-.08),(-.026,.004,.02),(-.09,-.02,.36),(-.115,-.03,.66)],[.027,.018,.014,.006],(.42,.8))
    crown(m,[(.08,.03,.885,.1,.115),(.145,.055,.75,.09,.1),(.03,.085,.74,.09,.105),(.075,-.05,.7,.1,.1),
             (.12,.02,.6,.08,.08,False),(-.11,-.03,.72,.095,.105),(-.165,.02,.6,.08,.09),(-.08,-.095,.6,.085,.09),
             (-.1,.04,.52,.075,.075,False)],'eab02f','ffe57c',5,size=.044)
    yield m

    m = LodMesh('Aspen 03')
    birch_trunk(m,[(0,0,-.08),(0,0,.02),(-.01,0,.36),(.006,0,.82)],[.034,.021,.017,.007],(.3,.7))
    crown(m,[(0,0,.885,.068,.115),(.035,.025,.77,.085,.11),(-.045,-.01,.7,.09,.115),(.03,-.045,.61,.095,.11),
             (-.02,.055,.55,.098,.11),(.055,.02,.47,.09,.1),(-.055,-.035,.44,.09,.1),(.005,0,.36,.075,.08,False)],
          'a5b43a','e6da5e',6,size=.044)
    yield m


def maples():
    """A dense round maple, a spreading oak and an open crown in three tiers."""
    m = LodMesh('Maple 01')
    m.limb([(0,0,-.08),(0,0,.025),(.012,-.006,.26),(0,0,.52)],[.056,.034,.029,.018],['5b3a30','744532','7f4d37'],7)
    for a,z in [(.3,.24),(2.3,.27),(4.3,.25)]:
        fork(m,radial(a,.012,z),radial(a,.17,z+.25),.017,'744532')
    crown(m,[(0,0,.86,.17,.14),(.15,.05,.75,.155,.14),(-.12,.12,.73,.16,.14),(-.1,-.13,.75,.155,.135),(.08,-.17,.67,.14,.125),
             (.225,-.05,.6,.13,.115),(.08,.2,.6,.14,.12),(-.225,.01,.59,.14,.12),(-.05,-.23,.55,.11,.1,False),(0,0,.58,.17,.12,False)],
          'c94f22','f7a035',7,size=.062)
    yield m

    m = LodMesh('Maple 02')
    m.limb([(0,0,-.08),(0,0,.03),(-.02,.01,.2),(.015,0,.4),(0,0,.6)],[.075,.044,.036,.029,.014],['4d3a33','624739','6b4d3c','6b4d3c'],7)
    for a,z,d in [(.1,.24,.25),(1.9,.3,.2),(3.2,.22,.26),(4.9,.28,.21)]:
        fork(m,radial(a,.015,z),radial(a,d,z+.24),.02,'624739')
    crown(m,[(.02,.01,.87,.18,.13),(.2,.06,.72,.155,.115),(-.19,.08,.73,.16,.115),(.02,-.19,.73,.165,.115),(.03,.21,.69,.15,.11),
             (.295,-.03,.55,.13,.09),(-.3,-.03,.54,.135,.09),(.14,-.2,.56,.12,.085,False),(-.14,-.2,.55,.125,.09),(0,0,.62,.19,.11,False)],
          '557b33','b3bd4d',7,size=.06)
    yield m

    m = LodMesh('Maple 03')
    m.limb([(0,0,-.08),(0,0,.025),(.035,0,.25),(-.02,.01,.5),(.015,0,.78)],[.052,.031,.026,.019,.008],['60402f','744f38','84593d','8a5f41'],7)
    for a,b in [((.02,0,.22),(.2,.05,.46)),((0,0,.36),(-.2,-.04,.6)),((-.01,.01,.46),(.06,.17,.66))]:
        fork(m,a,b,.017,'84593d')
    crown(m,[(.015,0,.9,.13,.1),(.095,-.055,.82,.12,.095),(-.08,.06,.82,.12,.095),(-.21,-.05,.66,.135,.095),(-.13,-.14,.64,.11,.085),
             (.06,.19,.7,.125,.09),(.22,.05,.52,.14,.095),(.16,-.1,.55,.12,.085),(.27,.14,.5,.085,.07,False),(-.28,.05,.62,.085,.07,False)],
          'd97f1f','ffcf55',6,size=.052)
    yield m


def willow():
    """A leaning bank willow. Long curtains of leaves hang from the dome."""
    m = LodMesh('Willow 01')
    r = m.rng.uniform
    m.limb([(0,0,-.08),(0,0,.03),(.05,0,.24),(.03,.02,.46),(.06,.01,.66)],[.07,.043,.035,.03,.014],['4f4336','66553f','70603f','70603f'],7)
    fork(m,(.045,0,.3),(-.14,.05,.6),.022,'66553f')
    fork(m,(.045,0,.28),(.22,-.05,.58),.022,'66553f')
    crown(m,[(.03,0,.86,.19,.14),(.2,.03,.74,.16,.13),(-.15,.07,.75,.17,.13),(.02,-.18,.73,.16,.125),(.05,.19,.72,.155,.12)],
          '7f9a3a','c5cc5c',6,size=.06)
    for i in range(17):
        a = (i+r(-.25,.25))*tau/17
        d = r(.25,.335)
        top = Vector((.03,0,0))+radial(a,d*.88,r(.68,.76))
        fall = r(.27,.47)
        c = blend('7d9738','ced164',r(0,.85))
        rows = []
        for t,w in [(0,.045),(.45,.058)]:
            p = top+radial(a,d*.27*t,-fall*t)
            u = radial(a+pi/2)
            rows.append([m.point(p+u*w),m.point(p+radial(a,w*.62)),m.point(p-u*w)][::-1])
        tip = m.point(top+radial(a,d*.17,-fall))
        # Hanging down, so the rings wind the other way around.
        m.face(rows[0],c*.8)
        m.join(rows[1],rows[0],c,.1,True)
        for j in range(3):
            m.face((rows[1][j],rows[1][j-1],tip),c*r(.86,1.02))
        if i%2:
            m.targets.update(dict.fromkeys((*rows[0],*rows[1],tip),rows[0][0]))
        else:
            m.targets.update(zip(rows[1],rows[0]))
    return m


# Granite

def rock(seed,sides,rings,pigment,cuts=(),moss=0,lichen=0,wobble=.07,m=None,shift=(0,0),far=5,crest=.1,lean=(0,0)):
    """Stacked rings from the buried foot to the crest. `cuts` are planes, as an
    angle, a slope and a distance, that split flat faces off the flanks. Lichen
    and moss settle on the faces that look up."""
    m = m or LodMesh(seed)
    r = m.rng.uniform
    phase = r(0,tau)
    outline = [(phase+tau*(i+r(-.2,.2))/sides,r(.86,1.1)) for i in range(sides)]
    planes = [(Vector((cos(a)*cos(s),sin(a)*cos(s),sin(s))),d) for a,s,d in cuts]
    def carve(p):
        for n,d in planes:
            p -= n*max(0,p.dot(n)-d)
        return p+Vector((shift[0]+lean[0]*p.z,shift[1]+lean[1]*p.z,0))
    first,rows = len(m.v),[]
    for k,(z,radius) in enumerate(rings):
        row = []
        for a,w in outline:
            d = radius*w*r(1-wobble,1+wobble)
            row.append(m.point(carve(radial(a+r(-.09,.09),d,z+r(-wobble,wobble)))))
        rows.append(row)
    tip = m.point(carve(Vector((r(-.12,.12),r(-.12,.12),rings[-1][0]+crest))))
    start = len(m.f)
    m.face(rows[0][::-1],pigment)
    for low,high in zip(rows,rows[1:]):
        m.join(low,high,pigment,0,True)
    for j in range(sides):
        m.face((rows[-1][j-1],rows[-1][j],tip),pigment)
    for i in range(start,len(m.f)):
        f = m.f[i]
        n = m.normal(f)
        z = sum(m.v[j].z for j in f)/len(f)
        c = blend(pigment,'dec4ab',.13*max(0,z)+.1*max(0,n.z))*(.92+.15*n.z)
        if lichen and n.z>-.1 and r(0,1)<lichen:
            c = blend(c,m.rng.choice(('c3b06a','c9c7b4','a98f5e')),r(.25,.6))
        if moss and n.z+r(-.22,.22)>1-moss and z>-.2:
            c = blend('5f8038','96aa45',r(0,.9))*r(.88,1.06)
        m.colors[i] = c*r(.94,1.06)
    # Keep the lowest and highest corners, a waist and a rounded shoulder.
    foot = min(range(sides),key=lambda j:m.v[rows[0][j]].z)
    m.thin(rows[0][foot:]+rows[0][:foot],3)
    crest = max(range(first,len(m.v)),key=lambda j:m.v[j].z)
    waist = max(range(1,len(rows)-1),key=lambda k:rings[k][1])
    shoulder = len(rows)-2 if len(rows)-2>waist else len(rows)-1
    m.thin(rows[waist],far)
    for k in range(1,waist):
        m.targets.update((v,m.targets[w]) for v,w in zip(rows[k],rows[waist]))
    m.thin(rows[shoulder],far)
    for k in range(waist+1,shoulder):
        m.targets.update((v,m.targets[w]) for v,w in zip(rows[k],rows[shoulder]))
    m.targets.update(dict.fromkeys((v for v in (*(j for row in rows[shoulder+1:] for j in row),tip)),crest))
    if crest in rows[shoulder]:
        # The kept corners already include the crest once it stands for its neighbours.
        old = m.targets[crest]
        m.targets.update((v,crest) for v in rows[shoulder] if m.targets[v]==old)
    return m


def granite():
    """Six solid shapes. The falls, the mine and the lake bed stack them as well,
    so each fills about a unit radius from -0.7 to 1."""
    # A boulder worn round by the ice, scattered with lichen.
    yield rock('Granite 01',9,[(-.64,.7),(-.22,.98),(.24,1.0),(.62,.83),(.86,.5)],'7d7a89',
               [(.6,.15,.86),(3.6,.35,.8)],lichen=.16,wobble=.06)
    # Split by frost, with one half settled lower than the other.
    m = rock('Granite 02',7,[(-.62,.62),(-.08,.86),(.48,.78),(.82,.5)],'77707e',
             [(0,.04,.3)],shift=(-.36,0),far=3)
    yield rock('Granite 02b',7,[(-.62,.6),(-.14,.82),(.3,.74),(.58,.44)],'81788a',
               [(pi,.08,.24)],m=m,shift=(.4,.05),far=3)
    # Three beds that have slipped over each other.
    m = rock('Granite 03',7,[(-.66,.86),(-.16,1.0),(-.02,.86)],'666f82',[(2.2,0,.78)],
             lichen=.07,wobble=.045,far=4,crest=.02)
    with m.fine():
        rock('Granite 03b',7,[(-.12,.78),(.3,.86),(.42,.7)],'7c7d8e',[(.7,0,.6)],wobble=.04,m=m,shift=(.14,-.1),crest=.03,lean=(.1,.06))
    yield rock('Granite 03c',6,[(.3,.56),(.74,.6),(.86,.44)],'908b98',[(3.8,0,.42)],lichen=.1,wobble=.04,m=m,
               shift=(-.12,.1),far=3,crest=.05,lean=(-.06,.05))
    # A crag. Steep splinters lean on the tallest one.
    m = rock('Granite 04',6,[(-.66,.74),(.1,.68),(.66,.44)],'8d817f',[(.5,.1,.5),(3.4,.16,.5)],
             wobble=.05,far=4,crest=.32,lean=(.1,.04),shift=(-.06,.04))
    with m.fine():
        rock('Granite 04b',5,[(-.66,.56),(-.02,.5),(.4,.3)],'7d7376',[(1.8,.1,.36)],
             wobble=.05,m=m,shift=(.5,-.24),crest=.2,lean=(-.16,.1))
        rock('Granite 04c',5,[(-.62,.5),(-.1,.44),(.14,.26)],'998c86',lichen=.12,
             wobble=.05,m=m,shift=(-.34,-.5),crest=.12,lean=(.12,.16))
    yield m
    # Damp and mossy, from under the trees.
    yield rock('Granite 05',8,[(-.64,.74),(-.16,1.0),(.34,.94),(.72,.7),(.9,.36)],'6f6a70',
               [(1.2,.2,.84)],moss=.44,wobble=.07)
    # A square block fallen from the cliffs, with one corner knocked off.
    yield rock('Granite 06',8,[(-.66,.9),(-.1,1.05),(.5,1.02),(.8,.86),(.9,.5)],'66758a',
               [(.35,.05,.74),(.35+pi/2,-.04,.72),(.35+pi,.05,.75),(.35-pi/2,.02,.7),(1.1,.75,.86)],lichen=.1,wobble=.05)


# Shrubs

def berry(m,p,size,color):
    with m.fine(),m.pure():
        ring = [m.point(p+radial(j*tau/4+.6,size)) for j in range(4)]
        low,high = m.point(p-UP*size),m.point(p+UP*size)
        for j in range(4):
            m.face((ring[j],ring[j-1],low),tint(color)*.75)
            m.face((ring[j-1],ring[j],high),tint(color)*m.rng.uniform(.95,1.15))


def shrubs():
    """Spreading juniper, a bush heavy with berries and one turning red for the autumn."""
    m = LodMesh('Juniper 01')
    r = m.rng.uniform
    for x,y,z,w,h in [(-.42,.02,.3,.52,.48),(.14,.2,.48,.56,.6),(.55,-.16,.24,.46,.42),(-.04,-.42,.28,.46,.44)]:
        c = blend('3c6b45','86a24a',z*.9+r(-.12,.12))
        m.lump((x,y,z),(w,w*.92,h),c,7)
        for _ in range(5):
            a,lift = r(0,tau),r(.1,.75)
            out = radial(a,(1-lift*lift)**.5,lift)
            p = Vector((x+.85*w*out.x,y+.85*w*out.y,z+.8*h*out.z))
            m.fleck(p,out+UP*.7,r(.17,.26) if p.z<.75 else .1,.085,blend(c,'b7c765',r(.1,.6)))
    yield m

    m = LodMesh('Juniper 02')
    r = m.rng.uniform
    for x,y,z,w,h in [(-.36,.1,.4,.48,.52),(.1,.24,.6,.48,.52),(.46,-.12,.38,.48,.5),(-.02,-.36,.42,.46,.5)]:
        c = blend('47703a','7f983f',z*.9+r(-.1,.1))
        m.lump((x,y,z),(w,w*.95,h),c,6)
        for _ in range(4):
            a,lift = r(0,tau),r(-.05,.7)
            out = radial(a,(1-lift*lift)**.5,lift)
            p = Vector((x+.93*w*out.x,y+.9*w*out.y,z+.87*h*out.z))
            berry(m,p,.085,m.rng.choice(('d8432f','c4302f','ef6a3a')))
    yield m

    m = LodMesh('Juniper 03')
    r = m.rng.uniform
    for x,y,z,w,h in [(-.4,-.08,.28,.48,.4),(.02,.26,.42,.52,.5),(.46,.06,.32,.5,.44),(.08,-.4,.26,.48,.38)]:
        c = blend('c94a2c','f0a63c',r(.05,.85))
        m.lump((x,y,z),(w,w*.9,h),c,7)
        for _ in range(8):
            a,lift = r(0,tau),r(0,.8)
            out = radial(a,(1-lift*lift)**.5,lift)
            p = Vector((x+.86*w*out.x,y+.86*w*out.y,z+.84*h*out.z))
            m.fleck(p,out+UP*r(-.5,.4),.2 if p.z<.65 else .07,.12,blend(c,m.rng.choice(('ffc451','dd4a2f','a9b24a')),r(.4,.95)))
    yield m


# Grasses, flowers and the forest floor

def blade(m,root,out,reach,height,width,color):
    """One leaf of grass, closed at the root."""
    a = out.to_2d().angle_signed(Vector((1,0)),0)
    ids = [m.point(root+radial(a+j*tau/3,width)) for j in range(3)]
    tip = m.point(root+out*reach+UP*height)
    m.face(ids[::-1],color)
    for j in range(3):
        m.face((ids[j-1],ids[j],tip),tint(color)*m.rng.uniform(.9,1.1))


def arching(m,root,out,reach,height,width,color,tip_color=None):
    """A folded leaf that rises, widens and bends over to its tip."""
    side = UP.cross(out)
    foot = m.point(root)
    rows = []
    for t,w,z in [(.34,.8,.62),(.72,1,1)]:
        p = root+out*(reach*t)+UP*(height*z)
        rows.append([m.point(p-side*width*w),m.point(p-UP*width*.55),m.point(p+side*width*w)])
    tip = m.point(root+out*reach+UP*height*.72)
    end = tint(tip_color or color)
    for j in range(3):
        m.face((rows[0][j],rows[0][j-1],foot),tint(color)*.72)
        m.face((rows[1][j-1],rows[1][j],tip),end*m.rng.uniform(.94,1.1))
    m.join(rows[0],rows[1],blend(color,end,.4),.1,True)


def bloom(m,p,size,petals,heart,count=5):
    """An open flower: a star of petals around a raised heart."""
    r = m.rng.uniform
    turn = r(0,tau)
    ring = [m.point(p+radial(turn+j*pi/count,size*(1 if j%2 else .7),size*(.62 if j%2 else .34))) for j in range(2*count)]
    under,top = m.point(p-UP*size*.3),m.point(p+UP*size*.16)
    for j in range(2*count):
        c = blend(petals,heart,0 if j%2 else .1)*r(.92,1.08)
        m.face((ring[j-1],ring[j],top),c)
        m.face((ring[j],ring[j-1],under),c*.7)
    core = [m.point(p+radial(turn+j*tau/3,size*.3,size*.2)) for j in range(3)]
    crest = m.point(p+UP*size*.7)
    m.face(core[::-1],heart)
    for j in range(3):
        m.face((core[j-1],core[j],crest),heart)


def spike(m,p,height,width,color,rows=3):
    """A tapering head of small bells, as on lupin and sage."""
    last = None
    for k in range(rows):
        t = k/rows
        ring = [m.point(p+radial(k*.6+j*tau/5,width*(1-.7*t)*m.rng.uniform(.85,1.15),height*t)) for j in range(5)]
        if last:
            m.join(last,ring,blend(color,'ffd9ef',.3*t),.14,True)
        else:
            m.face(ring[::-1],tint(color)*.7)
        last = ring
    tip = m.point(p+UP*height)
    for j in range(5):
        m.face((last[j-1],last[j],tip),blend(color,'ffe3f2',.4))


GRASSES = ('84a238','709141','b5c74c','ddbc52')


def herbs():
    """Two grasses, then flowers in gold and cream, red and white, violet and pink."""
    m = Mesh()
    m.rng = Random('Meadow 01')
    r,pick = m.rng.uniform,m.rng.choice
    for j in range(15):
        out = radial(j*2.4+r(-.3,.3))
        w = r(.08,.42)
        blade(m,out*w*.55-UP*.14,out,w*r(.6,1.3),r(.42,1.0),.075,pick(GRASSES))
    yield m

    # Sedge, bending over at the tips, with a few brown seed heads.
    m = Mesh()
    m.rng = Random('Meadow 02')
    r,pick = m.rng.uniform,m.rng.choice
    for j in range(6):
        out = radial(j*tau/6+r(-.3,.3))
        arching(m,out*.05-UP*.12,out,r(.4,.62),r(.5,.8),.05,pick(('6d9440','87a845','5f8a48')),'c7c65c')
    for j in range(3):
        out = radial(j*2.2+.5)
        blade(m,out*.06-UP*.12,out,r(.12,.24),r(.9,1.02),.035,'a89a4e')
    yield m

    for name,flowers in [('Meadow 03',[('ffd224','e0791c'),('fff3a3','f2a71f')]),
                         ('Meadow 04',[('f65932','4b2a2c'),('fff1db','f6c02e')])]:
        m = Mesh()
        m.rng = Random(name)
        r,pick = m.rng.uniform,m.rng.choice
        for j in range(8):
            out = radial(j*2.4+r(-.3,.3))
            w = r(.12,.44)
            blade(m,out*w*.5-UP*.14,out,w*r(.6,1.2),r(.32,.75),.08,pick(GRASSES[:3]))
        for j in range(6):
            p = radial(j*tau/6+r(-.4,.4),r(.12,.46),r(.62,1.16))
            m.pole(p*.66-UP*(.66*p.z+.09),p,.022,'507335',3)
            bloom(m,p,r(.13,.18),*pick(flowers))
        yield m

    m = Mesh()
    m.rng = Random('Meadow 05')
    r,pick = m.rng.uniform,m.rng.choice
    for j in range(6):
        out = radial(j*tau/6+r(-.3,.3))
        arching(m,out*.04-UP*.12,out,r(.3,.46),r(.26,.44),.07,pick(('5f8a48','7a9f4a')))
    for j in range(5):
        p = radial(j*tau/5+r(-.4,.4),r(.05,.36),r(.4,.62))
        m.pole(p*.5-UP*(.5*p.z+.1),p,.024,'5d7f3c',3)
        spike(m,p,r(.42,.56),.092,pick(('8760cf','6f58c9','e68db8')))
    yield m


def fern():
    m = Mesh()
    m.rng = Random('Meadow | fern')
    r = m.rng.uniform
    for j in range(10):
        out = radial(j*2.4+r(-.2,.2))
        c = blend('3f7440','86ab4a',r(0,.9))
        t = j/9
        arching(m,out*.05-UP*.1,out,(1-.45*t)*r(.85,1.08),.42+.5*t+r(-.05,.05),.088,c,blend(c,'c0cf62',.45))
    return m


def reeds():
    m = Mesh()
    m.rng = Random('Meadow | reeds')
    r,pick = m.rng.uniform,m.rng.choice
    for j in range(10):
        out = radial(j*2.4)
        w = r(.06,.3)
        blade(m,out*w-UP*.16,out,r(.05,.28),r(.65,1.2),.045,pick(('7c9a48','96a84e','b9b25a')))
    for j in range(4):
        p = radial(j*1.7+.4,r(.06,.24),r(.95,1.3))
        m.pole(p*.8-UP*(.8*p.z+.16),p+UP*.13,.015,'94934c',3)
        m.pole(p-UP*.12,p+UP*.07,.042,'74452c',5,.036)
    return m


def cushion(m,p,size,height,color):
    """A low, closed dome for moss and bracket fungus."""
    p = Vector(p)
    ring = [m.point(p+radial(j*tau/6,size*m.rng.uniform(.78,1.12))) for j in range(6)]
    low,high = m.point(p-UP*height*.5),m.point(p+radial(1,.15*size,height))
    for j in range(6):
        m.face((ring[j],ring[j-1],low),tint(color)*.72)
        m.face((ring[j-1],ring[j],high),tint(color)*m.rng.uniform(.88,1.1))


def moss(m,p,size,flat=.4):
    cushion(m,p,size,size*flat,blend(MOSS,'a8bb52',m.rng.uniform(0,.8)))


def log():
    """A windfall with a broken end, moss on its back and bracket fungus."""
    m = Mesh()
    m.rng = r = Random('Woodland | fallen log')
    last = None
    for x,w,z in [(-1.2,.27,.14),(-.5,.25,.15),(.25,.22,.13),(.95,.18,.12)]:
        ring = [m.point((x+(r.uniform(-.07,.07) if abs(x)>.9 else 0),.05*x*x+w*cos(j*tau/7),z+w*sin(j*tau/7))) for j in range(7)]
        if last:
            m.join(last,ring,'6b4a39',.13)
        else:
            m.face(ring[::-1],'d3a46d')
        last = ring
    m.face(last,'c4935f')
    m.pole((-.1,.12,.2),(.12,.5,.42),.07,'5f4234',5,.03)
    m.pole((.5,-.1,.22),(.72,-.3,.5),.05,'5f4234',4,.02)
    for x,y,s in [(-.85,.02,.24),(-.35,-.06,.28),(.34,.03,.2)]:
        moss(m,(x,y,.36),s,.32)
    for x,z in [(-.62,.16),(-.42,.24),(-.7,.3)]:
        cushion(m,(x,-.27,z),.11,.035,'e3b06c')
    return m


def stump():
    """An old felling cut with spreading roots, moss and a seedling on top."""
    m = Mesh()
    m.rng = r = Random('Woodland | stump')
    last = None
    for z,w,flare in [(-.16,.52,.5),(.06,.4,.3),(.42,.31,.06),(.46,.3,.05)]:
        ring = [m.point(radial(j*tau/10,w*(1+(flare if j%2 else -flare*.4))*r.uniform(.95,1.05),z+(.05*cos(j) if z>.4 else 0))) for j in range(10)]
        if last:
            m.join(last,ring,'76503b' if z<.44 else '4e362b',.12)
        else:
            m.face(ring[::-1],'4e362b')
        last = ring
    heart = [m.point(m.v[i].lerp(Vector((.02,.03,.47)),.45)) for i in last]
    m.join(last,heart,'d9ac75',.06)
    m.face(heart,'c48f59')
    for a,d,s,z in [(.7,.36,.2,.08),(2.9,.33,.23,.12),(4.6,.4,.18,.02)]:
        moss(m,radial(a,d,z),s,.6)
    for a in (.4,2.4,4.4):
        arching(m,radial(a,.14,.42),radial(a),.22,.2,.045,'7fa545')
    return m


def toadstools():
    """Fly agarics in a ring of three sizes."""
    m = Mesh()
    m.rng = Random('Woodland | toadstools')
    r = m.rng.uniform
    for x,y,h,w in [(0,0,.62,.36),(.42,.16,.4,.26),(-.26,.34,.3,.2),(.12,-.36,.22,.16)]:
        lean = Vector((r(-.05,.05),r(-.05,.05),0))
        root,p = Vector((x,y,-.08)),Vector((x,y,h))+lean
        m.pole(root,p,.075*w/.3,'f3e3c8',5,.055*w/.3)
        rim = [m.point(p+radial(j*tau/8,w*r(.94,1.05),-.05*h)) for j in range(8)]
        shoulder = [m.point(p+radial(j*tau/8+.2,w*.66,w*.4)) for j in range(8)]
        gill,top = m.point(p+UP*.02),m.point(p+UP*w*.62)
        m.join(rim,shoulder,'d6382b',.08,True)
        for j in range(8):
            m.face((shoulder[j-1],shoulder[j],top),blend('d6382b','f0603a',r(.1,.7)))
            m.face((rim[j],rim[j-1],gill),'f0dcbb')
        for j in range(4 if w>.18 else 0):
            q = p+radial(j*tau/4+.7,w*.52,w*.47)
            spot = [m.point(q+radial(k*tau/3,w*.13,-.02)) for k in range(3)]
            crest = m.point(q+UP*w*.1)
            m.face(spot[::-1],'fff3df')
            for k in range(3):
                m.face((spot[k-1],spot[k],crest),'fff3df')
    return m


def library(mat):
    """Every linked model as a Blender mesh, by family."""
    def make(name,models):
        return [m.data(f'{name} {i:02}',mat) for i,m in enumerate(models,1)]
    firs = make('Fir',[
        # A broad spruce, a mountain spire, a windswept fir and a young one, green to the ground.
        conifer('Fir 01',.238,7,7,.15,'1f5250','4c8a58',.36),
        conifer('Fir 02',.142,9,6,.1,'24524f','5d9468',.42,.6),
        conifer('Fir 03',.2,7,7,.17,'2f5f3c','8aab4d',.3,.55,sweep=.045),
        conifer('Fir 04',.262,5,8,.05,'39713f','a9c158',.2,.62,overlap=2.4,taper=.8)])
    larch = make('Larch',[conifer('Larch 01',.2,7,7,.15,'bd8a2b','f8da66',-.02,.4,1.9,-.02,'7a5642',.8,.93)])
    fir,spire,swept,young = firs
    trees = [fir,spire,*make('Pine',[pine()]),swept,*larch,young,
             *make('Aspen',aspens()),*make('Maple',maples()),*make('Willow',[willow()])]
    floor = {name:build().data(f'{group} | {name}',mat) for group,name,build in [
        ('Meadow','fern',fern),('Meadow','reeds',reeds),('Woodland','fallen log',log),
        ('Woodland','stump',stump),('Woodland','toadstools',toadstools)]}
    return trees,make('Granite',granite()),make('Juniper',shrubs()),make('Meadow',herbs()),floor
