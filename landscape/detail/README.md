# Valley detail at two heights

Each pair uses the same camera, High preset, sun direction and animation
time in Three.js. These snapshots compare `493db7d` (before) with `cc03957`
(after). The [current valley](../../README.md#places-to-visit) includes
later changes to the cottage, Mirror Island, the animated landmarks and sun
shadows.
Open an image for the full 1280 × 720 view.

## Juniper Crossing

The cottage has a tiled dormer, exposed rafter ends, porch braces and
supports under the flower boxes. Iron bands, crossed rails and four
lanterns follow the arch of the bridge.

| Before | After |
| --- | --- |
| [![Cottage from the garden at 4.4 m, before](chalet-before.jpg)](chalet-before.jpg) | [![Dormer and porch at 4.4 m](chalet-after.jpg)](chalet-after.jpg) |
| [![Timber crossing at 3.5 m, before](bridge-before.jpg)](bridge-before.jpg) | [![Cross braces, ironwork and lamps at 3.5 m](bridge-after.jpg)](bridge-after.jpg) |
| [![Juniper Crossing at 32 m, before](crossing-before.jpg)](crossing-before.jpg) | [![Juniper Crossing at 32 m with the new roofs, rails and trees](crossing-after.jpg)](crossing-after.jpg) |

## Mirror Island

Ropes tie the rowboat to the landing. Look along the far side for
the sagging handline and down the end of the jetty for the ladder.
The aerial pair shows the varied crowns and granite shoulders along the shore.

| Before | After |
| --- | --- |
| [![Jetty at 3.6 m, before](jetty-before.jpg)](jetty-before.jpg) | [![Moorings, ladder and braced piles at 3.6 m](jetty-after.jpg)](jetty-after.jpg) |
| [![Mirror Island at 34 m, before](island-before.jpg)](island-before.jpg) | [![Mirror Island at 34 m with the new landing and shoreline](island-after.jpg)](island-after.jpg) |

## How the switch works

For each copy, [valley.js](../../src/valley.js) estimates the diameter of
its bounding sphere as a fraction of the view height. It multiplies this
by the square root of the preset's detail setting. Trees use at least
Auto's initial detail even when the pixel budget drops.

| Family | Full triangles | Middle triangles | Distant triangles |
| --- | ---: | ---: | ---: |
| Fir and larch | 262–340 | 142–202 | 28–44 |
| Pine, aspen, maple and willow | 602–838 | 178–302 | 60–90 |
| Juniper | 248–296 | — | 32 |
| Granite | 78–114 | — | 20–34 |

As a tree shrinks from 42% to 27% of the view height, the shader moves
its corners and normals to the middle mesh. Firs and larches keep their
notched tiers, and broadleaf trees keep rounded crowns. All 13 tree models
share one draw at this distance. From 12.3% to 9%, trees simplify again.
This second transition uses the larger of the projected size and 8.5 m
divided by distance, so even small trees keep their crowns to about 69 m.
Trees stay visible out to the far plane. Mist softens the valley floor
between 15 and 115 m and appears once in lake reflections.

Junipers and granite simplify from 14.76% to 8.2%. They switch draws at
6.97% on retreat and 8.2% on approach. Small plants and rocks also have a
distance limit and reappear at 90% of that distance. The cottage, bridge
and jetty keep their full geometry.

The camera and lake reflection check visibility independently and share
one set of transforms. A tree above the screen can still appear in the water.
The sun always sees the full meshes, including off-screen trees.

## Flight profile at `cc03957`

On the flight from Juniper Crossing to the boundary, the renderer submitted
**13–25% fewer triangles** with the sun paused and **4–13% fewer** with it
moving. Mean and median frame times fell in all six comparisons. The slower
frames still cost more in five comparisons, by up to 0.50 ms at the 90th
percentile. Performance used about two extra draws per frame.

| Sun | Preset | Triangles per frame | Draws per frame | Mean ms | Median ms | 90th percentile ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Paused | Auto | 323,152 → 250,341 | 72.01 → 68.99 | 2.48 → 2.23 | 2.30 → 2.00 | 3.60 → 3.90 |
| Paused | High | 351,643 → 264,487 | 71.04 → 70.72 | 2.45 → 2.34 | 2.30 → 2.20 | 3.60 → 4.10 |
| Paused | Performance | 158,321 → 137,430 | 34.79 → 36.99 | 1.88 → 1.59 | 1.70 → 1.30 | 2.70 → 2.90 |
| Moving | Auto | 626,345 → 554,319 | 78.16 → 74.64 | 2.45 → 2.26 | 2.20 → 2.10 | 3.40 → 3.80 |
| Moving | High | 654,836 → 568,506 | 77.20 → 76.37 | 2.48 → 2.31 | 2.30 → 2.20 | 3.50 → 3.90 |
| Moving | Performance | 461,514 → 441,449 | 40.95 → 42.64 | 1.99 → 1.56 | 1.90 → 1.30 | 3.00 → 2.70 |

The comparison used headless Chrome 159.0.8154.113 on an NVIDIA GeForce
RTX 3070 with ANGLE and Direct3D 11. Auto held its initial quality for a
fair comparison. Auto and High drew at 1280 × 720, Performance at 961 × 541.
The benchmark recorded **Shift + W** at 60 steps per second on the old
clearance grid and replayed the same 489 views in each renderer. The sun
started 30° above the southern horizon. After a warm-up flight, four runs
per version alternated order for 1,956 measured frames per row and version.
Counts include reflections and shadow updates. Each WebGL multi-draw
counts as one call. Timing includes a one-pixel readback to wait for the
GPU and excludes display refresh and the flight controls.

The aerial tests isolate the savings from the distant meshes. At Auto,
the distant main-view batches at Juniper Crossing drew 74,466 triangles
instead of 299,510 for the same copies at full detail. At Mirror Island
they drew 64,022 instead of 240,364. Total cost still depends on the view.
Including all passes on High, the Juniper Crossing aerial frame went from
534,660 to 542,588 triangles and Mirror Island from 467,864 to 394,556.

For the transition check, a fir, aspen, maple, juniper and granite boulder
shared a level surface under a fixed sun. The camera passed the switch
on approach at 11 m/s and on retreat at 32 m/s, with 32 cm oscillations
around the hover point.
At the same point in the overlap, the frames from both directions matched
pixel for pixel on all three presets, including the shadows. Separate flights
from the aerial views to the cottage, bridge and jetty and back showed no
gaps in the structures or changes to their shadows. Small patches of grass
and stones can differ between directions at their distance limit.

## Repeat the checks

From the project root, run `npm test` for all 22 variants. The tests check
closed edges, pigments, heights, lens changes, approach and retreat,
small reversals near the switch, reflected crowns and full shadow casters.
They also count the distant triangles in both aerial views.

The profiler compares the baseline with your working tree. To measure
the current valley, extract the old renderer and export under the ignored
reviews folder. Expect different results from the historical table.

```powershell
New-Item -ItemType Directory -Force landscape/reviews/baseline
git archive --format=zip -o landscape/reviews/baseline.zip 493db7d src public/valley.bin.gz landscape/model/valley/daylight.json landscape/model/valley/water.json
tar.exe -xf landscape/reviews/baseline.zip -C landscape/reviews/baseline
npm run dev
```

Open [profile.html](profile.html) at `/landscape/detail/profile.html` on
the Vite server. Keep the tab visible until all twelve rows appear.

For the production app, follow the [web app checks](../../README.md#check-the-web-app).
Pause the sun with **P**, approach the woods from **R** with **W**, then
back away with **S**. Repeat with **Shift** held and use short taps near
the changeover. At Mirror Island, look down at the water while the crowns
leave the top of the view.
