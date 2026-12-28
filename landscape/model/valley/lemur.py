"""Lotus Point's character. Model units are 4 mm, Blender units are metres.

The landmark pairs describe the seated silhouette. Each long bone is built
at the same length in an upright T, then rotated into the landmark direction.
The resulting mesh is stored in rest space. Changing the armature's display
between Rest and Pose is enough to see both forms.
"""
from math import cos, sin, tau
from random import Random

import bmesh
import bpy
from mathutils import Matrix, Vector

from .geometry import Mesh, UP, collection, place, tint
from .terrain import POINT
from .yoga import animate

MM4 = .004
SIDES = [(1,'.L'),(-1,'.R')]
INK, SLATE, SILVER, MILK = '201e25', '53515a', '9b9090', 'eee1d6'
FORWARD = Vector((0,-1,0))

# The open hand in the rest pose, measured from the wrist: along the arm, across
# to the thumb and up out of the palm. Each digit has a base inside the palm, the way
# it points, the way its pad faces, three bones and the radius at each end of the first two
# and at the pad. Neighboring fingers fan out so they stay apart as they curl.
DIGITS = {
    'Thumb':  ((10,10,2),(.72,.62,.31),(.42,-.72,.55),(15,14,13),(6,5.3,4.7,5.2)),
    'Index':  ((35.5,14.4,0),(1,.10,0),UP,(20,14,12.5),(4.7,4.9,4.3,4.9)),
    'Middle': ((38.5,4.6,0),(1,.01,0),UP,(22,16,13),(4.8,4.9,4.4,4.9)),
    'Ring':   ((37,-5.2,0),(1,-.09,0),UP,(20.5,15,12.5),(4.7,4.8,4.3,4.8)),
    'Little': ((32,-14.4,0),(1,-.20,0),UP,(17,12,11),(4.4,4.4,3.9,4.4))}


class Skin(Mesh):
    def __init__(self):
        super().__init__()
        self.rest = {}
        self.motion = {}
        self.pads = {}  # Where the palm side of each hand and finger and the front of each ear face at rest.
        self.weights = []
        self.blink = {}
        self.gaze = {}
        self.rand = Random(499)
        self.bone('Root',None,(0,0,0),(0,0,40))
        self.bone('Pelvis','Root',(0,0,58),(0,0,126),offset=(0,0,311.1))
        self.bone('Spine','Pelvis',(0,0,126),(0,3,215))
        self.bone('Chest','Spine',(0,3,215),(0,1,277))
        self.bone('Neck','Chest',(0,1,277),(0,-3,336))
        self.bone('Head pose','Neck',(0,-3,336),(0,-3,424))
        self.bone('Head','Head pose',(0,-3,336),(0,-3,424))

    def bone(self,name,parent,a,b,axis=None,offset=None):
        a,b = Vector(a),Vector(b)
        if offset is not None:
            start = a+Vector(offset)
        elif parent:
            start = self.motion[parent].inverted() @ a
        else:
            start = a
        if axis is None:
            delta = self.motion[parent].to_3x3().inverted() @ (b-a) if parent else b-a
        else:
            delta = Vector(axis).normalized()*(b-a).length
        self.rest[name] = (parent,start,start+delta)
        turn = delta.rotation_difference(b-a).to_matrix().to_4x4()
        self.motion[name] = Matrix.Translation(a) @ turn @ Matrix.Translation(-start)
        return name

    def segment(self,name,parent,a,b,pad):
        """A finger bone built straight in the rest pose. It follows its parent into Lotus."""
        self.rest[name] = (parent,Vector(a),Vector(b))
        self.motion[name] = self.motion[parent]
        self.pads[name] = pad
        return name

    def vertex(self, p, joint):
        self.weights.append({joint:1})
        return self.point(self.motion[joint].inverted() @ Vector(p))

    def strip(self,lower,upper,pigment,jitter=.073):
        for j in range(len(lower)):
            a,b,c,d = lower[j-1],lower[j],upper[j],upper[j-1]
            color = tint(pigment[j] if isinstance(pigment,list) else pigment)
            for tri in ([(a,b,c),(a,c,d)] if j%2 else [(b,c,d),(a,b,d)]):
                self.face(tri,color*self.rand.uniform(1-jitter,1+jitter))

    def cap(self,row,center,pigment):
        for j in range(len(row)):
            self.face((row[j-1],row[j],center),pigment)

    def limb(self,joint,a,b,profile,n=8,guide=UP):
        """Tapered elliptical sections along a bone, including rounded ends."""
        a,b = Vector(a),Vector(b)
        axis = (b-a).normalized()
        u = axis.cross(guide).normalized()
        v = u.cross(axis)
        prev = None
        for j,(t,width,depth,color) in enumerate(profile):
            p = a.lerp(b,t)
            if width==0:
                pole = self.vertex(p,joint)
                if prev:
                    self.cap(prev,pole,color)
                continue
            row = []
            for i in range(n):
                angle = tau*(i+.163*(j%2))/n
                row.append(self.vertex(p+width*cos(angle)*u+depth*sin(angle)*v,joint))
            if prev:
                self.strip(prev,row,color)
            else:
                self.cap(row,pole,color)
            prev = row

    def finish(self,scene,mat):
        group = collection('11  |  Ring-tailed lemur',scene.collection)
        data = bpy.data.armatures.new('Lemur | T-pose')
        rig = place(group,data,POINT,name='Lemur | Lotus')
        rig.show_in_front = True
        data.display_type = 'STICK'
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
        for name,(parent,a,b) in self.rest.items():
            bone = data.edit_bones.new(name)
            bone.head,bone.tail = a*MM4,b*MM4
            if parent:
                bone.parent = data.edit_bones[parent]
                bone.use_connect = (bone.head-bone.parent.tail).length<.00001
            if name in self.pads:
                # A positive turn about the local X axis curls a finger into the palm or tilts an ear forward.
                bone.align_roll(self.pads[name])
        data.edit_bones['Head pose'].use_deform = False
        bpy.ops.object.mode_set(mode='OBJECT')
        # Keep the eyes, muzzle and fingertips dark against the sunset.
        for i,(p,weights) in enumerate(zip(self.v,self.weights)):
            joint = max(weights,key=weights.get)
            if joint=='Head' and p.y < -42:
                continue
            if joint.startswith(('Thumb','Index','Middle','Ring','Little','Foot','Toe')):
                continue
            self.rim[i] = .13 if joint.startswith('Tail') else 1
        self.v = [v*MM4 for v in self.v]
        skin = self.emit(group,'Lemur | pied coat',mat)
        skin.parent = rig
        # Winding flips on mirrored features.
        bm = bmesh.new()
        bm.from_mesh(skin.data)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(skin.data)
        bm.free()
        groups = {name:skin.vertex_groups.new(name=name) for name in self.rest}
        for i,weights in enumerate(self.weights):
            for name,w in weights.items():
                groups[name].add([i],w,'REPLACE')
        mod = skin.modifiers.new('Lotus | skin','ARMATURE')
        mod.object = rig
        mod.use_deform_preserve_volume = True
        animate(scene,rig,skin,self,MM4)
        bpy.context.view_layer.update()
        return skin


def torso(m):
    # Deep haunches, a soft belly and a narrower rib cage. Carry the pale
    # underside up between the shoulders and around the base of the jaw.
    prev = None
    for z,y,w,d,bib,flank,joint in [
            (4,5,52,43,'897f7a','625b5d','Pelvis'),
            (45,7,81,65,'c7b7aa','887c77','Pelvis'),
            (98,2,84,75,'e3d5c6','938983','Pelvis'),
            (144,-3,77,72,'efe4d6','928984','Spine'),
            (200,2,65,62,'f5eadc','847b78','Spine'),
            (248,6,62,54,'fff4e7','706667','Chest'),
            (277,6,55,50,'efe5da','575058','Chest'),
            (302,1,48,47,'e2d6c9','696064','Neck'),
            (337,-6,49,49,'d9cdc0','978d88','Neck')]:
        row = []
        for j in range(12):
            a = tau*j/12
            h = z + (m.rand.uniform(-7,7) if z>6 else 0)
            row.append(m.vertex((w*sin(a),y-d*cos(a),h),joint))
        if prev:
            half = [bib,tint(bib)*.9,flank,tint(flank)*.9,'776b67','726664']
            m.strip(prev,row,[half[0],*half,*half[:0:-1]])
        else:
            m.cap(row,m.vertex((0,0,0),joint),flank)
        prev = row
    m.cap(row,m.vertex((0,0,350),'Neck'),SILVER)


def legs(m,s,side):
    hip = (s*37,9,58)
    knee = (s*145,-83,73)
    ankle = (-30.3,-185,16.5) if s>0 else (57.7,-91,16.5)
    # Keep the soles level as the feet cross. Fan the forward toes out
    # beyond the other ankle and tuck the rear toes along the opposite calf.
    toe = (ankle[0]-s*53,ankle[1]+(0 if s>0 else 15),ankle[2])
    thigh = m.bone('Thigh'+side,'Pelvis',hip,knee,-UP)
    shin = m.bone('Shin'+side,thigh,knee,ankle,-UP)
    foot = m.bone('Foot'+side,shin,ankle,toe,FORWARD)
    # A continuous hip-to-ankle profile in the upright rest pose. Spread the
    # bend over five rings, with the kneecap forward and the calf behind it.
    prev = None
    for j,(joint,t,w,d,y,color,shin_weight) in enumerate([
            (thigh,-.14,43,50,0,SLATE,0),(thigh,.26,55,59,0,'807576',0),
            (thigh,.57,48,53,0,'8a8080',.04),(thigh,.84,39,42,-3,'948986',.26),
            (thigh,1,35,38,-6,'9a908c',.5),(shin,.13,33,36,0,'998f8a',.74),
            (shin,.31,32,35,6,'a19793',.96),(shin,.63,22,22,3,'b2a6a0',1),
            (shin,.99,15,16,0,'bdaea5',1)]):
        _,a,b = m.rest[joint]
        row = []
        for i in range(8):
            angle = tau*(i+.12*(j%2))/8
            z = m.rand.uniform(-4,4) if shin_weight==.5 else 0
            row.append(m.point(a.lerp(b,t)+Vector((s*w*cos(angle),y+d*sin(angle),z))))
            if 0<shin_weight<1:
                # The inner thigh and calf turn towards one another in Lotus.
                # Blend farther along those faces so they fold without crossing.
                inside = max(0,-cos(angle+(-.5 if joint==thigh else .5)))
                weight = shin_weight + .42*(.5-shin_weight)*inside
                m.weights.append({thigh:1-weight,shin:weight})
            else:
                m.weights.append({joint:1})
        if prev:
            m.strip(prev,row,color)
        else:
            m.cap(row,m.vertex(Vector(hip).lerp(Vector(knee),-.33),thigh),SLATE)
        prev = row
    m.cap(prev,m.vertex(Vector(knee).lerp(Vector(ankle),1.045),shin),SLATE)
    hindfoot(m,foot,s)


def hindfoot(m,foot,s):
    # Work in the standing foot's frame so both soles land flat. The same
    # bone then carries the heel and all five toes through the ankle crossing.
    ankle = m.rest[foot][1]
    def pad(x,y,z):
        return m.motion[foot] @ Vector((ankle.x+s*x,ankle.y-y,z))

    prev = None
    for y,w,h in [(-15,10,22),(0,16,31),(25,15,23),(47,20,19),(59,18,15)]:
        row = []
        for i in range(8):
            a = tau*i/8
            row.append(m.vertex(pad(w*cos(a),y,h*(1+sin(a))*.5),foot))
        if prev:
            m.strip(prev,row,['494249','a59991','bdb1a6','bdb1a6',
                              'a59991','494249',INK,INK])
        else:
            m.cap(row,m.vertex(pad(0,-20,12),foot),SLATE)
        prev = row
    m.cap(prev,m.vertex(pad(0,65,8),foot),SLATE)
    # Divergent hallux, short second toe and elongated middle toes.
    for x,y,dx,dy,r in [(-10,26,-33,61,8),(-14,53,-16,82,5),
                        (-5,54,-5,91,5),(5,54,6,96,5.5),(14,53,18,85,5)]:
        m.limb(foot,pad(x,y,9),pad(dx,dy,6),
               [(-.14,0,0,INK),(0,r,r,'6e6667'),(.55,.8*r,4.5,'49444a'),
                (.88,r,5.7,'363239'),(1.06,0,0,INK)],7)


def arms(m,s,side):
    shoulder,elbow,wrist = (s*56,0,265),(s*101,-39,166),(s*157,-86,125)
    lateral = Vector((s,0,0))
    upper = m.bone('Arm'+side,'Chest',shoulder,elbow,lateral)
    fore = m.bone('Forearm'+side,upper,elbow,wrist,lateral)
    palm = m.bone('Hand'+side,fore,wrist,(s*194,-91,112),lateral)
    # A single sleeve from the shoulder through the heel of the hand.
    # The same ring of vertices belongs to both sides of each hinge.
    prev = None
    for j,(joint,t,w,h,color,other) in enumerate([
            (upper,-.10,24,23,'524d53',None),(upper,.29,28,30,'71696b',None),
            (upper,.76,22,23,'837a7a',None),(upper,1,21,20,'958b88',fore),
            (fore,.32,22,20,'a69c97',None),(fore,.78,15,14,'bfb4a9',None),
            (fore,1,12,12,'ccbeb4',palm),(palm,.34,15,11,'877d7b',None),
            (palm,.68,20,11,'544e52',None),(palm,1,18.5,7.5,'353139',None)]):
        _,a,b = m.rest[joint]
        row = []
        for i in range(8):
            angle = tau*(i+.12*(j%2))/8
            row.append(m.point(a.lerp(b,t)+Vector((0,w*cos(angle),h*sin(angle)))))
            m.weights.append({joint:.5,other:.5} if other else {joint:1})
        if prev:
            m.strip(prev,row,color)
        else:
            m.cap(row,m.vertex(Vector(shoulder).lerp(Vector(elbow),-.29),upper),SLATE)
        prev = row
    m.cap(prev,m.vertex((s*199,-92,110),palm),INK)
    m.pads[palm] = UP
    # The digits have their own seed. Skip the draws they once took from the rest
    # of the coat, so its facets keep their shapes and colors.
    coat,m.rand = m.rand,Random(609)
    for name in DIGITS:
        digit(m,name,s,side,palm)
    m.rand = coat
    m.rand.getrandbits(32*312)


def digit(m,name,s,side,palm):
    base,along,pad,lengths,radii = DIGITS[name]
    def mirror(v):
        return Vector((s*v[0],v[1],v[2]))

    axis = mirror(along).normalized()
    pad = mirror(pad)
    pad = (pad-axis*axis.dot(pad)).normalized()
    across = axis.cross(pad)
    p = m.rest[palm][1]+mirror(base)
    back = m.point(p-axis*radii[0]*.8)
    m.weights.append({palm:1})
    # One ring at each joint, shared evenly by the bones on either side so the skin
    # bends around the knuckle. The base turns like a ball inside the palm.
    prev,parent = None,palm
    for j,length in enumerate(lengths):
        bone = m.segment(f'{name} {j+1}{side}',parent,p,p+axis*length,pad)
        rings = [(0,radii[j],{parent:.5,bone:.5})]
        if j==2:
            rings.append((.7,radii[3],{bone:1}))
        for t,r,weights in rings:
            row = []
            for i in range(6):
                # A flat side faces the palm, so fingertips meet pad to pad.
                a = tau*(i+.5)/6
                row.append(m.point(p+axis*length*t+r*(cos(a)*pad+sin(a)*across)))
                m.weights.append(weights)
            if prev:
                m.strip(prev,row,'302d35' if j==1 else INK)
            else:
                m.cap(row,back,'484249')
            prev = row
        p,parent = p+axis*length,bone
    m.cap(prev,m.point(p),'474149')
    m.weights.append({bone:1})


def head(m):
    # Build from the central blaze out to the cheeks and around the cranium.
    def face(p):
        return m.vertex(p,'Head')

    seam = [face(p) for p in [(0,-3,431),(0,-50,409),(0,-69,375),
                              (0,-78,345),(0,-52,326)]]
    outlines = []
    for s,side in SIDES:
        def arc(pts):
            return [face((s*x,y,z)) for x,y,z in pts]

        contour = [seam[0]]+arc([(28,-15,427),(46,-23,415),(57,-25,391),
                                  (60,-26,359),(46,-37,336),(22,-48,328)])+[seam[-1]]
        outlines.append(contour)
        patch = arc([(31,-52,397),(40,-48,396),(48,-43,386),(49,-42,373),
                     (44,-48,361),(31,-56,354),(21,-61,359),(13,-63,366),
                     (9,-65,374),(15,-63,385),(22,-59,392)])
        brow, = arc([(31,-45,406)])
        m.face((seam[0],contour[1],brow),'64595a')
        m.face((seam[0],brow,seam[1]),'5e5559')
        m.strip([brow]+contour[1:]+seam[-2:0:-1],patch,
                ['fff2e7','60565a','534e55','c0afaa',MILK,'eee7da','e5d5ca',
                 'c9b5a8','fff3e0','fff7eb','fff1e7'])
        first = len(m.v)
        lid = arc([(28,-62,384),(34,-60,384),(39,-57,381),(41,-56,376),
                   (38,-58,370),(32,-61,366),(25,-63,366),(20,-64,369),
                   (15,-65,374),(18,-65,379),(22,-64,382)])
        m.strip(patch,lid,['302d34','211e24','191820','302c30','26252e','38343a',
                           '2d2c34','1e1d26','16141c','292731','302d38'],.17)
        # Set the upper edge of the amber iris under the lid.
        amber = ['954305','b66208','ce7d11','e09319','eda322','f5b531',
                 'f0a728','e2951e','d98014','bb600a','984708']
        # The iris rim travels less than the pupil so the lids stay fixed.
        for r,y,c,travel in [(10,-63,'100f15',.5),(9,-64,'492509',.65),(4.2,-65,amber,1)]:
            row = arc([(28+r*cos(a),y+.24*r*cos(a),375+min(7.6,r*.93*sin(a))) for a in
                       (tau*(.25-i/11) for i in range(11))])
            m.strip(lid,row,c,.12)
            for i in row:
                m.gaze[i] = travel
            lid = row
        pupil = len(m.v)
        m.cap(lid,face((s*28,-66,375)),'100d12')
        glint = (s*28+2.65,-66,378)
        m.limb('Head',glint,(glint[0],-67,glint[2]),
               [(-2,0,0,MILK),(0,1.6,1.6,MILK),(1,0,0,'ffffff')],6)
        for i in range(pupil,len(m.v)):
            m.gaze[i] = 1
        for i in range(first,len(m.v)):
            x,y,z = m.motion['Head'] @ m.v[i]
            crease = 372 + .019*(abs(x)-28)**2
            # Fold the colored rings and glints back behind the meeting lids.
            inset = 0 if i<first+11 else 12
            m.blink[i] = Vector((0,inset,crease-z+.025*(z-375)))
        # A swept-back, cupped ear with a broad pale cuff and a dark recess.
        ear = m.bone('Ear'+side,'Head',(s*47,2,381),(s*84,19,437))
        m.pads[ear] = FORWARD
        outer = [(43,3,409),(58,9,426),(83,19,437),(90,23,426),(91,26,402),
                 (84,24,385),(66,11,375),(48,0,370),(42,0,390)]
        inner = [(55,-17,406),(64,-13,415),(78,0,425),(81,6,417),(82,9,402),
                 (76,2,391),(64,-9,385),(53,-15,380),(51,-19,392)]
        rim,fold = [[m.vertex((s*x,y,z),ear) for x,y,z in path] for path in (outer,inner)]
        m.strip(rim,fold,'fff5e8')
        m.cap(fold,m.vertex((s*65,14,402),ear),'28242b')
        m.cap(rim,m.vertex((s*65,39,404),ear),'d5c8bd')

    ring = outlines[0]+outlines[1][-2:0:-1]
    for y,w,h in [(20,.98,.96),(44,.77,.8),(56,.41,.49)]:
        back = []
        for j in ring:
            x,_,z = m.motion['Head'] @ m.v[j]
            back.append(face((x*w,y,378+(z-378)*h)))
        m.strip(ring,back,['585259','635c5a','635d62',SLATE,'aba09c','bcada4','918681',
                           SILVER,SILVER,'918681','bcada4','aba09c',SLATE,'635d62'])
        ring = back
    m.cap(ring,face((0,61,375)),SLATE)

    # A long descending bridge above a nearly level jaw. The small inset
    # between the cheek and the jaw carries the dark line of the mouth.
    prev = None
    for y,w,h,z,bridge,cheek in [
            (-49,32,24,349,MILK,MILK),(-70,26,22,350,'e5dbd2','e3d9d2'),
            (-85,23,19,348,'b4aaa6','d3c7bf'),(-98,21,16,346,'7a7171','aaa09c'),
            (-110,18,13,346,'49444b','403b43'),(-117,13,9,349,'39353e','2f2c34')]:
        row = [face((x*w,y,z+dz*h)) for x,dz in
               [(0,1.12),(.55,.84),(.93,.39),(1,-.32),(.96,-.39),(.98,-.46),(.69,-.86),
                (0,-1),(-.69,-.86),(-.98,-.46),(-.96,-.39),(-1,-.32),(-.93,.39),(-.55,.84)]]
        if prev:
            lip = INK if y<-85 else '94898a'
            half = [bridge,cheek,cheek,lip,lip,tint(cheek)*.78,tint(cheek)*.62]
            m.strip(prev,row,[half[0],*half,*half[:0:-1]])
        else:
            m.cap(row,face((0,-46,343)),cheek)
        prev = row
    m.cap(row,face((0,-123,347)),'24222a')
    for sign in (-1,1):
        m.limb('Head',(sign*5,-116,349),(sign*8,-122,352),
               [(-.4,0,0,INK),(0,5,4,'47434c'),(.7,4,2.5,'16151a'),
                (1,0,0,'09080b')],7)


def tail(m):
    # The bottom of the level curl rests on the rock.
    path = [Vector((x,y,23)) for x,y in [
        (0,33),(11,67),(43,85),(80,84),(115,70),(149,47),(178,20),
        (198,-13),(208,-51),(211,-90),(212,-130),(208,-169),(198,-206),
        (178,-237),(148,-258),(111,-270),(73,-274),(36,-274),
        (1,-272),(-32,-268),(-63,-266),(-89,-266)]]
    names = []
    for j,(a,b) in enumerate(zip(path,path[1:])):
        parent = names[-1] if names else 'Pelvis'
        names.append(m.bone(f'Tail.{j+1:02}',parent,a,b,(0,1,0)))
    # Space 13 pairs of bands independently of the 21 joints. Blend each
    # section between the two nearest bone centres, including at the curl.
    prev = None
    bands = 26
    for j in range(bands+1):
        t = 0 if j==0 else 1+(j-1)*(len(names)-1)/bands
        k = int(t)
        _,a,b = m.rest[names[k]]
        center = a.lerp(b,t-k)
        left = max(0,int(t-.5))
        blend = max(0,t-.5-left)
        weights = {names[left]:1-blend}
        if blend:
            weights[names[left+1]] = blend
        r = min(23,19+2*j,17+3*(bands-j))
        row = []
        for i in range(10):
            angle = tau*i/10
            row.append(m.point(center+Vector((r*sin(angle),0,r*cos(angle)))))
            m.weights.append(weights)
        if prev:
            color = '24222a' if j%2 else 'f7ebdd'
            m.strip(prev,row,'736967' if j==1 else color,.09)
        else:
            m.cap(row,m.vertex(path[0]-Vector((0,12,0)),names[0]),'736967')
        prev = row
    # Keep the last black band full until just before the rounded tip.
    end = m.rest[names[-1]][2]
    tip = []
    for i in range(10):
        angle = tau*i/10
        tip.append(m.point(end+Vector((11*sin(angle),-6,11*cos(angle)))))
        m.weights.append({names[-1]:1})
    m.strip(row,tip,'24222a')
    m.cap(tip,m.vertex(path[-1],names[-1]),'24222a')


def lemur(scene,mat):
    m = Skin()
    torso(m)
    head(m)
    for s,side in SIDES:
        arms(m,s,side)
        legs(m,s,side)
    tail(m)
    return m.finish(scene,mat)
