# Alpenglow

## Fly the valley in Three.js

Run these commands from the project root with Node.js 22 and npm installed.
The exported valley is included, so you can fly without opening Blender.

```powershell
npm ci
npm run dev
```

Open the local URL printed by Vite in a WebGL 2 browser. You can fly as soon
as the valley loads. Use **WASD** to move and drag the landscape to look
around. On a touch screen, drag to look and use the joystick and altitude
arrows to fly.

| Input | Action |
| --- | --- |
| Drag | Look around |
| W / S | Fly forward / backward in the direction you look |
| A / D | Strafe left / right |
| E / Q | Ascend / descend |
| Shift | Boost from 11 to 32 m/s |
| Esc | Stop moving or close an open panel |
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

The dotted ellipse on the map extends 190 m east and west and 205 m north
and south of the bridge. Flight tops out at 85 m above water. A clearance
grid lifts the camera over the terrain, tree crowns and structures. The
camera stays above obstacles even when you point straight down.

**Settings** lets you change look sensitivity, invert vertical look, display
the frame rate and choose a graphics preset. **Auto** reduces resolution,
tree detail and reflections when sustained flight drops below 45 FPS.
**Performance** keeps those costs low. **High** prioritizes detail. The
lake keeps rippling while you hover. The renderer reuses the reflection
and limits drawing to 30 FPS while the camera is still.

Run `npm test` to check the asset, yoga and gaze animation, water mesh,
movement, clearance, flight limits and rendering budgets. The tests also
check that the landscape and lemur shadows follow the sun down to the
ground and that a visible shadow keeps moving when the lemur leaves the view.
Run `npm run build` and `npm run preview` to test the production build.
To check performance locally, enable the frame rate in
Settings, press **R** and hold **Shift + W** through the woods to the boundary.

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
