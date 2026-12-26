import { MathUtils, OrthographicCamera, Vector3 } from 'three'
import daylight from '../landscape/model/valley/daylight.json' with { type: 'json' }

// Toward the visible disc in Blender world coordinates (+Z up).
export const initialSun = new Vector3(...daylight.sunDirection).normalize()
const low = 2, high = 80
const arcSeconds = 8 * 60
const shadowSamplesPerSecond = 10
const degreesPerSample = 180 / (arcSeconds * shadowSamplesPerSecond)

// Elevation follows a half turn, easing into sunrise, noon and dusk.
function risingPhase(elevation) {
  return MathUtils.radToDeg(Math.asin(Math.sqrt((elevation - low) / (high - low))))
}

export class Sun {
  direction = new Vector3()
  shadows = { from: new Vector3(), to: new Vector3(), mix: 0 }
  #startPhase
  #startBearing
  #elapsedSamples

  constructor() {
    this.setPath('south-north')
  }

  setPath(path) {
    this.path = path
    this.paused = false
    if (path === 'south-north') {
      this.#start(0)
    } else {
      const bearing = MathUtils.radToDeg(Math.atan2(initialSun.x, initialSun.y))
      const elevation = MathUtils.radToDeg(Math.asin(initialSun.z))
      this.#start(risingPhase(elevation), bearing, initialSun)
    }
  }

  // Manual placement starts a new pair of samples at the exact chosen angle.
  #start(phase, bearing = 0, direction) {
    this.#elapsedSamples = 0
    this.#startPhase = this.phase = phase
    this.#startBearing = bearing
    if (direction) this.direction.copy(direction)
    else this.#point(phase, this.direction)
    this.shadows.from.copy(this.direction)
    this.shadows.to.copy(this.direction)
    this.shadows.mix = 0
  }

  #bearing(phase) {
    if (this.path === 'south-north') return phase < 90 ? 180 : 0
    if (phase === this.#startPhase) return this.#startBearing // Keep the slider at 360°.
    return MathUtils.euclideanModulo(this.#startBearing + (phase - this.#startPhase), 360)
  }

  #height(phase) {
    if (this.path === 'south-north') return Math.min(phase, 180 - phase)
    return MathUtils.lerp(low, high, Math.sin(MathUtils.degToRad(phase)) ** 2)
  }

  get azimuth() { return this.#bearing(this.phase) }
  get elevation() { return this.#height(this.phase) }

  #point(phase, direction) {
    const e = MathUtils.degToRad(this.#height(phase))
    if (this.path === 'south-north') {
      // Stay in the north/up plane through the change in compass bearing.
      return direction.set(0, Math.sin(MathUtils.degToRad(phase - 90)), Math.sin(e))
    }
    // Clockwise from north, matching the flight compass.
    const a = MathUtils.degToRad(this.#bearing(phase))
    return direction.set(Math.sin(a) * Math.cos(e), Math.cos(a) * Math.cos(e), Math.sin(e))
  }

  place(azimuth, elevation) {
    this.paused = true
    const phase = risingPhase(MathUtils.clamp(elevation, low, high))
    this.#start(this.phase > 90 && this.phase < 180 ? 180 - phase : phase, azimuth)
  }

  seek(phase) {
    this.paused = true
    const target = MathUtils.clamp(phase, 0, 180)
    this.#start(target, this.#bearing(target))
  }

  toggle() {
    this.paused = !this.paused
    if (this.phase === 180) {
      // Only the clockwise path starts the next rise at the sunset bearing.
      this.#start(0, this.azimuth)
    }
  }

  advance(dt) {
    if (this.paused || dt <= 0) return false
    // The disc and direct light move every frame. Only the two landscape
    // projections use a fixed cadence, with no lag behind the visible sun.
    this.#elapsedSamples += dt * shadowSamplesPerSecond
    // Round away accumulation error so noon and dusk land exactly on time.
    const nearest = Math.round(this.#elapsedSamples)
    if (Math.abs(this.#elapsedSamples - nearest) < 1e-9) this.#elapsedSamples = nearest
    this.phase = this.#startPhase + this.#elapsedSamples * degreesPerSample
    if (this.phase >= 180) {
      this.#start(180, this.#bearing(180))
      this.paused = true
      return true
    }
    this.#point(this.phase, this.direction)
    const sample = Math.floor(this.#elapsedSamples)
    const from = this.#startPhase + sample * degreesPerSample
    const to = Math.min(180, this.#startPhase + (sample + 1) * degreesPerSample)
    if (sample > 0) this.#point(from, this.shadows.from)
    this.#point(to, this.shadows.to)
    this.shadows.mix = (this.phase - from) / (to - from)
    return true
  }
}

// Only the selected path advances. Keep the other disc and its shadow
// samples exactly where the visitor left them.
export class Lighting {
  sun = new Sun()
  moon = new Sun()
  night = false
  moonPhase = 180  // Degrees through the lunar cycle, independent of the path.

  get moonlight() {
    return (1 - Math.cos(MathUtils.degToRad(this.moonPhase))) / 2
  }

  get phaseName() {
    const phase = this.moonPhase
    if (phase === 0 || phase === 360) return 'New moon'
    if (phase === 90) return 'First quarter'
    if (phase === 180) return 'Full moon'
    if (phase === 270) return 'Last quarter'
    const shape = phase < 90 || phase > 270 ? 'crescent' : 'gibbous'
    return (phase < 180 ? 'Waxing ' : 'Waning ') + shape
  }

  constructor(narrowView = false) {
    this.moon.setPath('clockwise')
    // Frame the moon above the pass from Juniper Crossing. Tall phones
    // crop out the lake, so start a little higher and farther east.
    if (narrowView) this.moon.place(17, 11)
    else this.moon.place(7.5, 7.5)
  }

  get active() { return this.night ? this.moon : this.sun }
}

// Each shadow map extends this far on either side of its target.
export const shadowRange = 640

export function shadowCameras(lemurPosition, mapHeight = 2048) {
  // At sunset even a 3 m figure can cast a 67 m shadow. Crop only the
  // moving map's width and height, keeping the valley's full depth range.
  const radius = 239
  const world = new OrthographicCamera(-radius, radius, 174, -36, 1, 2 * shadowRange)
  const local = new OrthographicCamera(-2.6, 2.6, 2.6, -2.6, 1, 2 * shadowRange)
  const origin = new Vector3()
  const center = lemurPosition.clone()
  center.z += 1.5
  function point(camera, target, direction) {
    camera.position.copy(target).addScaledVector(direction, shadowRange)
    // At the zenith world up is parallel to the light. Use north instead.
    if (direction.z === 1) camera.up.set(0, 1, 0)
    else camera.up.set(0, 0, 1)
    camera.lookAt(target)
    camera.updateMatrixWorld()
  }
  function aim(direction) {
    // As the sun climbs, more of the valley floor projects onto the
    // vertical axis. Preserve the tighter sunset crop at grazing angles.
    const floor = radius * direction.z
    const bottom = Math.min(-36, -floor - 6)
    const top = Math.max(174, floor + 110 * Math.hypot(direction.x, direction.y))
    // Lock the bridge (world origin) to a texel boundary as the crop grows.
    // Reserve one row so rounding down never clips the top of the valley.
    const texel = (top - bottom) / (mapHeight - 1)
    world.bottom = Math.floor(bottom / texel) * texel
    world.top = world.bottom + mapHeight * texel
    world.updateProjectionMatrix()
    point(world, origin, direction)
    point(local, center, direction)
  }
  aim(initialSun)
  return { world, local, aim }
}
