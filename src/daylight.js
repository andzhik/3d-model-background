import { MathUtils, OrthographicCamera, Vector3 } from 'three'
import daylight from '../landscape/model/valley/daylight.json' with { type: 'json' }

// Toward the visible disc in Blender world coordinates (+Z up).
export const initialSun = new Vector3(...daylight.sunDirection).normalize()
const low = 2, high = 80
const arcSeconds = 8 * 60
const updatesPerSecond = 10
const arcTicks = arcSeconds * updatesPerSecond
const degreesPerTick = 180 / arcTicks

// Elevation follows a half turn, easing into sunrise, noon and dusk.
function risingPhase(elevation) {
  return MathUtils.radToDeg(Math.asin(Math.sqrt((elevation - low) / (high - low))))
}

export class Sun {
  direction = new Vector3()
  #arcTick = 0
  #remainder

  constructor() {
    this.setPath('south-north')
  }

  setPath(path) {
    this.path = path
    this.paused = false
    this.#remainder = 0
    if (path === 'south-north') {
      this.#moveTo(0)
    } else {
      this.direction.copy(initialSun)
      this.azimuth = MathUtils.radToDeg(Math.atan2(initialSun.x, initialSun.y))
      this.elevation = MathUtils.radToDeg(Math.asin(initialSun.z))
      this.#arcTick = risingPhase(this.elevation) / degreesPerTick
    }
  }

  // Count ticks so small frame steps land exactly at noon and dusk.
  get phase() {
    return this.#arcTick * degreesPerTick
  }

  #moveTo(tick) {
    const turn = (tick - this.#arcTick) * degreesPerTick
    this.#arcTick = tick
    const phase = this.phase
    if (this.path === 'clockwise') {
      const height = Math.sin(MathUtils.degToRad(phase)) ** 2
      this.#point(MathUtils.euclideanModulo(this.azimuth + turn, 360), MathUtils.lerp(low, high, height))
      return
    }

    // Stay in the north/up plane through the change in compass bearing.
    this.azimuth = phase < 90 ? 180 : 0
    this.elevation = Math.min(phase, 180 - phase)
    const north = Math.sin(MathUtils.degToRad(phase - 90))
    this.direction.set(0, north, Math.sin(MathUtils.degToRad(this.elevation)))
  }

  #point(azimuth, elevation) {
    this.azimuth = azimuth
    this.elevation = elevation
    // Clockwise from north, matching the flight compass.
    const a = MathUtils.degToRad(azimuth), e = MathUtils.degToRad(elevation)
    this.direction.set(Math.sin(a) * Math.cos(e), Math.cos(a) * Math.cos(e), Math.sin(e))
  }

  place(azimuth, elevation) {
    this.paused = true
    this.#point(azimuth, MathUtils.clamp(elevation, low, high))
    const phase = risingPhase(this.elevation)
    this.#arcTick = (this.phase > 90 && this.phase < 180 ? 180 - phase : phase) / degreesPerTick
  }

  seek(phase) {
    this.paused = true
    this.#moveTo(MathUtils.clamp(phase, 0, 180) / degreesPerTick)
  }

  toggle() {
    this.paused = !this.paused
    this.#remainder = 0
    if (this.#arcTick === arcTicks) {
      // Only the clockwise path starts the next rise at the sunset bearing.
      if (this.path === 'clockwise') this.#arcTick = 0
      else this.#moveTo(0)
    }
  }

  advance(dt) {
    if (this.paused) return false
    // Step all lighting together. The disc moves about a pixel per tick
    // at 1080p, and most frames reuse the landscape map.
    this.#remainder += dt * updatesPerSecond
    const ticks = Math.floor(this.#remainder + 1e-9)
    if (!ticks) return false
    this.#remainder -= ticks
    this.#moveTo(Math.min(this.#arcTick + ticks, arcTicks))
    this.paused = this.#arcTick === arcTicks
    return true
  }
}

// Each shadow map extends this far on either side of its target.
export const shadowRange = 640

export function shadowCameras(lemurPosition) {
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
    world.bottom = Math.min(-36, -floor - 6)
    world.top = Math.max(174, floor + 110 * Math.hypot(direction.x, direction.y))
    world.updateProjectionMatrix()
    point(world, origin, direction)
    point(local, center, direction)
  }
  aim(initialSun)
  return { world, local, aim }
}
