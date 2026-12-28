# Alpenglow code review

Reviewed the current codebase at `e06d018` on 2026-12-27. The working tree started clean. The review covered the web app, scene generation and export, automated verification, and deployment workflow. It focused on runtime behavior and the interfaces between Blender and Three.js. No application or asset changes are included.

**Address the verification command first.** On this Windows setup, the documented invocation rebuilt the scene even with `--no-build`. Four other findings concern animation, graphics compatibility, and touch controls.

## Correctness and compatibility

### 1. High — PowerShell can drop the flag that protects the saved scene

[Verification instructions](landscape/landmark-guide.md#check) · [Build decision](landscape/verify.mjs#L88) · [Scene writer](landscape/model/flyover.py)

In Windows PowerShell 5.1 with the `npm.ps1` launcher, `npm run verify -- river --quick --no-build` printed `node landscape/verify.mjs river`. Neither flag reached the verifier. The full build ran, rewriting the scene and map. The scene writer sets `save_version = 0`, so this can erase saved manual work without a Blender backup.

Document the tested direct command below for checking a saved scene. For added protection, consider requiring an explicit rebuild option before overwriting the scene. Test the documented invocation on Windows against a disposable scene and assert that its file hash stays unchanged.

```powershell
node landscape/verify.mjs river --quick --no-build
```

### 2. Medium — An animation can stay hidden when it moves back into view

[Bounds update](src/valley.js#L103) · [Visibility check](src/valley.js#L518) · [Animation gate](src/renderer.js#L205)

The visibility check uses the last animated frame’s bounding sphere. Once that sphere leaves the camera view, the renderer skips the animation that would move it back. A stationary camera can miss the rest of the loop.

A Node probe using the shipped asset, a 16∶9 camera with a 46° vertical field of view, position `(31, 12, 5)`, heading `0.06` and pitch `-0.30` radians reproduced this at Bell Meadow. At time zero the herd was culled. Forcing `herd.animate(17 / 12)` and updating the same camera put 200 triangle vertices inside the view and made the mesh visible.

Use a bounding volume covering every sample for the check before animation. Keep the current frame’s bounds for drawing. Add a fixed-camera regression test that advances time through the normal visibility gate.

### 3. Medium — The night lighting texture exceeds a 2,048-pixel device limit

[Texture layout](src/lamps.js#L21) · [Shader lookup](src/shaders.js#L191) · [Renderer capabilities](src/renderer.js#L26)

The shipped asset produces a 49 × 43 grid. One texture row per cell makes the lamp texture **36 × 2,107**. A device reporting `MAX_TEXTURE_SIZE = 2048` cannot upload it, putting local lights at risk. The renderer already consults this limit for shadow maps. The measured texture dimensions are confirmed. The device behavior remains untested.

Pack several cells per row and pass the layout to the shader. Test with a simulated 2,048 limit and compare the decoded lights for every cell, including the last one, with the original grid.

### 4. Medium — Touch controls are unavailable on some hybrid devices

[Input selection](src/controls.js#L141) · [Touch handlers](src/controls.js#L310) · [Pointer rules](src/style.css#L31)

On a touchscreen laptop reporting a fine primary pointer, the app starts in mouse-look mode. CSS disables tapping the minimap while that mode is active. A touch drag can rotate the camera, but the joystick and altitude buttons stay hidden because their setup only runs for a coarse primary pointer.

Initialize touch controls on the first touch input and release mouse look when switching to touch. Test tapping the map, flying by touch, and returning to mouse input on the same device. This finding comes from tracing the handlers and CSS.

## Standards

### 5. Medium — River foam moves upstream during a visible reset

[Loop rule](landscape/landmark-guide.md#L62) · [Crest generation](landscape/model/valley/river.py#L522) · [Browser interpolation](src/valley.js#L115)

The landmark guide requires parts to shrink to nothing before jumping back. The crest phase wraps with `%1` while `size = .16+.84*…` retains at least 16% of its scale. The browser interpolates across the jump.

In the shipped river mesh, the six vertices starting at index 3493 move **5.79 m upstream** and rise **2.83 m** between samples 6 and 7, just 1/12 second apart. The fleck still spans 16 cm halfway through. Hide both samples bracketing the reset or explicitly skip interpolation for that discontinuity. Check intermediate frames after export, including the loop boundary.

### 6. Low — Water and foam duplicate the waterfall profile

[Water profile](landscape/model/valley/river.py#L457) · [Spill offset](landscape/model/valley/river.py#L474) · [Foam profile](landscape/model/valley/river.py#L532)

Both paths calculate the same lip and foot smoothing and apply the same brink and notch offsets. Editing one path alone could separate the foam from the water. Consider extracting the shared profile calculations while keeping the ripple and particle motion separate. This is a maintenance suggestion.

## Spec

No separate specification was supplied. The review used repository documentation to interpret behavior and skipped a formal requirements comparison.

## Verification

| Check | Result and coverage |
| --- | --- |
| Full verification for `river` | Passed the Blender rebuild, river and trail checks, 25 clearance points, remaining site and scene checks, atlas render, web export, Node tests, and Vite production build. |
| Direct quick verification | Passed the saved-scene river and trail checks and all 25 clearance points. |
| Targeted Node probes | Measured the herd visibility change, lamp texture dimensions, and interpolated foam movement using `public/valley.bin.gz`. |
| Browser and hardware | No interactive browser, GPU compatibility, or hybrid-device tests were run. |

The scene and atlas were restored to their original tracked versions after verification. The exported web asset had no Git diff.

**Summary** — Four correctness and compatibility findings, led by the risk of overwriting saved work. Two standards findings, led by the visible foam reset. Formal spec review skipped.
