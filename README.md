# Alpenglow

## Fly the valley in Three.js

Run these commands from the project root with Node.js 22 and npm installed.
The exported valley is included, so you can fly without opening Blender.

```powershell
npm ci
npm run dev
```

Open the local URL printed by Vite in a WebGL 2 browser. As soon as the
valley loads, move the mouse to look around and use **WASD** to fly.
Your first movement key or landscape click locks the pointer so you can
keep turning past the edges of the window. If the browser blocks pointer
lock, you can still look within the window and click to retry.

Press **Esc** to stop and use the map, Lemur menu, sun controls or Settings.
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
| Q | Descend |
| Shift | Boost from 11 to 32 m/s |
| P | Pause or resume the sun |
| M | Open the map and jump to a landmark, including Lotus Point |
| R | Return to Juniper Crossing |
| H / F | Show controls / toggle fullscreen |

Press **M** and choose **Lotus Point** to see the lemur. Use the **Lemur**
menu there to watch the 14-second yoga flow or hold Mountain, Upward salute,
either side bend or Lotus. The lemur breathes and blinks in every pose.

Strafe with **A** or **D** in front of the lemur to see its eyes lead a
gentle head turn. It starts following you as you cross 20 m and reaches full
attention by 8 m. The head turns up to 30° either way during the flow
and in held poses. Fly past or away and the lemur relaxes back into the stretch.

Choose **South Tarn** on the map to see the waterfall on the left side
of the lake. Pass the island on its right, then turn left toward the spray.
Climb over the lip to follow the stream back to its spring.

### Explore the trails

Press **M** or tap the minimap to jump to any of the ten named stops.
The gold dots mark the sights. Each label takes you to a view nearby.

- Follow the wheel ruts off the west lane to **Woodcutter's Bend**. The
  half-loaded cart carries the same firewood you can see behind the chalet.
- Skirt the well and fly through the open gate to **Bell Meadow**. A Highland
  cow chews by the spring with a wagtail on her back. Her calf lies in the
  poppies and watches a butterfly.
- Stay on the path as it winds north to **Lakeview Bench**.
  Choose **Clockwise**, then press **P** to hold the sun just above the
  pass and see it reflected in Mirror Lake.
- Off the path, follow the buttercups and daisies up to **Honey Hill**. Bees
  commute between the lavender and four painted hives. One is open, with a
  frame of comb drawn up. At **Ember Cove**, watch the fire flicker over the stones, then look
  past the kettle for the falls across South Tarn.

### Flight limits and settings

The dotted ellipse on the map extends 190 m east and west and 205 m north
and south of the bridge. Flight tops out at 85 m above water. A clearance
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

Select the **sun icon** beside Settings and choose a **Path**. Each full
pass takes eight minutes.

- **South to north** is the default. The sun starts on the southern horizon
  (0°), passes directly overhead at four minutes (90°) and stops on the
  northern horizon (0°).
  Drag the slider to preview any point along the arc. At the end, select
  **Replay** or press **P** to start again in the south. The mountains can
  hide the sun near either horizon.
- **Clockwise** starts at the Blender scene's low angle and covers half the
  compass over a full rise and fall. **Direction** runs from north (0°)
  through east (90°), south (180°) and west (270°).
  **Elevation** ranges from 2° to 80°. At dusk the sun stops at 2°.
  Resume to start another rise from the same bearing.

Moving a slider pauses the sun. Select **Resume** or press **P** to
continue from that position. The pause badge on the sun icon means the
light is held. Flight, waves and yoga continue.

While hovering, the lake keeps rippling at up to 30 FPS. The sky, shadows
and water reflections follow the sun every frame. The renderer blends the
shade from two landscape shadow maps taken a tenth of a second apart.
Pausing holds the blend and reuses both maps. The reflection also stays
cached until the view changes, except when the waterfall or a nearby
campfire is in view.

Run `npm test` to check the asset, yoga and gaze animation, water mesh,
mouse look, menus, movement, saved views and settings, landmark views and
labels, trail clearance, flight limits and rendering budgets.
The tests also check low-angle shadow motion on both sun paths, pause and
replay, shadow coverage at the horizon and zenith, a visible shadow that
keeps moving when the lemur leaves the view, and motion and camera
clearance at the falls, the flicker of the campfire, the bees' flights
to and from the hives and the cattle at Bell Meadow.
Run `npm run build` and `npm run preview` to test the production build.
To check performance locally, enable the frame rate in
Settings, close it and click the landscape. Press **R** and hold **Shift + W**
through the woods to the boundary.

See the [matched views and flight profile](landscape/detail/README.md) to
compare the cottage, bridge and jetty at two heights and check the cost of
trees, shrubs and rocks across the three presets.

The [scene guide](landscape/README.md#export-for-threejs) covers regenerating
the web asset after Blender changes.

### Publishing

Each push to `master` tests, builds and publishes the app to GitHub Pages
with [the deploy workflow](.github/workflows/deploy.yml). Before the first
run, set **Settings → Pages → Source** to **GitHub Actions** in the GitHub
repository.

## Watch the Blender flyover

Open [the flyover](landscape/flyover.blend) in Blender 5.2 and press **Shift + Left Arrow**, then **Space** to play the 70-second flight through the valley. Jump to **frame 1261** to see the rigged lemur at Lotus Point.

![Sunset at Lotus Point](landscape/lotus-point.png)

The [scene guide](landscape/README.md) covers the cameras, lemur rig and how to rebuild and check the scene from [Python source](landscape/model/).

- [Valley map](landscape/flyover-map.png)
- [Opening frame](landscape/flyover.png)
- [Five yoga poses](landscape/lemur-poses.png)
- [Original reference](images/yoga-lemur.png)
