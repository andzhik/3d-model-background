"""Linked, root-pivoted plants, stone and cloud families."""
from math import cos, sin, tau, hypot, floor
from random import Random

from mathutils import Vector

from .geometry import Mesh, collection, place, blend, col
from .lotus import POCKETS, granite_top
from .terrain import bank_x, channel, shore, ISLANDS, POINT, WELL

rng = Random(813)
rand,pick = rng.uniform,rng.choice


class LodMesh(Mesh):
    """Keep the destination of each edge collapse with the linked Blender mesh."""
    def __init__(self):
        super().__init__()
        self.targets = {}

    def thin(self,row,sides):
        # Keep evenly spaced corners in winding order, including the first.
        stride = len(row)/sides
        for j,index in enumerate(row):
            corner = round(j/stride)%sides
            self.targets[index] = row[round(corner*stride)]

    def pole(self,*args,branch=False):
        root,crown = super().pole(*args)
        self.thin(root,3)
        self.thin(crown,1 if branch else 3)

    def lump(self,*args):
        # Each lobe retains its own colour, waist, base and peak.
        base,(lower,waist,upper),tip = super().lump(*args)
        self.targets.update(dict.fromkeys(lower,base))
        self.targets.update(dict.fromkeys(upper,tip))
        self.thin(waist,4 if len(waist)<8 else 6)

    def data(self,name,material):
        data = super().data(name,material)
        target = data.attributes.new('Distant vertex','INT','POINT')
        target.data.foreach_set('value',[self.targets.get(i,i) for i in range(len(self.v))])
        return data


def fir(width,levels,green,sweep):
    m = LodMesh()
    m.pole((0,0,-.068),(0,0,.68),.022,'694132',7,.006)
    for i in range(levels):
        t = i/levels
        phase = rand(0,tau)
        h = .13+.68*t
        rise = min(1-h,.37-.118*t)
        if i==levels-1:
            rise = 1-h
        r = width*(1-.75*t)*(1+.11*cos(phase))
        # Wind-pruned skirts and a bent leader. Keep the trunk on the root.
        lean = sweep*t*t
        shoulder = .46+.11*sin(phase)
        c = blend(green,'93b350',t*.47)
        n = 10
        low,mid = [],[]
        for j in range(n):
            a = phase+j*tau/n
            w = (rand(.62,.79) if j%2 else rand(.87,1.14))
            w *= 1+.14*cos(a+phase)
            low.append(m.point((lean+r*w*cos(a),r*w*sin(a),h+.42*(1-w)*rise)))
            mid.append(m.point((lean+r*shoulder*w*cos(a+.07),r*shoulder*w*sin(a+.07),h+rand(.39,.52)*rise)))
        foot = m.point((lean,0,h+rise*.14))
        tip = m.point((sweep*(h+rise)**3,0,h+rise))
        m.thin(low,5)
        m.targets[foot] = low[0]
        m.targets.update(dict.fromkeys(mid,tip))
        m.join(low,mid,c,.12,True)
        for j in range(n):
            m.face((low[j],low[j-1],foot),c*.66)
            m.face((mid[j-1],mid[j],tip),c*rand(.89,1.13))
    return m


def broadleaf(green,slender,spread):
    m = LodMesh()
    wood = 'e4c6a1' if slender else '744532'
    m.pole((0,0,-.08),(0,0,.8),.032,wood,7,.014)
    w = .14 if slender else .231
    for i in range(5):
        a = i*tau/5
        d = spread*w*rand(.59,.9)
        h = rand(.51,.67)+.052*sin(2*a+spread)
        x,y = d*cos(a),d*sin(a)
        m.pole((0,0,h-.27),(x,y,h),.015,wood,6,.008,branch=True)
        m.lump((x,y,h+.048),(w*.83,w*.71,(.235 if slender else .177)/spread),
               col(green)*rand(.86,1.08),6)
    m.lump((w*(spread-1),0,.744),(w*spread,w,.285),blend(green,'ffee8e',.18),8)
    return m


def boulder(pigment,sides,shoulder,cut):
    m = LodMesh()
    phase = rand(0,tau)
    tilt = rand(-.25,.29)
    outline = [(phase+tau*(i+rand(-.19,.19))/sides,rand(.84,1.14)) for i in range(sides)]
    for k,(height,radius) in enumerate([(-.64,.76),(shoulder,1),(.74,.77),(.94,.49)]):
        row = []
        for a,w in outline:
            u = a+rand(-.12,.12)
            r = radius*w*rand(.93,1.06)
            x,y = r*cos(u),r*sin(u)
            # A fracture on one flank, ranging from a low skirt to a steep
            # shoulder. Keep the upper profile that sets underwater clearance.
            if k==1:
                x = min(x,cut)
            row.append(m.point((x,y,height+tilt*x+rand(-.088,.088))))
        c = blend(pigment,'dec4ab',.093*k)
        if not k:
            m.face(row[::-1],col(pigment)*.59)
            bottom = min(range(sides),key=lambda i:m.v[row[i]].z)
            m.thin(row[bottom:]+row[:bottom],3)
        else:
            m.join(prev,row,c*(.64+.115*k),.116,True)
            if k==1:
                m.thin(row,5)
        prev = row
    tip = m.point((0,0,1))
    peak = max([*prev,tip],key=lambda v:m.v[v].z)
    m.targets.update(dict.fromkeys([*prev,tip],peak))
    for j in range(sides):
        m.face((prev[j-1],prev[j],tip),c*rand(.97,1.1))
    return m


def cloud(profile):
    m = Mesh()
    for x,y,w,h in profile:
        # Broad bases and offset lobes, with depth as well as height.
        m.lump((x,y,h*.78),(w,w*rand(.67,1.23),h),'ffbaa1',7,.12,True)
    return m


def grass(flowers):
    m = Mesh()
    for j in range(13):
        a = rand(0,tau)
        h = rand(.29,.9)
        x,y = cos(a),sin(a)
        w = rand(.12,.46)
        root = (x*w*.51,y*w*.51,-.14)
        tip = m.point((x*w*1.43,y*w*1.43,h))
        ids = [m.point((root[0]+.08*cos(a+i*tau/3),root[1]+.08*sin(a+i*tau/3),root[2]))
               for i in range(3)]
        c = pick(['84a238','709141','b5c74c','ddbc52'])
        m.face(ids[::-1],c)
        for i in range(3):
            m.face((ids[i-1],ids[i],tip),c)
    if flowers:
        for i in range(5):
            x,y,h = rand(-.41,.41),rand(-.41,.41),rand(.68,1.21)
            m.pole((x*.67,y*.67,-.09),(x,y,h),.026,'507335',4)
            m.lump((x,y,h),(.136,.136,.101),pick(flowers),5)
    return m


def shrub(c):
    m = LodMesh()
    for x,y,z,w in [(-.46,0,.32,.56),(.12,.22,.49,.66),(.56,-.17,.24,.49),(-.05,-.42,.3,.49)]:
        m.lump((x,y,z),(w,w,w),col(c)*rand(.91,1.06),6)
    return m


def library(mat):
    def make(name,gen,variants):
        return [gen(*v).data(f'{name} {i+1:02}',mat) for i,v in enumerate(variants)]
    trees = make('Fir',fir,[(.211,4,'226055',.03),(.156,6,'235053',-.01),(.185,5,'34623b',.044),
                            (.197,5,'1e524b',-.03),(.15,4,'457348',.018),(.22,4,'2d6755',-.046)])
    trees += make('Aspen',broadleaf,[('e99b23',True,.86),('fed044',True,1.08),('c1d04a',True,1)])
    trees += make('Maple',broadleaf,[('e87827',False,1.23),('95af38',False,.94),('eea72b',False,1.12)])
    rocks = make('Granite',boulder,[('787583',6,.36,.67),('645d6b',8,.05,.85),('697385',7,.24,.58),
                                   ('938985',9,.43,.82),('8b7472',6,.07,.54),('6a7580',5,.32,.88)])
    bushes = make('Juniper',shrub,[('708c37',),('426e41',),('9da938',),('507e4c',)])
    herbs = make('Meadow',grass,[(None,),(None,),(['ffd224','fff3a3'],),
                                (['fff1db','f65932'],),(['8760cf','e68db8'],)])
    return trees,rocks,bushes,herbs


def sky(scene,mat):
    group = collection('07  |  Cumulus',scene.collection)
    patterns = [
        [(-.32,0,.2,.071),(-.09,.045,.29,.15),(.09,0,.215,.235),(.28,.03,.2,.087)],
        [(-.41,.02,.12,.054),(-.24,0,.17,.096),(0,0,.26,.187),(.25,.02,.24,.083),(.49,0,.085,.037)],
        [(-.24,.04,.21,.17),(-.06,.0,.221,.271),(.17,.1,.208,.118),(.31,0,.17,.071)],
        [(-.31,0,.22,.075),(-.1,.04,.24,.102),(.16,0,.26,.061),(.4,.06,.17,.043)],
        [(-.31,0,.12,.063),(-.18,.05,.16,.125),(.03,.03,.22,.165),(.24,-.03,.18,.11)]
    ]
    models = [cloud(p).data(f'Cumulus {i+1:02}',mat) for i,p in enumerate(patterns)]
    for i in range(62):
        a = (i+rand(-.28,.28))*tau/23
        distance = rand(137,229) if i<23 else rand(265,435)
        z = rand(84,123) if i<23 else rand(151,204)
        obj = place(group,pick(models),(distance*cos(a),distance*sin(a),z),
                    rand(29,75) if i<23 else rand(52,113),rand(-.83,.78))
        obj.visible_shadow = False
    for i,x,y,z,w in [(1,-15,281,29,31),(4,55,298,30,27),(2,23,301,18,17),
                      (3,4,322,23,13),(1,-63,287,42,14),(0,69,312,40,13),
                      (1,-32,309,21,19),(3,39,301,22,12)]:
        place(group,models[i],(x,y,z),(w,.55*w,.68*w),-.08).visible_shadow = False


def populate(scene,basin,mats):
    trees,rocks,bushes,herbs = library(mats['land'])
    forest = collection('03  |  Woodlands',scene.collection)
    grove = collection('04  |  Junipers',scene.collection)
    stone = collection('05  |  Granite & shingle',scene.collection)
    field = collection('06  |  Alpine flowers & sedges',scene.collection)
    bins = {}

    def plant(i,x,y,h):
        if 5<x<17 and 96<y<115 or 15<x<26 and 103<y<112:
            return
        if y>130 and abs(x-10)<.61*(y-102):
            if y>207 or basin.ground(x,y)[0]>7:
                return
            i = i%6
            h *= .24 if y>175 else .69
        z,n = basin.ground(x,y,original=True)
        if z<.42 or z>38 or n<.71:
            return
        a,b = floor(x/6),floor(y/6)
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                for u,v,s in bins.get((a+dx,b+dy),[]):
                    if hypot(x-u,y-v)<(h+s)*.153:
                        return
        bins.setdefault((a,b),[]).append((x,y,h))
        x = bank_x(x,y)
        place(forest,trees[i],(x,y,basin.ground(x,y)[0]),h,rand(0,tau))

    def rock(x,y,s):
        if y>135 and abs(x-10)<.58*(y-102):
            s = min(s,1.25)
        if hypot(x-POINT.x,y-POINT.y)<4.4 or 5<x<15 and 97<y<109:
            return
        z,n = basin.ground(x,y,original=True)
        if z<-.61*s or n<.5:
            return
        x = bank_x(x,y)
        z = basin.ground(x,y)[0]
        place(stone,pick(rocks),(x,y,z-.062*s),(s,s*rand(.62,1.22),s*rand(.45,1.14)),rand(0,tau))

    def green(x,y,s,flowers=False):
        if y>158 and abs(x-10)<.68*(y-102) and not flowers:
            return
        if hypot(x-POINT.x,y-POINT.y)<4.4 or 5<x<15 and 97<y<109:
            return
        z,n = basin.ground(x,y,original=True)
        if z<.052 or z>27 or n<.67:
            return
        x = bank_x(x,y)
        z = basin.ground(x,y)[0]
        if flowers:
            mesh = pick(herbs)
        else:
            mesh = pick(bushes)
        yaw = rand(0,tau)
        if 15.8<x<19.2 and 5.1<y<8.2:
            return
        # Nothing grows in the well, and bushes stand back from its wall.
        away = Vector((x,y))-Vector(WELL[-1])
        if flowers and away.length<.95:
            return
        if not flowers and away.length<1.4:
            x,y = Vector(WELL[-1])+away.normalized()*1.65
            z = basin.ground(x,y)[0]
        place(field if flowers else grove,mesh,(x,y,z-.043*s),s,yaw)

    # Place the orchard and the trees that frame the bridge by hand.
    for site in [(6,12.1,12.6,6.9),(9,24.78,12.89,5.9),(7,25.7,6.6,5.38),
                 (1,8.2,12,9.42),(3,6.8,14.2,6.52),(11,7.4,8.2,5.06),
                 (2,13.4,18.1,9.53),(7,16,18.3,7.01),(0,25.6,19.54,10.8),
                 (3,27.9,17.49,7.9),(3,31.1,6.1,9.49),(7,30.7,2.1,6.2),
                 (3,-9.8,5.2,9.5),(0,-12.3,6.2,6.6),(8,-8.2,6.9,5.3),
                 (1,-14.8,-6.2,8.2),(5,-17.4,-6.1,6.8),(6,-12,-9.8,4.5),
                 (4,12.6,-10.4,7.1),(6,10.76,-11.8,5.9),(3,15,-11.8,8.3)]:
        plant(*site)

    # Uneven stands and open glades, with the same range of scales on all sides.
    for _ in range(535):
        cx,cy = rand(-243,243),rand(-240,240)
        if hypot(.93*cx,cy)>242:
            continue
        deciduous = rng.random()<.155
        radius = rand(7,27)
        for j in range(rng.randint(9,33)):
            a = rand(0,tau)
            d = radius*rand(.12,1)
            x,y = cx+d*cos(a),cy+.71*d*sin(a)
            if -20<x<31 and -15<y<18 or shore(x,y,original=True)<1.34:
                continue
            if x<0 and y<5 and basin.path_dist(x,y)<3.12:
                continue
            index = rng.randrange(6,12) if (deciduous or rng.random()<.043) else rng.randrange(6)
            h = rand(4.12,12.41) if index<6 else rand(3.9,8.52)
            plant(index,x,y,h)
            if j%6==0:
                green(x+1.7,y,rand(.64,1.86))
    for x,y,w,h in ISLANDS:
        for i in range(29):
            plant(pick([0,1,2,3,6,7]),x+rand(-.77,.77)*w,y+rand(-.74,.74)*h,rand(4,10))

    for i in range(258):
        x,y = rand(-210,210),rand(-203,203)
        if hypot(x,y)<37 or shore(x,y,original=True)<1 or basin.path_dist(x,y)<5:
            continue
        size = rand(.93,4.25)
        for j in range(rng.randint(2,6)):
            rock(x+rand(-1.13,1.13)*size,y+rand(-.64,.64)*size,size*rand(.35,1))

    for i in range(442):
        y = rand(-195,193)
        center,width = channel(y)
        x = center+pick([-1,1])*(width+rand(-.42,1.46))
        if abs(y)<3.68:
            continue
        size = rand(.21,1.36)
        for j in range(rng.randint(2,6)):
            rock(x+rand(-1.2,1.2),y+rand(-1.44,1.44),size*rand(.25,1.07))
        if i%2:
            green(x,y,rand(.34,1.19))
    for i in range(215):
        y = rand(-34,37)
        x,w = channel(y)
        x += pick([-1,1])*(w+rand(.35,2.4))
        if abs(y)>1.67:
            green(x,y,rand(.23,.84),True)
            rock(x+.28,y,rand(.12,.38))

    # Informal beds run up to the house, with wildflowers by the fence.
    for x,y in [(12.5,6.65),(13.9,6.89),(15.3,6.64),(19.7,6.9),(21.18,6.88),
                (12.39,9.46),(12.28,12.5),(22.43,11.76),(21.8,4.38),(23.77,3.4),
                (25.5,.34),(9.33,3.1),(9.64,7.35),(10.3,-1.45),(-8.23,2.26)]:
        green(x,y,rand(.48,.93))
        for _ in range(11):
            a = rand(0,tau)
            green(x+rand(.53,1.52)*cos(a),y+rand(.52,1.03)*sin(a),rand(.22,.53),True)
    for _ in range(164):
        x,y = rand(-33,38),rand(-35,33)
        if shore(x,y,original=True)<2.4 or basin.path_dist(x,y)<2.3 or (11<x<26 and 3<y<15):
            continue
        for j in range(5):
            green(x+rand(-.97,.97),y+rand(-.67,.67),rand(.17,.58),True)
    for a,b in basin.paths:
        d = (b-a).normalized()
        for i in range(5):
            p = a.lerp(b,rng.random()) + pick([-1,1])*rand(1.15,1.66)*Vector((-d.y,d.x))
            x,y = p
            if 8<x<25:
                continue
            if i%2:
                green(x,y,rand(.17,.44),True)
            else:
                rock(x,y,rand(.06,.22))
    for x,y,w,h in ISLANDS:
        for i in range(63):
            a = rand(0,tau)
            d = rand(.83,1.04)
            if cos(a)>.82 and x==16:
                continue
            rock(x+d*w*cos(a),y+d*h*sin(a),rand(.37,1.83))
    for x,y,s in [(25.94,94.31,.81),(26.62,94.53,.46),(26.8,94.05,.65),
                  (26.34,99.12,.83),(26.51,100.2,.5),(27.23,99.59,.8)]:
        rock(x,y,s)
        green(x-.82,y,.61,True)
    # Firs growing right down to the water, framing the pass.
    for i in range(490):
        y = rand(148,205)
        x,w = channel(y)
        plant(pick([0,1,3]),x+pick([-1,1])*(w+rand(.9,6)),y,rand(5,12))
    for x,y,w,h in ISLANDS[-2:]:
        for i in range(100):
            plant(pick([0,1,2,3]),x+rand(-.93,.93)*w,y+rand(-.87,.87)*h,rand(4,10))
    lotus_point(scene,basin,mats['land'],rocks,herbs)
    sky(scene,mats['cloud'])
    return rocks


def lotus_point(scene, basin, mat, rocks, herbs):
    """A broad granite shelf, scree and little clumps of lakeside sedge."""
    group = collection('10  |  Lotus Point',scene.collection)
    m = Mesh()
    # The middle is level under the seat and tail. Break up the perimeter.
    rings = []
    for d,z in [(1.04,-.5),(1.1,-.16),(1,-.045),(.84,0),(.68,0)]:
        row = []
        for j in range(20):
            t = (j+rand(-.22,.22))*tau/20
            w = d*rand(.93,1.07)
            h = z+rand(-.048,.025) if z else 0
            if d==.84:
                h = rand(-.017,0)
            row.append(m.point((2.32*w*cos(t),2.18*w*sin(t)-.29,h)))
        if rings:
            c = '9d8c89' if not z else '8a7b7f' if z>-.15 else '645e6c'
            m.join(rings[-1],row,c,.065,True)
        else:
            m.face(row[::-1],'554959')
        rings.append(row)
    granite_top(m,row)
    m.emit(group,'Lotus Point | rose granite',mat,POINT)
    for s in (-1,1):
        for x,y,w,h in [(2.91,.75,.71,.82),(2.32,1.09,.52,.41),(3.12,-.51,.84,.53),
                        (2.5,-1.48,.65,.45),(1.95,1.75,.33,.25),(1.78,-1.68,.47,.26)]:
            p = POINT+Vector((s*x,y+rand(-.22,.22),-.21))
            place(group,pick(rocks),p,(w,w*rand(.6,1.2),h*rand(.77,1.15)),rand(0,tau))
        def pebble(x,y,size):
            z,_ = basin.ground(x,y)
            w = rand(.56,1)*size
            place(group,pick(rocks),(x,y,z),(w,w*.81,w*rand(.42,.88)),rand(0,tau))
        for _ in range(31):
            pebble(POINT.x+s*rand(1.68,3.52),POINT.y+rand(-2.28,2.18),.18)
        # Split the island scatter evenly between the two passes.
        for u,v in POCKETS[0 if s<0 else 1::2]:
            for size in (.48,.29,.18):
                pebble(u+rand(-.54,.54),v+rand(-.47,.47),size)
        # Leave room for the tail on the southeast edge.
        front = 1.88 if s>0 else 1.56
        for x,y,h in [(2.49,-.1,.61),(1.85,1.34,.52),(2.23,-1.2,.65),
                      (front,-1.42,.33),(2.89,1.49,.57),(2.04,.33,.32)]:
            place(group,pick(herbs[:2]),POINT+Vector((s*x,y,-.105)),h*1.15,rand(0,tau))
