import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { gunzipSync } from 'node:zlib'
import { bounds, Flight, landmarks, minimumAltitude } from '../src/flight.js'
import { unpack, populate, decodeValley } from '../src/valley.js'
import { Matrix4, PerspectiveCamera, Scene, Vector3 } from 'three'
import water from '../landscape/model/valley/water.json' with { type: 'json' }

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
  assert.equal(meshes.length, 54)
  assert.equal(meshes.reduce((sum, m) => sum + m.instances, 0), 13297)
  assert.equal(meshes.find(m => m.name.startsWith('Lemur')).count, 2386)
  assert.equal(meshes.filter(m => m.low).length, 12)
  for (const m of meshes) {
    assert.ok(m.matrices.every(Number.isFinite))
    assert.ok(m.geometry.boundingSphere.radius > 0)
  }
})

test('the yoga loop and held poses keep breathing, blinking and ground clearance', () => {
  const { lemur } = populate(new Scene(), meshes)
  const { mesh, poses } = lemur
  const { geometry, position: origin } = mesh
  const { position, normal } = geometry.attributes
  assert.deepEqual(poses, ['Mountain', 'Upward salute', 'Bend left', 'Bend right', 'Lotus'])
  function height(time, pose) {
    lemur.animate(time, pose)
    geometry.computeBoundingBox()
    assert.ok(Math.abs(geometry.boundingBox.min.z) < .01)
    return geometry.boundingBox.max.z
  }
  const standing = height(0)
  assert.ok(standing > 3 && standing < 3.1)
  const start = position.array.slice()
  assert.ok(height(69 / 24) > standing + .2)
  assert.ok(height(252 / 24) < 1.8)
  height(14)
  assert.deepEqual(position.array, start)
  for (const pose of poses) {
    const resting = height(0, pose)
    // Raised fingertips can stay still while the chest expands.
    const exhale = position.array.slice()
    height(2, pose)
    assert.ok(position.array.some((v, i) => i % 3 === 2 && v > exhale[i] + .01))
    const open = position.array.slice()
    height(33 / 24, pose)
    assert.ok(position.array.some((v, i) => Math.abs(v - open[i]) > .03))
    assert.ok(normal.array.every(Number.isFinite))
    assert.ok(minimumAltitude(grid, origin.x, origin.y) > resting + origin.z)
  }
})

test('flying away keeps the lemur moving while in view and skips distant off-screen updates', () => {
  const { lemur, update } = populate(new Scene(), meshes.filter(m => m.yoga))
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  camera.up.set(0, 0, 1)
  const origin = lemur.mesh.position
  const { position } = lemur.mesh.geometry.attributes
  camera.position.copy(origin).add(new Vector3(0, -8, 2))
  camera.lookAt(origin)
  update(camera, 1)
  lemur.animate(0)
  const standing = position.array.slice()

  camera.position.copy(origin).add(new Vector3(0, -180, 45))
  update(camera, 1)
  lemur.animate(252 / 24)
  assert.ok(position.array.some((v, i) => Math.abs(v - standing[i]) > 1), 'settled into Lotus')
  assert.ok(lemur.animate(14))
  assert.deepEqual(position.array, standing)

  camera.rotateY(Math.PI)
  update(camera, 1)
  assert.equal(lemur.animate(252 / 24), false)
  assert.deepEqual(position.array, standing)
})

test('the mine at the end of the west lane has a glowing lantern and lamplit walls', () => {
  const [frame, lantern] = ['timber', 'lantern'].map(part => meshes.find(m => m.name.startsWith('Mine | ' + part)))
  assert.deepEqual(frame.matrices, lantern.matrices)
  assert.ok(Math.hypot(frame.matrices[12] + 195, frame.matrices[13] + 104) < .01)
  const emission = ({ geometry: { attributes: { pigment } } }) =>
    new Set(Array.from({ length: pigment.count }, (_, i) => pigment.array[4 * i + 3]))
  assert.deepEqual([...emission(lantern)], [208])
  assert.deepEqual([...emission(frame)].sort(), [0, 40])
  assert.ok(emission(meshes.find(m => m.name.startsWith('Watershed'))).has(40))
})

test('pondweed and driftwood are instanced and stay below the lowest trough', () => {
  const transform = new Matrix4()
  const point = new Vector3()
  for (const family of ['Pondweed', 'Driftwood']) {
    const variants = meshes.filter(m => m.name.startsWith(family))
    assert.ok(variants.length >= 2)
    for (const { geometry, instances, matrices } of variants) {
      assert.ok(instances > 1)
      const { position } = geometry.attributes
      for (let i = 0; i < instances; i++) {
        transform.fromArray(matrices, i * 16)
        for (let j = 0; j < position.count; j++) {
          point.fromBufferAttribute(position, j).applyMatrix4(transform)
          assert.ok(point.z < -.04)
        }
      }
    }
  }
})

test('the whole channel uses one continuous, single-tint water surface', () => {
  const { lake } = populate(new Scene(), meshes)
  assert.equal(lake.children.length, 1)
  const { attributes: { position, pigment }, index } = lake.children[0].geometry
  const colors = new Uint32Array(pigment.array.buffer)
  assert.equal(new Set(colors).size, 1)
  assert.equal(new Set(index.array).size, position.count)
  for (let k = 0; k < index.count; k++) {
    const i = index.getX(k)
    const j = index.getX(k % 3 === 2 ? k - 2 : k + 1)
    assert.equal(position.getZ(i), 0)
    const length = Math.hypot(position.getX(i) - position.getX(j), position.getY(i) - position.getY(j))
    assert.ok(length > .4 && length < 1.45)
  }
})

test('wave keys vary in phase and strength across the lake and loop in 70 seconds', () => {
  const { position, waveSin, waveCos } = meshes.find(m => m.waterVertices).geometry.attributes
  assert.equal(water.waves.length, 4)
  assert.ok(water.waves.reduce((h, w) => h + w.amplitude, 0) < .04)
  for (const [i, { period, kx, ky }] of water.waves.entries()) {
    assert.ok(Number.isInteger(70 / period))
    let quiet = 0
    let strong = 0
    let aligned = 0
    for (let j = 0; j < position.count; j++) {
      const s = waveSin.getComponent(j, i)
      const c = waveCos.getComponent(j, i)
      const strength = Math.hypot(s, c)
      assert.ok(strength <= 1.006)
      if (strength < .6) quiet++
      if (strength > .9) strong++
      const phase = kx * position.getX(j) + ky * position.getY(j)
      if (s * Math.sin(phase) + c * Math.cos(phase) > 0) aligned++
    }
    assert.ok(quiet > position.count * .05 && strong > position.count * .05)
    assert.ok(aligned > position.count * .25 && aligned < position.count * .75)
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
      triangles += (obj.geometry.index ?? obj.geometry.attributes.position).count / 3 * (obj.count ?? 1)
    })
    t.diagnostic(`${place.name} ≤ ${draws} draws, ${triangles} triangles`)
    assert.ok(draws <= 61 && triangles < 450000)
  }
})
