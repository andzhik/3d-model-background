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
        self.rand = Random(499)
        self.bone('Root',None,(0,0,0),(0,0,40))
        self.bone('Pelvis','Root',(0,0,58),(0,0,126),offset=(0,0,311.1))
        self.bone('Spine','Pelvis',(0,0,126),(0,3,215))
        self.bone('Chest','Spine',(0,3,215),(0,1,277))
        self.bone('Neck','Chest',(0,1,277),(0,-3,336))
        self.bone('Head','Neck',(0,-3,336),(0,-3,424))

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
        bpy.ops.object.mode_set(mode='OBJECT')
        # Convert global rotations to Blender's parent-relative pose channels.
        for name,(parent,_,_) in self.rest.items():
            rest = data.bones[name].matrix_local
            delta = self.motion[name].copy()
            if parent:
                delta = self.motion[parent].inverted() @ delta
            delta.translation *= MM4
            pose = rig.pose.bones[name]
            pose.matrix_basis = rest.inverted() @ delta @ rest
            pose.keyframe_insert('location',frame=1)
            pose.keyframe_insert('rotation_quaternion',frame=1)
        rig.animation_data.action.name = 'Lotus | seated meditation'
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
        bpy.context.view_layer.update()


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
    m.limb(thigh,hip,knee,[
        (-.33,0,0,SLATE),(-.14,39,44,SLATE),(.26,53,56,'696165'),
        (.68,52,58,'736868'),(1,39,45,'817575'),(1.24,0,0,SLATE)],9)
    m.limb(shin,knee,ankle,[
        (-.24,0,0,SLATE),(-.15,33,32,'645d64'),(.06,47,49,'827b81'),
        (.31,40,36,'706971'),(.63,26,23,'837a79'),(.99,19,17,'807776'),
        (1.045,0,0,SLATE)],8)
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
    m.limb(upper,shoulder,elbow,[
        (-.29,0,0,SLATE),(-.1,26,26,'534f56'),(.29,33,30,'5e5960'),
        (.7,26,23,'686268'),(.99,22,20,'6e676d'),(1.17,0,0,SLATE)],8,FORWARD)
    m.limb(fore,elbow,wrist,[
        (-.19,0,0,SLATE),(.04,23,20,'71686b'),(.39,22,18,'93837d'),
        (.94,15,13,'9d8e87'),(1.12,0,0,'5e5556')],7)
    m.limb(palm,wrist,(s*197,-92,111),[
        (-.22,0,0,INK),(0,15,13,'363238'),(.58,20,14,'322f36'),
        (.97,15,11,'24232b'),(1.19,0,0,INK)],7)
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

    seam = [face(p) for p in [(0,0,437),(0,-49,412),(0,-74,372),
                              (0,-85,342),(0,-47,319)]]
    outlines = []
    for s,side in SIDES:
        def arc(pts):
            return [face((s*x,y,z)) for x,y,z in pts]

        contour = [seam[0]]+arc([(27,-18,430),(49,-22,420),(57,-28,399),
                                  (64,-30,350),(45,-35,329),(21,-48,322)])+[seam[-1]]
        outlines.append(contour)
        patch = arc([(31,-62,406),(38,-59,401),(46,-55,391),(49,-53,376),
                     (44,-59,362),(31,-69,355),(19,-71,360),(12,-73,364),
                     (8,-75,374),(14,-71,391),(23,-68,398)])
        m.strip(contour+seam[-2:0:-1],patch,
                ['f5e8dd','5b5354','534e55','a99994',MILK,'eee7da','e5d5ca',
                 'c9b5a8','fff3e0','fff7eb','fff1e7'])
        lid = arc([(28,-77,387),(35,-76,386),(42,-74,383),(44,-72,379),
                   (38,-75,373),(31,-78,370),(22,-79,370),(18,-79,373),
                   (16,-79,376),(19,-79,381),(23,-78,385)])
        m.strip(patch,lid,['302d34','211e24','191820','302c30','26252e','38343a',
                           '2d2c34','1e1d26','16141c','292731','302d38'],.17)
        # Inset amber irises, dark limbal rings, pupils and catchlights.
        for r,y,c in [(8.5,-78,'131119'),(6.1,-79,'8c430b'),(4.45,-80,'d27b11')]:
            row = arc([(29+r*cos(a),y,378+r*.8*sin(a)) for a in
                       (tau*(.27-i/11) for i in range(11))])
            m.strip(lid,row,c,.16)
            lid = row
        m.cap(lid,face((s*29,-82,378)),'100d12')
        glint = (s*29+3.4,-80.5,381)
        m.limb('Head',glint,(glint[0],-83,glint[2]),
               [(-.8,0,0,MILK),(0,1.8,1.8,MILK),(1,0,0,'ffffff')],6)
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
    for y,w,h,z,c in [(-57,23,19,343,'493e42'),(-78,22,17,343,'3b373b'),
                      (-94,16,11,341,'28252b'),(-101,11,7,343,'131218')]:
        row = [face((x*w,y,z+dz*h)) for x,dz in
               [(0,1.35),(.52,.97),(1,.07),(.9,-.49),(.49,-.92),
                (0,-1),(-.49,-.92),(-.9,-.49),(-1,.07),(-.52,.97)]]
        if prev:
            m.strip(prev,row,c,.15)
        else:
            m.cap(row,face((0,-46,343)),c)
        prev = row
    m.cap(row,face((0,-105,337)),'100e11')
    for sign in (-1,1):
        m.limb('Head',(sign*5,-98,343),(sign*6,-104,344),
               [(-.3,0,0,INK),(0,5,3,'27242a'),(.5,4,2,'16151a'),
                (1,0,0,'0a090c')],6)


def tail(m):
    # One continuous tube. Share each boundary ring between adjacent bones.
    # Successive rotations about Z keep the stripes upright through the curl.
    path = [Vector((x,y,28)) for x,y in [
        (0,33),(12,75),(48,97),(91,96),(130,77),(168,46),(199,11),
        (218,-31),(226,-78),(228,-126),(225,-177),(216,-228),(206,-280),
        (186,-330),(150,-366),(110,-388),(70,-398),(33,-398),
        (-3,-393),(-38,-387),(-71,-382),(-96,-379)]]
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
    m.finish(scene,mat)
