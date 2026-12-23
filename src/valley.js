import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { initialSun, shadowRange } from './daylight.js'
import { createGaze } from './gaze.js'

// See landscape/model/export_web.py. Keep Blender axes throughout, including
// the camera and map. +X is east, +Y north, +Z up. One unit is one metre.
export function unpack(buffer) {
  const length = new DataView(buffer).getUint32(0, true)
  const { grid, meshes } = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, length)))
  let offset = 4 + length
  function read(Type, count) {
    const values = new Type(buffer, offset, count)
    offset += values.byteLength
    return values
  }
  function geometry(count, waterVertices) {
    const result = new THREE.BufferGeometry()
    const vertices = waterVertices || 3 * count
    if (waterVertices) result.setIndex(new THREE.BufferAttribute(read(Uint32Array, 3 * count), 1))
    result.setAttribute('position', new THREE.BufferAttribute(read(Float32Array, 3 * vertices), 3))
    const colors = new Uint32Array(vertices)
    if (waterVertices) {
      colors.fill(read(Uint32Array, 1)[0])
      for (const name of ['waveSin', 'waveCos']) {
        result.setAttribute(name, new THREE.BufferAttribute(read(Int8Array, 4 * vertices), 4, true))
      }
    } else {
      const faces = read(Uint32Array, count)
      for (let i = 0; i < count; i++) colors.fill(faces[i], 3 * i, 3 * i + 3)
      result.computeVertexNormals()
    }
    result.setAttribute('pigment', new THREE.BufferAttribute(new Uint8Array(colors.buffer), 4, true))
    result.computeBoundingSphere()
    return result
  }
  grid.heights = read(Uint16Array, grid.size ** 2)
  for (const mesh of meshes) {
    mesh.geometry = geometry(mesh.count, mesh.waterVertices)
    if (mesh.distant) mesh.low = geometry(mesh.distant)
    mesh.matrices = read(Float32Array, mesh.instances * 16)
    const motion = mesh.yoga ?? mesh.cascade
    if (motion) {
      const { vertices, period, step } = motion
      const samples = mesh.yoga ? 3 * period / step : period
      motion.indices = read(Uint32Array, 3 * mesh.count)
      motion.samples = read(Int16Array, 3 * vertices * samples)
    }
  }
  if (offset !== buffer.byteLength) throw new Error('Unexpected valley data size')
  return { grid, meshes }
}

// Expand shared animated points back into flat-shaded triangle buffers.
function movingMesh({ name, geometry, matrices }, { indices, vertices }, material) {
  const mesh = new THREE.Mesh(geometry, material)
  mesh.name = name
  mesh.applyMatrix4(new THREE.Matrix4().fromArray(matrices))
  mesh.matrixAutoUpdate = false
  const { position, normal } = geometry.attributes
  position.setUsage(THREE.DynamicDrawUsage)
  normal.setUsage(THREE.DynamicDrawUsage)
  const points = new Float32Array(vertices * 3)
  function apply() {
    for (let i = 0; i < indices.length; i++) {
      const j = indices[i] * 3
      position.setXYZ(i, points[j], points[j + 1], points[j + 2])
    }
    position.needsUpdate = true
    geometry.computeVertexNormals()
    geometry.computeBoundingSphere()
  }
  return { mesh, points, apply }
}

function waterfall(source, material) {
  const { mesh, points, apply } = movingMesh(source, source.cascade, material)
  const { period, fps, scale, samples } = source.cascade
  function animate(seconds) {
    const frame = seconds * fps % period
    const start = Math.floor(frame) * points.length
    const next = (start + points.length) % samples.length
    const mix = frame - Math.floor(frame)
    for (let i = 0; i < points.length; i++) {
      points[i] = THREE.MathUtils.lerp(samples[start + i], samples[next + i], mix) / scale
    }
    apply()
  }
  return { mesh, animate }
}

// Sample the Blender rig between keys, then layer breathing, blinking and
// gaze over that pose. Reuse the same flat-shaded buffers on every draw.
function character(source, material) {
  const { mesh, points, apply } = movingMesh(source, source.yoga, material)
  const { period, step, fps, poses, scale, samples } = source.yoga
  const width = points.length
  const track = createGaze(source.yoga.gaze)
  const local = mesh.matrix.clone().invert()
  const localEye = new THREE.Vector3()
  let viewer
  // Include the longest shadow down to water level, even if the last
  // frame drawn was seated and the lemur itself is outside the view.
  const radius = 4
  const end = new THREE.Vector3()
  const reach = new THREE.Box3()
  let active = true
  function cull(eye, frustum, sun) {
    viewer = localEye.copy(eye).applyMatrix4(local)
    // Horizontal rays reach the end of the shadow map before water level.
    const height = mesh.position.z + radius
    const distance = sun.z * shadowRange > height ? height / sun.z : shadowRange
    end.copy(mesh.position).addScaledVector(sun, -distance)
    reach.makeEmpty().expandByPoint(mesh.position).expandByPoint(end).expandByScalar(radius)
    // Keep nearby reflections moving even just outside the view.
    active = eye.distanceToSquared(mesh.position) < 55 ** 2 || frustum.intersectsBox(reach)
  }
  function weight(values, frame) {
    const i = Math.floor(frame)
    return THREE.MathUtils.lerp(values[i], values[(i + 1) % period], frame - i)
  }
  function animate(seconds, pose) {
    if (!active) return false
    const time = seconds * fps % period
    const inhale = weight(source.yoga.inhale, time)
    const blink = weight(source.yoga.blink, time)
    const frame = (poses[pose] ?? time) / step
    const mix = frame - Math.floor(frame)
    const start = Math.floor(frame) * width * 3
    const next = (start + width * 3) % samples.length
    for (let i = 0; i < width; i++) {
      const a = start + i, b = next + i
      const from = samples[a] + inhale * samples[a + width] + blink * samples[a + 2 * width]
      const to = samples[b] + inhale * samples[b + width] + blink * samples[b + 2 * width]
      points[i] = THREE.MathUtils.lerp(from, to, mix) / scale
    }
    track(points, viewer, seconds, frame, blink)
    apply()
    return true
  }
  return { mesh, cull, animate, poses: Object.keys(poses) }
}

export async function decodeValley(response) {
  if (!response.ok) throw new Error(`Landscape download failed (${response.status})`)
  const bytes = await response.arrayBuffer()
  // Some servers set Content-Encoding on .gz files, so fetch has already
  // decompressed them. Other static hosts deliver the gzip file verbatim.
  if (new DataView(bytes).getUint16(0) !== 0x1f8b) return unpack(bytes)
  const stream = new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'))
  return unpack(await new Response(stream).arrayBuffer())
}

export async function loadValley() {
  return decodeValley(await fetch(import.meta.env.BASE_URL + 'valley.bin.gz'))
}

function batch(scene, geometry, material, size) {
  const mesh = new THREE.InstancedMesh(geometry, material, size)
  mesh.frustumCulled = false // Per-instance culling below
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
  scene.add(mesh)
  return mesh
}

// Pack only visible copies into each draw call. Reuse the arrays every frame.
function family(scene, source, material) {
  const { name, geometry, low, instances, matrices } = source
  const near = batch(scene, geometry, material, instances)
  const far = low && batch(scene, low, material, instances)
  const copies = []
  for (let i = 0; i < instances; i++) {
    const matrix = new THREE.Matrix4().fromArray(matrices, 16 * i)
    const sphere = geometry.boundingSphere.clone().applyMatrix4(matrix)
    copies.push({ matrix, sphere })
  }
  const range = name.startsWith('Meadow ') ? 90 : 145
  return (eye, frustum, detail) => {
    near.count = 0
    if (far) far.count = 0
    for (const { sphere, matrix } of copies) {
      if (!frustum.intersectsSphere(sphere)) continue
      const d2 = eye.distanceToSquared(sphere.center)
      const size = sphere.radius * detail
      if (d2 > (size * range) ** 2) continue
      const target = far && d2 > (size * 21) ** 2 ? far : near
      target.setMatrixAt(target.count++, matrix)
    }
    near.instanceMatrix.needsUpdate = true
    if (far) far.instanceMatrix.needsUpdate = true
  }
}

export function populate(scene, meshes, land, water) {
  let lemur, falls
  const cullers = []
  const fixed = new Map()
  const identity = new THREE.Matrix4()
  const frustum = new THREE.Frustum()
  const matrix = new THREE.Matrix4()
  const lastView = new THREE.Matrix4()
  let lastDetail
  const lake = new THREE.Group()
  // Keep full instance transforms for the light, independent of view
  // culling and tree detail. Both scenes share the same geometry buffers.
  const landscape = new THREE.Scene()
  scene.add(lake)
  for (const source of meshes) {
    const { name, geometry, instances, matrices } = source
    if (source.yoga) {
      lemur = character(source, land)
      scene.add(lemur.mesh)
      continue
    }
    if (source.cascade) {
      falls = waterfall(source, land)
      scene.add(falls.mesh)
      continue
    }
    if (instances > 1) {
      if (!name.startsWith('Cumulus ')) {
        const casters = new THREE.InstancedMesh(geometry, land, instances)
        casters.instanceMatrix.array.set(matrices)
        landscape.add(casters)
      }
      cullers.push(family(scene, source, land))
      continue
    }
    // Batch nearby static props in world space. Keep the distant mine,
    // lake and tarn independently cullable as more stops are added.
    const surface = Boolean(source.waterVertices)
    const key = surface ? 'water' : [Math.round(matrices[12] / 100), Math.round(matrices[13] / 100)].join()
    if (!fixed.has(key)) fixed.set(key, { name, surface, parts: [] })
    const transform = new THREE.Matrix4().fromArray(matrices)
    const part = transform.equals(identity) ? geometry : geometry.clone().applyMatrix4(transform)
    fixed.get(key).parts.push(part)
  }
  for (const { name, surface, parts } of fixed.values()) {
    const merged = parts.length === 1 ? parts[0] : mergeGeometries(parts)
    const mesh = new THREE.Mesh(merged, surface ? water : land)
    mesh.name = name
    mesh.matrixAutoUpdate = false
    const parent = surface ? lake : scene
    parent.add(mesh)
    if (!surface) landscape.add(mesh.clone())
  }
  function update(camera, detail, sun = initialSun) {
    camera.updateMatrixWorld()
    matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
    // During a hover only the reach of the lemur's shadow changes.
    if (detail !== lastDetail || !lastView.equals(matrix)) {
      lastDetail = detail
      lastView.copy(matrix)
      frustum.setFromProjectionMatrix(matrix)
      for (const cull of cullers) cull(camera.position, frustum, detail)
    }
    lemur.cull(camera.position, frustum, sun)
    if (falls) {
      falls.mesh.updateMatrixWorld()
      falls.mesh.visible = frustum.intersectsObject(falls.mesh)
    }
  }
  return { lake, landscape, lemur, falls, update }
}
