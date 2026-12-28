# Alpenglow rendering roadmap

Preserve the clean polygon faces, readable silhouettes and warm Alpine palette.
Use light, atmosphere and motion to bring out depth and material differences.

## Where to start

Try one effect at a time in this order. The checklists below group the work
by theme. Check an item once we've compared it with the current scene and
recorded whether to keep, revise or drop it.

| Order | Experiment | First comparison | What to look for |
| --- | --- | --- | --- |
| 1 | Ambient occlusion | Woodcutter's Bend | Logs feel stacked together while gaps still have color. |
| 2 | Localized mist | Lakeview Bench at sunrise | The far shore recedes while the island and reflected sun stay clear. |
| 3 | Water caustics | Lakeview Landing at midday | Light moves across submerged stones without hiding fish. |
| 4 | Contact-hardening shadows | Lotus Point at sunset | Shadows stay sharp at the feet and soften farther away. |
| 5 | Foliage translucency | Mirror Island with the sun behind the trees | Backlit leaves glow while the crowns retain their facets. |

## Phase 1 — Grounding and lighting

- [x] **Ambient occlusion (AO).** Start by baking subtle shading into vertex
  attributes on static props. Apply it to ambient light. Check the woodpile,
  cottage eaves and bench supports for muddy corners or shading that spreads
  too far across large faces. Compare screen-space AO (SSAO or GTAO) if moving
  objects need more definition.
- [x] **Soft directional shadows.** Compare filtered shadow edges (PCF) with
  distance-dependent softness (PCSS). Watch long tree shadows as the sun moves.
  Consider cascaded shadow maps only if nearby resolution limits the result.
- [x] **Contact shadows.** Check the lemur's feet through a full step and
  small props on the bench. Look for gaps, flicker and excess darkening where
  contact shadows overlap AO.
- [x] **Indirect lighting.** Try cool skylight and warm ground bounce with
  hemispheric lighting. Explore light probes if sheltered areas such as the
  cottage porch need more local variation.

## Phase 2 — Atmospheric depth

- [ ] **Height fog.** Extend the existing distance haze with denser air near
  the valley floor. Inspect the mountain layers from North Pass.
- [ ] **Localized mist.** Try thin, drifting patches over Mirror Lake and
  low pockets in Bell Meadow. Use broad procedural noise to vary density.
  Check the view from water level, from above and in reflections.
- [ ] **Waterfall moisture.** Add a small volume of suspended spray near the
  South Tarn impact pools. Keep the individual falls visible.
- [ ] **Foliage translucency.** Let sunlight through autumn leaves, grass and
  petals. Compare frontlit and backlit views of the same plants.
- [ ] **Atmospheric particles.** Try sparse pollen or seeds in Bell Meadow
  and fireflies near Ember Cove. Check for distracting motion during flight.

## Phase 3 — Living water

- [ ] **Water caustics.** Add broad moving patterns of focused sunlight to
  shallow beds, rocks and jetty supports. Coordinate them with the waves.
  Fade them with depth, shade and falling sunlight. Check that they vanish
  at night and repeat cleanly over the 70-second flight.
- [ ] **Wet shorelines and roughness maps.** Use a procedural mask to darken
  wet granite and tighten highlights near the waterline and in splash zones.
  Compare roughness values on the jetty, kettle and glazed teacup before
  adding texture maps.
- [ ] **Shoreline foam.** Test sparse foam where moving water meets rocks.
  Keep quiet stretches of Mirror Lake calm.
- [ ] **Depth-based absorption.** Review the existing underwater depth fade
  from above and at grazing angles. Preserve visibility of the fish.
- [ ] **Planar reflections.** Build on the browser's lower-resolution reflection
  pass. Compare ripple distortion, reflected mist and night lights. Explore
  adaptive resolution and check for shimmering highlights during flight.

## Phase 4 — Cinematic polish

- [ ] **Volumetric light shafts.** Try sunlight through the trees at Juniper
  Crossing. Profile full volumetric rendering as a High graphics option.
- [ ] **Bloom.** Keep the glow around lanterns, fire and sunlight narrow enough
  to retain bulb shapes and flame colors.
- [ ] **Color grading.** Compare sunrise, midday, dusk and moonlight from the
  same viewpoint. Keep the lemur and trail landmarks easy to recognize.
- [ ] **Procedural wind.** Coordinate grass, flowers and tree movement with
  a shared wind direction and different amounts of bend.
- [ ] **Subsurface scattering (SSS).** Compare a lightweight backlighting
  approximation on the lemur's and cat's ears with the existing Fresnel rim
  lighting. Check that the two effects don't create an overly bright outline.

## Material techniques to use selectively

- **Procedural noise** already varies the waves. Explore broad, seeded
  variation in grass color, moss, mountain minerals and snow boundaries.
  Keep the pattern stable during camera movement.
- **Normal mapping** is low priority. If a close-up needs finer detail,
  try it on one surface such as water ripples, wood grain or metal. Check
  for shimmer and loss of the flat-shaded look before expanding its use.

## How to compare each experiment

1. Capture a baseline and a trial from the same camera with matching light,
   animation time, resolution and graphics settings. Compare both a still and
   a moving view.
2. Check the effect in daylight, at low sun and at night where applicable.
   Compare Blender and the browser for effects shared by both renderers.
3. Measure browser frame time on the same route and device. Watch for the
   [45 FPS automatic quality threshold](../README.md) and record any change
   in detail or reflections that could hide the effect's cost.
4. Follow the [landmark guide](landmark-guide.md) for scene changes and
   [Blender instructions](README.md) for matching views. Record the result
   below, including any fallback needed on lower graphics settings.

| Experiment | Visual result | Performance change | Decision and next step |
| --- | --- | --- | --- |
| Ambient occlusion | Logs separate in the stack. Color remains between them and the porch fascia stays clear. | The compressed valley grew by 313,227 bytes. No extra draw. | Keep the static bake on all presets. Moving feet use the contact pass, so defer screen-space AO. |
| Soft directional shadows | The low sun casts broader tree shadows across the path near Woodcutter's Bend. The edge stays narrow near the feet. | High samples four depth intervals in the existing shadow maps. | Keep approximate PCSS on High. Auto, Performance and reflections retain the original filtering. Local contact detail is sufficient without cascades. |
| Contact shadows | Shade follows the planted foot and fades as the other lifts. The teapot has a soft base even under the string lights. | One 512 × 128 draw at load and one 256 × 256 draw per animated lemur update. | Keep both on all presets. Use the stronger of contact shade and AO on ambient light to avoid dark seams. |
| Indirect lighting | The first hemisphere blend was hard to see from the map stops. A warm patch of sky above the sun now picks out the bridge rails, stacked logs and bench against cooler shade. | Adds a directional term to the hemisphere blend without another draw. | Keep on all presets. Preserve moonlight and defer local probes. |

### Phase 1 comparison

[Before and after](detail/phase-1.jpg) shows the original on the left
and Phase 1 on the right. The first four rows use Auto at the starting
South to north sun angle. They show Juniper Crossing, Woodcutter's Bend,
Lakeview Bench and Lotus Point as seen from the map stops. The last four
use High for the cottage porch, tree shadows, the step into Warrior I
and the tea table. Cycles already
traces occlusion, soft sun and diffuse bounce. Its fixed sunset provided
the reference for the browser's Clockwise starting angle.

In Chrome we compared frames 524–616 at Lotus Point and moved past Juniper
Crossing as the sun rose. The supporting foot stayed grounded through the
step with no visible flicker. We also checked the tea table and woodpile
with the sun at 64° and under a full moon.

The table below reports the median of three 60-frame runs in headless
Chrome at 800 × 450 on the same machine, after 24 warm-up frames per run.
The measured route started at (-13, -21, 11), moved (0.12, 0.20, 0) m per frame
and looked at (5, 6, 4). The Clockwise sun advanced by 1/60 s per frame
from bearing 150° and elevation 10° at warm-up. These timings cover all four changes
together. Both fixed presets stayed above the 45 FPS Auto threshold.

| Preset | Before | Phase 1 | Change | Detail and reflections |
| --- | ---: | ---: | ---: | --- |
| High | 11.31 ms | 13.32 ms | +2.01 ms | 1.3× detail, 960 px reflection |
| Performance | 10.50 ms | 11.71 ms | +1.21 ms | 0.5× detail, reflections off |
