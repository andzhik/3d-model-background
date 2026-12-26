import { MathUtils, Matrix4, Sphere, Vector3 } from 'three'

// Draw small things out to this many times their length, about five pixels on
// a 1080p display. Fish shrink over the last part so that none blink out.
export const range = 250

// The same calculation as locate in landscape/model/valley/fish.py. The browser
// clock never restarts, so a traveler goes on to finish its tour of the valley.
export function locate({ route: { points, period }, phase, ahead, string, side, depth, sway, period: swing, shift }, seconds, position) {
  const n = points.length
  // The room around the middle of a school sets its shape. It strings out where
  // the way is narrow and gathers again in open water.
  let s = (seconds / period + phase) % 1 * n
  let i = Math.floor(s) % n
  let mix = s - Math.floor(s)
  const room = MathUtils.lerp(points[i][3], points[(i + 1) % n][3], mix)
  // One more lap keeps this positive for the fish behind the middle.
  s = (seconds / period + phase + ahead + string * (1 - room) ** 2 + 1) % 1 * n
  i = Math.floor(s) % n
  mix = s - Math.floor(s)
  const a = points[i], b = points[(i + 1) % n]
  const before = points[(i + n - 1) % n], after = points[(i + 2) % n]
  // Blend the directions at both points for a steady turn.
  const u = Math.hypot(b[0] - before[0], b[1] - before[1]), v = Math.hypot(after[0] - a[0], after[1] - a[1])
  const x = MathUtils.lerp((b[0] - before[0]) / u, (after[0] - a[0]) / v, mix)
  const y = MathUtils.lerp((b[1] - before[1]) / u, (after[1] - a[1]) / v, mix)
  const heading = Math.atan2(y, x)
  const offset = side * room + sway * Math.sin(2 * Math.PI * (seconds / swing + shift))
  position.set(
    MathUtils.lerp(a[0], b[0], mix) - Math.sin(heading) * offset,
    MathUtils.lerp(a[1], b[1], mix) + Math.cos(heading) * offset,
    MathUtils.lerp(a[2], b[2], mix) + depth,
  )
  return heading
}

// Move the fish in view inside the shared scenery draw. The rest cost only a lookup.
export function createFish(shoals, props, ids, frustum) {
  const matrix = new Matrix4()
  const sphere = new Sphere()
  const position = sphere.center
  const scale = new Vector3()
  for (const { geometry } of shoals) for (const id of ids.get(geometry).copies) props.setVisibleAt(id, false)
  function animate(seconds, eye) {
    for (const { geometry, swim, animate } of shoals) {
      const { id, copies } = ids.get(geometry)
      let near = false
      swim.forEach((fish, i) => {
        const heading = locate(fish, seconds, position)
        sphere.radius = fish.length
        const size = !frustum.intersectsSphere(sphere) ? 0 : fish.length * (1 - MathUtils.smoothstep(eye.distanceTo(position), .8 * range * fish.length, range * fish.length))
        props.setVisibleAt(copies[i], size > 0)
        if (!size) return
        near = true
        props.setMatrixAt(copies[i], matrix.makeRotationZ(heading).scale(scale.setScalar(size)).setPosition(position))
      })
      if (!near) continue
      // Bend the shared body for the tail beat.
      animate(seconds)
      props.setGeometryAt(id, geometry)
    }
  }
  return { animate }
}
