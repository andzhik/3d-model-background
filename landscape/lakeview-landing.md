# Lakeview Landing

**Approved concept · Implementation pending**

The lemur walks from the cottage at Juniper Crossing to Lakeview Bench, takes
a short path down to the water and rows to Mirror Island. The empty landing
and the red rowboat tied to the island jetty tell us the lemur has already
made the trip to Lotus Point.

![Wide concept showing the widened bend, empty pier left of the bench, cottage and bridge on the right, and the rowboat at Mirror Island](lakeview-landing-concept.png)

The wide preview was generated with the built-in image tool using the
[crossing aerial](detail/crossing-after.jpg), [cottage view](flyover.png) and
[island aerial](detail/island-after.jpg). Use it for the shape of the bend
and the relationship between the pier, bench and island. Use the
[existing map](flyover-map.png) and Blender scene for scale and placement.
The preview simplifies the bench, vegetation and shoreline.

## Shape the landing

1. **Widen the bend opposite the bench.** Pull back the western, forested
   bank to form a small turning pool. Blend it into Mirror Lake to the north
   and taper back to the existing channel before Juniper Crossing. Keep the
   cottage bank, grassy point and bridge approaches in place.
2. **Fork the existing footpath just before the bench.** Let the main path
   continue to the terrace. Curve the shorter branch downhill to the left
   when facing the lake. Keep the bench, cat, lights, planting and open view
   across the lake.
3. **Build one empty timber pier.** Place it just south of the bench on the
   west-facing edge of the point. Extend it west into the pool. Use warm
   planks and short mooring posts that echo the island jetty. Keep the deck
   low and the approach clear of rocks. Leave room for the boat to pull
   alongside and turn toward the lake.
4. **Keep the island arrival intact.** Leave the existing east jetty, rowboat,
   oars, ropes and route to Lotus Point in place. Juniper Crossing remains
   the only bridge. No second boat or travel animation is planned.

## Starting dimensions

| Feature | Target |
| --- | --- |
| Water width at the landing | About 20–22 m, up from roughly 14 m |
| Pier | About 5 m over water and 1.6 m wide |
| Open water beyond the pier tip | About 15–17 m to the opposite bank |
| Existing rowboat | About 4.3 m long and 1.4 m wide |

These are design estimates. Check the finished waterline and depth alongside
the pier in Blender. Keep a clear route past the shallows, submerged rocks
and driftwood. Preserve irregular rocky edges and the transition from pale
shallows to deeper blue water.

## Implementation notes for the next session

Read [project guidance](../AGENTS.md), the [landmark guide](landmark-guide.md)
and the [Blender workflow](README.md) first. Build from the Python sources
and preserve the existing camera route, lighting, lemur rig and poster.

- [terrain.py](model/valley/terrain.py) defines the channel, footpath and
  bench center at `(-2.8, 39, 1.62)` metres. The channel uses a center and
  half-width. Adjust both together to hold the eastern bank in place.
- [lakeview.py](model/valley/lakeview.py) contains the terrace and garden.
  [homestead.py](model/valley/homestead.py) has the island jetty and boat
  for style and scale. Isolate any new random draws as the guide describes.
- [shallows.py](model/valley/shallows.py) places submerged details. Check
  their positions along the reshaped bank and the boat approach.

## Review after implementation

Run `npm run verify -- lakeview --quick` from the repository root during
iteration for the site, trails and clearance. Finish with
`npm run verify -- lakeview` for the full scene checks, export, map,
web tests and build. Both commands rebuild the scene by default.

Compare a wide aerial with the concept and inspect the updated map. Check
the path fork and bench sightline from ground level, the clear water beside
the pier from boat height, and the flyover from the river bend to the
island jetty at frame 901. The viewer should be able to follow the journey
without a sign or an animated crossing.
