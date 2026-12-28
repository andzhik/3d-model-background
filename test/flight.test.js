import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { gunzipSync } from 'node:zlib'
import { bounds, edge, Flight, landmarks, locationName, minimumAltitude, outward } from '../src/flight.js'
import { shadowCameras } from '../src/daylight.js'
import { lampGrid, lampRadius } from '../src/lamps.js'
import { unpack, populate, decodeValley, trees } from '../src/valley.js'
import { locate } from '../src/fish.js'
import { Frustum, Line3, Matrix4, PerspectiveCamera, Quaternion, Ray, Scene, Triangle, Vector3, Vector4 } from 'three'
import water from '../landscape/model/valley/water.json' with { type: 'json' }
import trails from './trail-clearance.json' with { type: 'json' }
import daylight from '../landscape/model/valley/daylight.json' with { type: 'json' }

const compressed = readFileSync(new URL('../public/valley.bin.gz', import.meta.url))
const bytes = gunzipSync(compressed)
const { grid, meshes } = unpack(bytes.buffer)

const sceneryBatch = scene => scene.children.find(o => o.isBatchedMesh && !o.geometry.attributes.coarsePosition)
const treeBatch = scene => scene.children.find(o => o.isBatchedMesh && o.geometry.attributes.coarsePosition)

test('both static gzip files and HTTP-decoded responses load the same valley', async () => {
  for (const body of [bytes, compressed]) {
    const decoded = await decodeValley(new Response(body))
    assert.deepEqual(decoded.grid, grid)
    assert.equal(decoded.meshes.length, meshes.length)
  }
})

test('the export includes the posed lemur and reuses the original mesh library', () => {
  assert.equal(meshes.length, 109)
  assert.equal(meshes.reduce((sum, m) => sum + m.instances, 0), 16182)
  assert.equal(meshes.find(m => m.name.startsWith('Lakeview Landing |')).instances, 1)
  assert.equal(meshes.find(m => m.name.startsWith('Rowboat & oars')).instances, 1)
  assert.equal(meshes.find(m => m.name.startsWith('Lemur')).count, 3108)
  assert.equal(meshes.filter(m => m.low).length, 22)
  for (const m of meshes) {
    assert.ok(m.matrices.every(Number.isFinite))
    assert.ok(m.geometry.boundingSphere.radius > 0)
  }
})

test('Lotus Point blooms on both sides of the view and leaves clear the highest wave', () => {
  const { eye } = landmarks.find(place => place.name === 'Lotus Point')
  const crest = water.waves.reduce((sum, wave) => sum + wave.amplitude, 0)
  const sides = new Set()
  const point = new Vector3()
  const matrix = new Matrix4()
  for (const { name, instances, geometry, matrices } of meshes) {
    if (!/^Lotus \| (leaf|blossom|bud)/.test(name)) continue
    const { position } = geometry.attributes
    for (let i = 0; i < instances; i++) {
      matrix.fromArray(matrices, i * 16)
      if (name.endsWith('blossom')) sides.add(Math.sign(matrix.elements[12] - eye[0]))
      for (let j = 0; j < position.count; j++) {
        point.fromBufferAttribute(position, j).applyMatrix4(matrix)
        assert.ok(point.z > crest, name)
      }
    }
  }
  assert.deepEqual(sides, new Set([-1, 1]))
})

test('reduced meshes retain the source pigments, ground contact and peaks, with no open edges', () => {
  function check({ name, geometry, count }, low, distant) {
    assert.ok(distant > 0 && distant < count, name)
    assert.equal(low.attributes.pigment, geometry.attributes.pigment)
    assert.equal(low.index.count, 3 * distant)
    geometry.computeBoundingBox()
    low.computeBoundingBox()
    for (const end of ['min', 'max']) {
      assert.equal(low.boundingBox[end].z, geometry.boundingBox[end].z, name)
    }
    const edges = new Map()
    const point = new Vector3()
    const { position, normal } = low.attributes
    const key = i => point.fromBufferAttribute(position, i).toArray().join()
    const retained = []
    for (let i = 0; i < count * 3; i += 3) {
      const ring = [key(i), key(i + 1), key(i + 2)]
      if (new Set(ring).size < 3) continue
      retained.push(i, i + 1, i + 2)
      assert.ok(point.fromBufferAttribute(normal, i).lengthSq() > .99, name)
      for (let j = 0; j < 3; j++) {
        const a = ring[j], b = ring[(j + 1) % 3]
        const edge = a < b ? a + '/' + b : b + '/' + a
        edges.set(edge, (edges.get(edge) ?? 0) + (a < b ? 1 : -1))
      }
    }
    assert.deepEqual([...low.index.array], retained, name)
    assert.ok([...edges.values()].every(balance => balance === 0), name)
  }
  for (const model of meshes) {
    const { name, mid, middle, low, distant } = model
    assert.equal(Boolean(mid), trees.test(name), name)
    if (mid) {
      check(model, mid, middle)
      const kept = new Set(mid.index.array)
      assert.ok(middle > distant && low.index.array.every(i => kept.has(i)), name)
    }
    if (mid || /^(Granite|Juniper) \d+$/.test(name)) check(model, low, distant)
  }
})

test('approach, retreat and hover pack one copy and switch only at matching geometry', () => {
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  for (const model of meshes.filter(m => m.low)) {
    const size = model.mid ? 1 : .082
    const scale = model.mid ? 10 : 2
    const transform = new Matrix4().makeScale(scale, scale, scale)
    const sphere = model.geometry.boundingSphere.clone().applyMatrix4(transform)
    // One centred subject and a second copy well outside the frustum.
    const matrices = new Float32Array([...transform.elements, ...new Matrix4().makeTranslation(5000, 0, 0).elements])
    const scene = new Scene()
    const { update } = populate(scene, [meshes.find(m => m.yoga), { ...model, matrices, instances: 2 }])
    const [near, far] = scene.children.filter(obj => obj.isInstancedMesh)
    const mid = treeBatch(scene)
    const { coarsePosition, coarseNormal, lodBlend } = near.geometry.attributes
    assert.equal(coarsePosition, (model.mid ?? model.low).attributes.position)
    assert.equal(coarseNormal, (model.mid ?? model.low).attributes.normal)
    function observe(ratio, active, detail = 1) {
      camera.position.copy(sphere.center)
      camera.position.z += sphere.radius * camera.projectionMatrix.elements[5] / (ratio * size)
      update(camera, detail)
      const inMiddle = Boolean(mid?.visible && mid.getVisibleAt(0))
      assert.equal(near.count + far.count + Number(inMiddle), 1, model.name)
      assert.equal(far.count, Number(active === far), model.name)
      assert.equal(near.count, Number(active === near), model.name)
      const matrix = new Matrix4()
      active.getMatrixAt(0, matrix)
      assert.ok(matrix.equals(transform))
      if (active === mid) {
        const tint = mid.getColorAt(0, new Vector4())
        assert.deepEqual(tint.toArray().slice(0, 3), Array.from(model.tints.slice(0, 3), x => x / 128))
        return tint.w
      }
      return lodBlend.getX(0)
    }
    assert.equal(observe(mid ? .54 : 2, near), 0)
    const version = near.instanceMatrix.version
    const initialBlend = lodBlend.version
    assert.ok(Math.abs(observe(mid ? .345 : 1.4, near) - .5) < .001)
    assert.equal(near.instanceMatrix.version, version, 'movement within the same batch only updates the blend')
    assert.ok(lodBlend.version > initialBlend)
    if (mid) {
      for (const [source, target] of [[near, mid], [mid, far]]) {
        const { coarsePosition, coarseNormal } = source.geometry.attributes
        assert.deepEqual(coarsePosition.array, target.geometry.attributes.position.array)
        assert.deepEqual(coarseNormal.array, target.geometry.attributes.normal.array)
      }
      for (const detail of [1, .5]) {
        assert.ok(observe(.27001, near, detail) > .99999)
        assert.equal(observe(.26999, mid, detail), 0)
        assert.ok(Math.abs(observe(.1065, mid, detail) - .5) < .001)
        assert.ok(observe(.09001, mid, detail) > .99999)
        observe(.08999, far, detail)
        observe(.04, far, detail)
        assert.ok(observe(.09001, mid, detail) > .99999)
        assert.equal(observe(.26999, mid, detail), 0)
      }
      observe(.12, mid)
    } else {
      for (const ratio of [.99, .86, .98, .87]) assert.equal(observe(ratio, near), 1)
      for (const ratio of [.84, .99, .86, .99]) observe(ratio, far)
      observe(1.01, near)
    }
    camera.fov = 82
    camera.updateProjectionMatrix()
    update(camera, 1)
    assert.equal(far.count, 1, 'a wider lens makes the same subject smaller')
    camera.fov = 46
    camera.updateProjectionMatrix()
  }
})

test('small trees keep their middle crowns alongside taller neighbours on Performance', () => {
  const model = meshes.find(m => m.name === 'Fir 04')
  const matrices = new Float32Array([...new Matrix4().makeScale(2, 2, 2).elements,
    ...new Matrix4().makeScale(8, 8, 8).setPosition(4, 0, 0).elements])
  const scene = new Scene()
  const { update } = populate(scene, [meshes.find(m => m.yoga), { ...model, matrices, instances: 2 }])
  const mid = treeBatch(scene)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  const center = model.geometry.boundingSphere.center.clone().multiplyScalar(2)
  for (const distance of [60, 80, 96, 60]) {
    camera.position.copy(center)
    camera.position.z += distance
    update(camera, .5)
    assert.equal(mid.getVisibleAt(0), distance < 96)
    assert.ok(mid.getVisibleAt(1))
    if (distance < 96) {
      const blend = mid.getColorAt(0, new Vector4()).w
      if (distance === 60) assert.equal(blend, 0)
      else assert.ok(blend > 0 && blend < 1)
    }
  }
})

test('each copy keeps its own tint as it moves between batches, and bark keeps its color', () => {
  const key = (matrix, i) => [12, 13, 14].map(j => Math.fround(matrix[16 * i + j])).join()
  const expected = new Map()
  for (const { name, tints, matrices, instances, geometry: { attributes: { pigment } } } of meshes) {
    if (!tints) continue
    const shades = new Set()
    for (let i = 0; i < instances; i++) {
      const tint = [...tints.subarray(4 * i, 4 * i + 3)]
      assert.ok(tint.every(c => c > 60 && c < 200), name)
      expected.set(name + key(matrices, i), tint)
      shades.add(tint.join())
    }
    assert.ok(shades.size > Math.min(20, instances / 4), `${name} has ${shades.size} shades`)
    const marked = new Set(Array.from({ length: pigment.count }, (_, i) => pigment.array[4 * i + 3]))
    assert.deepEqual([...marked].sort((a, b) => a - b), trees.test(name) || name === 'Juniper 02' ? [0, 255] : [0], name)
  }
  for (const family of ['Fir', 'Pine', 'Larch', 'Aspen', 'Maple', 'Willow', 'Granite', 'Juniper']) {
    assert.ok(meshes.some(m => m.name.startsWith(family + ' ') && m.tints), family)
  }
  const scene = new Scene()
  const { update } = populate(scene, meshes)
  const names = new Map(meshes.flatMap(m => [m.geometry, m.low].filter(Boolean).map(g => [g.attributes.position, m.name])))
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  const flight = new Flight(grid)
  let checked = 0
  for (const place of landmarks.slice(0, 5)) {
    flight.visit(place)
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, 1)
    for (const batch of scene.children) {
      if (!batch.isInstancedMesh || !batch.instanceColor) continue
      const name = names.get(batch.geometry.attributes.position)
      for (let i = 0; i < batch.count; i++) {
        const tint = expected.get(name + key(batch.instanceMatrix.array, i))
        const shown = batch.instanceColor.array.subarray(3 * i, 3 * i + 3)
        assert.ok(tint.every((c, j) => shown[j] === c / 128), name)
        checked++
      }
    }
  }
  assert.ok(checked > 1000)
})

test('changing the view keeps off-screen landscape casters available for the next sun angle', () => {
  const { landscape, update } = populate(new Scene(), meshes)
  // Of the animated loops only the cattle, woodlot and bench cast a shadow, from a still copy.
  const casters = meshes.filter(m => !m.yoga && (!m.cascade || /^(Highland|Woodlot|Lakeview) /.test(m.name)) &&
    !m.waterVertices && !m.name.startsWith('Cumulus '))
  const expected = casters.reduce((n, m) => n + m.count * m.instances, 0)
  const camera = new PerspectiveCamera()
  for (const direction of [1, -1]) {
    camera.lookAt(direction, 0, 0)
    update(camera, .5)
    let triangles = 0
    landscape.traverse(mesh => {
      if (mesh.isMesh) triangles += mesh.geometry.attributes.position.count / 3 * (mesh.count ?? 1)
    })
    assert.equal(triangles, expected)
  }
})

test('distant copies in the two aerial views use less than half their full triangles', t => {
  const scene = new Scene()
  const { update } = populate(scene, meshes)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  const flight = new Flight(grid)
  const sources = new Map(meshes.filter(m => m.low).map(m => [m.low, m]))
  for (const [name, eye, aim] of [
    ['Juniper Crossing', [-21, -39, 32], [6, 4, 2.1]],
    ['Mirror Island', [46, 67, 34], [17, 98, 3]],
  ]) {
    flight.visit({ eye, aim })
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    for (const detail of [.5, 1, 1.3]) {
      update(camera, detail, undefined, detail >= 1)
      let triangles = 0
      let full = 0
      for (const batch of scene.children) {
        const model = sources.get(batch.geometry)
        if (!model || !batch.layers.isEnabled(1)) continue
        triangles += batch.count * batch.geometry.index.count / 3
        full += batch.count * model.count
      }
      t.diagnostic(`${name} at ${detail} detail, distant batches use ${triangles} of ${full} triangles`)
      assert.ok(triangles > 0 && triangles < full / 2)
    }
  }
})

test('patch culling keeps trees visible in either view, including reflection-only crowns', () => {
  const scene = new Scene()
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  const { update } = populate(scene, meshes)
  const middle = treeBatch(scene)
  const species = meshes.filter(m => m.mid)
  const flight = new Flight(grid)
  const matrix = new Matrix4()
  function frustum(view) {
    view.updateMatrixWorld()
    return new Frustum().setFromProjectionMatrix(matrix.multiplyMatrices(view.projectionMatrix, view.matrixWorldInverse))
  }
  let mirrorOnly = 0
  for (const place of landmarks.slice(0, 5)) {
    flight.visit(place)
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, .5, undefined, true)
    const main = frustum(camera)
    const mirror = camera.clone()
    mirror.position.z *= -1
    mirror.rotation.set(Math.PI / 2 - flight.pitch, 0, -flight.heading, 'ZXY')
    const reflected = frustum(mirror)
    for (const { name, geometry, low, matrices, instances } of meshes.filter(m => m.low)) {
      const batches = scene.children.filter(o => o.isInstancedMesh &&
        (o.geometry.attributes.position === geometry.attributes.position || o.geometry === low))
      const packed = new Set()
      for (let i = 0; i < middle.instanceCount; i++) {
        if (!middle.getVisibleAt(i) || species[middle.getGeometryIdAt(i)].name !== name) continue
        middle.getMatrixAt(i, matrix)
        assert.ok(!packed.has(matrix.elements.join()), name)
        packed.add(matrix.elements.join())
      }
      for (const batch of batches) {
        let inMain = false
        let inMirror = false
        for (let i = 0; i < batch.count; i++) {
          batch.getMatrixAt(i, matrix)
          const sphere = geometry.boundingSphere.clone().applyMatrix4(matrix)
          const visible = main.intersectsSphere(sphere)
          const reflection = sphere.center.z + sphere.radius > 0 && reflected.intersectsSphere(sphere)
          assert.ok(visible || reflection, name)
          inMain ||= visible
          inMirror ||= reflection
          const key = matrix.elements.join()
          assert.ok(!packed.has(key), name)
          packed.add(key)
        }
        assert.equal(batch.layers.isEnabled(1), inMain, name)
        assert.equal(batch.layers.isEnabled(2), inMirror, name)
      }
      if (!trees.test(name)) continue
      for (let i = 0; i < instances; i++) {
        const sphere = geometry.boundingSphere.clone().applyMatrix4(matrix.fromArray(matrices, 16 * i))
        const visible = main.intersectsSphere(sphere)
        const reflection = reflected.intersectsSphere(sphere)
        assert.equal(packed.has(matrix.elements.join()), visible || reflection, name)
        if (reflection && !visible) mirrorOnly++
      }
    }
    update(camera, .5, undefined, false)
    assert.ok(scene.children.every(o => !o.layers.isEnabled(2)))
  }
  assert.ok(mirrorOnly > 0)
})

test('moving only the sun reuses the visible instance buffers', () => {
  const scene = new Scene()
  const { update } = populate(scene, meshes)
  // Look across the woods so the preset change moves trees between batches.
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  camera.position.copy(flight.position)
  camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
  const buffers = []
  scene.traverse(mesh => {
    if (mesh.isInstancedMesh) buffers.push(mesh.instanceMatrix)
  })
  const versions = () => buffers.map(buffer => buffer.version)
  update(camera, 1)
  const initial = versions()
  update(camera, 1, new Vector3(-1, 0, 1).normalize())
  assert.deepEqual(versions(), initial)
  update(camera, .5)
  assert.notDeepEqual(versions(), initial)
})

function checkProjection(camera, sun, tip, ground) {
  const foot = tip.clone().addScaledVector(sun, (ground - tip.z) / sun.z)
  const a = tip.clone().project(camera)
  const b = foot.project(camera)
  // The caster and its shadow must land on the same texel, in depth order.
  assert.ok(Math.hypot(a.x - b.x, a.y - b.y) < 1e-6)
  assert.ok(Math.abs(a.x) < 1 && Math.abs(a.y) < 1)
  assert.ok(-1 < a.z && a.z < b.z && b.z < 1, 'shadow clipped before reaching the ground')
}

test('both shadow maps project along the sky direction all the way to the ground', () => {
  const { lemur } = populate(new Scene(), meshes)
  const { world, local } = shadowCameras(lemur.mesh.position)
  const sun = new Vector3(...daylight.sunDirection)
  checkProjection(world, sun, new Vector3(0, 1.142, 3), 1.78) // Bridge post and deck
  for (const pose of lemur.poses) {
    lemur.animate(0, pose)
    lemur.mesh.geometry.computeBoundingBox()
    const tip = lemur.mesh.position.clone()
    tip.z += lemur.mesh.geometry.boundingBox.max.z
    checkProjection(world, sun, tip, 0)
    checkProjection(local, sun, tip, 0)
    // The warriors reach wider than the other poses. Keep fingertips and tail in the lemur's own map.
    const { position } = lemur.mesh.geometry.attributes
    for (let i = 0; i < position.count; i++) {
      const { x, y } = new Vector3().fromBufferAttribute(position, i).applyMatrix4(lemur.mesh.matrix).project(local)
      assert.ok(Math.max(Math.abs(x), Math.abs(y)) < .98, `${pose} leaves the shadow map`)
    }
  }
})

test('re-aiming the light keeps both shadow maps aligned across the flying area', () => {
  const { lemur } = populate(new Scene(), meshes.filter(m => m.yoga))
  const { world, local, aim } = shadowCameras(lemur.mesh.position)
  const tip = lemur.mesh.position.clone()
  tip.z += 3.4
  for (const sun of [new Vector3(1, 0, .04), new Vector3(-1, -1, 1), new Vector3(0, 1, 5), new Vector3(0, 0, 1)]) {
    sun.normalize()
    aim(sun)
    checkProjection(world, sun, tip, 0)
    checkProjection(local, sun, tip, 0)
    for (let i = 0; i < 360; i += 5) {
      const bearing = i * Math.PI / 180
      for (const z of [-4, bounds.ceiling]) {
        const point = new Vector3(bounds.east * Math.cos(bearing), bounds.north * Math.sin(bearing), 0)
          .multiplyScalar(edge(bearing)).setZ(z).project(world)
        assert.ok(point.toArray().every(v => Math.abs(v) < 1), 'clipped at bearing ' + i)
      }
    }
  }
})

test('the yoga loop and held poses keep breathing, blinking and ground clearance', () => {
  const { lemur } = populate(new Scene(), meshes)
  const { mesh, poses } = lemur
  const { geometry, position: origin } = mesh
  const { position, normal } = geometry.attributes
  assert.deepEqual(poses, ['Mountain', 'Upward salute', 'Bend left', 'Bend right', 'Tree', 'Chair',
    'Lotus', 'Warrior I', 'Warrior II'])
  function height(time, pose) {
    lemur.animate(time, pose)
    geometry.computeBoundingBox()
    assert.ok(Math.abs(geometry.boundingBox.min.z) < .01)
    return geometry.boundingBox.max.z
  }
  const standing = height(0)
  assert.ok(standing > 2.95 && standing < 3.05)
  const start = position.array.slice()
  assert.ok(height(69 / 24) > standing + .2)
  assert.ok(height(420 / 24) < 1.8)
  height(35)
  assert.deepEqual(position.array, start)
  const outlines = poses.map(pose => {
    const top = height(0, pose)
    const { min, max } = geometry.boundingBox
    return [min.x, max.x, top]
  })
  for (const [i, a] of outlines.entries()) {
    for (const [j, b] of outlines.slice(0, i).entries()) {
      assert.ok(a.some((v, k) => Math.abs(v - b[k]) > .04), `${poses[i]} looks like ${poses[j]}`)
    }
  }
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

function standingSoles(position) {
  // Identify contacts in Mountain, excluding the low curl of the tail.
  const soles = [[], []]
  for (let i = 0; i < position.count; i++) {
    const x = position.getX(i)
    if (Math.abs(x) < .4 && position.getZ(i) < .002) soles[x < 0 ? 0 : 1].push(i)
  }
  assert.ok(soles.every(sole => sole.length))
  return soles
}

test('the interpolated limbs keep their facets and the supporting foot holds still through every step', () => {
  const source = meshes.find(m => m.yoga)
  const { lemur } = populate(new Scene(), [source])
  const { position, normal } = lemur.mesh.geometry.attributes
  const { period, fps, step, poses, indices, gaze } = source.yoga
  lemur.animate(0)
  const soles = standingSoles(position)
  const vertices = Array.from({ length: position.count }, (_, i) => i)
  const head = new Set(gaze.head)
  const body = vertices.filter(i => i % 3 === 0 && !head.has(indices[i]))
  const seat = gaze.frames[poses.Lotus / step][2]
  let previous
  for (let f = 0; f < period; f++) {
    lemur.animate(f / fps)
    const feet = soles.map(sole => sole.map(i => new Vector3().fromBufferAttribute(position, i)))
    // The feet are free to cross while seated. Otherwise one of them carries the weight.
    const seated = gaze.frames[Math.floor(f / step)][2] < seat + .2
    let planted = 0
    feet.forEach((sole, side) => {
      assert.ok(sole.every(p => p.z > -.002), `sole below the shelf at frame ${f + 1}`)
      const contacts = sole.filter((p, i) => p.z < .002 && (!previous || previous[side][i].z < .002))
      if (contacts.length) planted++
      if (previous && !seated) sole.forEach((p, i) => {
        const q = previous[side][i]
        if (p.z < .002 && q.z < .002) assert.ok(Math.hypot(p.x - q.x, p.y - q.y) < .004, `foot slides at frame ${f + 1}`)
      })
    })
    assert.ok(seated || planted, `airborne at frame ${f + 1}`)
    previous = feet
    for (const i of body) {
      const length = normal.getX(i) ** 2 + normal.getY(i) ** 2 + normal.getZ(i) ** 2
      assert.ok(length > .99 && length < 1.01, `collapsed face at frame ${f + 1}, vertex ${i}`)
    }
  }
})

// Every finger is a separate closed surface of 26 points: a pole inside the palm, rings at the base,
// both knuckles and the pad, then the tip. Return them from thumb to little finger, left hand first.
function findFingers(indices) {
  const parent = Array.from({ length: Math.max(...indices) + 1 }, (_, i) => i)
  const root = i => {
    while (parent[i] !== i) i = parent[i] = parent[parent[i]]
    return i
  }
  const corner = []
  indices.forEach((v, i) => {
    corner[v] = i
    parent[root(v)] = root(indices[i - i % 3])
  })
  const parts = Map.groupBy(parent.keys(), root)
  const fingers = [...parts.values()].filter(part => part.length === 26)
  assert.equal(fingers.length, 10)
  return [fingers.slice(0, 5), fingers.slice(5)].map(hand => hand.map(points => ({
    corners: points.map(v => corner[v]),
    faces: [...indices.keys()].filter(i => i % 3 === 0 && points.includes(indices[i])),
  })))
}

test('the fingers open in the standing poses, close into a loop for Lotus and never collapse or cross', () => {
  const source = meshes.find(m => m.yoga)
  const { lemur } = populate(new Scene(), [source])
  const { position } = lemur.mesh.geometry.attributes
  const { period, fps, poses, indices } = source.yoga
  const hands = findFingers(indices)
  const at = i => new Vector3().fromBufferAttribute(position, i)
  function measure({ corners, faces }) {
    const points = corners.map(at)
    const rings = [1, 7, 13, 19].map(i => points.slice(i, i + 6))
    const joints = rings.map(ring => ring.reduce((sum, p) => sum.add(p), new Vector3()).divideScalar(6))
    const radii = rings.map((ring, i) => Math.min(...ring.map(p => p.distanceTo(joints[i]))))
    const line = [...joints, points[25]]
    const bones = line.slice(1).map((p, i) => new Line3(line[i], p))
    const surface = () => faces.map(i => new Triangle(at(i), at(i + 1), at(i + 2)))
    return { points, tip: points[25], surface, radii, bones, lengths: bones.map(b => b.distance()) }
  }
  const nearest = new Vector3()
  // Distance between the center lines of two fingers.
  const apart = (a, b) => Math.min(...[[a, b], [b, a]].flatMap(([from, to]) => from.bones.flatMap(({ start, end }) =>
    [0, .25, .5, .75, 1].flatMap(t => {
      const p = start.clone().lerp(end, t)
      return to.bones.map(bone => bone.closestPointToPoint(p, true, nearest).distanceTo(p))
    }))))
  // Exact tests for the thumb and index finger, which meet.
  const gap = (a, b) => Math.min(...[[a, b], [b, a]].flatMap(([from, to]) => {
    const faces = to.surface()
    return from.points.flatMap(p => faces.map(face => face.closestPointToPoint(p, nearest).distanceTo(p)))
  }))
  const ray = new Ray()
  const cross = (a, b) => [[a, b], [b, a]].some(([from, to]) => {
    const faces = to.surface()
    return from.surface().some(({ a, b, c }) => [[a, b], [b, c], [c, a]].some(([p, q]) => {
      ray.set(p, q.clone().sub(p).normalize())
      return faces.some(f => ray.intersectTriangle(f.a, f.b, f.c, false, nearest) && nearest.distanceTo(p) < p.distanceTo(q))
    }))
  })
  const curl = ({ bones }) => bones[0].delta(new Vector3()).angleTo(bones[2].delta(nearest)) * 180 / Math.PI
  lemur.animate(0)
  const relaxed = hands.map(hand => hand.map(measure))
  for (let f = 0; f < period; f++) {
    lemur.animate(f / fps)
    hands.forEach((parts, side) => {
      const hand = parts.map(measure)
      hand.forEach((finger, i) => {
        for (const key of ['radii', 'lengths']) finger[key].forEach((v, j) => {
          // Blending between samples shortens a finger by up to 3% while the arm swings.
          const change = v / relaxed[side][i][key][j]
          assert.ok(change > .95 && change < 1.05, `finger ${i} on hand ${side} loses its shape at frame ${f + 1}`)
        })
        hand.slice(0, i).forEach((other, j) => assert.ok(i === 1 ? apart(finger, other) > .05 || !cross(finger, other) : apart(finger, other) > .035,
          `fingers ${j} and ${i} on hand ${side} cross at frame ${f + 1}`))
      })
      // The loops stay closed while Flight holds at Lotus Point.
      if (f >= poses.Lotus && f <= poses.Lotus + 30) assert.ok(gap(hand[0], hand[1]) < .002, `loop open at frame ${f + 1}`)
    })
  }
  for (const pose of lemur.poses) {
    lemur.animate(0, pose)
    for (const hand of hands) {
      const [thumb, index, ...rest] = hand.map(measure)
      if (pose === 'Lotus') {
        assert.ok(gap(thumb, index) < .002 && curl(index) > 70, pose)
        // Look through the loop.
        const middle = [thumb, index].flatMap(f => [f.bones[1].start, f.bones[1].end]).reduce((sum, p) => sum.add(p), new Vector3()).divideScalar(4)
        assert.ok([thumb, index].every(f => f.surface().every(face => face.closestPointToPoint(middle, nearest).distanceTo(middle) > .02)))
      } else {
        assert.ok(thumb.tip.distanceTo(index.tip) > .1 && [index, ...rest].every(finger => curl(finger) < 50), pose)
      }
    }
  }
})

function observeLemur() {
  // Each observation needs its own dynamic mesh, including the neutral reference.
  const source = meshes.find(m => m.yoga)
  const { lemur, update } = populate(new Scene(), [{ ...source, geometry: source.geometry.clone() }])
  const camera = new PerspectiveCamera()
  const { position } = lemur.mesh.geometry.attributes
  lemur.animate(0)
  // Follow both cheeks and a catchlight on the rendered mesh. Measuring
  // across the face isolates eye travel from the turn of the whole head.
  // The ears turn by themselves.
  const point = i => new Vector3().fromBufferAttribute(position, i)
  const vertices = Array.from({ length: position.count }, (_, i) => i)
  const { indices, gaze, ears } = source.yoga
  const head = new Set(gaze.head).difference(new Set(ears.flatMap(ear => ear.vertices)))
  const eyes = new Set(gaze.eyes.map(([i]) => i))
  const face = vertices.filter(i => head.has(indices[i]))
  const left = face.reduce((a, b) => position.getX(a) < position.getX(b) ? a : b)
  const right = face.reduce((a, b) => position.getX(a) > position.getX(b) ? a : b)
  const front = (a, b) => position.getY(a) < position.getY(b) ? a : b
  const glint = face.filter(i => eyes.has(indices[i])).reduce(front)
  const offset = position.getX(glint) - position.getX(left)
  const nose = face.reduce(front)
  const noseRadius = point(nose).distanceTo(new Vector3().fromArray(gaze.frames[0]))
  const foot = standingSoles(position)[0][0]
  function move(x, y, z) {
    camera.position.copy(lemur.mesh.position).add(new Vector3(x, y, z))
    update(camera, 1)
  }
  function sample(seconds, pose) {
    lemur.animate(seconds, pose)
    const across = point(right).sub(point(left)).normalize()
    return {
      yaw: Math.atan2(across.y, across.x) * 180 / Math.PI,
      eye: point(glint).sub(point(left)).dot(across) - offset,
      nose: point(nose), foot: point(foot),
    }
  }
  return { move, sample, noseRadius }
}

test('nearby flight leads with the eyes and eases the head through a comfortable arc', () => {
  const { move, sample } = observeLemur()
  let frame = 0, yaw = 0
  function watch(x, y, count) {
    move(x, y, 2.74)
    let current
    for (let i = 0; i < count; i++) {
      current = sample(++frame / 60, 'Mountain')
      assert.ok(Math.abs(current.yaw - yaw) <= 55.01 / 60, `turn rate at frame ${frame}`)
      yaw = current.yaw
    }
    return current
  }
  // Approach at eye level, off-axis so the turn is measurable at the boundary.
  const approach = d => watch(.6 * d, -.8 * d - .012, 60)
  const outside = approach(20.1)
  assert.ok(Math.abs(outside.yaw) < .01 && Math.abs(outside.eye) < .00001)
  const entering = approach(19)
  assert.ok(entering.yaw > .2 && entering.yaw < 1 && entering.eye > .0001, '19 m')
  const glance = watch(5, -4, 4)
  assert.ok(glance.eye > .003 && glance.eye < .01)
  assert.ok(glance.yaw > 0 && glance.yaw < 6)
  const near = watch(5, -4, 68)
  assert.ok(near.yaw > 25 && near.yaw <= 30)
  const opposite = watch(-5, -4, 96)
  assert.ok(opposite.yaw < -25 && opposite.yaw >= -30)
  assert.ok(opposite.eye < -.003 && opposite.eye > -.01)
  const leaving = watch(-16, -13, 1)
  assert.ok(leaving.yaw < -14)
  const far = watch(-16, -13, 119)
  assert.ok(Math.abs(far.yaw) < .01 && Math.abs(far.eye) < .00001)
  assert.ok(Math.abs(watch(3, 4, 60).yaw) < .01)
})

test('a slow strafe keeps the eyes and head tracking through every frame of the yoga flow', () => {
  const neutral = observeLemur(), watching = observeLemur()
  const { period, fps, step, poses, blink, gaze: { frames, eyeHeight } } = meshes.find(m => m.yoga).yoga
  // A longer muzzle travels farther under the same 30 degree head turn.
  const maxTravel = 2 * neutral.noseRadius * Math.sin(Math.PI / 12)
  let previous
  for (let i = 0; i <= period; i++) {
    const t = (period + i) / fps // Resume after a pause and cross the loop boundary.
    const x = 4 * Math.sin(2 * Math.PI * i / period)
    watching.move(x, -5, 3.8)
    // The warriors look along the front leg, so measure from where the head points.
    const head = frames[Math.floor(i / step) % frames.length]
    const level = new Quaternion(...head.slice(3)).invert()
    const aim = new Vector3(x, -5, 3.8).sub(new Vector3(...head)).applyQuaternion(level)
    aim.y -= eyeHeight
    const yaw = Math.atan2(aim.x, aim.z)
    const rest = neutral.sample(t), gaze = watching.sample(t)
    const turn = gaze.nose.sub(rest.nose)
    const eye = gaze.eye - rest.eye
    assert.deepEqual(gaze.foot, rest.foot)
    assert.ok(turn.length() <= maxTravel && Math.abs(eye) < .009, `limits at frame ${i + 1}`)
    if (previous) assert.ok(turn.distanceTo(previous) < .01, `jump at frame ${i + 1}`)
    if (Math.abs(yaw) > .42 && aim.z > .5 * aim.length()) {
      assert.ok(Math.sign(yaw) * turn.clone().applyQuaternion(level).x > .04, `nose at frame ${i + 1}`)
      if (!blink[i % period]) assert.ok(Math.sign(yaw) * eye > .002, `eyes at frame ${i + 1}`)
    }
    if (blink[i % period] === 1) assert.ok(Math.abs(eye) < .00001, 'eyes close completely')
    if (i === poses.Lotus) assert.ok(turn.z > .025, 'looks up from Lotus')
    previous = turn
  }
})

test('each ear flicks and turns by itself in the flow and every hold, rooted in the fur', () => {
  const source = meshes.find(m => m.yoga)
  const { period, fps, poses, indices, gaze, ears } = source.yoga
  // Compare with the same lemur holding its ears still.
  const [moving, still] = [ears, []].map(ears => {
    const { lemur, update } = populate(new Scene(), [{ ...source, geometry: source.geometry.clone(), yoga: { ...source.yoga, ears } }])
    const camera = new PerspectiveCamera()
    const { position } = lemur.mesh.geometry.attributes
    return { position, at: i => new Vector3().fromBufferAttribute(position, i), show(seconds, pose, x) {
      camera.position.copy(lemur.mesh.position).add(new Vector3(x, -5, 3.8))
      update(camera, 1)
      lemur.animate(seconds, pose)
    } }
  })
  const owner = new Map(ears.flatMap(({ vertices }, side) => vertices.map(v => [v, side])))
  const head = new Set(gaze.head)
  const corners = Array.from(indices.keys())
  const others = corners.filter(i => !owner.has(indices[i]))
  const parts = ears.map(({ vertices }) => vertices.map(v => indices.indexOf(v)))
  const skull = others.filter(i => i % 3 === 0 && head.has(indices[i]))
  assert.deepEqual(parts.map(part => part.length), [20, 20])
  const travel = () => parts.map(part => Math.max(...part.map(i => moving.at(i).distanceTo(still.at(i)))))
  const ray = new Ray(), hit = new Vector3()
  function buried(lemur) {
    const faces = skull.map(i => [lemur.at(i), lemur.at(i + 1), lemur.at(i + 2)])
    ray.direction.set(.123, .456, .8815).normalize()
    return parts.flat().map(i => {
      ray.origin.copy(lemur.at(i))
      return faces.filter(([a, b, c]) => ray.intersectTriangle(a, b, c, false, hit)).length % 2 === 1
    })
  }

  const flow = []
  for (let f = 0; f <= period; f++) {
    const x = 4 * Math.sin(2 * Math.PI * f / period)
    for (const lemur of [moving, still]) lemur.show((period + f) / fps, '', x)
    // Gaze, blinks and breath carry on underneath.
    assert.ok(others.every(i => [0, 1, 2].every(k => moving.position.array[3 * i + k] === still.position.array[3 * i + k])), `frame ${f + 1}`)
    const now = travel()
    if (f) now.forEach((d, side) => assert.ok(Math.abs(d - flow[f - 1][side]) < .08, `ear ${side} jumps at frame ${f + 1}`))
    if (Math.max(...now) > .02 && f % 3 === 0) {
      const inside = buried(still)
      assert.equal(inside.filter(Boolean).length, 10)
      assert.deepEqual(buried(moving), inside, `ear through head at frame ${f + 1}`)
    }
    flow.push(now)
  }
  assert.ok(Math.max(...flow[0], ...flow[period]) < 1e-6, 'rests across the loop')
  const only = side => flow.filter(now => now[side] > .01 && now[1 - side] < 1e-6).length
  assert.ok(only(0) > 100 && only(1) > 100)
  for (const side of [0, 1]) {
    const reach = Math.max(...flow.map(now => now[side]))
    assert.ok(reach > .07 && reach < .15, `ear ${side} moves ${reach} m`)
  }
  assert.ok(flow.filter(now => Math.max(...now) < 1e-6).length > .3 * period)

  // A change of pose never interrupts an ear, wherever the viewer is.
  const busy = flow.flatMap((now, f) => f % 5 === 0 && Math.max(...now) > .01 ? [f] : [])
  for (const [k, pose] of Object.keys(poses).entries()) {
    for (const f of busy) {
      for (const lemur of [moving, still]) lemur.show((3 * period + f) / fps, pose, k % 2 ? 4 : -4)
      travel().forEach((d, side) => assert.ok(Math.abs(d - flow[f][side]) < .001, `ear ${side} in ${pose} at frame ${f + 1}`))
    }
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
  lemur.animate(420 / 24)
  assert.ok(position.array.some((v, i) => Math.abs(v - standing[i]) > 1), 'settled into Lotus')
  assert.ok(lemur.animate(35))
  assert.deepEqual(position.array, standing)

  camera.rotateY(Math.PI)
  update(camera, 1)
  assert.equal(lemur.animate(420 / 24), false)
  assert.deepEqual(position.array, standing)

  // From above the lake the figure is behind us, but its shadow is in view.
  camera.position.copy(origin).add(new Vector3(-4, -56, 12))
  camera.lookAt(origin.clone().add(new Vector3(-5, -69, 0)))
  update(camera, 1)
  assert.ok(lemur.animate(420 / 24), 'visible shadow keeps moving')

  // Stay over the lake and turn the sun. Only the long southerly shadow
  // reaches this view, even though the figure itself never moves into it.
  update(camera, 1, new Vector3(0, -1, .045).normalize())
  assert.equal(lemur.animate(11), false)
  update(camera, 1, new Vector3(0, 1, .045).normalize())
  assert.ok(lemur.animate(12))
  update(camera, 1, new Vector3(0, -1, 0))
  assert.equal(lemur.animate(13), false, 'horizontal light from the south casts away from the lake')
  update(camera, 1, new Vector3(0, 1, 0))
  assert.ok(lemur.animate(35))
})

test('ambient occlusion varies across static prop corners and leaves moving meshes clear', () => {
  for (const prefix of ["Woodcutter's Bend |", 'Mossy clay roof', 'Porch,', 'Lakeview Bench |']) {
    const { geometry } = meshes.find(m => m.name.startsWith(prefix))
    const { occlusion, position } = geometry.attributes
    assert.equal(occlusion.count, position.count)
    assert.ok(occlusion.normalized)
    assert.ok(occlusion.array.some(value => value === 0), prefix)
    assert.ok(occlusion.array.some(value => value > 128), prefix)
    assert.ok(occlusion.array.some((value, i, a) => i % 3 && value !== a[i - 1]), prefix)
  }
  for (const mesh of meshes) {
    if (mesh.cascade || mesh.yoga || mesh.instances > 1 || mesh.waterVertices) {
      assert.ok(!mesh.geometry.attributes.occlusion.array.some(Boolean), mesh.name)
    }
  }
})

test('rim lighting follows the animals and fire ring without lighting neighboring props', () => {
  const { lemur, herd, lakeside } = populate(new Scene(), meshes)
  const marked = meshes.filter(m => m.rim)
  assert.deepEqual(marked.map(m => m.name.split(' |')[0]).sort(),
    ['Bell Meadow', 'Ember Cove', 'Highland', 'Lakeview', 'Lemur'])
  const n = new Vector3()
  for (const { name, geometry } of marked) {
    const { rim, pigment } = geometry.attributes
    let lit = 0
    for (let i = 0; i < rim.count; i++) {
      if (!rim.getW(i)) continue
      lit++
      assert.equal(rim.getW(i) < 0, name.startsWith('Ember Cove'), name)
      assert.equal(pigment.getW(i), 0, name)
      assert.ok(Math.abs(n.fromBufferAttribute(rim, i).length() - 1) < .01, name)
    }
    assert.ok(lit > 0 && lit < rim.count, name)
  }
  for (const actor of [lemur, herd, lakeside]) {
    const { rim } = actor.mesh.geometry.attributes
    actor.animate(0)
    const before = rim.array.slice()
    actor.animate(1.5)
    let changed = false
    for (let i = 0; i < rim.count; i++) {
      assert.equal(rim.array[4 * i + 3], before[4 * i + 3])
      if (rim.getW(i) && rim.array[4 * i] !== before[4 * i]) changed = true
    }
    assert.ok(changed, actor.mesh.name)
  }
})

test('North Pass ridge light fades across facets and stays flat within each triangle', () => {
  const { position, pigment } = meshes.find(m => m.name.startsWith('Watershed')).geometry.attributes
  const levels = new Set()
  for (let i = 0; i < position.count; i += 3) {
    if (position.getY(i) < 200 || position.getZ(i) < 15) continue
    const strength = pigment.getW(i)
    assert.equal(pigment.getW(i + 1), strength)
    assert.equal(pigment.getW(i + 2), strength)
    levels.add(strength)
  }
  assert.ok(levels.has(0) && Math.max(...levels) > .4 && levels.size > 10)
})

test('night lights follow the glass into world space and cover both sides of cell boundaries', () => {
  const sources = meshes.filter(m => m.lamps)
  const areas = [
    ['Amber glass', 15], ['Juniper crossing', 6], ['Well', 1], ['Split rail', 13],
    ['Footpath', 14], ['East jetty', 2], ['Lakeview Landing', 2], ['Cart track', 5],
    ['Lakeview | cat', 10], ['Woodlot', 1], ['Mine | timber', 1],
  ]
  assert.equal(sources.length, areas.length)
  for (const [prefix, count] of areas) {
    assert.equal(sources.find(m => m.name.startsWith(prefix))?.lamps.length, count, prefix)
  }
  const { texture, bounds } = lampGrid(meshes)
  const { data, width } = texture.image
  for (const { lamps, name, geometry, matrices } of sources) {
    const { pigment, position } = geometry.attributes
    const glass = []
    for (let i = 0; i < pigment.count; i++) {
      if (pigment.getW(i)) glass.push(new Vector3().fromBufferAttribute(position, i))
    }
    for (const [x, y, z, power, r, g, b, focus] of lamps) {
      const p = new Vector3(x, y, z)
      const reach = name === 'Amber glass' ? 1.1 : .23
      assert.ok(power > 0 && glass.some(v => v.distanceTo(p) < reach), name)
      p.applyMatrix4(new Matrix4().fromArray(matrices))
      for (const [dx, dy] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const column = Math.floor(p.x / lampRadius + dx) - bounds.x
        const row = Math.floor(p.y / lampRadius + dy) - bounds.y
        const offset = (row * bounds.z + column) * width * 4
        const cells = data.subarray(offset, offset + width * 4)
        assert.ok(cells.some((v, i) => i % 8 === 0 && v === Math.fround(p.x) &&
          cells[i+1] === Math.fround(p.y) && cells[i+2] === Math.fround(p.z) &&
          cells[i+3] === Math.fround(power) &&
          [r, g, b, focus].every((v, j) => cells[i+4+j] === Math.fround(v))), name)
      }
    }
  }
})

test('the string lights at the bench cast nine colors that match their glass', () => {
  const { lamps, geometry: { attributes: { position, pigment } } } = meshes.find(m => m.name.startsWith('Lakeview | cat'))
  const bulbs = lamps.slice(1)
  assert.equal(new Set(bulbs.map(l => l.slice(4, 7).join())).size, 9)
  for (const [x, y, z, , ...light] of bulbs) {
    assert.ok(light.pop() > 0)
    let near = Infinity, glass
    for (let i = 0; i < position.count; i++) {
      const d = Math.hypot(position.getX(i) - x, position.getY(i) - y, position.getZ(i) - z)
      if (pigment.getW(i) && d < near) [near, glass] = [d, [pigment.getX(i), pigment.getY(i), pigment.getZ(i)]]
    }
    assert.equal(glass.indexOf(Math.max(...glass)), light.indexOf(Math.max(...light)), String(glass))
  }
})

test('only cloud, smoke and summit emissions switch off at night, even where lamps share their strength', () => {
  const daylight = new Set()
  const local = new Set()
  for (const { name, geometry } of meshes) {
    const { pigment, bakedSun } = geometry.attributes
    for (let i = 0; i < pigment.count; i += 3) {
      if (!pigment.getW(i)) continue
      if (bakedSun.getX(i)) daylight.add(name)
      else local.add(name)
    }
  }
  assert.equal(daylight.size, 11)
  for (const name of daylight) assert.match(name, /^(Watershed|Cumulus|Cottage) /)
  for (const prefix of ['Amber glass', 'Mine', 'Honey Hill', 'Ember Cove', 'Campfire', 'Woodlot', 'Lakeview']) {
    assert.ok([...local].some(name => name.startsWith(prefix)), prefix)
  }
})

test('the mine at the end of the west lane has a glowing lantern and lamplit walls', () => {
  const [frame, lantern] = ['timber', 'lantern'].map(part => meshes.find(m => m.name.startsWith('Mine | ' + part)))
  assert.deepEqual(frame.matrices, lantern.matrices)
  assert.ok(Math.hypot(frame.matrices[12] + 195, frame.matrices[13] + 104) < .01)
  const emission = ({ geometry: { attributes: { pigment } } }) =>
    new Set(Array.from({ length: pigment.count }, (_, i) => pigment.array[4 * i + 3]))
  assert.deepEqual([...emission(lantern)], [208])
  assert.deepEqual([...emission(frame)].sort((a, b) => a - b), [0, 40, 208])
  assert.ok(emission(meshes.find(m => m.name.startsWith('Watershed'))).has(40))
})

test('the South Tarn view includes the animated falls, with a looping drop and splash', () => {
  const { falls, update } = populate(new Scene(), meshes)
  const flight = new Flight(grid)
  flight.visit(landmarks.find(place => place.name === 'South Tarn'))
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  camera.position.copy(flight.position)
  camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
  update(camera, 1)
  assert.ok(falls.mesh.visible)
  const { position, normal } = falls.mesh.geometry.attributes
  const { fps, period } = meshes.find(m => m.name.startsWith('Waterfall')).cascade
  falls.animate(0)
  const start = position.array.slice()
  const previous = start.slice()
  const point = new Vector3()
  for (let frame = 1; frame <= period; frame++) {
    falls.animate(frame / fps)
    let drop = false, splash = false
    for (let i = 0; i < position.count; i++) {
      assert.ok(point.fromBufferAttribute(normal, i).lengthSq() > .99)
      point.fromBufferAttribute(position, i).applyMatrix4(falls.mesh.matrix)
      assert.ok(minimumAltitude(grid, point.x, point.y) > point.z + .5)
      const z = previous[3 * i + 2]
      if (z > 2 && z < 8 && point.z < z - .2) drop = true
      if (z < .8 && point.z > z + .04) splash = true
    }
    assert.ok(drop && splash, `waterfall frame ${frame}`)
    previous.set(position.array)
  }
  assert.deepEqual(position.array, start)
  falls.animate(70)
  assert.deepEqual(position.array, start)
})

test('the river runs from beyond the ridge to the falls, loops and hides when out of view', () => {
  const { river, falls, update } = populate(new Scene(), meshes)
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  const look = ({ eye, aim }) => {
    flight.visit({ eye, aim })
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, 1)
  }
  look(landmarks.find(place => place.name === "Woodcutter's Bend"))
  assert.ok(!river.mesh.visible)
  look({ eye: [6, -164, 33], aim: [-86, -126, 15] })
  assert.ok(river.mesh.visible && falls.mesh.visible)

  const { position, normal } = river.mesh.geometry.attributes
  const { fps, period } = meshes.find(m => m.name.startsWith('River')).cascade
  const point = new Vector3()
  river.animate(0)
  const start = position.array.slice()
  for (let frame = 0; frame <= period; frame++) {
    river.animate(frame / fps)
    let west = Infinity, east = -Infinity, moved = 0
    for (let i = 0; i < position.count; i++) {
      assert.ok(point.fromBufferAttribute(normal, i).lengthSq() > .99, `flat triangle ${i} in frame ${frame}`)
      point.fromBufferAttribute(position, i).applyMatrix4(river.mesh.matrix)
      west = Math.min(west, point.x)
      east = Math.max(east, point.x)
      if (Math.abs(position.array[3 * i + 2] - start[3 * i + 2]) > .01) moved++
      if (point.x > -215) assert.ok(minimumAltitude(grid, point.x, point.y) > point.z + .5)
    }
    assert.ok(west < -bounds.east - 60 && east > -60)
    if (frame > 0 && frame < period) assert.ok(moved > position.count / 4, `river frame ${frame}`)
  }
  river.animate(70)
  assert.deepEqual(position.array, start)
})

test('the camera can skim the tarn and clears the lip, banks and rocks above the falls', () => {
  const ledge = meshes.find(m => m.name.startsWith('South Tarn |'))
  const site = new Matrix4().fromArray(ledge.matrices)
  const lip = new Vector3().setFromMatrixPosition(site)
  const point = new Vector3()
  const transform = new Matrix4()
  for (const m of meshes.filter(m => m === ledge || m.name.startsWith('Granite '))) {
    for (let i = 0; i < m.instances; i++) {
      transform.fromArray(m.matrices, i * 16)
      point.setFromMatrixPosition(transform)
      if (point.distanceTo(lip) > 25) continue
      const { position } = m.geometry.attributes
      for (let j = 0; j < position.count; j++) {
        point.fromBufferAttribute(position, j).applyMatrix4(transform)
        assert.ok(minimumAltitude(grid, point.x, point.y) > point.z + .5)
      }
    }
  }
  const flight = new Flight(grid)
  const eye = new Vector3(0, -22, 0).applyMatrix4(site)
  flight.visit({ eye: eye.toArray(), aim: lip.toArray() })
  assert.ok(flight.position.z < 1.5)
  flight.keys = new Set(['ShiftLeft', 'KeyW'])
  const local = site.clone().invert()
  for (let i = 0; i < 30; i++) {
    flight.advance(.05)
    point.copy(flight.position).applyMatrix4(local)
    if (Math.abs(point.y) < 1) assert.ok(point.z > 10)
    assert.ok(flight.speed <= 32.001)
  }
  assert.ok(point.y > 12 && point.z > 11)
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

test('windfalls, stumps and toadstools share the scenery draw and hide at a distance', () => {
  const finds = meshes.filter(m => m.name.startsWith('Woodland |'))
  assert.equal(finds.length, 3)
  const scene = new Scene()
  const { update } = populate(scene, meshes)
  const props = sceneryBatch(scene)
  const camera = new PerspectiveCamera()
  const shown = () => Array.from({ length: props.instanceCount }, (_, i) => props.getVisibleAt(i)).filter(Boolean).length
  camera.position.set(0, 0, 5000)
  update(camera, 1)
  const none = shown()
  for (const { matrices, instances } of finds) {
    assert.ok(instances > 20)
    camera.position.set(matrices[12], matrices[13], matrices[14] + 5)
    update(camera, 1)
    assert.ok(shown() > none)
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

test('the five new stops face their exported landmarks and keep the location label on approach', () => {
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(82, 390 / 844, .08, 1100)
  for (const name of ['Bell Meadow', "Woodcutter's Bend", 'Lakeview Bench', 'Ember Cove', 'Honey Hill']) {
    const place = landmarks.find(p => p.name === name)
    const prop = meshes.find(m => m.name.startsWith(name + ' |'))
    flight.visit(place)
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    camera.updateMatrixWorld()
    const center = prop.geometry.boundingSphere.center.clone().applyMatrix4(new Matrix4().fromArray(prop.matrices))
    assert.equal(locationName(center), name)
    assert.ok(center.project(camera).toArray().every(coord => Math.abs(coord) < 1), name)
  }
  const coals = meshes.find(m => m.name.startsWith('Ember Cove')).geometry.attributes.pigment
  assert.ok(coals.array.some((v, i) => i % 4 === 3 && v === 208))
  const honey = meshes.find(m => m.name.startsWith('Honey Hill')).geometry.attributes.pigment
  assert.ok(honey.array.some((v, i) => i % 4 === 3 && v === 40))
  const lantern = meshes.find(m => m.name.startsWith('Woodlot |')).geometry.attributes.pigment
  assert.ok(lantern.array.some((v, i) => i % 4 === 3 && v === 208))
  const bulbs = meshes.find(m => m.name.startsWith('Lakeview |')).geometry.attributes.pigment
  assert.ok(bulbs.array.some((v, i) => i % 4 === 3 && v === 208))
})

test('the campfire flickers within its stones in a seamless loop and rests out of view', () => {
  const { fire, update } = populate(new Scene(), meshes)
  const { fps, period } = meshes.find(m => m.name.startsWith('Campfire')).cascade
  assert.equal(70 * fps % period, 0)
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  function look(name) {
    flight.visit(landmarks.find(place => place.name === name))
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, 1)
  }
  look('Lotus Point')
  assert.ok(!fire.mesh.visible)
  look('Ember Cove')
  assert.ok(fire.mesh.visible)
  const { position, pigment } = fire.mesh.geometry.attributes
  assert.ok(pigment.array.every((v, i) => i % 4 !== 3 || v === 208))
  fire.animate(0)
  const start = position.array.slice()
  const previous = start.slice()
  for (let frame = 1; frame <= period; frame++) {
    fire.animate(frame / fps)
    let moved = 0
    for (let i = 0; i < position.array.length; i += 3) {
      const [x, y, z] = position.array.subarray(i, i + 3)
      if (z < 1.2) assert.ok(Math.hypot(x, y) < .95 && z > 0)
      moved = Math.max(moved, Math.abs(z - previous[i + 2]))
    }
    assert.ok(moved > .01, `campfire frame ${frame}`)
    previous.set(position.array)
  }
  assert.deepEqual(position.array, start)
})

test('bees fly on without jumping back when their loop restarts, and only near the hives', () => {
  const { bees, update } = populate(new Scene(), meshes)
  const { fps, period } = meshes.find(m => m.name.startsWith('Bees')).cascade
  assert.equal(70 * fps % period, 0)
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  function look(name) {
    flight.visit(landmarks.find(place => place.name === name))
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, 1)
  }
  look('Juniper Crossing')
  assert.ok(!bees.mesh.visible)
  look('Honey Hill')
  assert.ok(bees.mesh.visible)
  const { position } = bees.mesh.geometry.attributes
  // Half steps show whether the last frame blends towards the wrong bee.
  // Compare sorted corners across the restart, where the bees trade places.
  const sorted = () => Array.from({ length: position.count }, (_, i) =>
    [0, 1, 2].map(j => position.array[3 * i + j].toFixed(3)).join()).sort()
  bees.animate(0)
  const start = sorted()
  const previous = position.array.slice()
  for (let step = 1; step < 2 * period; step++) {
    bees.animate(step / 2 / fps)
    let moved = 0
    for (let i = 0; i < position.array.length; i += 3) {
      const p = position.array
      moved = Math.max(moved, Math.hypot(p[i] - previous[i], p[i + 1] - previous[i + 1], p[i + 2] - previous[i + 2]))
    }
    assert.ok(moved > .005 && moved < .13, `half frame ${step}: ${moved}`)
    previous.set(position.array)
  }
  const { samples, vertices, scale } = meshes.find(m => m.name.startsWith('Bees')).cascade
  const corners = frame => Array.from({ length: vertices }, (_, i) =>
    Array.from(samples.subarray(3 * (frame * vertices + i), 3 * (frame * vertices + i) + 3)))
  const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) <= .002 * scale)
  const first = corners(0)
  assert.ok(corners(period).every(p => first.some(q => near(p, q))))
  bees.animate(period / fps)
  assert.deepEqual(sorted(), start)
})

test('the cattle graze in a seamless loop, cast a shadow and rest out of view', () => {
  const { herd, landscape, update } = populate(new Scene(), meshes)
  const source = meshes.find(m => m.name.startsWith('Highland'))
  const { fps, period, samples, vertices, scale } = source.cascade
  assert.equal(70 * fps % period, 0)
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  function look(name) {
    flight.visit(landmarks.find(place => place.name === name))
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, 1)
  }
  look('Lotus Point')
  assert.ok(!herd.mesh.visible)
  look('Bell Meadow')
  assert.ok(herd.mesh.visible)
  // One merged caster holds every single prop. Look for the tip of a horn.
  const horn = new Vector3()
  const { position } = herd.mesh.geometry.attributes
  for (let i = 0, top = 0; i < position.count; i++) {
    if (position.getZ(i) > top && position.getX(i) < -1.9) {
      top = position.getZ(i)
      horn.fromBufferAttribute(position, i)
    }
  }
  horn.applyMatrix4(herd.mesh.matrix)
  const point = new Vector3()
  assert.ok(landscape.children.some(({ geometry: { attributes }, isInstancedMesh }) => {
    if (isInstancedMesh) return false
    for (let i = 0; i < attributes.position.count; i++) {
      if (point.fromBufferAttribute(attributes.position, i).distanceToSquared(horn) < 1e-6) return true
    }
    return false
  }))
  // The samples have been summed back into positions, ending where they began.
  const last = 3 * vertices * period
  for (let i = 0; i < 3 * vertices; i++) {
    assert.ok(Math.abs(samples[i] - samples[last + i]) <= 1)
    assert.ok(Math.abs(samples[last + i]) < 8 * scale)
  }
  herd.animate(0)
  const start = position.array.slice()
  const previous = start.slice()
  for (let step = 1; step <= 2 * period; step++) {
    herd.animate(step / 2 / fps)
    let moved = 0
    for (let i = 0; i < position.array.length; i++) moved = Math.max(moved, Math.abs(position.array[i] - previous[i]))
    assert.ok(moved > .005 && moved < .2, `half step ${step}: ${moved}`)
    previous.set(position.array)
  }
  assert.deepEqual(position.array, start)
})

test('the woodlot stirs in a seamless loop, stays near the shed and rests out of view', () => {
  const { woodlot, update } = populate(new Scene(), meshes)
  const { fps, period } = meshes.find(m => m.name.startsWith('Woodlot')).cascade
  assert.equal(70 * fps % period, 0)
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  function look(name) {
    flight.visit(landmarks.find(place => place.name === name))
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, 1)
  }
  look('Lotus Point')
  assert.ok(!woodlot.mesh.visible)
  look("Woodcutter's Bend")
  assert.ok(woodlot.mesh.visible)
  const { position, pigment } = woodlot.mesh.geometry.attributes
  woodlot.animate(0)
  const start = position.array.slice()
  const previous = start.slice()
  for (let step = 1; step <= 2 * period; step++) {
    woodlot.animate(step / 2 / fps)
    let swing = 0
    for (let i = 0; i < position.count; i++) {
      const [x, y, z] = position.array.subarray(3 * i, 3 * i + 3)
      assert.ok(Math.hypot(x, y) < 4 && z > 0 && z < 3.5, `half step ${step}`)
      // The glowing panes swing gently all the time.
      if (pigment.array[4 * i + 3]) {
        swing = Math.max(swing, Math.hypot(x - previous[3 * i], y - previous[3 * i + 1], z - previous[3 * i + 2]))
      }
    }
    assert.ok(swing > .0005 && swing < .03, `half step ${step}: ${swing}`)
    previous.set(position.array)
  }
  assert.deepEqual(position.array, start)
})

test('the bench lights sway in a seamless loop, stay over the terrace and rest out of view', () => {
  const { lakeside, update } = populate(new Scene(), meshes)
  const { fps, period } = meshes.find(m => m.name.startsWith('Lakeview |')).cascade
  assert.equal(70 * fps % period, 0)
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  function look(name) {
    flight.visit(landmarks.find(place => place.name === name))
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, 1)
  }
  look('Lotus Point')
  assert.ok(!lakeside.mesh.visible)
  look('Lakeview Bench')
  assert.ok(lakeside.mesh.visible)
  const { position, pigment } = lakeside.mesh.geometry.attributes
  lakeside.animate(0)
  const start = position.array.slice()
  const previous = start.slice()
  for (let step = 1; step <= 2 * period; step++) {
    lakeside.animate(step / 2 / fps)
    let swing = 0
    for (let i = 0; i < position.count; i++) {
      const [x, y, z] = position.array.subarray(3 * i, 3 * i + 3)
      assert.ok(Math.hypot(x, y) < 3.2 && z > .3 && z < 2.7, `half step ${step}`)
      // Bulbs, the lantern and fireflies glow. Something is always stirring.
      if (pigment.array[4 * i + 3]) {
        swing = Math.max(swing, Math.hypot(x - previous[3 * i], y - previous[3 * i + 1], z - previous[3 * i + 2]))
      }
    }
    assert.ok(swing > .0005 && swing < .05, `half step ${step}: ${swing}`)
    previous.set(position.array)
  }
  assert.deepEqual(position.array, start)
})

test('chimney smoke rises from the cottage in a seamless loop and rests out of view', () => {
  const scene = new Scene()
  const { smoke, update } = populate(scene, meshes)
  const { fps, period } = meshes.find(m => m.name.startsWith('Cottage |')).cascade
  assert.equal(70 * fps % period, 0)
  const flight = new Flight(grid)
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  function look(place) {
    flight.visit(place)
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    update(camera, 1)
  }
  look(landmarks.find(place => place.name === 'Lotus Point'))
  assert.ok(!smoke.mesh.visible)
  look({ eye: [14, -4, 6], aim: [17.5, 10, 6] })
  assert.ok(smoke.mesh.visible)
  const { position } = smoke.mesh.geometry.attributes
  // The puffs are drawn as one part of the shared scenery, so check that copy too.
  const batch = sceneryBatch(scene)
  const drawn = () => {
    const { array } = batch.geometry.attributes.position
    for (let id = 0; id < batch.instanceCount; id++) {
      const { vertexStart, vertexCount } = batch.getGeometryRangeAt(id)
      if (vertexCount !== position.count) continue
      if (position.array.every((v, i) => array[3 * vertexStart + i] === v)) return true
    }
    return false
  }
  smoke.animate(0)
  const start = position.array.slice()
  for (let step = 1; step <= 2 * period; step++) {
    smoke.animate(step / 2 / fps)
    let top = 0
    for (let i = 0; i < position.count; i++) {
      const [x, y, z] = position.array.subarray(3 * i, 3 * i + 3)
      assert.ok(Math.hypot(x - 2.9, y - 1) < 1.6 && z > 7.2 && z < 10.4, `half step ${step}`)
      top = Math.max(top, z)
    }
    assert.ok(top > 9, `half step ${step}: ${top}`)
    if (step % 40 === 0) assert.ok(drawn(), `half step ${step}`)
  }
  assert.deepEqual(position.array, start)
})

test('fish follow the Blender routes, circle at home or tour the whole valley, and hide at a distance', () => {
  const shoals = meshes.filter(m => m.swim)
  assert.equal(shoals.length, 8)
  const point = new Vector3()
  const matrix = new Matrix4()
  const tours = []
  for (const { name, swim, instances, matrices, cascade: { period, fps } } of shoals) {
    assert.equal(swim.length, instances)
    assert.equal(70 * fps % period, 0)
    swim.forEach((fish, i) => {
      // The exported transforms are Blender's own at frame 1.
      matrix.fromArray(matrices, 16 * i)
      const heading = locate(fish, 0, point)
      const [x, y, z] = matrix.elements.slice(12)
      assert.ok(Math.hypot(point.x - x, point.y - y, point.z - z) < .03, name)
      assert.ok((Math.cos(heading) * matrix.elements[0] + Math.sin(heading) * matrix.elements[1]) / fish.length > .995, name)
      if (fish.route.period > 70) return tours.push(fish)
      assert.ok(Math.abs(70 / fish.route.period - Math.round(70 / fish.route.period)) < 1e-6)
    })
  }
  assert.ok(tours.length > 30)
  const reach = [Infinity, -Infinity]
  const previous = new Vector3()
  for (let t = 0; t <= tours[0].route.period; t += .5) {
    locate(tours[0], t, point)
    if (t) assert.ok(point.distanceTo(previous) < .9, `jump at ${t} s`)
    previous.copy(point)
    reach[0] = Math.min(reach[0], point.y)
    reach[1] = Math.max(reach[1], point.y)
  }
  assert.ok(reach[0] < -165 && reach[1] > 165)
  // The traveling schools stay in a cluster and never trail out into a long chain.
  const schools = Map.groupBy(tours, fish => fish.phase)
  for (const [phase, school] of schools) if (school.length === 1) schools.delete(phase)
  assert.equal(schools.size, 4)
  for (const school of schools.values()) {
    for (let t = 0; t < school[0].route.period; t += 5) {
      const spots = school.map(fish => (locate(fish, t, point), point.clone()))
      const across = Math.max(...spots.flatMap(a => spots.map(b => a.distanceTo(b))))
      assert.ok(across < school.length * school[0].length, `${across.toFixed(1)} m across at ${t} s`)
    }
  }

  const scene = new Scene()
  const { fish, update } = populate(scene, meshes)
  const batch = sceneryBatch(scene)
  const shown = () => Array.from({ length: batch.instanceCount }, (_, i) => batch.getVisibleAt(i)).filter(Boolean).length
  const camera = new PerspectiveCamera(46, 16 / 9, .08, 1100)
  function look(height, pitch) {
    locate(tours[0], 12, point)
    camera.position.copy(point).setZ(height)
    camera.rotation.set(pitch, 0, 0)
    update(camera, 1)
    fish.animate(12, new Vector3(0, 0, 9999))
    const others = shown()
    fish.animate(12, camera.position)
    return shown() - others
  }
  assert.ok(look(4, 0) > 0, 'overhead')
  assert.equal(look(4, Math.PI), 0, 'behind the camera')
  assert.equal(look(250, 0), 0, 'too small to see')
})

test('the clearance grid allows low flight through the gate and along both trails', () => {
  for (const [x, y, ceiling] of trails) assert.ok(minimumAltitude(grid, x, y) < ceiling, [x, y].join())
})

test('every landmark has ground clearance and the flight ceiling clears the valley', () => {
  const flight = new Flight(grid)
  for (const place of landmarks) {
    flight.visit(place)
    assert.deepEqual(flight.position.toArray(), place.eye, place.name)
    assert.equal(locationName(flight.position), place.name)
  }
  const reach = (grid.size - 3) / 2 * grid.step
  for (let x = -reach; x <= reach; x += grid.step) {
    for (let y = -reach; y <= reach; y += grid.step) {
      if (outward(x, y) <= 1.01) {
        const z = minimumAltitude(grid, x, y)
        assert.ok(z >= 1 && z < bounds.ceiling)
      }
    }
  }
  assert.ok(minimumAltitude(grid, 17, 10) > 7)
  assert.ok(minimumAltitude(grid, -49, -6) > 13) // Above the woodshed ridge
  assert.ok(minimumAltitude(grid, 10, 110.5) > 3)
})

test('the west lane leads to the mine inside the boundary, which leaves the rest of the valley as it was', () => {
  const flight = new Flight(grid)
  const { matrices } = meshes.find(m => m.name.startsWith('Mine | timber'))
  const portal = new Matrix4().fromArray(matrices)
  const sill = new Vector3(2.6, 0, 0).applyMatrix4(portal)
  const eye = new Vector3(30, 0, 3).applyMatrix4(portal)
  flight.visit({ eye: eye.toArray(), aim: [sill.x, sill.y, eye.z] })
  flight.keys = new Set(['KeyW', 'KeyQ'])
  for (let i = 0; i < 2000 && flight.position.distanceTo(sill) > 5; i++) {
    flight.advance(1 / 60)
    assert.equal(flight.limit, '')
  }
  assert.ok(flight.position.distanceTo(sill) <= 5, 'reaches the threshold')
  assert.ok(flight.position.z - sill.z < 3.6, 'low enough to look in under the lintel')
  for (let i = 0; i < 360; i += 5) {
    const bearing = i * Math.PI / 180
    if (i < 175 || i > 245) assert.equal(edge(bearing), 1, `bearing ${i}`)
    else assert.ok(edge(bearing) >= 1 && edge(bearing) <= 1.16)
  }
})

test('restoring a view respects terrain clearance, the flight envelope and look limits', () => {
  const flight = new Flight(grid)
  flight.restore({ x: 17, y: 10, z: -5, heading: 4 * Math.PI, pitch: 2 })
  assert.equal(flight.position.z, minimumAltitude(grid, 17, 10))
  assert.equal(flight.heading, 0)
  assert.equal(flight.pitch, 1.53)
  flight.restore({ x: 0, y: -500, z: 500, heading: 1, pitch: -2 })
  assert.deepEqual(flight.position.toArray(), [0, -bounds.north, bounds.ceiling])
  assert.equal(flight.pitch, -1.53)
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
      assert.ok(outward(x, y) <= 1.000001)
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
  const view = new Frustum()
  // The mine has no pin, but the boundary takes in its porch. Look in and back along the lane.
  const porch = [-186, -102.4, 31]
  const visits = [
    { name: 'Mine', eye: porch, aim: [-195, -104, 29.5] },
    { name: 'Out from the mine', eye: porch, aim: [-150, -94, 27] },
  ]
  for (const place of [...landmarks, ...visits]) {
    flight.visit(place)
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    valley.update(camera, 1)
    // Take the most fish in view at any time during a tour of the valley.
    let shoal = 0
    let busiest = 0
    for (let t = 0; t < 840; t += 20) {
      valley.fish.animate(t, camera.position)
      const batch = sceneryBatch(scene)
      let n = 0
      for (let i = 0; i < batch.instanceCount; i++) if (batch.getVisibleAt(i)) n++
      if (n > shoal) [shoal, busiest] = [n, t]
    }
    valley.fish.animate(busiest, camera.position)
    view.setFromProjectionMatrix(new Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse))
    let draws = 0
    let triangles = 0
    // Loops out of view are hidden and cost nothing. The renderer skips the lemur the same way.
    scene.traverseVisible(obj => {
      if (!obj.isMesh || obj.count === 0) return
      if (obj.frustumCulled && !obj.isBatchedMesh && !view.intersectsObject(obj)) return
      draws++
      if (obj.isBatchedMesh) {
        // Upper bound before the renderer culls individual props and clouds.
        for (let i = 0; i < obj.instanceCount; i++) {
          if (obj.getVisibleAt(i)) triangles += obj.getGeometryRangeAt(obj.getGeometryIdAt(i)).count / 3
        }
        return
      }
      triangles += (obj.geometry.index ?? obj.geometry.attributes.position).count / 3 * (obj.count ?? 1)
    })
    t.diagnostic(`${place.name} ≤ ${draws} draws, ${triangles} triangles`)
    assert.ok(draws <= 58 && triangles < 450000)
  }
})
