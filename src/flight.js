import { MathUtils, Vector3 } from 'three'

export const bounds = { east: 190, north: 205, ceiling: 85 }

// The edge of the valley at a bearing in radians north of east, on a map scaled
// so that the ellipse is a unit circle. It swells to take in the mine.
const mine = Math.atan2(-104 / bounds.north, -195 / bounds.east)
export function edge(bearing) {
  const turn = Math.abs(Math.atan2(Math.sin(bearing - mine), Math.cos(bearing - mine)))
  return 1 + .16 * (1 - MathUtils.smoothstep(turn, 0, .55))
}

// Distance from the bridge as a fraction of the way to the edge.
export function outward(x, y) {
  const u = x / bounds.east
  const v = y / bounds.north
  return Math.hypot(u, v) / edge(Math.atan2(v, u))
}

// A short approach keeps both the landing and the feature inside its named area.
const stops = [
  { name: 'Bell Meadow', eye: [32.45, 6.7, 5.09], aim: [34.72, 11.5, 3.75], label: [82, 51] },
  { name: "Woodcutter's Bend", eye: [-46.5, -13, 11.65], aim: [-49, -7, 9.54], label: [18, 65] },
  { name: 'Lakeview Bench', eye: [-3.13, 34.75, 3.55], aim: [-2.8, 39, 2.53], label: [18, 43] },
  { name: 'Ember Cove', eye: [6.45, -122.4, 4.08], aim: [2, -124, 2.18], label: [82, 86] },
  { name: 'Honey Hill', eye: [68, 15.45, 9.43], aim: [70, 22, 7.43], label: [82, 34] },
]

export const landmarks = [
  { name: 'Juniper Crossing', eye: [-13, -21, 11], aim: [5, 6, 7.6], pin: [0, 0], label: [82, 68] },
  { name: 'Mirror Island', eye: [36, 74, 17], aim: [14, 103, 8], pin: [16, 97], label: [82, 17] },
  { name: 'Lotus Point', eye: [10, 102.7, 1.92], aim: [10, 110.5, 1.75], label: [18, 26] },
  { name: 'North Pass', eye: [16, 140, 17], aim: [22, 228, 20], pin: [16, 140], label: [18, 9] },
  { name: 'South Tarn', eye: [-32, -182, 18], aim: [-31, -143, 9], pin: [-32, -165], label: [18, 88] },
  ...stops,
]

export function locationName({ x, y }) {
  for (const { name, aim } of stops) {
    if (Math.hypot(x - aim[0], y - aim[1]) < 9) return name
  }
  if (Math.hypot(x - 10, y - 110.5) < 14) return 'Lotus Point'
  if (y >= 140 && Math.abs(x) < 64) return 'North Pass'
  if (Math.hypot(x - 16, y - 97) < 33) return 'Mirror Island'
  if (y > 55 && Math.abs(x) < 72) return 'Mirror Lake'
  if (y < -112 && Math.abs(x + 30) < 70) return 'South Tarn'
  if (Math.abs(x) > 64) return x < 0 ? 'West Ridge' : 'East Ridge'
  if (Math.hypot(x - 17.5, y - 10.55) < 12) return 'The Chalet'
  if (Math.abs(y) > 40) return 'River Bends'
  return 'Juniper Crossing'
}

// Bilinear interpolation prevents half-metre steps when following the ground.
export function minimumAltitude({ size, step, heights }, x, y) {
  const u = x / step + (size - 1) / 2
  const v = y / step + (size - 1) / 2
  const i = Math.floor(v) * size + Math.floor(u)
  const t = u - Math.floor(u)
  const floor = MathUtils.lerp(
    MathUtils.lerp(heights[i], heights[i + 1], t),
    MathUtils.lerp(heights[i + size], heights[i + size + 1], t),
    v - Math.floor(v),
  ) / 100
  // Give the pilot more room to see approaching slopes in the high ridges.
  return floor + Math.max(0, floor - 20) * .2
}

export class Flight {
  position = new Vector3()
  velocity = new Vector3()
  target = new Vector3()
  previous = new Vector3()
  stepStart = new Vector3()
  keys = new Set()
  stick = { x: 0, y: 0 }
  sensitivity = 1
  invert = false

  constructor(grid) {
    this.grid = grid
    this.visit(landmarks[0])
  }

  restore({ x, y, z, heading, pitch }) {
    if (![x, y, z, heading, pitch].every(Number.isFinite)) return
    this.stop()
    this.position.set(x, y, z)
    this.setDirection(heading, pitch)
    this.constrain()
  }

  visit({ eye, aim }) {
    this.stop()
    this.position.fromArray(eye)
    const { x, y, z } = this.target.fromArray(aim).sub(this.position)
    this.setDirection(Math.atan2(x, y), Math.atan2(z, Math.hypot(x, y)))
    this.constrain()
  }

  stop() {
    this.keys.clear()
    this.stick.x = this.stick.y = 0
    this.velocity.setScalar(0)
    this.speed = 0
    this.limit = ''
  }

  look(dx, dy) {
    const rate = this.sensitivity * .0023
    this.setDirection(this.heading + dx * rate, this.pitch + dy * rate * (this.invert ? 1 : -1))
  }

  setDirection(heading, pitch) {
    this.heading = heading % (2 * Math.PI)
    this.pitch = MathUtils.clamp(pitch, -1.53, 1.53)
  }

  constrain() {
    this.limit = ''
    const pos = this.position
    const radius = outward(pos.x, pos.y)
    if (radius > 1) {
      pos.x /= radius
      pos.y /= radius
      this.limit = 'Valley boundary'
    }
    if (pos.z > bounds.ceiling) this.limit = 'Altitude limit'
    pos.z = MathUtils.clamp(pos.z, minimumAltitude(this.grid, pos.x, pos.y), bounds.ceiling)
  }

  move(dt) {
    const start = this.stepStart.copy(this.position)
    const pos = this.position.addScaledVector(this.velocity, dt)
    this.constrain()
    // When the ground pushes us up, spend part of this step on the climb.
    // Shorten the horizontal travel until the 3D distance fits the step.
    const budget = this.velocity.lengthSq() * dt * dt
    if (start.distanceToSquared(pos) <= budget + 1e-9) return
    const dx = pos.x - start.x
    const dy = pos.y - start.y
    let low = 0
    let high = 1
    for (let i = 0; i < 8; i++) {
      const t = (low + high) / 2
      const x = start.x + dx * t
      const y = start.y + dy * t
      const z = Math.max(start.z, minimumAltitude(this.grid, x, y))
      if ((dx * dx + dy * dy) * t * t + (z - start.z) ** 2 > budget) high = t
      else low = t
    }
    pos.set(start.x + dx * low, start.y + dy * low, start.z)
    pos.z = Math.max(pos.z, minimumAltitude(this.grid, pos.x, pos.y))
  }

  advance(dt) {
    const pressed = key => Number(this.keys.has(key))
    const forward = pressed('KeyW') - pressed('KeyS') + this.stick.y
    const right = pressed('KeyD') - pressed('KeyA') + this.stick.x
    const up = pressed('Space') + pressed('KeyE') - pressed('KeyQ') - pressed('KeyC')
    const speed = pressed('ShiftLeft') || pressed('ShiftRight') ? 32 : 11
    const sin = Math.sin(this.heading)
    const cos = Math.cos(this.heading)
    const horizontal = forward * Math.cos(this.pitch)
    this.target.set(horizontal * sin + right * cos, horizontal * cos - right * sin,
      forward * Math.sin(this.pitch) + up).clampLength(0, 1).multiplyScalar(speed)
    this.previous.copy(this.position)
    // Substep over the clearance grid even when a frame takes longer than usual.
    const steps = Math.ceil(dt / .012)
    for (let i = 0; i < steps; i++) {
      this.velocity.lerp(this.target, 1 - Math.exp(-13 * dt / steps))
      if (this.velocity.lengthSq() < .0001) this.velocity.setScalar(0)
      this.move(dt / steps)
    }
    this.speed = dt ? this.position.distanceTo(this.previous) / dt : 0
  }
}
