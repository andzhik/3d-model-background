# Landmark guide

Read this before changing a landmark, then open only that landmark's module.
It replaces reading the exporter, renderer and tests up front.

## What to open

| Place | Module in `model/valley` | Check | Moving mesh |
| --- | --- | --- | --- |
| Bell Meadow | `meadow.py` | `cattle` | `Highland \|` |
| Woodcutter's Bend | `woodlot.py` | `woodlot` | `Woodlot \|` |
| Honey Hill | `apiary.py` | `apiary` | `Bees \|` |
| Ember Cove | `campfire.py` | `campfire` | `Campfire \| flames` |
| Lakeview Bench | `lakeview.py` | `lakeview` | `Lakeview \|` |
| Juniper Crossing cottage | `cottage.py` | `cottage` | `Cottage \|` |
| Juniper Crossing well | `well.py` | `well` | none |
| Mine | `mine.py` | `mine` | none |
| South Tarn falls | `waterfall.py` | `waterfall` | `Waterfall \|` |
| Snowmelt river and upper fall | `river.py` | `river` | `River \|` |
| Fish, throughout the water | `fish.py` | `fish` | `Fish \|` |

- Trees, stones, shrubs and grasses are in `library.py` and `nature.py`, clouds in
  `clouds.py` and the forest floor in `undergrowth.py`. The `rest` checks cover them.
- `landmarks.py` places the five trail stops. Site coordinates such as `BEND`
  are in `terrain.py`.
- Start with `grep -n "^def \|^[A-Z]* =" <module>` and read the functions you
  need. `meadow.py` is 49 KB and `test/flight.test.js` is 43 KB.
- Open `src/renderer.js`, `src/shaders.js`, `export_web.py`, the tests and other
  landmarks only when a failure points there or the task changes them.
- Don't read `landscape/reviews`. It holds old renders and one-off scripts
  that Git ignores.

## Build props

- `yard(m)`, or the module's equivalent, adds parts to one `Mesh`
  (`geometry.py`). Units are metres from the site center, with z up.
  The browser's landing view is `eye` in `src/flight.js`.
- `Mesh` offers `box`, `beam`, `pole`, `lump`, `solid` and `join`. `solid` takes
  its ring counterclockwise seen from its top. `at(m, x, y, z, yaw)` from
  `apiary.py` moves whatever is built inside a `with` block.
- Every mesh must be closed, with no zero-area faces. Colors are sRGB hex,
  one per face.
- **Random draws are shared.** Adding or removing one moves everything built
  after it. Give new parts their own `Random(seed)` through `m.rng`. When
  removing draws, skip the same number with `rng.getrandbits(32*n)`.

- **Night lights:** glowing glass doesn't light its surroundings in the browser.
  Build with `LitMesh` (`homestead.py`), or set `obj.data['Lamps']` from
  `source(position, power, color, focus)`. Add the count to the night lights test.

## Animate

Copy `bustle` and `release` in `woodlot.py`. All moving parts at a site share
one mesh and one loop.

1. Create a `Herd()`. Build each part at rest inside `with herd.part(motion):`,
   where `motion(t, points)` returns the moved points. `rigid(f)` wraps a function
   that returns a matrix. `flutter`, `wings`, `pulse` and `wave` are in `meadow.py`.
2. Emit the mesh at `herd.at(0)`, then call `cycle(obj, name, samples, STEP)`.
   `PERIOD, STEP = 10, 2` gives 120 keys, two frames apart.
3. Every motion must repeat after `PERIOD`, which must divide the 70-second
   flight. To make a part jump back, shrink it to nothing first.
4. Offset the object slightly (`UP*.003`) if it shares an origin with the static mesh.

An existing moving mesh needs no web changes. A new one needs its name prefix
in `moving` (`export_web.py`), `populate` (`src/valley.js`) and `draw`
(`src/renderer.js`), plus a check and a web test. Search for `woodlot` in those files.

## Limits

- **Flight clearance:** any vertex, at any point in a loop, lifts the camera's
  floor by 1.15 m above it. The floor slopes down by 1.35 m per grid cell
  (0.5 m) times 0.5, so a raised part near a trail or landing point can still
  break a limit. Trail limits are in `test/trail-clearance.json`.
- **Rendering:** at most 58 draws and 450,000 triangles from any landmark. Hidden
  loops don't count. Props count in every view. Woodcutter's Bend is within 1,000
  triangles of the limit and South Tarn, where the whole river counts, within
  1,500. The web test log lists the count for each landmark.
  A new moving mesh adds one draw while in view. The shadow pass isn't counted: it
  draws every copy at full detail while the sun moves.
- **Fish routes:** the fish are planned last, around everything below the water.
  Moving a rock, pile or hull reroutes them. The build stops with `The tour is
  too tight` or `No way through the water` if it closes a passage.
- **Contact:** moving parts stay more than 1 cm from the props unless they are
  meant to touch them. Give each deliberate contact its own check.

## Check

Run from the repository root:

```powershell
npm run verify -- woodlot --quick   # build, site check, trails and flight clearance
npm run verify -- woodlot           # the same, then every check, export, map, web tests and build
```

- `--quick` is for iterating. Get it passing before the full run.
- The build overwrites `flyover.blend`. Add `--no-build` to check the saved scene.
- A clearance failure names the mesh and vertex that raised the floor.
- Each step prints one line and failures show their cause. Full logs are in
  `landscape/reviews/verify`. Search them instead of printing them.
- Set `BLENDER` if Blender is installed somewhere else.
- The script doesn't judge looks. Render one contact sheet of the changed
  parts and view that, rather than opening several full-size images.
