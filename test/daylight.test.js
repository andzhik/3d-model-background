import assert from 'node:assert/strict'
import test from 'node:test'
import { Vector3 } from 'three'
import daylight from '../landscape/model/valley/daylight.json' with { type: 'json' }
import { Sun } from '../src/daylight.js'

test('manual placement holds a compass bearing and resumes from that direction', () => {
  const sun = new Sun()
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

test('the arc wraps north, sets once and holds at dusk until resumed', () => {
  const sun = new Sun()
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

test('automatic light updates are shared across frames and independent of flight frame rate', () => {
  function fly(fps) {
    const sun = new Sun()
    const previous = sun.direction.clone()
    let changes = 0
    for (let i = 0; i < fps * 5; i++) {
      sun.advance(1 / fps)
      if (!previous.equals(sun.direction)) changes++
      previous.copy(sun.direction)
    }
    assert.ok(changes > 0 && changes <= 50)
    return sun.direction
  }
  assert.ok(fly(30).distanceTo(fly(144)) < 1e-10)
})
