import assert from 'node:assert/strict'
import test from 'node:test'
import { Vector3 } from 'three'
import daylight from '../landscape/model/valley/daylight.json' with { type: 'json' }
import { Lighting, Sun, shadowCameras } from '../src/daylight.js'

test('phase controls night brightness independently of the path and survives daylight', () => {
  const lighting = new Lighting()
  lighting.night = true
  assert.equal(lighting.moonlight, 1)
  const direction = lighting.active.direction.clone()
  for (const [phase, name, fraction] of [
    [0, 'New moon', 0], [45, 'Waxing crescent', .146447], [90, 'First quarter', .5],
    [135, 'Waxing gibbous', .853553], [180, 'Full moon', 1],
    [225, 'Waning gibbous', .853553], [270, 'Last quarter', .5],
    [315, 'Waning crescent', .146447], [360, 'New moon', 0],
  ]) {
    lighting.moonPhase = phase
    assert.equal(lighting.phaseName, name)
    assert.ok(Math.abs(lighting.moonlight - fraction) < 1e-6)
    assert.deepEqual(lighting.active.direction, direction)
  }
  lighting.moonPhase = 45
  lighting.active.setPath('south-north')
  lighting.night = false
  lighting.active.advance(10)
  lighting.night = true
  assert.equal(lighting.moonPhase, 45)
})

test('full moon starts above the northern horizon and keeps a separate path and pause state', () => {
  const lighting = new Lighting()
  assert.equal(lighting.active.path, 'south-north')
  lighting.active.advance(37.25)
  const day = lighting.active.direction.clone()
  const mix = lighting.active.shadows.mix
  lighting.night = true
  const moon = lighting.active
  assert.equal(moon.path, 'clockwise')
  assert.ok(moon.direction.y > .95 && moon.direction.z > .1)
  assert.equal(moon.advance(20), false)
  assert.deepEqual(moon.shadows.from, moon.direction)
  moon.place(270, 30)
  moon.toggle()
  assert.ok(moon.advance(1))
  assert.ok(moon.azimuth > 270 && moon.elevation > 30)
  moon.toggle()
  const held = moon.direction.clone()
  lighting.night = false
  assert.deepEqual(lighting.active.direction, day)
  assert.equal(lighting.active.shadows.mix, mix)
  assert.ok(lighting.active.advance(1))
  lighting.night = true
  assert.ok(lighting.active.paused)
  assert.deepEqual(lighting.active.direction, held)
})

test('manual placement holds a compass bearing and resumes from that direction', () => {
  const sun = new Sun()
  sun.setPath('clockwise')
  const initial = new Vector3(...daylight.sunDirection).normalize()
  assert.ok(sun.direction.distanceTo(initial) < 1e-12)
  sun.advance(1)
  assert.ok(sun.direction.x > initial.x && sun.direction.z > initial.z)

  sun.place(90, 30)
  const east = new Vector3(Math.sqrt(.75), 0, .5)
  assert.ok(sun.direction.distanceTo(east) < 1e-12)
  assert.ok(sun.paused)
  sun.advance(600)
  assert.ok(sun.direction.distanceTo(east) < 1e-12)
  sun.toggle()
  assert.ok(sun.direction.distanceTo(east) < 1e-12)
  sun.advance(.2)
  assert.ok(sun.direction.angleTo(east) > 0 && sun.direction.angleTo(east) < .005)
  sun.toggle()
  const held = sun.direction.clone()
  sun.advance(10)
  assert.deepEqual(sun.direction, held)
})

test('the clockwise arc wraps north, sets once and holds at dusk until resumed', () => {
  const sun = new Sun()
  sun.setPath('clockwise')
  sun.place(359, 80)
  sun.toggle()
  sun.advance(4)
  assert.ok(sun.azimuth < 1)
  assert.ok(sun.elevation < 80)
  sun.place(270, 30)
  sun.toggle()
  sun.advance(1)
  assert.ok(sun.elevation < 30, 'repositioning during descent preserves the descent')
  sun.advance(600)
  assert.equal(sun.elevation, 2)
  assert.ok(sun.paused)
  const dusk = sun.direction.clone()
  sun.advance(60)
  assert.deepEqual(sun.direction, dusk)
  sun.toggle()
  sun.advance(.2)
  assert.ok(sun.elevation > 2 && sun.direction.angleTo(dusk) < .005)
})

test('the default path runs south to north and crosses the zenith halfway', () => {
  const sun = new Sun()
  assert.equal(sun.path, 'south-north')
  assert.deepEqual(sun.direction.toArray(), [0, -1, 0])
  assert.equal(sun.azimuth, 180)
  assert.equal(sun.elevation, 0)
  sun.advance(120)
  assert.ok(sun.direction.distanceTo(new Vector3(0, -Math.SQRT1_2, Math.SQRT1_2)) < 1e-12)
  sun.advance(120)
  assert.deepEqual(sun.direction.toArray(), [0, 0, 1])
  assert.equal(sun.elevation, 90)
  sun.advance(120)
  assert.ok(sun.direction.distanceTo(new Vector3(0, Math.SQRT1_2, Math.SQRT1_2)) < 1e-12)
  sun.advance(120)
  assert.deepEqual(sun.direction.toArray(), [0, 1, 0])
  assert.equal(sun.azimuth, 0)
  assert.equal(sun.elevation, 0)
  assert.ok(sun.paused)
})

test('a full pass in small steps holds at north and replays from south', () => {
  const sun = new Sun()
  for (let i = 0; i < 240 * 60; i++) sun.advance(1 / 60)
  assert.deepEqual(sun.direction.toArray(), [0, 0, 1])
  for (let i = 0; i < 240 * 60; i++) sun.advance(1 / 60)
  assert.ok(sun.paused)
  assert.equal(sun.advance(1), false)
  assert.deepEqual(sun.direction.toArray(), [0, 1, 0])
  sun.toggle()
  assert.deepEqual(sun.direction.toArray(), [0, -1, 0])
  sun.advance(.1)
  assert.ok(sun.elevation > 0 && sun.azimuth === 180)
})

test('scrubbing holds either side of the zenith and resumes towards north', () => {
  const sun = new Sun()
  for (const phase of [45, 90, 135]) {
    sun.seek(phase)
    assert.ok(sun.paused)
    assert.equal(sun.advance(120), false)
    assert.equal(sun.phase, phase)
    assert.equal(sun.elevation, phase === 90 ? 90 : 45)
    const held = sun.direction.clone()
    sun.toggle()
    sun.advance(.1)
    assert.ok(sun.direction.y > held.y && sun.direction.angleTo(held) < .001)
  }
  sun.setPath('clockwise')
  assert.deepEqual(sun.direction, new Vector3(...daylight.sunDirection).normalize())
  sun.place(270, 10)
  sun.toggle()
  sun.advance(1)
  assert.ok(sun.azimuth > 270 && sun.elevation > 10)
  sun.setPath('south-north')
  assert.deepEqual(sun.direction, new Sun().direction)
})

test('long shadows advance every frame at the same rate in hover and flight', () => {
  function fly(path, fps) {
    const sun = new Sun()
    sun.setPath(path)
    if (path === 'south-north') sun.seek(6)
    else sun.place(150, 6)
    sun.toggle()
    // Project a 5 m post onto level ground at a low sun angle.
    const foot = () => new Vector3(0, 0, 5).addScaledVector(sun.direction, -5 / sun.direction.z)
    let previous = foot()
    let lastStep
    for (let i = 0; i < fps; i++) {
      sun.advance(1 / fps)
      const next = foot()
      const step = previous.distanceTo(next)
      assert.ok(step > 0, 'shadow stopped between lighting updates')
      if (lastStep) assert.ok(Math.abs(step / lastStep - 1) < .01, 'shadow jumped')
      previous = next
      lastStep = step
    }
    return previous
  }
  for (const path of ['south-north', 'clockwise']) {
    assert.ok(fly(path, 30).distanceTo(fly(path, 144)) < 1e-10)
  }
})

test('landscape samples bracket the live sun and carry across pauses and map changes', () => {
  for (const path of ['south-north', 'clockwise']) {
    const sun = new Sun()
    sun.setPath(path)
    if (path === 'south-north') sun.seek(89.98)
    else sun.place(359.98, 6)
    const start = sun.direction.clone()
    sun.toggle()
    sun.advance(.04)
    const { shadows } = sun
    assert.deepEqual(shadows.from, start)
    assert.ok(Math.abs(shadows.mix - .4) < 1e-10)
    const end = shadows.to.clone()
    const held = sun.direction.clone()
    const mix = shadows.mix
    assert.ok(start.clone().lerp(end, shadows.mix).normalize().distanceTo(held) < 2e-7)
    sun.toggle()
    assert.equal(sun.advance(30), false)
    assert.deepEqual(sun.direction, held)
    assert.equal(shadows.mix, mix)
    sun.toggle()
    sun.advance(.07)
    assert.deepEqual(shadows.from, end)
    assert.ok(Math.abs(shadows.mix - .1) < 1e-10)
    sun.advance(600)
    assert.ok(sun.paused)
    assert.deepEqual(shadows.from, sun.direction)
    assert.equal(shadows.mix, 0)
  }
})

test('seeking discards old shadow samples and the last interval ends at dusk', () => {
  const sun = new Sun()
  sun.advance(12.34)
  sun.seek(179.91)
  assert.deepEqual(sun.shadows.from, sun.direction)
  assert.equal(sun.shadows.mix, 0)
  sun.toggle()
  // Skip two samples and land halfway through the final 40 ms.
  sun.advance(.22)
  assert.ok(Math.abs(sun.shadows.mix - .5) < 1e-10)
  const end = sun.shadows.to.clone()
  assert.deepEqual(end.toArray(), [0, 1, 0])
  sun.advance(.02)
  assert.ok(sun.paused)
  assert.deepEqual(sun.direction, end)
  sun.toggle()
  assert.deepEqual(sun.shadows.from.toArray(), [0, -1, 0])
  assert.equal(sun.shadows.mix, 0)
})

test('the shadow grid stays anchored at the bridge as the sun climbs', () => {
  const sun = new Sun()
  for (const height of [1365, 2048]) {
    const { world, aim } = shadowCameras(new Vector3(), height)
    for (const angle of [0, 15, 15.0375, 30, 89.99, 90, 90.01, 160, 180]) {
      sun.seek(angle)
      aim(sun.direction)
      const row = (new Vector3().project(world).y + 1) * height / 2
      assert.ok(Math.abs(row - Math.round(row)) < 1e-9)
    }
  }
})
