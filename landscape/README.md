# Alpenglow

## Blender flyover

Open [flyover.blend](flyover.blend) in Blender 5.2. Press **Shift + Left Arrow**
to return to the start and **Space** to play the 70-second flight. The camera
circles the cottage at Juniper Crossing, follows the river to Mirror Island,
descends to the seated lemur at Lotus Point, then climbs toward the north pass.

Jump to **frame 1261** for the composition based on
[the yoga reference](../images/yoga-lemur.png). The camera stays with the
lemur through frame 1381. Press **F12** to see the sunset sky, reflected
clouds and faceted water in Cycles. Solid shading uses the mesh colors for
faster playback.

![Ring-tailed lemur at Lotus Point, frame 1261](lotus-point.png)

![The cottage and timber crossing at frame 1](flyover.png)

The bridge is at the origin. North is +Y, up is +Z and water level is zero.
The main flying area is approximately 380 × 330 m, about four times the
footprint of the original pair of banks. The lakes and surrounding mountain
ranges continue beyond this area. The outer edge of the terrain is finite.
See the [overhead map](flyover-map.png) for the full valley.

Choose a camera under **Scene Properties → Camera**.

- **Flight** has an editable, fixed 38 mm camera move over frames 1–1681 at 24 fps.
- **Lotus Point** holds the frame 1261 composition at any point on the timeline.
- **Scout** is unanimated. Use it to set up your own shots. To explore without
  moving any camera, leave camera view with **Numpad 0**, press **F3**, and
  choose **Fly Navigation**.
- **Atlas** gives a parallel projection without perspective foreshortening.
  The map uses this camera with a 4:3 output. Hide the Cumulus collection
  for an unobstructed view.

Trees, rocks and clouds use linked mesh data. Edit a mesh in Edit Mode to
change its whole family. To change a single copy, make its mesh single-user first.

### Inspect the lemur

![T-pose and two views of the seated lemur](lemur-poses.png)

Select **Lemur | Lotus** in the **11 | Ring-tailed lemur** collection.
In **Armature Data Properties → Skeleton**, switch between **Rest Position**
for the standing T-pose with extended tail and **Pose Position** for meditation.
To see the bones, turn on **Show Overlays** in the viewport and enter Pose Mode.

The 51-bone armature drives a single flat-shaded mesh made of overlapping
volumes at the joints. The **Lotus | seated meditation** action holds one
keyed pose throughout the flight. The fingers keep their gesture in the
rest pose. Each digit has its own bone and the tail has 21 segments.
The model and pose are specific to the landscape and live in
[`model/valley/lemur.py`](model/valley/lemur.py).

### Rebuild and check the flyover

From this folder, the first command below the variable assignment overwrites
only `flyover.blend`. Save any hand edits under a different filename first.
The second command checks the saved meshes, linked model reuse, tree grounding,
rest and seated poses, skin weights, framing during the five-second hold and
camera clearance at every frame using the posed geometry.
The last command renders `lemur-poses.png` without changing the saved file.

```powershell
$blender = 'E:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
& $blender --background --factory-startup --python-exit-code 1 --python model/flyover.py
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/check_flyover.py
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/render_poses.py
```

Edit the river sections and lanes in `model/valley/terrain.py`, the buildings
in `homestead.py`, the linked models and placement in `nature.py`, and the
camera waypoints in `flight.py`.
