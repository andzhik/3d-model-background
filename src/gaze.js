import { Euler, MathUtils, Quaternion, Vector2, Vector3 } from 'three'

// The sampled Head pose bone supplies a moving neck pivot and axes for each
// stretch. In that frame +X is right, +Y up and +Z forward.
function headPose(frames) {
  const pivot = new Vector3(), nextPivot = new Vector3()
  const base = new Quaternion(), inverse = new Quaternion()
  function sample(frame) {
    const i = Math.floor(frame), mix = frame - i
    const a = frames[i], b = frames[(i + 1) % frames.length]
    pivot.fromArray(a).lerp(nextPivot.fromArray(b), mix)
    base.fromArray(a, 3).slerp(inverse.fromArray(b, 3), mix).normalize()
    inverse.copy(base).invert()
  }
  return { pivot, base, inverse, sample }
}

// Turn each ear about its root in the fur, on the clock rather than with the
// pose. Call this before the gaze, which then carries both ears with the head.
export function createEars(ears, { frames }) {
  const { pivot, base, inverse, sample } = headPose(frames)
  const root = new Vector3(), point = new Vector3()
  const turn = new Quaternion(), next = new Quaternion()
  return function listen(points, time, frame) {
    sample(frame)
    const i = Math.floor(time)
    for (const ear of ears) {
      turn.fromArray(ear.turns[i]).slerp(next.fromArray(ear.turns[(i + 1) % ear.turns.length]), time - i)
      if (turn.w === 1) continue
      turn.premultiply(base).multiply(inverse)
      root.fromArray(ear.root).applyQuaternion(base).add(pivot)
      for (const index of ear.vertices) {
        point.fromArray(points, index * 3).sub(root).applyQuaternion(turn).add(root).toArray(points, index * 3)
      }
    }
  }
}

export function createGaze(gaze) {
  const { near, far, eyeHeight, share } = gaze
  const { pivot, base, inverse, sample } = headPose(gaze.frames)
  const point = new Vector3(), rotation = new Quaternion()
  const angles = new Euler(0, 0, 0, 'YXZ')
  const head = new Vector2(), eyes = new Vector2(), target = new Vector2()
  let last

  return function track(points, viewer, seconds, frame, blink) {
    const dt = seconds - (last ?? seconds)
    last = seconds
    if (!viewer || dt < 0) {
      head.setScalar(0)
      eyes.setScalar(0)
      return
    }
    // Skip the extra vertex work once a departing glance has settled.
    const nearby = viewer.lengthSq() < (far + 4) ** 2
    if (!nearby && head.lengthSq() + eyes.lengthSq() < 1e-10) return

    sample(frame)
    point.copy(viewer).sub(pivot).applyQuaternion(inverse)
    point.y -= eyeHeight
    const { x, y, z } = point
    const distance = point.length()
    const weight = (1 - MathUtils.smoothstep(distance, near, far)) *
      MathUtils.smoothstep(z / Math.max(.001, distance), 0, .5)
    const yaw = Math.atan2(x, Math.max(.001, z))
    const pitch = Math.atan2(y, Math.hypot(x, z))

    // Match the soft elliptical limit in valley/gaze.py. The eyes pick up
    // the target first, then recenter as the slower turn catches up.
    const radius = share * Math.hypot(yaw / gaze.yaw, pitch / gaze.pitch)
    target.set(yaw, pitch).multiplyScalar(weight * share / (1 + radius ** 4) ** .25)
    const maxStep = gaze.turnSpeed * dt
    head.lerp(target, Math.min(1 - Math.exp(-dt / gaze.headTime), maxStep / Math.max(1e-6, head.distanceTo(target))))
    target.set((yaw - head.x) / gaze.eyeYaw, (pitch - head.y) / gaze.eyePitch)
      .clampScalar(-1, 1).multiplyScalar(weight)
    eyes.lerp(target, 1 - Math.exp(-dt / gaze.eyeTime))

    if (head.lengthSq() + eyes.lengthSq() < 1e-10) return
    for (const [index, dx, dy] of gaze.eyes) {
      point.set(dx * eyes.x, dy * eyes.y, 0).multiplyScalar(1 - blink).applyQuaternion(base)
      const j = index * 3
      points[j] += point.x
      points[j + 1] += point.y
      points[j + 2] += point.z
    }
    angles.set(-head.y, head.x, 0)
    rotation.setFromEuler(angles).premultiply(base).multiply(inverse)
    for (const index of gaze.head) {
      point.fromArray(points, index * 3).sub(pivot).applyQuaternion(rotation).add(pivot).toArray(points, index * 3)
    }
  }
}
