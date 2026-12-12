# Alpenglow

## Blender flyover

Open [flyover.blend](flyover.blend) in Blender 5.2. Press **Space** to play the
45-second flight from Juniper Crossing to Mirror Island and the north pass.
The markers on the timeline identify the main stops. Press **F12** to render
the current frame in Cycles with reflected water and atmospheric depth.

![The cottage and timber crossing at frame 1](flyover.png)

The bridge is at the origin. North is +Y, up is +Z and water level is zero.
The main flying area is approximately 380 × 330 m, about four times the
footprint of the original pair of banks. The lakes and surrounding mountain
ranges continue beyond this area. The outer edge of the terrain is finite.
See the [overhead map](flyover-map.png) for the full valley.

Choose a camera under **Scene Properties → Camera**.

- **Flight** has an editable, fixed 38 mm camera move over frames 1–1081 at 24 fps.
- **Scout** is unanimated. Use it to set up your own shots. To explore without
  moving any camera, leave camera view with **Numpad 0**, press **F3**, and
  choose **Fly Navigation**.
- **Atlas** gives a parallel projection without perspective foreshortening.
  The map uses this camera with a 4:3 output. Hide the Cumulus collection
  for an unobstructed view.

Trees, rocks and clouds use linked mesh data. Edit a mesh in Edit Mode to
change its whole family. To change a single copy, make its mesh single-user first.

### Rebuild and check the flyover

From this folder, the first command below the variable assignment overwrites
only `flyover.blend`. Save any hand edits under a different filename first.
The second command opens the saved file in the background and checks mesh
faces, linked model reuse, tree grounding and camera clearance at every frame.

```powershell
$blender = 'E:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
& $blender --background --factory-startup --python-exit-code 1 --python model/flyover.py
& $blender --background --factory-startup --python-exit-code 1 flyover.blend --python model/check_flyover.py
```

Edit the river sections and lanes in `model/valley/terrain.py`, the buildings
in `homestead.py`, the linked models and placement in `nature.py`, and the
camera waypoints in `flight.py`. The flyover is separate from the web viewer.

## Original overlook and web viewer

A stand-alone Three.js view across a low-poly alpine lake. The terrain is built for a limited orbit from the rocky overlook. It ends outside the viewing area. The camera stays within that area as you drag, pinch or scroll. Double-click, Home or Escape restores the original view.

![The browser view from the overlook](preview.png)

### Run

From this folder, run `npm run dev` and open the local URL printed by Vite. This checkout already has Three.js and Vite in its parent directory. For an independent copy, run `npm install` here first.

Use `npm run build` to generate `dist/` and `npm run preview` to serve it. The viewer needs WebGL 2 and loads the GLB over HTTP. The PNG above is only a review image.

### Edit the original landscape

Open `alpenglow.blend` in Blender 5.2 for the editable scene. The saved viewport shows flat vertex colors. Render with F12 to see the Blender lights. The browser adds fog, the sky gradient, a hemisphere light and rippled planar reflections. Its appearance is shown in the preview.

Make reproducible changes in the Python generator. From this folder the following rebuilds both `public/alpenglow.glb` and `alpenglow.blend`, overwriting those generated files. Save manual Blender edits under another name before rebuilding.

```powershell
& 'E:/Program Files/Blender Foundation/Blender 5.2/blender.exe' --background --factory-startup --python-exit-code 1 --python model/build.py
```

Running `model/build.py` via Blender MCP with `runpy.run_path` rebuilds the generated Alpenglow scene and exports the GLB. Only the separate background process saves a complete Blender workspace.

- `model/build.py` defines the camera, lamps, sky shell, sun, clouds, mountain ridges and lake. Blender uses +Y into the valley, +Z up and a lake level of zero. Crest pairs specify horizontal and vertical offsets relative to ridge depth.
- `model/shore.py` defines the two shoreline paths as distances into the valley and distances from its center. The banks, rocks and firs follow these paths. Trees use ray casts to find the ground. The overlook has its own mesh group.
- `navigate.js` controls the camera limits and portrait framing. Expand the surrounding terrain and shadow coverage before widening the orbit.

### Animation

The viewer redraws on demand. The exported `landscape` promise in `main.js` resolves with the scene and controls. To add motion, update these inputs in a frame loop and call `draw()` once per frame.

| Element | Control |
| --- | --- |
| Water | Set `lake.material.uniforms.time.value` in seconds to move the surface vertices and reflection ripples. |
| Sky | Move `clouds` or any of its 14 child meshes. To move the sun, reposition `SolarDisc` and update the shared `sunlight` direction with `sunlight.copy(sun.position).sub(camera.position).normalize()`. The Blender lamps are independently art-directed. |
| Trees | Each of the 405 pines has a pivot at its root. Adjust the source trees in `forest.batches`, then call `forest.sync()` to update the 12 instanced meshes. |
