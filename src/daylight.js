import { MathUtils, OrthographicCamera, Vector3 } from 'three'
import daylight from '../landscape/model/valley/daylight.json' with { type: 'json' }

// Toward the visible disc in Blender world coordinates (+Z up).
export const initialSun = new Vector3(...daylight.sunDirection).normalize()
const low = 2, high = 80
const arcSeconds = 8 * 60
const updatesPerSecond = 10

// Elevation follows a half turn, easing into sunrise, noon and dusk.
function risingPhase(elevation) {
  return MathUtils.radToDeg(Math.asin(Math.sqrt((elevation - low) / (high - low))))
}

export class Sun {
  direction = initialSun.clone()
  azimuth = MathUtils.radToDeg(Math.atan2(initialSun.x, initialSun.y))
  elevation = MathUtils.radToDeg(Math.asin(initialSun.z))
  paused = false
  #phase = risingPhase(this.elevation)
  #ticks = 0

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
    this.#phase = this.#phase > 90 && this.#phase < 180 ? 180 - phase : phase
  }

  toggle() {
    this.paused = !this.paused
    this.#ticks = 0
    if (this.#phase === 180) this.#phase = 0
  }

  advance(dt) {
    if (this.paused) return false
    // Step all lighting together. The disc moves about a pixel per tick
    // at 1080p, and most frames reuse the landscape map.
    this.#ticks += dt * updatesPerSecond
    const ticks = Math.floor(this.#ticks + 1e-9)
    if (!ticks) return false
    this.#ticks -= ticks
    const degrees = Math.min(ticks * 180 / (arcSeconds * updatesPerSecond), 180 - this.#phase)
    this.#phase += degrees
    this.paused = this.#phase === 180
    const height = Math.sin(MathUtils.degToRad(this.#phase)) ** 2
    this.#point((this.azimuth + degrees) % 360, MathUtils.lerp(low, high, height))
    return true
  }
}

export function shadowCameras(lemurPosition) {
  // At sunset even a 3 m figure can cast a 67 m shadow. Crop only the
  // moving map's width and height, keeping the valley's full depth range.
  const radius = 239
  const world = new OrthographicCamera(-radius, radius, 174, -36, 1, 1280)
  const local = new OrthographicCamera(-2.6, 2.6, 2.6, -2.6, 1, 1280)
  const origin = new Vector3()
  const center = lemurPosition.clone()
  center.z += 1.5
  function point(camera, target, direction) {
    camera.position.copy(target).addScaledVector(direction, 640)
    camera.up.set(0, 0, 1)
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
