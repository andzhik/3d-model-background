import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { gunzipSync } from 'node:zlib'
import { bounds, Flight, landmarks, minimumAltitude } from '../src/flight.js'
import { unpack, populate, decodeValley } from '../src/valley.js'
import { PerspectiveCamera, Scene } from 'three'

const compressed = readFileSync(new URL('../public/valley.bin.gz', import.meta.url))
const bytes = gunzipSync(compressed)
const { grid, meshes } = unpack(bytes.buffer)

test('both static gzip files and HTTP-decoded responses load the same valley', async () => {
  for (const body of [bytes, compressed]) {
    const decoded = await decodeValley(new Response(body))
    assert.deepEqual(decoded.grid, grid)
    assert.equal(decoded.meshes.length, meshes.length)
  }
})

test('the export includes the posed lemur and reuses the original mesh library', () => {
  assert.equal(meshes.length, 48)
  assert.equal(meshes.reduce((sum, m) => sum + m.instances, 0), 8786)
  assert.equal(meshes.find(m => m.name.startsWith('Lemur')).count, 2374)
  assert.equal(meshes.filter(m => m.low).length, 12)
  for (const m of meshes) {
    assert.ok(m.matrices.every(Number.isFinite))
    assert.ok(m.geometry.boundingSphere.radius > 0)
  }
})

test('the whole channel uses one evenly tessellated, single-tint water surface', () => {
  const { lake } = populate(new Scene(), meshes)
  assert.equal(lake.children.length, 1)
  const { position, pigment } = lake.children[0].geometry.attributes
  const colors = new Uint32Array(pigment.array.buffer)
  assert.equal(new Set(colors).size, 1)
  for (let i = 0; i < position.count; i++) {
    // The vertex shader animates a flat basis. A second patch at Lotus Point
    // would introduce much shorter edges than elsewhere along the river.
    assert.equal(position.getZ(i), 0)
    const j = i % 3 === 2 ? i - 2 : i + 1
    const length = Math.hypot(position.getX(i) - position.getX(j), position.getY(i) - position.getY(j))
    assert.ok(length > .4 && length < 1.45)
  }
})

test('every landmark has ground clearance and the flight ceiling clears the valley', () => {
  const flight = new Flight(grid)
  for (const place of landmarks) {
    flight.visit(place)
    assert.deepEqual(flight.position.toArray(), place.eye, place.name)
  }
  for (let x = -bounds.east; x <= bounds.east; x += grid.step) {
    for (let y = -bounds.north; y <= bounds.north; y += grid.step) {
      if (Math.hypot(x / bounds.east, y / bounds.north) <= 1.01) {
        const z = minimumAltitude(grid, x, y)
        assert.ok(z >= 1 && z < bounds.ceiling)
      }
    }
  }
  assert.ok(minimumAltitude(grid, 17, 10) > 7)
  assert.ok(minimumAltitude(grid, 10, 110.5) > 3)
})

test('boosting in all directions respects the valley, ceiling and surface', () => {
  const flight = new Flight(grid)
  for (let i = 0; i < 16; i++) {
    flight.visit(landmarks[0])
    flight.heading = Math.PI * i / 8
    flight.pitch = 0
    flight.keys = new Set(['KeyW', 'ShiftLeft', 'Space'])
    for (let j = 0; j < 350; j++) {
      if (j === 150) {
        assert.equal(flight.position.z, bounds.ceiling)
        flight.keys.delete('Space')
        flight.keys.add('KeyQ')
      }
      flight.advance(.05)
      const { x, y, z } = flight.position
      assert.ok(flight.speed <= 32.0001)
      assert.ok(Math.hypot(x / bounds.east, y / bounds.north) <= 1.000001)
      assert.ok(z >= minimumAltitude(grid, x, y) && z <= bounds.ceiling)
    }
    assert.equal(flight.limit, 'Valley boundary')
  }
})

test('automatic climbs over slopes respect the selected flight speed', () => {
  for (const speed of [11, 32]) {
    const flight = new Flight(grid)
    flight.keys.add('KeyW')
    if (speed === 32) flight.keys.add('ShiftLeft')
    let climbed = false
    for (let i = 0; i < 1800; i++) {
      flight.advance(1 / 60)
      if (flight.position.z > 25) climbed = true
      assert.ok(flight.speed <= speed + .001)
    }
    assert.ok(climbed)
    assert.equal(flight.limit, 'Valley boundary')
  }
})

test('movement is relative to look, normalized and independent of frame rate', () => {
  const flight = new Flight(grid)
  flight.position.set(0, 0, 60)
  flight.heading = flight.pitch = 0
  flight.look(Math.PI / 2 / .0023, 0)
  flight.keys.add('KeyW')
  for (let i = 0; i < 120; i++) flight.advance(1 / 60)
  assert.ok(Math.abs(flight.position.y) < .001)
  assert.ok(flight.position.x > 21)
  const distance = flight.position.x
  flight.stop()
  flight.position.set(0, 0, 60)
  flight.keys = new Set(['KeyW', 'KeyD'])
  for (let i = 0; i < 60; i++) flight.advance(1 / 30)
  assert.ok(Math.abs(Math.hypot(flight.position.x, flight.position.y) - distance) < .05)
  assert.ok(flight.position.y < 0)
  flight.look(0, -99999)
  assert.ok(flight.pitch > 1.5 && flight.pitch < Math.PI / 2)
})

test('instancing and culling keep the scene within the per-pass geometry budget', t => {
  const scene = new Scene()
  const valley = populate(scene, meshes)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  const flight = new Flight(grid)
  for (const place of landmarks) {
    flight.visit(place)
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    valley.update(camera, 1)
    let draws = 0
    let triangles = 0
    scene.traverse(obj => {
      if (!obj.isMesh || obj.count === 0) return
      draws++
      triangles += obj.geometry.attributes.position.count / 3 * (obj.count ?? 1)
    })
    t.diagnostic(`${place.name} ≤ ${draws} draws, ${triangles} triangles`)
    assert.ok(draws <= 61 && triangles < 450000)
  }
})
