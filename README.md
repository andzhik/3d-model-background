# Alpenglow

Visit ten places in an animated Alpine valley. Watch the lemur practise yoga
at Lotus Point, follow a bee home at Honey Hill or watch the fire at Ember
Cove. Choose each view on the map or fly between them.

## Open the valley

Run these commands from the project root with Node.js 22 and npm installed.
The exported valley is included, so you can explore without opening Blender.

```powershell
npm ci
npm run dev
```

Open the local URL printed by Vite in a WebGL 2 browser. Your first visit
starts at **Juniper Crossing**. Press **M** on a keyboard or tap the
minimap on a touch screen, then choose a label or gold dot. You arrive
facing the landmark. The camera holds still while the scene keeps moving.
Press **M** again or tap the minimap to visit another place.

## Places to visit

| Map label | What to look for |
| --- | --- |
| Juniper Crossing | Look across the timber bridge to the old cottage and its smoking chimney. Follow the lane past the well to the meadow gate. |
| Bell Meadow | A Highland cow chews by the spring with a wagtail on her back. Her calf watches a butterfly in the poppies. |
| Honey Hill | Follow the bees from the lavender to four painted hives. Look for the raised frame of comb. |
| Woodcutter's Bend | Watch the red-crowned woodpecker tap at the cart while the lantern sways and leaves drift off the woodshed roof. Follow the west lane along the shelf above the river to the mine and look in past the lanterns. |
| Lakeview Bench | A ginger cat watches the lake from the arm of a carved bench, with tea steaming under the string lights. Open the sun controls, choose **Clockwise** and press **P** to hold the low sun over Mirror Lake. Use **High** graphics for reflections. |
| Mirror Island | Look down at the rowboat by the east jetty. Drop closer to see the mooring ropes and the ladder. |
| Lotus Point | Choose a pose from the **Lemur** menu or watch the 35-second yoga flow. |
| North Pass | Look north along the snowy ridges. Adjust the sun to watch the light move across the slopes. |
| South Tarn | Find the falls on the left. Pass the island on its right, turn left toward the spray and climb over the lip. Follow the river past the upper fall to the cascades on the ridge. |
| Ember Cove | Watch sparks rise past the kettle, then look across the tarn toward the falls. |

Look into the water for schools of trout, char and dace. Most stay near
one spot. Others tour the river and both lakes in about 14 minutes. Juniper Crossing,
Lakeview Bench, Mirror Island, South Tarn and Ember Cove all overlook them.

At **Lotus Point**, hold Mountain, Upward salute, either side bend or Lotus.
The lemur breathes, blinks and flicks its ears in every pose. Click the landscape and strafe
with **A** or **D** to see its eyes lead a gentle head turn. Tracking starts
at 20 m and reaches full strength at 8 m. The head turns up to 30° either
way. Fly past or away and the lemur relaxes back into the stretch.

## Explore between stops

Click the landscape after a map visit to look around and use **WASD** to fly.
On initial load, mouse look and movement work immediately.
Your first movement key or landscape click locks the pointer so you can
keep turning past the edges of the window. If the browser blocks pointer
lock, you can still look within the window and click to retry.

Press **Esc** to stop and use the map, Lemur menu, lighting controls or Settings.
Opening the map with **M**, showing the controls with **H** or switching
windows also frees the cursor. **Click the landscape** to resume looking
and flying. Closing a menu leaves the cursor free.

On a touch screen, drag to look and use the joystick and altitude arrows
to fly.

| Input | Action |
| --- | --- |
| Move mouse | Look around |
| Esc | Stop flying and free the cursor, or close an open panel |
| Click landscape | Resume mouse look and flight |
| W / S | Fly forward / backward in the direction you look |
| A / D | Strafe left / right |
| Space or E | Ascend |
| Q or C | Descend |
| Shift | Boost from 11 to 32 m/s |
| P | Pause or resume the sun or moon |
| M | Open or close the map |
| R | Return to Juniper Crossing |
| H / F | Show controls / toggle fullscreen |

### Flight limits and settings

The dotted line on the map extends 190 m east and west and 205 m north
and south of the bridge, and bulges in the southwest to take in the mine
at the end of the west lane. Flight tops out at 85 m above water. A clearance
grid lifts the camera over the terrain, tree crowns and structures. The
camera stays above obstacles even when you point straight down.

**Settings** lets you change look sensitivity, invert vertical look, display
the frame rate and choose a graphics preset. **Auto** reduces resolution,
model detail and reflections when sustained flight drops below 45 FPS.
**Performance** keeps those costs low. **High** prioritizes detail.

When browser storage is available, reloading brings you back to the same
spot, facing the same direction and at rest. Your four Settings preferences
also carry over. Press **R** or choose **Return to Juniper Crossing** in
Settings to reset the view while keeping those preferences.

### Sun and reflections

Press **Esc** to use the menus, select the **sun icon** beside Settings
and choose **Night**. Use **Moon phase** to move from new moon through
full moon and back. The full moon is the default. The lit fraction sets
the brightness of the sky, landscape and water. Changing phase leaves
the moon's position and motion alone.

The moon starts still above the ridges at Juniper Crossing. Visit **Lakeview
Bench** to see its reflection or use **Direction** and **Elevation** to
place it in your view. On tall phones it starts a little higher and farther
east to fit the narrower view.

Choose **Resume** or press **P** to set the moon in motion. Open the
**moon icon** and choose **Daylight** to return to the sun. Each keeps its
own position, path and pause state while you switch. The moon keeps its phase.

At night, follow the warm pools of light from the bridge past the cottage,
fences and well to Bell Meadow and along the footpath to Lakeview Bench,
where colored bulbs scatter a rainbow over the terrace.
A lantern marks each end of the Lakeview and Mirror Island piers. On the west
lane, low lamps lead to Woodcutter's Bend and another hangs over the mine entrance.
These lights stay equally bright under every moon phase.

Both the sun and moon have two **Path** options. A full 180° arc takes
eight minutes.

- **South to north** is the daylight default. The disc starts on the southern horizon
  (0°), passes directly overhead at four minutes (90°) and stops on the
  northern horizon (0°).
  Drag the slider to preview any point along the arc. At the end, select
  **Replay** or press **P** to start again in the south. The mountains can
  hide the sun or moon near either horizon.
- **Clockwise** starts at the Blender scene's low angle when selected and moves clockwise
  as it rises and falls. **Direction** runs from north (0°)
  through east (90°), south (180°) and west (270°).
  **Elevation** ranges from 2° to 80°. The light stops when it falls back to 2°.
  Resume to start another rise from the same bearing.

Moving a direction or elevation slider pauses the sun or moon.
Select **Resume** or press **P** to
continue from that position. The pause badge on the icon means the
light is held. Flight, waves and yoga continue.

While hovering, the lake keeps rippling at up to 30 FPS. The sky, shadows
and water reflections follow the sun or moon every frame. The renderer blends the
shade from two landscape shadow maps taken a tenth of a second apart.
Pausing holds the blend and reuses both maps. The reflection also stays
cached until the view changes, except when the waterfall or a nearby
campfire is in view.

## Check the web app

Run `npm test` to check the asset, yoga and gaze animation, water mesh,
mouse look, menus, movement, saved views and settings, landmark views and
labels, trail clearance, flight limits and rendering budgets.
They also check switching between daylight and moonlight, local light
emissions, low-angle shadow motion on both paths, pause and
replay, shadow coverage at the horizon and zenith, off-screen shadow casters,
waterfall and river motion and clearance, firelight, bee routes, and the cattle,
woodlot, bench, chimney smoke and fish animation.

Run `npm run build` and `npm run preview` to serve the production build.
Open the preview URL, visit **Bell Meadow** and check that the cow moves
while the camera stays still. Switch to **Lotus Point**, choose **Lotus**
and reopen the map. Press **Esc** to close it, then **R** to return home.

To check performance locally, enable the frame rate in
Settings, close it and click the landscape. Press **R** and hold **Shift + W**
through the woods to the boundary.

See the [matched views and flight profile](landscape/detail/README.md) to
compare the cottage, bridge and jetty at two heights and check the cost of
trees, shrubs and rocks across the three presets.

The [scene guide](landscape/README.md#export-for-threejs) covers regenerating
the web asset after Blender changes.

### Publishing

Pushes to `master` and manual runs test, build and publish the app to GitHub Pages
with [the deploy workflow](.github/workflows/deploy.yml). Before the first
run, set **Settings → Pages → Source** to **GitHub Actions** in the GitHub
repository.

## Optional Blender tour

For a continuous shot from Juniper Crossing to North Pass, open [flyover.blend](landscape/flyover.blend) in Blender 5.2 and press **Shift + Left Arrow**, then **Space** to play the 70-second flight through the valley. Jump to **frame 1261** to see the rigged lemur at Lotus Point.

![Sunset at Lotus Point](landscape/lotus-point.png)

The [scene guide](landscape/README.md) covers the cameras, lemur rig and how to rebuild and check the scene from [Python source](landscape/model/).

- [Valley map](landscape/flyover-map.png)
- [Opening frame](landscape/flyover.png)
- [Nine yoga poses](landscape/lemur-poses.png)
- [Original reference](images/yoga-lemur.png)
