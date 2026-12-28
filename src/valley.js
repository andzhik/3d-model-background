import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { initialSun, shadowRange } from './daylight.js'
import { createEars, createGaze } from './gaze.js'
import { createFish, range as smallest } from './fish.js'

// Mesh families from landscape/model/valley/library.py. Trees stay in view
// however small they get.
export const trees = /^(Fir|Pine|Larch|Aspen|Maple|Willow) /
// A few dozen copies each, or one colony. They share the scenery draw.
const scattered = /^(Lotus \||Woodland \||Driftwood |Sunflower)/

// See landscape/model/export_web.py. Keep Blender axes throughout, including
// the camera and map. +X is east, +Y north, +Z up. One unit is one metre.
export function unpack(buffer) {
  const length = new DataView(buffer).getUint32(0, true)
  const { grid, routes, meshes } = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, length)))
  let offset = 4 + length
  function read(Type, count) {
    const values = new Type(buffer, offset, count)
    // Animation samples are padded to keep the next array aligned.
    offset = Math.ceil((offset + values.byteLength) / 4) * 4
    return values
  }
  function geometry({ name, count, waterVertices, rim, occlusion }) {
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
    // Clouds, smoke and summit faces carry baked sunlight in the same channel
    // as lamps and flames. Keep that distinction when batching scenery.
    const sunlit = new Uint8Array(vertices)
    if (/^(Cumulus|Cottage) /.test(name)) sunlit.fill(1)
    if (name.startsWith('Watershed ')) sunlit.fill(2) // Rose-lit ridges use their own rim.
    result.setAttribute('bakedSun', new THREE.BufferAttribute(sunlit, 1))
    const ao = occlusion ? read(Uint8Array, vertices) : new Uint8Array(vertices)
    result.setAttribute('occlusion', new THREE.BufferAttribute(ao, 1, true))
    const edges = rim ? read(Int8Array, 4 * vertices) : new Int8Array(4 * vertices)
    result.setAttribute('rim', new THREE.BufferAttribute(edges, 4, true))
    result.computeBoundingSphere()
    return result
  }
  function reduced(mesh, count) {
    const result = new THREE.BufferGeometry()
    result.setAttribute('position', new THREE.BufferAttribute(read(Float32Array, mesh.count * 9), 3))
    result.setAttribute('pigment', mesh.geometry.attributes.pigment)
    result.setAttribute('bakedSun', mesh.geometry.attributes.bakedSun)
    result.setAttribute('occlusion', mesh.geometry.attributes.occlusion)
    result.setAttribute('rim', mesh.geometry.attributes.rim)
    // Compute flat normals for the transition before dropping collapsed faces.
    result.computeVertexNormals()
    result.setIndex(new THREE.BufferAttribute(read(Uint32Array, count * 3), 1))
    return result
  }
  grid.heights = read(Uint16Array, grid.size ** 2)
  for (const mesh of meshes) {
    mesh.geometry = geometry(mesh)
    // Each fish carries its closed route and its place in the group.
    mesh.swim = mesh.swim?.map(([route, phase, ahead, string, side, depth, length, sway, period, shift]) =>
      ({ route: routes[route], phase, ahead, string, side, depth, length, sway, period, shift }))
    if (mesh.middle) mesh.mid = reduced(mesh, mesh.middle)
    if (mesh.distant) mesh.low = reduced(mesh, mesh.distant)
    mesh.matrices = read(Float32Array, mesh.instances * 16)
    // One multiplier per copy, 128 for no change.
    if (mesh.tinted) mesh.tints = read(Uint8Array, mesh.instances * 4)
    const motion = mesh.yoga ?? mesh.cascade
    if (motion) {
      const { vertices, period, step } = motion
      const samples = mesh.yoga ? 3 * period / step : period + 1
      motion.indices = read(Uint32Array, 3 * mesh.count)
      motion.samples = read(Int16Array, 3 * vertices * samples)
      // Samples store the change since the previous one. A yoga sample is the pose, then its breath and blink.
      const stride = 3 * vertices * (mesh.yoga ? 3 : 1)
      for (let i = stride; i < motion.samples.length; i++) motion.samples[i] += motion.samples[i - stride]
    }
  }
  if (offset !== buffer.byteLength) throw new Error('Unexpected valley data size')
  return { grid, meshes }
}

// Expand shared animated points back into flat-shaded triangle buffers.
function movingMesh({ name, geometry, matrices, rim }, { indices, vertices }, material) {
  const mesh = new THREE.Mesh(geometry, material)
  mesh.name = name
  mesh.applyMatrix4(new THREE.Matrix4().fromArray(matrices))
  mesh.matrixAutoUpdate = false
  const { position, normal } = geometry.attributes
  position.setUsage(THREE.DynamicDrawUsage)
  normal.setUsage(THREE.DynamicDrawUsage)
  const points = new Float32Array(vertices * 3)
  // Recompute only the masked animals' smooth rim after the pose and gaze.
  // Shared indices keep adjacent triangles continuous without rounding the base.
  const smooth = rim && new THREE.BufferGeometry()
  if (smooth) {
    smooth.setIndex(new THREE.BufferAttribute(indices, 1))
    smooth.setAttribute('position', new THREE.BufferAttribute(points, 3))
    geometry.attributes.rim.setUsage(THREE.DynamicDrawUsage)
  }
  function apply() {
    if (smooth) smooth.computeVertexNormals()
    const normals = smooth && smooth.attributes.normal.array
    for (let i = 0; i < indices.length; i++) {
      const j = indices[i] * 3
      position.setXYZ(i, points[j], points[j + 1], points[j + 2])
      if (smooth) geometry.attributes.rim.setXYZ(i, normals[j], normals[j + 1], normals[j + 2])
    }
    position.needsUpdate = true
    if (smooth) geometry.attributes.rim.needsUpdate = true
    geometry.computeVertexNormals()
    geometry.computeBoundingSphere()
  }
  return { mesh, points, apply }
}

// Loop the shape keys of the falls, river, campfire, bees, cattle, woodlot, bench or smoke at any frame
// rate. The last sample looks like the first, but each bee may end a period
// in the place of another, so blend into it rather than back to the start.
function looping(source, material) {
  const { mesh, points, apply } = movingMesh(source, source.cascade, material)
  const { period, fps, scale, samples } = source.cascade
  function animate(seconds) {
    const frame = seconds * fps % period
    const start = Math.floor(frame) * points.length
    const next = start + points.length
    const mix = frame - Math.floor(frame)
    for (let i = 0; i < points.length; i++) {
      points[i] = THREE.MathUtils.lerp(samples[start + i], samples[next + i], mix) / scale
    }
    apply()
  }
  return { mesh, animate }
}

// Sample the Blender rig between keys, then layer breathing, blinking, the
// ears and gaze over that pose. Reuse the same flat-shaded buffers on every draw.
function character(source, material) {
  const { mesh, points, apply } = movingMesh(source, source.yoga, material)
  const { period, step, fps, poses, scale, samples } = source.yoga
  const width = points.length
  const listen = createEars(source.yoga.ears, source.yoga.gaze)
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
    listen(points, time, frame)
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

function batch(scene, geometry, material, size, tinted) {
  const mesh = new THREE.InstancedMesh(geometry, material, size)
  if (tinted) mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(3 * size), 3).setUsage(THREE.DynamicDrawUsage)
  mesh.frustumCulled = false // Per-instance culling below
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
  scene.add(mesh)
  // Matrices never move. A camera step often changes only the blend, or
  // removes a few copies from the end of an otherwise identical list.
  const previous = new Array(size)
  const { lodBlend } = geometry.attributes
  let matricesChanged = false
  let blendChanged = false
  function reset() {
    mesh.count = 0
    mesh.layers.disableAll()
  }
  function pack({ matrix, tint }, visible, reflected, amount) {
    const i = mesh.count++
    if (visible) mesh.layers.enable(1)
    if (reflected) mesh.layers.enable(2)
    if (previous[i] !== matrix) {
      previous[i] = matrix
      mesh.setMatrixAt(i, matrix)
      if (tint) mesh.instanceColor.array.set(tint, 3 * i)
      matricesChanged = true
    }
    if (lodBlend && lodBlend.getX(i) !== amount) {
      lodBlend.setX(i, amount)
      blendChanged = true
    }
  }
  function upload() {
    mesh.visible = mesh.count > 0
    if (matricesChanged) {
      uploadPrefix(mesh.instanceMatrix, mesh.count)
      if (tinted) uploadPrefix(mesh.instanceColor, mesh.count)
    }
    if (blendChanged) uploadPrefix(lodBlend, mesh.count)
    matricesChanged = blendChanged = false
  }
  return { reset, pack, upload }
}

function uploadPrefix(attribute, count) {
  attribute.clearUpdateRanges()
  attribute.addUpdateRange(0, count * attribute.itemSize)
  attribute.needsUpdate = true
}

function transitionGeometry(geometry, low, instances) {
  // Share the full-resolution attributes with the stationary shadow casters.
  const result = new THREE.BufferGeometry()
  for (const [key, value] of Object.entries(geometry.attributes)) result.setAttribute(key, value)
  result.setAttribute('coarsePosition', low.attributes.position)
  result.setAttribute('coarseNormal', low.attributes.normal)
  if (geometry.index) result.setIndex(geometry.index)
  if (instances) {
    result.setAttribute('lodBlend', new THREE.InstancedBufferAttribute(new Float32Array(instances), 1)
      .setUsage(THREE.DynamicDrawUsage))
  }
  return result
}

// Share one middle-distance draw across all tree species. Each copy keeps
// its matrix while the alpha channel of its tint carries the skyline blend.
function middleTrees(models, material) {
  const capacity = models.reduce((n, m) => n + m.instances, 0)
  const vertices = models.reduce((n, m) => n + m.count * 3, 0)
  const indices = models.reduce((n, m) => n + m.mid.index.count, 0)
  const mesh = new THREE.BatchedMesh(capacity, vertices, indices, material)
  mesh.sortObjects = false
  mesh.frustumCulled = false
  const active = []
  const color = new THREE.Vector4()
  function reset() {
    for (const id of active) mesh.setVisibleAt(id, false)
    active.length = 0
  }
  function register(mid, low) {
    const type = mesh.addGeometry(transitionGeometry(mid, low))
    return (copy, blend) => {
      if (copy.middleId === undefined) {
        copy.middleId = mesh.addInstance(type)
        mesh.setMatrixAt(copy.middleId, copy.matrix)
      }
      const id = copy.middleId
      active.push(id)
      mesh.setVisibleAt(id, true)
      if (copy.tint) color.set(...copy.tint, blend)
      else color.set(1, 1, 1, blend)
      mesh.setColorAt(id, color)
    }
  }
  function upload() {
    mesh.visible = active.length > 0
  }
  return { mesh, register, reset, upload }
}

// Pack only visible copies into each draw call. Reuse the arrays every frame.
function family(scene, source, material, transition, cells, batches, middle) {
  const { name, geometry, mid, low, instances, matrices, tints } = source
  const tree = trees.test(name)
  const packMiddle = mid && middle.register(mid, low)
  const near = low ? batch(scene, transitionGeometry(geometry, mid ?? low, instances), transition, instances, tints)
    : batch(scene, geometry, material, instances, tints)
  const far = low && batch(scene, low, material, instances, tints)
  batches.push(near)
  if (far) batches.push(far)
  // Grasses and flowers are slight, and the water veils the weeds.
  const range = name.startsWith('Meadow ') ? 90 : name.startsWith('Pondweed ') ? 60 : 145
  function packCopy(copy, eye, visible, reflected, detail, scale, treeScale) {
    const { sphere } = copy
    const d2 = eye.distanceToSquared(sphere.center)
    if (packMiddle) {
      const distance = Math.sqrt(d2)
      const size = treeScale * sphere.radius / distance
      // Keep small crowns beside their taller neighbours until the whole
      // grove is distant enough to share the skyline silhouette.
      const canopy = Math.max(size, 8.5 / distance)
      if (size >= .27) near.pack(copy, visible, reflected, Math.fround(1 - THREE.MathUtils.smoothstep(size, .27, .42)))
      else if (canopy > .09) packMiddle(copy, 1 - THREE.MathUtils.smoothstep(canopy, .09, .123))
      else far.pack(copy, visible, reflected, 0)
      return
    }
    if (!tree) {
      const limit = sphere.radius * detail * range
      copy.hidden = d2 > limit * limit * (copy.hidden ? .81 : 1)
      if (copy.hidden) return
    }
    let amount = 0
    if (low) {
      const coarse = .082
      const diameter = scale * sphere.radius / Math.sqrt(d2)
      copy.distant = diameter < coarse * (copy.distant ? 1 : .85)
      if (!copy.distant) amount = Math.fround(1 - THREE.MathUtils.smoothstep(diameter, coarse, coarse * 1.8))
    }
    // A crown can appear only in the reflection. Share a single upload for
    // the union of the views, then skip a draw if the whole batch misses.
    const target = copy.distant ? far : near
    target.pack(copy, visible, reflected, amount)
  }
  // Test one enclosing sphere for each 24 m patch before visiting its copies.
  for (let i = 0; i < instances; i++) {
    const matrix = new THREE.Matrix4().fromArray(matrices, 16 * i)
    const sphere = geometry.boundingSphere.clone().applyMatrix4(matrix)
    const key = [Math.floor(sphere.center.x / 24), Math.floor(sphere.center.y / 24)].join()
    if (!cells.has(key)) cells.set(key, { bounds: new THREE.Sphere(), copies: [] })
    const cell = cells.get(key)
    cell.bounds.union(sphere)
    const tint = tints && Array.from(tints.subarray(4 * i, 4 * i + 3), c => c / 128)
    cell.copies.push({ matrix, tint, sphere, distant: false, hidden: false, packCopy })
  }
}

// A few dozen props and clouds can share a draw while retaining individual
// frustum tests, even in the mirror. Keep the watershed out of their bounds.
function scenery(parts, material) {
  const capacity = parts.reduce((n, part) => n + part.instances, 0)
  const vertices = parts.reduce((n, part) => n + part.geometry.attributes.position.count, 0)
  const props = new THREE.BatchedMesh(capacity, vertices, 0, material)
  const transform = new THREE.Matrix4()
  const ids = new Map()
  props.sortObjects = false
  for (const { geometry, instances, matrices } of parts) {
    const id = props.addGeometry(geometry)
    const copies = []
    for (let i = 0; i < instances; i++) {
      copies.push(props.addInstance(id))
      props.setMatrixAt(copies[i], transform.fromArray(matrices, i * 16))
    }
    ids.set(geometry, { id, copies })
  }
  return { props, ids }
}

export function populate(scene, meshes, land, water, transition) {
  let lemur, falls, river, fire, bees, herd, woodlot, lakeside, smoke
  let fish
  const shoals = []
  const cells = new Map()
  const batches = []
  const crowns = meshes.filter(m => m.mid)
  const middle = crowns.length && middleTrees(crowns, transition)
  const fixed = []
  const finds = []
  const shadows = []
  const frustum = new THREE.Frustum()
  const mirror = new THREE.Frustum()
  const matrix = new THREE.Matrix4()
  const lastView = new THREE.Matrix4()
  let lastDetail, lastReflections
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
      const loop = looping(source, land)
      if (source.swim) {
        // They swim in the scenery draw too, and the water hides their shadows.
        shoals.push({ ...source, animate: loop.animate })
        fixed.push(source)
        continue
      }
      if (name.startsWith('Cottage ')) {
        // A few small puffs. They share the scenery draw and cast no shadow.
        smoke = loop
        fixed.push(source)
        continue
      }
      if (name.startsWith('Campfire ')) fire = loop
      else if (name.startsWith('Bees ')) bees = loop
      else if (/^(Highland|Woodlot|Lakeview) /.test(name)) {
        if (name.startsWith('Woodlot ')) woodlot = loop
        else if (name.startsWith('Lakeview ')) lakeside = loop
        else herd = loop
        // They stay close to one place, so one still pose serves for the shadows.
        shadows.push(geometry.clone().applyMatrix4(new THREE.Matrix4().fromArray(matrices)))
      }
      else if (name.startsWith('River ')) river = loop
      else falls = loop
      scene.add(loop.mesh)
      continue
    }
    if (name.startsWith('Cumulus ')) {
      fixed.push(source)
      continue
    }
    if (instances > 1) {
      const casters = new THREE.InstancedMesh(geometry, land, instances)
      casters.instanceMatrix.array.set(matrices)
      landscape.add(casters)
      // Share the scenery draw across leaf and flower variants, windfalls
      // and toadstools while retaining per-plant culling.
      if (scattered.test(name)) fixed.push(source)
      else family(scene, source, land, transition, cells, batches, middle)
      continue
    }
    const surface = Boolean(source.waterVertices)
    const transform = new THREE.Matrix4().fromArray(matrices)
    if (!surface && !name.startsWith('Watershed ')) {
      fixed.push(source)
      shadows.push(geometry.clone().applyMatrix4(transform))
      continue
    }
    const mesh = new THREE.Mesh(geometry, surface ? water : land)
    mesh.applyMatrix4(transform)
    mesh.name = name
    // Draw ground first so equal-depth samples at roots and rock bases
    // resolve the same way on both sides of a material/batch change.
    if (!surface) mesh.renderOrder = -1
    mesh.matrixAutoUpdate = false
    const parent = surface ? lake : scene
    parent.add(mesh)
    if (!surface) landscape.add(mesh.clone())
  }
  if (fixed.length) {
    const { props, ids } = scenery(fixed, land)
    scene.add(props)
    for (const { name, geometry, instances, matrices } of fixed) {
      if (!scattered.test(name)) continue
      // The lotuses frame a landing view, so keep them out to about a pixel.
      const range = name.startsWith('Driftwood ') ? 60 : 100
      const reach = name.startsWith('Lotus |') ? () => 2 * smallest : detail => range * detail
      for (let i = 0; i < instances; i++) {
        const sphere = geometry.boundingSphere.clone().applyMatrix4(matrix.fromArray(matrices, i * 16))
        finds.push((eye, detail) => props.setVisibleAt(ids.get(geometry).copies[i],
          eye.distanceTo(sphere.center) < sphere.radius * reach(detail)))
      }
    }
    if (smoke) {
      const { mesh: { geometry }, animate } = smoke
      smoke.animate = seconds => {
        animate(seconds)
        props.setGeometryAt(ids.get(geometry).id, geometry)
      }
    }
    if (shoals.length) fish = createFish(shoals, props, ids, frustum)
  }
  if (middle) {
    scene.add(middle.mesh)
    batches.push(middle)
  }
  if (shadows.length) landscape.add(new THREE.Mesh(mergeGeometries(shadows), land))
  function update(camera, detail, sun = initialSun, reflections = false) {
    camera.updateMatrixWorld()
    matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
    // During a hover only the reach of the lemur's shadow changes.
    if (detail !== lastDetail || reflections !== lastReflections || !lastView.equals(matrix)) {
      lastDetail = detail
      lastReflections = reflections
      lastView.copy(matrix)
      frustum.setFromProjectionMatrix(matrix)
      if (reflections) {
        mirror.copy(frustum)
        for (const plane of mirror.planes) plane.normal.z *= -1
      }
      const scale = camera.projectionMatrix.elements[5] * Math.sqrt(detail)
      const treeScale = camera.projectionMatrix.elements[5] * Math.sqrt(Math.max(1, detail))
      for (const batch of batches) batch.reset()
      for (const { bounds, copies } of cells.values()) {
        const inView = frustum.intersectsSphere(bounds)
        const inMirror = reflections && mirror.intersectsSphere(bounds)
        if (!inView && !inMirror) continue
        for (const copy of copies) {
          const { sphere } = copy
          const visible = inView && frustum.intersectsSphere(sphere)
          const reflected = inMirror && sphere.center.z + sphere.radius > 0 && mirror.intersectsSphere(sphere)
          if (visible || reflected) copy.packCopy(copy, camera.position, visible, reflected, detail, scale, treeScale)
        }
      }
      for (const batch of batches) batch.upload()
      for (const show of finds) show(camera.position, detail)
    }
    lemur.cull(camera.position, frustum, sun)
    for (const loop of [falls, river, fire, herd, woodlot, lakeside, smoke]) {
      if (!loop) continue
      loop.mesh.updateMatrixWorld()
      loop.mesh.visible = frustum.intersectsObject(loop.mesh)
    }
    // A bee is smaller than a pixel beyond this range.
    if (bees) {
      bees.mesh.updateMatrixWorld()
      bees.mesh.visible = camera.position.distanceToSquared(bees.mesh.position) < 75 ** 2 && frustum.intersectsObject(bees.mesh)
    }
  }
  return { lake, landscape, lemur, falls, river, fire, bees, herd, woodlot, lakeside, smoke, fish, update }
}
