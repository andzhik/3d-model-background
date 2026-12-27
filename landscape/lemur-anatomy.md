# Ring-tailed lemur study

The [yoga poster](../images/yoga-lemur.png) sets the pose and composition.
The photographs below guide the proportions and markings of the faceted
model. The upright stance, meditation gesture and oversized scale in the
valley are deliberate.

To watch the lemur, [visit Lotus Point](../README.md#places-to-visit) or
[inspect the rig in Blender](README.md#inspect-the-lemur).

## Photo references

| View | What changed in the model |
| --- | --- |
| [Front portrait at Whipsnade Zoo, Francis C. Franklin](https://commons.wikimedia.org/wiki/File:Ring_tailed_lemur_portrait.jpg) | The old amber eyes were narrow slits in tall masks. Rounder lids now frame the irises. The white blaze tapers between the eyes and the ears have broader pale rims. |
| [Side profile, Mattis2412](https://commons.wikimedia.org/wiki/File:Ring-tailed_lemur_profile.jpg) | The old forehead ran nearly to the tip of the nose. The eyes now sit farther back, with a sloping bridge, a dark nose and a distinct lower jaw. The ear cups sweep back against the skull. |
| [Sunbathing at the National Zoo, Amaury Laporte](https://commons.wikimedia.org/wiki/File:Ring-Tailed_Lemur_Taking_in_the_Sun_1.jpg) | The straight waist and square shoulders gave the figure a human outline. A deeper belly, narrower upper chest and wider pale underside bring the weight lower in the seated pose. |
| [Full body in motion, Alex Dunkel](https://commons.wikimedia.org/wiki/File:Lemur_catta_-_tail_length_01.jpg) | The limbs taper more from thigh to ankle and from shoulder to wrist. The tail was thick and pointed, with one stripe per joint. It now has a slimmer shaft, closer bands and a rounded black tip. The [San Francisco Zoo species guide](https://www.sfzoo.org/animals-exhibits/a-to-z/ring-tailed-lemur/) informed the choice of 13 dark and 13 pale bands. |
| [Palm](https://commons.wikimedia.org/wiki/File:Lemur_catta_hand_01.jpg) and [sole](https://commons.wikimedia.org/wiki/File:Lemur_catta_foot_01.jpg), Alex Dunkel | The fingers were short, separate pieces at each bend. Each finger now curves continuously to a wider pad. When the hand opens, four long, slender fingers fan out from a narrow palm and the thumb stands apart from them. The short three-toed feet have become longer feet with four forward toes and a big toe set apart on the inside. |

## Matching views

The images compare `ccc4a81` with `493db7d`. Each pair uses the same
orthographic camera, light, frame and neutral gaze. The flow was shorter then.
Lotus is now at frame 421.
The front view shows the masks and taper of the limbs. The profile shows
the muzzle, belly and length of the feet. Open either image to inspect it
at full size.

| Mountain · frame 1 · before | Mountain · frame 1 · after |
| --- | --- |
| [![Original Mountain, front and side](lemur-mountain-before.jpg)](lemur-mountain-before.jpg) | [![Revised Mountain, front and side](lemur-mountain.jpg)](lemur-mountain.jpg) |

| Lotus · frame 253 · before | Lotus · frame 253 · after |
| --- | --- |
| [![Original Lotus, front and side](lemur-lotus-before.jpg)](lemur-lotus-before.jpg) | [![Revised Lotus, front and side](lemur-lotus.jpg)](lemur-lotus.jpg) |

At [Lotus Point, frame 1261](lotus-point.png), look for the two amber eyes,
the openings between thumb and index finger and the striped curl below
the crossed legs. The [overhead view](lemur-overhead.png) shows the front
foot and its separate big toe.

## Motion checks

The [Blender checks](README.md#rebuild-and-check-the-scene) exercise all
840 frames of the flow. They check the elbows, wrists and knees for folds,
keep each supporting foot still on the ground and check the limbs against
each other, the body and the tail. The fingers stay whole and separate as the hands
[open and close](lemur-hands.png). The checks also test blink closure, gaze tracking, [the ears](README.md#move-the-ears) and the
five seconds of framing at Lotus Point.

With the [web export](README.md#export-for-threejs) rebuilt, run `npm test`
from the project root. The tests follow both soles, check for collapsed
body triangles, follow every finger from the open hand into the loop, watch each ear move by itself in the flow and holds and track the eyes and nose as the viewer moves through a
full cycle. In the browser, open the map with **M**, choose **Lotus Point**
and use the **Lemur** menu to switch between the nine holds and the flow.

The web player interpolates between samples three frames apart. In a
neutral-gaze comparison at `493db7d`, the web mesh matched
Blender within 0.18 mm at sampled frames. The largest difference between
samples was 3.8 cm at the left middle fingertip on frame 137. Both soles
stayed within 1 cm of the ground in Blender and Three.js.

## Reproduce the comparison

From `landscape`, use the [Blender setup](README.md#rebuild-and-check-the-scene)
and run the following command on the saved scene.

```powershell
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/render_poses.py -- --comparison
```

This writes `lemur-mountain.jpg` and `lemur-lotus.jpg` beside the input
file. The two `-before.jpg` images use the same script with a separate copy
of `flyover.blend` from revision `ccc4a81`.
