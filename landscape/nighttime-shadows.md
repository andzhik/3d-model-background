# Nighttime shadows at Juniper Crossing

**Status** — Feasibility notes for the browser's Night mode. Local lights
currently cast no shadows. Recount the lights after the next round of additions.

## Recommendation

Start with the six bridge lanterns. Precompute which directions are blocked
by nearby static scenery at each lantern, then use that information to shade
the deck, rails and water. The camera and moon can move without invalidating
these shadows. A moving object can receive a baked shadow, but casting its
own moving shadow would need a separate pass.

| Approach | Estimated difficulty | Main cost |
| --- | --- | --- |
| Bake shadows during export | Medium | Extra asset size, GPU memory and shadow lookups |
| Generate and cache shadows on first use | Medium | A delay on the first night view, plus memory and lookups |
| Update every light's shadows every frame | High | Repeated rendering of nearby geometry for each light |

These are engineering estimates. Frame time and memory use still need
measurement. A conventional point-light shadow map has six faces, so the
current 70 sources would need 420 views for a full refresh.

## Current lights

The counts below come from the exported [valley asset](../public/valley.bin.gz).
They include windows and the glazed door. The campfire uses a separate shader
calculation and is outside this count.

| Location | Sources |
| --- | ---: |
| Chalet windows, door and porch | 15 |
| Bridge | 6 |
| Paddock and west fence | 13 |
| Well | 1 |
| **Juniper Crossing subtotal** | **35** |
| Bell Meadow and Lakeview footpath | 14 |
| Lakeview Bench lantern and string lights | 10 |
| West lane, cart track and handcart | 5 |
| Woodcutter's Bend lantern | 1 |
| Mine entrance | 1 |
| Mirror Island jetty | 2 |
| Lakeview Landing | 2 |
| **Valley total** | **70** |

[`LitMesh`](model/valley/homestead.py) records each source's position,
power, color and focus. [`lampGrid`](../src/lamps.js) transforms the sources into world space
and groups them into 5 m cells. [`lamplight`](../src/shaders.js) uses distance
and surface orientation within a 5 m radius. It currently has no way to tell
whether a wall or railing lies between the source and the surface.
The [renderer](../src/renderer.js) handles sun and moon shadows separately.

## Bridge test

The light sources sit inside the lantern glass. A ray from a source toward
the deck can hit the glass, base or metal trim before it reaches a plank.

The check sampled 819 deck points, one row of 21 points across each of 39
planks. For each light within 5 m, it weighted the ray by the shader's
distance and facing terms and tested it against the exported bridge mesh.

| Geometry blocking the rays | Direct lamplight reaching the sampled deck, relative to today |
| --- | ---: |
| None | 100% |
| Entire bridge, including glass | 0% |
| Bridge with emissive glass excluded | 13% |
| Same, also ignoring hits within 25 cm of each source | 69% |

The **87% loss** with glass excluded measures direct lamp contribution,
not final image brightness. The 25 cm cutoff was a diagnostic. It can also
skip nearby woodwork. Try excluding the emitting lantern's own housing first,
while keeping the post, rails and braces as shadow casters.

## When adding more lights

1. Recount exported sources, including mesh instances. Check how many lights
   overlap in the busiest cells, especially around the chalet.
2. Give each source a stable shadow index shared by every grid cell that
   references it. Rebuild the baked data when lights or nearby geometry move.
3. Compare the bridge before and after at deck level and from the starting
   view. Look for readable rail shadows, warm pools of light, light leaking
   through planks, and consistency on water and in reflections.
4. Measure asset size, first-night load time, GPU memory and frame time on
   desktop and mobile before extending coverage to the chalet, well, fences
   and paths. Check that daylight and moon phase changes still work as before.
