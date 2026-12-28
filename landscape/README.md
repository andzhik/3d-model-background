# Alpenglow

## Find a location in Blender

Open [flyover.blend](flyover.blend) in Blender 5.2. For a quick visit in
the browser, use the [interactive map guide](../README.md#places-to-visit).
In Blender, use the timeline for views along the camera route. For other
places, leave camera view with **Numpad 0**, select the object in the
Outliner and press **Numpad .** with the pointer over the 3D viewport.
Press **Space** to play or pause the local animation.

| Map location | Where to look |
| --- | --- |
| Juniper Crossing | Frame **1** for the bridge or **181** for the [old cottage](#juniper-crossing-cottage) |
| Bell Meadow | Collection **15**, [Highland cattle & trough](#bell-meadow-cattle) |
| Honey Hill | Collection **19**, [painted hives](#honey-hill-apiary) |
| Woodcutter's Bend | Collection **16**, [woodshed, cart and chopping block](#woodcutters-bend) |
| Lakeview Landing | Frame **601** for the [empty pier and turning pool](#lakeview-landing), just south of the bench |
| Lakeview Bench | Collection **17**, [carved bench, tea & string lights](#lakeview-bench). Look north across Mirror Lake. |
| Mirror Island | Frame **901** for the jetty or **1081** for the island |
| Lotus Point | Frame **1261** or the [still camera and pose guide](#inspect-the-lemur) |
| North Pass | Frame **1681**, looking along the ridge |
| South Tarn | Collection **14**, [river, twin falls & spray](#south-tarn-falls) |
| Ember Cove | Collection **18**, [kettle & fire ring](#ember-cove-campfire) |
| River and both lakes | Collection **20**, [trout, char and dace](#fish) |

The mine is off the west lane beyond Woodcutter's Bend. In collection **13**,
select **Mine | timber portal & stone cheeks**. It has no separate map pin, but
the browser camera can follow the lane to its porch.

## Play the camera tour

With **Flight** active in camera view, press **Shift + Left Arrow** to
return to the start and **Space** to play the 70-second shot. The camera
circles the cottage, follows the river to Mirror Island, descends to the
lemur at Lotus Point and climbs toward North Pass.

Jump to **frame 1261** for the composition based on
[the yoga reference](../images/yoga-lemur.png). The camera stays with the
lemur through frame 1381. Press **F12** to see the sunset sky, reflected
clouds and translucent water in Cycles. Solid shading shows the moving facets
with opaque mesh colors for faster playback.

![Ring-tailed lemur at Lotus Point, frame 1261](lotus-point.png)

At **frame 1081**, follow the stepping stones past the ferns to the
granite shelf. At **frame 1501**, look for pale veins of quartz around
the lemur's feet. [`lotus.py`](model/valley/lotus.py) cuts the veins
into the flat stone and places the lotuses along the shore. Its
`POCKETS` list sets the centers of the groups of wildflowers and small
rocks across [Mirror Island](mirror-island.png).

![The cottage and timber crossing at frame 1](flyover.png)

At **frame 901**, press **F12** to look into the shallows by the jetty on
Mirror Island. The **12 | Riverbed & lake shallows** collection contains
submerged granite, forked branches and clumps of pondweed.

![Closer view of the stones, driftwood and pondweed beside the boat](shallows.png)

The bridge is at the origin. North is +Y, up is +Z and water level is zero.
[`daylight.json`](model/valley/daylight.json) gives the direction toward the
sun in these coordinates. Blender uses this fixed direction for the sky,
shadows and water reflections. The [browser app](../README.md#sun-and-reflections)
defaults to **South to north**. Choose **Clockwise** to start at the
Blender sun angle. In Blender the sun is
about 2.6° above the horizon, so a sunlit 1 m post casts a 22.3 m shadow
on level ground. At Lotus Point,
watch the shadows from the lemur's feet stretch toward the camera as it stands.

The browser camera travels within an ellipse 380 m east to west and
410 m north to south, centered on the bridge. `edge` in
[`flight.js`](../src/flight.js) widens it toward the mine by up to 16%.
The landscape extends beyond this boundary.
See the [overhead map](flyover-map.png) for the full valley.

At **frame 1681**, look along North Pass. The snowline and rose light
follow the slope at shared terrain vertices. Each triangle averages its
three samples into a flat color. On summit faces the alpha channel of
`Tint` controls the strength of the rose light in both Cycles and Three.js.

### Fresnel highlights

Render frame **1261** in Cycles to see the warm edge on the lemur's ears
and shoulders. In the browser, visit **Lotus Point**, select **Lotus**
and choose **Clockwise** for the same sun angle. The rim cools under
moonlight and fades with the moon phase. The cattle and cat use the same
effect. At **Ember Cove**, the kettle and stones follow the flicker of the
fire. **North Pass** uses the existing rose mask on the summit faces.

[`daylight.py`](model/valley/daylight.py) and [`shaders.js`](../src/shaders.js)
use smooth normals for the animal and fire highlights while retaining flat
shading on each face. The `Rim weight` point attribute selects parts within
a shared mesh. The web export stores its weight alongside the normal, with
negative weights for firelight. Both renderers use the index of refraction
in [`water.json`](model/valley/water.json) for the lake and river.

### Cameras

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
**Object Properties → Viewport Display → Color** tints one copy in renders and
in the browser. Solid shading shows the mesh colors without it.

The [before and after views](detail/README.md) show the dormer and
porch joinery, the braced bridge with lanterns and the jetty ladder and
mooring ropes. Each location also has a matching aerial view.

## Location details

### Trails and clearings

[`terrain.py`](model/valley/terrain.py) defines the sites and fits the
footpath and cart ruts into the watershed triangulation. Planting uses
the original hillside to choose locations and the finished ground for
root heights. [`landmarks.py`](model/valley/landmarks.py) clears the
approaches and calls the meadow, woodlot, bench, campfire and apiary
builders. Edit the browser camera positions, sightlines and
map labels in [`flight.js`](../src/flight.js). [`hud.js`](../src/hud.js)
places the markers on the map and shows the Lemur menu at Lotus Point.

### Woods, stones and sky

[`library.py`](model/valley/library.py) builds the linked models: firs, a Scots
pine, golden larch, birches, maples, an oak and a bank willow, six shapes of
granite, three shrubs, grasses and flowers. Each has its own random seed, so
you can change one without moving anything in the valley.

[`nature.py`](model/valley/nature.py) places them. `species` and `stone_kind`
choose a model to suit the ground: pines on the knolls, willows on the banks,
moss in the woods and crags on the slopes. `TINTS` sets the range of colors in
each family. Neighbors share a tone. Bark and berries keep their own color
through the `Untinted` face attribute.

[`undergrowth.py`](model/valley/undergrowth.py) runs once everything is planted. It tints the turf
under the trees, beds ledges into the bare slopes and fills
**21 | Forest floor** with ferns, reeds, windfalls, stumps and toadstools.
`Clearing` keeps them off the trails and away from the landmarks.

[`clouds.py`](model/valley/clouds.py) shapes seven cumulus from the domes listed
in `CUMULUS` and two high wisps, and sets them around the valley.

### Juniper Crossing cottage

In **02 | Juniper crossing**, open **Chalet | stone, oak & moss** and select
**Porch, arched door & rocking chair**, then press **Numpad .** to frame the
front. Orbit east for the ivy and the rain barrel, or north for the woodpile
and the mossiest tiles. Press **Space** to watch smoke rise from the chimney.

[`cottage.py`](model/valley/cottage.py) builds the house. `ROOF`, `PORCH` and
`DORMER` set how far each ridge sags, the slopes dip and the eaves wander.
`moss` chooses the damp tiles. `masonry` lays the rubble in the footing,
porch and chimney, and `bare` opens a patch of brick in the plaster. Each part
has its own random seed, so changes there leave the rest of the valley in place.

The smoke is one mesh, **Cottage | chimney smoke**, with 120 absolute shape
keys two frames apart, like the cattle. `drift` sets the path and size of each
puff. In the browser it shares a draw with the other props and casts no shadow.

### Juniper Crossing well

East of the cottage in **02 | Juniper crossing**, select **Well | rubble curb,
windlass & mossy roof** and press **Numpad .** to frame it. Look from the
southwest for the lantern and the rose on the gable, or from the north for
the mossiest tiles.

[`well.py`](model/valley/well.py) builds it with the stone, timber, tile and
rose functions from `cottage.py`. `ROOF` sets the sag and slope, `PAIL` the
bucket below the windlass, `WATER` the level in the shaft and `LAMP` the
lantern. `dig` opens the ground below the wall, and `nature.py` keeps plants
out of it. The well has its own seed.

### South Tarn falls

In **14 | South Tarn falls**, select **Waterfall | lower fall, pool & spray**
and press **Numpad .** in the 3D viewport to frame it. Orbit to the southeast
and press **Space** to watch the water fall 9.5 m into the tarn. The lip is
at `(-45, -126, 9.5)`. The Flight camera stays on its route north of here.

The water comes from a snowmelt tarn beyond the western ridge, outside the
flying area. **River | snowmelt & upper fall** runs 286 m. It leaps down a gully
in eight falls of 3 to 7 m with a pool below each, crosses the meadow, and drops 7 m
in two tiers about 45 m behind the lip. A mossy rib splits the second tier.

[`river.py`](model/valley/river.py) follows the points in `COURSE`, each with a
water level and half width. It digs the bed and banks after everything has been
planted. Growth within the banks is removed and the rest settles onto the new
ground, so changing the course moves nothing elsewhere. `LEDGES` sets the relative
heights of the falls in the gully, `TIER` and `SHELF` the first tier of the upper
fall and the ledge below it. `TERRACE` sets the height of the west lane where it
runs beside the river to the mine. The ground slopes from there down to the water on one
side and into the valley on the other, and `FLANK` sets how steeply. `lane`, `folds`, `brink` and `notch` shape each curtain,
`plunge` the foam where it lands, and `boulders` the crags beside it. The river uses
21 shape keys, two frames apart.

[`waterfall.py`](model/valley/waterfall.py) builds the granite shelf and
pool from the same cross sections. The stream bends over the lip in one
continuous mesh that reaches below the lowest wave. The sheet, white streaks,
spray and spreading foam use 42 frames of absolute shape keys. The web
export stores those frames and includes their motion in the clearance grid.

### Bell Meadow cattle

In **15 | Bell Meadow**, select **Bell Meadow | Highland cattle & trough** and
press **Numpad .** to frame the clearing. Press **Space** to watch the cow
chew, blink and shake off a fly while her calf follows a butterfly.

[`meadow.py`](model/valley/meadow.py) builds the cattle, the hollowed trough
and its spring, the hay rack, the sign and the planting from its own random
seed. `BODY` and `NECK` set the build of the cow. `lock` lays each tuft of
hair over the finished body, so the coat follows if you change them.

The heads, tail, bell, butterflies, wagtail and falling water share one mesh,
**Highland | cow, calf & spring**, with 120 absolute shape keys two frames
apart. The rest of both bodies is still. `nod` and `look` turn the heads.

### Woodcutter's Bend

In **16 | Woodcutter's Bend**, select **Woodcutter's Bend | split logs, block & cart**
and press **Numpad .** to frame the clearing. Look from the southeast for
the woodpecker on the cart. Orbit east to see the rope on the end wall.

[`woodlot.py`](model/valley/woodlot.py) builds the shed and tools, stacks
the firewood and plants the clearing edges. `BLOCK` and `WAGON` position the
chopping block and handcart relative to the center of the clearing.

Press **Space** to watch the woodpecker hop along the rail and tap for grubs,
the lantern sway, two butterflies circle and leaves drift off the roof.
These share one mesh, **Woodlot | woodpecker, lantern & leaves**, with
120 absolute shape keys two frames apart, like the cattle. `perch`, `crouch`
and `peer` pose the bird and `TAPS` times its pecking. `LEAVES` sets where each
leaf starts and lands. The lantern uses the chalet's glowing material.

`TRACK` places the low lamps along the west lane and the ruts, and `CART_LAMP`
the one beside the handcart.

### Lakeview Landing

Follow the footpath from Juniper Crossing and take the left fork just before
the terrace. The [short timber pier](detail/lakeview-landing.jpg) extends
5.1 m into the [widened bend](detail/lakeview-aerial.jpg). The boat can pull
alongside the north edge and turn out toward the lake. Look across the water
[from the bench](detail/lakeview-bench.jpg) to see the red rowboat at Mirror
Island. Frame **901** shows its mooring.

In collection **17**, select **Lakeview Landing | planks & mooring posts**.
[`terrain.py`](model/valley/terrain.py) sets the west bank setback, the path
fork and the height of the deck at the shore. [`lakeview.py`](model/valley/lakeview.py)
fits each pile to the riverbed. The trail checks measure the deck transition,
the waterline and the depth in the berth and turning circle.

To reproduce the three views from `landscape`, use the
[Blender executable below](#rebuild-and-check-the-scene). The script moves
Scout in a background session and leaves the saved cameras unchanged.

```powershell
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/render_lakeview.py
```

### Lakeview Bench

In **17 | Lakeview Bench**, select **Lakeview Bench | carved pine bench & tea table**
and press **Numpad .** to frame the terrace. Look from the south for the low
sun through the string lights, or from the lake for the cushions and the cat.

[`lakeview.py`](model/valley/lakeview.py) lays the flagstones and builds the
bench, plaid throw, tea table, knitting basket and rose-covered light posts
from its own random seed. `crest` sets the arch of the back and `holes`
places the hearts sawn out of it. `garden` plants the lavender, foxgloves
and daisies.

Press **Space** to watch the cat look around and swing its tail, the lights
sway, steam curl from the cup and fireflies drift over the flowers. These
share one mesh, **Lakeview | cat, lights & fireflies**, with 120 absolute
shape keys two frames apart, like the cattle. `gaze` turns the cat's head and
`FIREFLIES` sets each path. The bulbs, lantern and fireflies use the
chalet's glowing material. `BULBS` pairs the color of each bulb with the light
it casts in the browser at night.

### Ember Cove campfire

In **18 | Ember Cove**, select **Ember Cove | kettle & fire ring** and press
**Numpad .** to frame the camp. Press **Space** to watch the flames lick
around the kettle and the sparks climb past the chain.

[`campfire.py`](model/valley/campfire.py) builds the stones, charred logs,
kettle, tripod, log seat and woodpile from its own random seed, so changes
there leave the rest of the valley in place. The flames and sparks use 48
frames of absolute shape keys, like the falls. A small point light flickers
above the coals. In the browser, `firelight` in [`shaders.js`](../src/shaders.js)
stands in for that light and fades out 6 m from the fire. It casts no shadows.

### Honey Hill apiary

In **19 | Honey Hill**, select **Honey Hill | painted hives** and press
**Numpad .** to frame the clearing. Press **Space** to watch the bees leave
the doorways, work the flower beds and come home.

[`apiary.py`](model/valley/apiary.py) builds the hives, straw skep, honey
table, hurdles and planting from its own random seed. `HIVES` sets the
position, angle and painted lifts of each hive. The lavender, daisies,
buttercups, foxgloves and sunflowers are linked meshes in
**06 | Alpine flowers & sedges**.

The bees share 60 frames of absolute shape keys. Those on a route follow
one another 2.5 seconds apart, so each ends the loop where the next began
and a round trip lasts 10 to 15 seconds. The web export includes the final
frame to carry each bee on to that position. Edit the stops in `routes`.

### Fish

In **20 | Fish**, select any fish and press **Numpad .** to frame it, then
press **Space** to watch it swim. Golden trout, red char and silver dace swim
in schools. Others, including the rainbow trout, swim alone.

[`fish.py`](model/valley/fish.py) builds four kinds of fish and plans their
routes. Most circle at random spots and repeat within the 70-second flight.
The travelers share **Fish route | Tour**, a loop through South Tarn, the
river and the north lake that takes about 14 minutes. In Blender they jump
back when the timeline restarts. The browser clock keeps running, so there
they complete the tour.

`TOUR` lists the places the tour passes. The planner finds a way between them
around the rocks, piles and rowboat. Northbound fish swim above
the southbound ones, and residents deepest. `school` arranges a rounded
cluster. `leeway` measures the free water along each route, and the school
draws in and lengthens to pass a narrow gap, then gathers again. `WIDE` sets
the widest cluster and `FUNNEL` how gradually it changes. The curve radius
stores the room at each point. Each fish follows its route with a **Follow
Path** constraint and sways a little to either side. The tail beat is a short loop of
shape keys shared by all fish of a kind. The web export stores each route once
with the place of every fish on it, and [`src/fish.js`](../src/fish.js) repeats
the calculation in `locate`.

### Inspect the lemur

![Mountain, upward salute, left and right bends, Tree, Chair, Lotus, Warrior I and Warrior II](lemur-poses.png)

See the [photo references and matched views](lemur-anatomy.md) for the
changes to the face, body, hands, feet and tail in Mountain and Lotus.

Choose **Lotus Point | still** under **Scene Properties → Camera**. Start
at frame 1 and press **Space** to see the entire 35-second cycle. The
default **Flight** camera flies in over Tree and Chair, arrives during
Lotus at frame 1261 and catches the rise back to standing. The flow lasts
840 frames and plays twice during the flight, so both loop together.

| Pose | Frame in the first cycle |
| --- | --- |
| Mountain | 1 |
| Upward salute | 70 |
| Bend left | 112 |
| Bend right | 175 |
| Tree | 265 |
| Chair | 340 |
| Lotus | 421 |
| Warrior I | 631 |
| Warrior II | 712 |

The lemur steps between poses instead of sliding its feet.

| Frames | Weight shift |
| --- | --- |
| 172–260 | Coming up from the right bend, it stands on the right foot, steps the left forward and moves over it. The right foot rises to the calf for Tree. |
| 272–346 | The right foot comes down beside the left and the hips sink into Chair. |
| 346–412 | The hips sink through a squat to the seat. The legs cross, then the tail wraps around the front. |
| 452–518 | The legs uncross, the chest leans over the feet and the lemur stands up. |
| 524–616 | The right foot takes a long step to the side while the chest turns to follow it into Warrior I. |
| 644–698 | Both feet stay down as the hips open and the arms lower into Warrior II. |
| 715–834 | It pushes off the front foot, then brings back the right foot and the left to Mountain. |

To hold a pose, select **Lemur | Lotus** in the **11 | Ring-tailed lemur**
collection. Open the **Dope Sheet**, switch its mode to **Action Editor**
and choose the corresponding **Yoga** action. Select **Yoga | Flow** to
resume the sequence. The **Inhale** and **Blink** shape keys play on the
coat and [the ears](#move-the-ears) move independently of the selected action.

The lemur follows the active scene camera during the flow and the holds.
Choose **Scout | free flight** and move it across the front of the lemur
while playing to see the eyes lead the head. Tracking fades in between
20 m and 8 m and fades out as the camera passes to the side. The **Head**
bone adds up to 30° of turn either way or 11° of tilt to the animated
**Head pose** bone. **Look sideways** and **Look up** move the pupils,
irises and highlights under the lids.

During forward playback, a Geometry Nodes simulation eases the eyes and
limits the head turn to 55° per second. Jump to a pose to preview the
settled gaze. Two single-vertex meshes in the lemur collection carry the
smoothed values to the drivers. Both work with Python auto-execution disabled.

In **Armature Data Properties → Skeleton**, **Rest Position** shows the
T-pose with an extended tail. Switch back to **Pose Position** for animation.
Turn on **Show Overlays** and enter Pose Mode to inspect the 72 bones.
Each arm runs continuously through the elbow and wrist into the palm.
Each leg has a continuous surface from hip to ankle. Five rings of vertices
share the bend at the knee as the legs fold into Lotus. Each foot has four
long toes and a separate big toe. The tail has 13 pairs of bands on 21 bones.
See [the overhead view](lemur-overhead.png) and [the eyelids](lemur-blink.png).

#### Move the ears

![Front and three-quarter views of both ears at rest, the left one flicked, the left one pricked and the right one turned back](lemur-ears.png)

Each ear flicks or turns towards a sound about nine times in the 35-second loop, by
itself. The keys are in the **Lemur | ears** action on the **Ears** track of the
**Nonlinear Animation** editor. The track plays beneath the flow and every hold, so
leave the ears out of the **Yoga** actions, which would override it. The **Head** bone
carries both ears as it follows the camera.

`EARS` in [`yoga.py`](model/valley/yoga.py) lists the movements of each ear.
`FLICK`, `PERK` and `BACK` set how far they go. The roots are only just
buried in the fur and the raised arms pass close by in Tree and Warrior I, so
check any change with `npm run verify -- ears --quick`.

#### Pose the hands

![Both hands relaxed in Mountain, closing at frame 400 and in the loop of Lotus](lemur-hands.png)

The hands hang open in Mountain, reach through the fingertips in the salute
and warriors and soften in Tree. The thumb and index finger close the loop over
frames 380–414, touch throughout Lotus and part again over frames 452–490.

Each thumb and finger has three bones, numbered from the palm to the tip, such as
**Index 1.L**, **Index 2.L** and **Index 3.L**. To pose them by hand:

1. Stop playback and choose one of the holds as described above.
2. In Pose Mode, select a finger bone and press **R**, **X**, **X** to turn it about
   its own X axis. A positive angle curls it into the palm on either hand.
   For a thumb, do this with the outer two bones.
3. Press **R**, **Z**, **Z** on the first bone of a finger to spread it. Turn
   **Thumb 1** on any axis to bring the thumb across the palm.
4. Turn **Hand.L** or **Hand.R** to move the wrist and palm with all five digits.
5. Press **I** to key the bones. Without a key, they return to the hold when the
   frame changes.

Rebuilding the scene discards these edits. To keep a gesture, add it to `yoga.py`.

[`lemur.py`](model/valley/lemur.py) builds the model and rig.
[`yoga.py`](model/valley/yoga.py) sets the pose timing, solves the knees,
curls the tail and keys the actions. Each table near the top holds
`(frame, value)` keys: `HIPS` and `SINK` move the pelvis, `STEPS` plants the
feet, `TURN` and `LEAN` move the spine and `ARMS` the arms. `ROLL` turns the palms.
`SOFT`, `LONG` and `LOOP` hold the angles of every finger joint in each gesture and
`HANDS` says when each hand moves between them. `DIGITS` in `lemur.py` sets the
length, thickness and direction of the fingers. If you change it, adjust the first index angle
in `LOOP` until the fingertips touch again. `dips` lowers the
hips where a foot would be out of reach. To retime a pose, move its keys in
every table and its frame in `POSES`. Keep each frame in `POSES` one more than a multiple of
three, where the web export takes its samples.
[`gaze.py`](model/valley/gaze.py) sets the tracking range, timing and limits for
both Blender and the web export.

## Rebuild and check the scene

To rebuild, check and export everything in one step, run `npm run verify` from
the repository root. The [landmark guide](landmark-guide.md#check) covers its
options. The separate commands below do the same work one step at a time.

Run these commands from `landscape`. **Save hand edits separately** before
running `flyover.py`. It overwrites `flyover.blend` without making a backup.
To check the existing scene, set `$blender` and skip the build command.

```powershell
$blender = 'E:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
& $blender --background --factory-startup --python-exit-code 1 --python model/flyover.py
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/check_flyover.py
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/render_poses.py
```

[`check_flyover.py`](model/check_flyover.py) checks the saved scene.

- **Terrain and lighting checks** cover mesh reuse, tree grounding, North Pass shading,
  sky direction, viewport shadows and the shadow of a 1 m post in Cycles.
- **Lemur and camera checks** cover rest pose, nine holds, skin weights, limb
  intersections and clearance from nearby plants and stones over 840 frames.
  They turn all 30 finger joints one at a time, check that the hands are open in Mountain and closed
  in Lotus, and look for fingers that cross, thin out or leave the palm in every frame.
  They follow the weight through each step: supporting feet hold still, Tree
  balances over its standing foot and the knees and torso move without a jolt. Scout tests blinking, hand positions, the neck pivot and
  gaze during a strafe and reversal. The `ears` check covers the loop, how far and fast each
  ear moves by itself, and its clearance from the skull and arms in the flow and
  every hold, with the viewer in front and to either side. Flight checks cover camera clearance
  along the route and framing through the five seconds at Lotus Point.
- **Water checks** cover tint, facets, transparency, wave loops and submerged details.
  At South Tarn the checks cover folds, flow, splash, contact with the
  lake and sightlines from above and at water level. The `river` check covers
  folds, a downhill course, gaps along the banks, rock showing through a fall, a pool
  below each one, the join with the lower pool and the view of both tiers of the upper
  fall from over the tarn.
- **Fish checks** cover the clearance of every fish from the surface, bed, rocks and
  other fish along its whole route, check that schools stay in a cluster, and compare the Blender motion with
  the formula the browser uses.
- **Trail and landmark checks** cover the cottage roof, footing and chimney smoke, the well's roof, footing and hanging pail, prop grounding, paths through the gate,
  cart ruts, the view of the woodshed and axe, the woodpecker's taps on the
  cart, falling leaves clear of the props, the mine entrance and its
  lantern, and sunlight and reflections at the bench. There the checks also cover
  the cat, tea and string lights. They also cover fire
  containment, bee routes through hive doors, cattle clearance from the
  path, animation loops and views of the kettle, hives and cattle on arrival.

The last command renders the pose lineup, both hands, the ears and two detail views without
changing the saved scene. Add `-- --hands` or `-- --ears` to render only those.

### Model sources

Edit the river sections and lanes in `model/valley/terrain.py`, the cottage in
`cottage.py`, the well in `well.py`, the bridge and fences in `homestead.py`, the mine in `mine.py`, the linked models in `library.py`, their placement in `nature.py`, and the
camera waypoints in `flight.py`.

The west lane ends at a timbered mine in the **13 | West adit** collection.
[`mine.py`](model/valley/mine.py) cuts the tunnel out of the
finished terrain, which leaves every tree and rock elsewhere in place. The
lamplight and the darkness further in are baked into the face colors, so
Cycles and the browser need no extra light. The lamp above the entrance,
at `PORCH_LAMP`, is a light source like those at the chalet.

The river and both lakes share one irregular triangulated surface.
[`terrain.py`](model/valley/terrain.py) scatters the vertices with a fixed
seed and varies the direction and strength of each wave with Perlin noise.
[`water.json`](model/valley/water.json) sets the base phase gradients
(`kx`, `ky` in radians per metre), amplitudes in metres and periods in
seconds. The four periods divide the 70-second flight so the surface loops.
The web exporter packs the four pairs of Blender shape keys into two
four-component attributes per vertex. Rebuild and export after changing
the waves or the placement in [`shallows.py`](model/valley/shallows.py).

## Export for Three.js

After checking the saved scene, run this from the `landscape` folder with
the same Blender executable as above.

```powershell
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/export_web.py
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/render_atlas.py
```

These write [valley.bin.gz](../public/valley.bin.gz) and the cloud-free
[Atlas](flyover-map.png) shared by the map and minimap. Both leave the
Blender file untouched. The exporter samples the yoga flow every three frames and
packs the breathing and blinking offsets separately. The samples leave the ears at
rest. Their turns are exported for every frame, so they keep moving when the browser holds a pose. It also exports the head
pivot and orientation at each sample and the eye offsets. Three.js applies
these to the live camera position, easing the eyes toward it faster than the
head. It groups linked meshes and copies per-face colors and transforms.
For trees, junipers and granite, [library.py](model/valley/library.py)
stores the index of each corner's destination in the `Distant vertex` point
attribute and its place in `Distant position`. The exporter writes those
positions and the indices of the triangles that survive the transition.
Trees also carry a `Middle vertex` attribute. It points to original vertices
that keep branch tiers, rounded crowns and trunk bends at middle distance.
The exporter writes this level first and checks that every distant face
survives both transitions. See [tree detail](detail/README.md#how-the-switch-works)
for the browser thresholds.
Rebuild the scene before exporting if you change those meshes or their vertex order.

Animated loops are stored as the change from one key to the next, which
compresses to about a third of the size.

The exporter also samples camera clearance every half metre. The web camera
uses the same axes and scale as the Blender scene. The browser approximates
Cycles lighting by blending two cached landscape shadows as the sun moves.
It uses a separate shadow map for the moving lemur and a lower-resolution
reflection pass.

On High, the browser estimates the distance to shadow casters by sampling
four depth intervals. It widens the filter with distance. Auto, Performance
and the reflection pass keep fixed filtering. Two small upward-facing
cameras shade the granite under the lemur and the surfaces beneath the tea
set and book. The bench map is rendered once. If you change the seat or
table height, update the clipping range in [renderer.js](../src/renderer.js).

`prop_occlusion` in [export_web.py](model/export_web.py) casts 16 rays out
to 24 cm from each selected static prop corner. It packs one byte per
triangle vertex. [shaders.js](../src/shaders.js) applies this to sky and
ground light only. Re-export after changing the props. See the
[Phase 1 comparison](rendering-roadmap.md#phase-1-comparison) for views and timings.

For the browser's night view, `LitMesh` in [homestead.py](model/valley/homestead.py)
records each source's local position, strength, color and focus in the mesh's
`Lamps` property. `PATH` sets the strength of the lamps beside the paths. A focus
above zero gathers the light into a pool below, as with the string lights. Cycles uses the emissive glass directly in its fixed sunset scene.
[lamps.js](../src/lamps.js) transforms the exported sources into world space
and groups them by 5 m squares. The shader lights nearby surfaces according
to distance and face direction, including the water and reflected scenery.
Like the campfire, the lamps have a limited reach and cast no extra shadows.
The [nighttime shadow notes](nighttime-shadows.md) cover the light count,
bridge occlusion test and options for adding shadows.

See the [web app checks](../README.md#check-the-web-app).
