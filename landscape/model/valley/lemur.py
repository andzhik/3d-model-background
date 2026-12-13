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


class Skin(Mesh):
    def __init__(self):
        super().__init__()
        self.rest = {}
        self.motion = {}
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
        data.edit_bones['Head pose'].use_deform = False
        bpy.ops.object.mode_set(mode='OBJECT')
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
    # A tapered charcoal mantle with an irregular ivory bib.
    prev = None
    for z,y,w,d,bib,flank,joint in [
            (4,1,49,39,'736969','494650','Pelvis'),
            (43,2,78,60,'9e8f88','57505a','Pelvis'),
            (95,6,79,59,'c9b7ab','645b60','Pelvis'),
            (148,3,68,54,'d9c9bf','59545c','Spine'),
            (207,0,65,49,'e8dbd1','57535c','Spine'),
            (259,0,76,48,'f4e6dd','504d58','Chest'),
            (282,3,60,43,'efe2d9','514e54','Chest'),
            (306,2,44,39,'d0bdb3','665e61','Neck'),
            (342,-1,47,41,'beaea3','605961','Neck')]:
        row = []
        for j in range(10):
            a = tau*j/10
            h = z + (m.rand.uniform(-7,7) if z>6 else 0)
            row.append(m.vertex((w*sin(a),y-d*cos(a),h),joint))
        if prev:
            shades = [bib,bib,flank,SLATE,'635e60',flank,flank,'635e60',SLATE,flank]
            m.strip(prev,row,shades)
        else:
            m.cap(row,m.vertex((0,0,0),joint),flank)
        prev = row
    m.cap(row,m.vertex((0,0,350),'Neck'),SILVER)


def legs(m,s,side):
    hip = (s*37,9,58)
    knee = (s*145,-83,73)
    ankle = (-39,-173,24) if s>0 else (55,-125,24)
    toe = (ankle[0]-s*53,ankle[1]-18,18)
    thigh = m.bone('Thigh'+side,'Pelvis',hip,knee,-UP)
    shin = m.bone('Shin'+side,thigh,knee,ankle,-UP)
    foot = m.bone('Foot'+side,shin,ankle,toe,FORWARD)
    # A continuous hip-to-ankle profile in the upright rest pose. Spread the
    # bend over five rings, with the kneecap forward and the calf behind it.
    prev = None
    for j,(joint,t,w,d,y,color,shin_weight) in enumerate([
            (thigh,-.14,39,44,0,SLATE,0),(thigh,.26,52,55,0,'696165',0),
            (thigh,.57,50,52,0,'736868',.04),(thigh,.84,42,46,-3,'786e70',.26),
            (thigh,1,38,41,-6,'7c7275',.5),(shin,.13,36,38,0,'796f73',.74),
            (shin,.31,37,38,5,'746c72',.96),(shin,.63,26,23,2,'837a79',1),
            (shin,.99,19,17,0,'807776',1)]):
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
                weight = shin_weight + .34*(.5-shin_weight)*inside
                m.weights.append({thigh:1-weight,shin:weight})
            else:
                m.weights.append({joint:1})
        if prev:
            m.strip(prev,row,color)
        else:
            m.cap(row,m.vertex(Vector(hip).lerp(Vector(knee),-.33),thigh),SLATE)
        prev = row
    m.cap(prev,m.vertex(Vector(knee).lerp(Vector(ankle),1.045),shin),SLATE)
    m.limb(foot,ankle,toe,[(-.24,0,0,SLATE),(0,19,16,SLATE),
           (.41,23,16,'464147'),(.66,22,13,'363139'),(.91,0,0,INK)],7)
    for j in range(-1,2):
        start = Vector(ankle).lerp(Vector(toe),.47)+Vector((0,j*12,j*5))
        end = Vector(toe)+Vector((-s*(8-6*abs(j)),j*14,j*7))
        m.limb(foot,start,end,[(-.18,0,0,INK),(0,8,10,'4b494e'),
               (.82,7,8,'39363c'),(1,0,0,INK)],6)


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
            (upper,-.10,26,26,'534f56',None),(upper,.29,30,33,'5e5960',None),
            (upper,.76,24,26,'686268',None),(upper,1,23,22,'6e676d',fore),
            (fore,.32,22,20,'83787a',None),(fore,.78,17,16,'968681',None),
            (fore,1,16,14,'94827c',palm),(palm,.34,18,14,'494147',None),
            (palm,.68,21,14,'38343b',None),(palm,1,16,11,'29272e',None)]):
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
    m.cap(prev,m.vertex((s*204,-92,110),palm),INK)
    # Thumb and index meet above the open palm, leaving a clear loop.
    digits = [
        ('Thumb',[(174,-92,126,10),(189,-90,141,8),(198,-91,154,5)]),
        ('Index',[(207,-93,116,7),(211,-91,137,6),(207,-91,150,5),(198,-91,154,5)]),
        ('Middle',[(202,-104,113,6),(220,-100,120,6),(222,-97,140,4)]),
        ('Ring',[(196,-110,111,6),(214,-111,117,5),(219,-110,131,4)]),
        ('Little',[(191,-114,112,5),(205,-118,116,5),(213,-117,124,3)])]
    for name,points in digits:
        pts = [Vector((s*(x-7),y,z-4)) for x,y,z,r in points]
        finger = m.bone(name+side,palm,pts[0],pts[-1])
        for j,(a,b) in enumerate(zip(pts,pts[1:])):
            w,r = points[j][-1],points[j+1][-1]
            m.limb(finger,a,b,[(-.38,0,0,INK),(-.08,w,w,'2c2a32'),
                   (1,r,r,INK),(1.29,0,0,'322e31')],5,FORWARD)


def head(m):
    # Build from the central blaze out to the cheeks and around the cranium.
    def face(p):
        return m.vertex(p,'Head')

    seam = [face(p) for p in [(0,0,437),(0,-53,411),(0,-76,372),
                              (0,-85,342),(0,-50,317)]]
    outlines = []
    for s,side in SIDES:
        def arc(pts):
            return [face((s*x,y,z)) for x,y,z in pts]

        contour = [seam[0]]+arc([(28,-21,434),(49,-29,422),(59,-34,398),
                                  (66,-35,349),(46,-43,329),(21,-50,321)])+[seam[-1]]
        outlines.append(contour)
        patch = arc([(32,-62,402),(39,-59,395),(47,-55,386),(49,-54,373),
                     (43,-61,359),(32,-68,352),(20,-72,359),(13,-74,363),
                     (9,-76,372),(15,-73,385),(23,-69,393)])
        # The dark crown ends in a low, nearly horizontal brow above the blaze.
        brow, = arc([(25,-49,411)])
        m.face((seam[0],contour[1],brow),'64595a')
        m.face((seam[0],brow,seam[1]),'5e5559')
        m.strip([brow]+contour[1:]+seam[-2:0:-1],patch,
                ['fff2e7','60565a','534e55','c0afaa',MILK,'eee7da','e5d5ca',
                 'c9b5a8','fff3e0','fff7eb','fff1e7'])
        first = len(m.v)
        lid = arc([(29,-78,382),(36,-77,382),(42,-75,380),(44,-74,377),
                   (39,-77,371),(31,-79,368),(23,-80,369),(18,-80,372),
                   (15,-80,375),(19,-80,378),(23,-79,381)])
        m.strip(patch,lid,['302d34','211e24','191820','302c30','26252e','38343a',
                           '2d2c34','1e1d26','16141c','292731','302d38'],.17)
        # Set the upper edge of the amber iris under the lid.
        amber = ['743706','864308','a5520b','b96510','bc6811','c36d12',
                 'bf690d','b7610a','a5520b','884006','71330a']
        # The iris rim travels less than the pupil so the lids stay fixed.
        for r,y,c,travel in [(9.2,-80,'100f15',.5),(8.1,-81,'492509',.65),(4.35,-82,amber,1)]:
            row = arc([(29+r*cos(a),y,375+min(4.9,r*.81*sin(a))) for a in
                       (tau*(.25-i/11) for i in range(11))])
            m.strip(lid,row,c,.12)
            for i in row:
                m.gaze[i] = travel
            lid = row
        pupil = len(m.v)
        m.cap(lid,face((s*29,-83,375)),'100d12')
        glint = (s*29+2.65,-82.7,377.4)
        m.limb('Head',glint,(glint[0],-84,glint[2]),
               [(-.8,0,0,MILK),(0,1.55,1.55,MILK),(1,0,0,'ffffff')],6)
        for i in range(pupil,len(m.v)):
            m.gaze[i] = 1
        for i in range(first,len(m.v)):
            x,y,z = m.motion['Head'] @ m.v[i]
            crease = 372 + .022*(abs(x)-28)**2
            # Fold the colored rings and glints back behind the meeting lids.
            inset = 0 if i<first+11 else 9
            m.blink[i] = Vector((0,inset,crease-z+.025*(z-375)))
        ear = m.bone('Ear'+side,'Head',(s*49,-2,384),(s*88,13,444))
        outer = [(41,-1,411),(56,-2,430),(90,13,444),(93,9,405),
                 (81,3,386),(57,-2,370),(46,-3,382)]
        inner = [(53,-10,408),(63,-9,419),(83,-4,433),(86,-7,405),
                 (76,-10,389),(60,-12,381),(53,-12,392)]
        rim,fold = [[m.vertex((s*x,y,z),ear) for x,y,z in path] for path in (outer,inner)]
        m.strip(rim,fold,'f0e3d6')
        m.cap(fold,m.vertex((s*71,8,405),ear),'211e25')
        m.cap(rim,m.vertex((s*70,26,410),ear),'a09490')

    ring = outlines[0]+outlines[1][-2:0:-1]
    for y,w,h in [(21,.96,.93),(45,.74,.76),(57,.4,.43)]:
        back = []
        for j in ring:
            x,_,z = m.motion['Head'] @ m.v[j]
            back.append(face((x*w,y,378+(z-378)*h)))
        m.strip(ring,back,['585259','635c5a','635d62',SLATE,'aba09c','bcada4','918681',
                           SILVER,SILVER,'918681','bcada4','aba09c',SLATE,'635d62'])
        ring = back
    m.cap(ring,face((0,63,375)),SLATE)

    # The dark muzzle narrows at the tear ducts and projects beyond the chin.
    prev = None
    for y,w,h,z,c in [(-57,25,19,343,'493e42'),(-78,24,17,342,'494348'),
                      (-93,17,11,338,'302d33'),(-99,12,7,340,'18161b')]:
        row = [face((x*w,y,z+dz*h)) for x,dz in
               [(0,1.35),(.52,.97),(1,.07),(.9,-.49),(.49,-.92),
                (0,-1),(-.49,-.92),(-.9,-.49),(-1,.07),(-.52,.97)]]
        if prev:
            m.strip(prev,row,c,.15)
        else:
            m.cap(row,face((0,-46,343)),c)
        prev = row
    m.cap(row,face((0,-105,333)),'100e11')
    for sign in (-1,1):
        m.limb('Head',(sign*5,-98,343),(sign*6,-104,344),
               [(-.3,0,0,INK),(0,5,3,'27242a'),(.5,4,2,'16151a'),
                (1,0,0,'0a090c')],6)


def tail(m):
    # One continuous tube. Share each boundary ring between adjacent bones.
    # Successive rotations about Z keep the stripes upright through the curl.
    path = [Vector((x,y,28)) for x,y in [
        (0,33),(11,67),(43,85),(80,84),(115,70),(149,47),(178,20),
        (198,-13),(208,-51),(211,-90),(212,-130),(208,-169),(198,-206),
        (178,-237),(148,-258),(111,-270),(73,-274),(36,-274),
        (1,-272),(-32,-268),(-63,-266),(-89,-266)]]
    names = []
    for j,(a,b) in enumerate(zip(path,path[1:])):
        parent = names[-1] if names else 'Pelvis'
        names.append(m.bone(f'Tail.{j+1:02}',parent,a,b,(0,1,0)))
    prev = None
    for j,name in enumerate(names):
        _,a,b = m.rest[name]
        c = '24222a' if (len(names)-j)%2 else 'e8dad0'
        if j==0:
            c = '5a5353'
        r = 28 if j<18 else [27,25,19][j-18]
        row = []
        for i in range(9):
            t = tau*(i+.12*(j%2))/9
            row.append(m.point(a+Vector((r*cos(t),0,r*sin(t)))))
            m.weights.append({name:.5,names[j-1]:.5} if j else {name:1})
        if prev:
            m.strip(prev,row,last_color,.09)
        else:
            m.cap(row,m.vertex(path[0]-Vector((0,12,0)),name),c)
        last_color,prev = c,row
    m.cap(row,m.vertex(path[-1],names[-1]),last_color)


def lemur(scene,mat):
    m = Skin()
    torso(m)
    head(m)
    for s,side in SIDES:
        arms(m,s,side)
        legs(m,s,side)
    tail(m)
    return m.finish(scene,mat)
