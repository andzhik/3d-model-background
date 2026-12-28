import * as THREE from 'three'
import { populate } from './valley.js'
import { fragmentShader, sky, vertexShader } from './shaders.js'
import { shadowCameras } from './daylight.js'
import { lampGrid } from './lamps.js'
import waterSettings from '../landscape/model/valley/water.json'

// Look up through the support plane. Inverted depth gives the nearest
// underside full weight at contact and fades it out as the caster lifts.
function contactMap(renderer, caster, floor, height, width, rows) {
  const scene = new THREE.Scene()
  scene.overrideMaterial = new THREE.MeshDepthMaterial()
  scene.add(caster)
  const target = new THREE.WebGLRenderTarget(width, rows, { format: THREE.RedFormat })
  const y = 2.5 * rows / width
  const camera = new THREE.OrthographicCamera(-2.5, 2.5, y, -y, 0, height)
  camera.position.setFromMatrixPosition(caster.matrix)
  camera.position.z += floor
  camera.rotation.y = Math.PI
  camera.updateMatrixWorld()
  const matrix = new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
  function draw() {
    renderer.setRenderTarget(target)
    renderer.render(scene, camera)
    renderer.setRenderTarget(null)
  }
  return { draw, matrix, texture: target.texture }
}

function shadowMap(renderer, scene, light, width, height) {
  const depth = new THREE.DepthTexture(width, height)
  depth.compareFunction = THREE.LessEqualCompare
  depth.minFilter = depth.magFilter = THREE.LinearFilter
  // Keep the unused color attachment down to one byte per texel.
  const target = new THREE.WebGLRenderTarget(width, height, { depthTexture: depth, format: THREE.RedFormat })
  scene.overrideMaterial ??= new THREE.MeshBasicMaterial({ side: THREE.BackSide, colorWrite: false })
  const matrix = new THREE.Matrix4()
  function draw() {
    matrix.multiplyMatrices(light.projectionMatrix, light.matrixWorldInverse)
    renderer.setRenderTarget(target)
    renderer.render(scene, light)
    renderer.setRenderTarget(null)
  }
  return { draw, depth, matrix, direction: new THREE.Vector3() }
}

function sunlight(renderer, landscape, lemur, uniforms) {
  const width = Math.min(3072, renderer.capabilities.maxTextureSize)
  const height = Math.floor(width * 2 / 3)
  const { world, local, aim } = shadowCameras(lemur.position, height)
  let current = shadowMap(renderer, landscape, world, width, height)
  let next = shadowMap(renderer, landscape, world, width, height)
  const casters = new THREE.Scene()
  casters.add(lemur.clone()) // Shares the animated geometry.
  const moving = shadowMap(renderer, casters, local, 512, 512)
  const feet = contactMap(renderer, lemur.clone(), -.025, .2, 256, 256)
  Object.assign(uniforms, {
    sunlight: { value: current.depth },
    nextSunlight: { value: next.depth },
    shadowMix: { value: 0 },
    softShadows: { value: false },
    landscapeWidth: { value: world.right - world.left },
    lemurWidth: { value: local.right - local.left },
    texel: { value: new THREE.Vector2(1 / width, 1 / height) },
    lightMatrix: { value: current.matrix },
    nextLightMatrix: { value: next.matrix },
    lemurShadow: { value: moving.depth },
    lemurMatrix: { value: moving.matrix },
    feetContact: { value: feet.texture },
    feetMatrix: { value: feet.matrix },
  })
  function project(map, direction) {
    if (map.direction.equals(direction)) return
    aim(direction)
    map.draw()
    map.direction.copy(direction)
  }
  return function updateShadows({ from, to, mix }, lightChanged, animated) {
    if (lightChanged) {
      // Reuse the upper sample as the lower one across each interval.
      // A seek or a long frame may invalidate both projections.
      if (next.direction.equals(from)) [current, next] = [next, current]
      project(current, from)
      if (mix > 0) project(next, to)
      uniforms.sunlight.value = current.depth
      uniforms.lightMatrix.value = current.matrix
      uniforms.nextSunlight.value = mix > 0 ? next.depth : current.depth
      uniforms.nextLightMatrix.value = next.matrix
      uniforms.shadowMix.value = mix
      // The animated caster always uses the exact direction of the disc.
      aim(uniforms.sun.value)
    }
    if (lightChanged || animated) moving.draw()
    if (animated) feet.draw()
  }
}

export function createRenderer(canvas, meshes, preset = 'auto') {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(49, 1, .08, 1100)
  camera.layers.enable(1) // Layer 0 is shared scenery. Layers 1 and 2 hold each view's instances.
  const mirror = new THREE.PerspectiveCamera()
  const reflection = new THREE.WebGLRenderTarget(1, 1)
  const lamps = lampGrid(meshes)
  const uniforms = {
    sun: { value: new THREE.Vector3() },
    night: { value: false },
    moonlight: { value: 1 },
    waxing: { value: 0 },
    lamps: { value: lamps.texture },
    lampBounds: { value: lamps.bounds },
    mirrored: { value: false },
    lakeView: { value: reflection.texture },
    reflections: { value: true },
    resolution: { value: new THREE.Vector2() },
    sinWeights: { value: new THREE.Vector4() },
    cosWeights: { value: new THREE.Vector4() },
    waterOpacity: { value: waterSettings.opacity },
    waterIOR: { value: waterSettings.ior },
    fadeDepth: { value: waterSettings.fadeDepth },
    firelight: { value: new THREE.Vector4() },
  }
  const land = new THREE.ShaderMaterial({ vertexShader, fragmentShader, uniforms })
  const transition = new THREE.ShaderMaterial({ vertexShader, fragmentShader, uniforms, defines: { LOD: 1 } })
  const water = new THREE.ShaderMaterial({
    vertexShader, fragmentShader, uniforms, defines: { WATER: 1 },
    transparent: true, depthWrite: false,
  })
  const valley = populate(scene, meshes, land, water, transition)
  const { lemur, falls, river, fire, bees, herd, woodlot, lakeside, smoke, fish } = valley
  // Hold the light among the flame tips, above the stones that ring them.
  const glow = uniforms.firelight.value.setFromMatrixPosition(fire.mesh.matrix)
  glow.z += .64
  const updateShadows = sunlight(renderer, valley.landscape, lemur.mesh, uniforms)
  // Clip past the cushion base, just under the .53 m tea table (lakeview.py).
  const bench = meshes.find(m => m.name.startsWith('Lakeview Bench |'))
  const props = new THREE.Mesh(bench.geometry, land)
  props.applyMatrix4(new THREE.Matrix4().fromArray(bench.matrices))
  const tea = contactMap(renderer, props, .52, .16, 512, 128)
  uniforms.benchContact = { value: tea.texture }
  uniforms.benchMatrix = { value: tea.matrix }
  tea.draw()

  const dome = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16),
    new THREE.ShaderMaterial({ ...sky, uniforms, side: THREE.BackSide, depthWrite: false }))
  dome.frustumCulled = false
  dome.renderOrder = 1
  scene.add(dome)

  // Cap fill cost on dense/4K displays. Reduce the pixel budget and canopy
  // detail together when sustained motion exceeds the frame budget.
  const levels = [
    { pixels: 520000, detail: .5, reflection: 0 },
    { pixels: 1050000, detail: .77, reflection: 0 },
    { pixels: 2000000, detail: 1, reflection: 640 },
    { pixels: 3200000, detail: 1.3, reflection: 960 },
  ]
  let level
  let mode
  let frames = 0
  let elapsed = 0
  let headroom = 0

  function resize() {
    const w = canvas.clientWidth
    const h = canvas.clientHeight
    const { pixels, reflection: width } = levels[level]
    const scale = Math.min(devicePixelRatio, Math.sqrt(pixels / (w * h)), 1.6)
    renderer.setSize(Math.round(w * scale), Math.round(h * scale), false)
    renderer.getDrawingBufferSize(uniforms.resolution.value)
    camera.aspect = w / h
    camera.fov = THREE.MathUtils.clamp(2 * Math.atan(.77 / camera.aspect) * 180 / Math.PI, 46, 82)
    camera.updateProjectionMatrix()
    if (width) reflection.setSize(width, Math.round(width / Math.max(.6, camera.aspect)))
    uniforms.reflections.value = width > 0
    uniforms.softShadows.value = level === 3
  }

  function quality(value) {
    mode = value
    level = { auto: 2, performance: 0, high: 3 }[value]
    elapsed = frames = headroom = 0
    resize()
  }

  function measure(dt) {
    if (mode !== 'auto') return
    if (!dt) {
      frames = elapsed = headroom = 0
      return
    }
    elapsed += dt
    frames++
    if (elapsed < 1) return
    const fps = frames / elapsed
    // Recover more slowly than we step down to avoid switching every second.
    headroom = fps > 57 ? headroom + 1 : 0
    let next = level
    if (fps < 45) next = Math.max(0, level - 1)
    if (headroom >= 5) next = Math.min(2, level + 1)
    if (next !== level) {
      level = next
      headroom = 0
      resize()
    }
    elapsed = frames = 0
  }

  function reflect() {
    // Mirror the camera across z=0. Hide water and clip submerged geometry.
    mirror.copy(camera)
    mirror.layers.disable(1)
    mirror.layers.enable(2)
    mirror.position.z *= -1
    // Copying through a quaternion can flip two Euler axes above the horizon.
    mirror.rotation.set(Math.PI - camera.rotation.x, 0, camera.rotation.z, 'ZXY')
    uniforms.mirrored.value = true
    valley.lake.visible = false
    renderer.setRenderTarget(reflection)
    renderer.render(scene, mirror)
    renderer.setRenderTarget(null)
    valley.lake.visible = true
    uniforms.mirrored.value = false
  }

  let pose = ''
  function selectPose(name) {
    pose = name
  }
  function draw(time, { active: { direction, shadows }, night, moonPhase, moonlight }, flight) {
    const lightChanged = uniforms.night.value !== night || !uniforms.sun.value.equals(direction)
    const waxing = Math.sin(THREE.MathUtils.degToRad(moonPhase))
    const phaseChanged = night && (uniforms.moonlight.value !== moonlight || uniforms.waxing.value !== waxing)
    uniforms.moonlight.value = moonlight
    uniforms.waxing.value = waxing
    uniforms.night.value = night
    if (lightChanged) uniforms.sun.value.copy(direction)
    if (flight) {
      camera.position.copy(flight.position)
      camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    }
    if (flight || lightChanged) valley.update(camera, levels[level].detail, direction, uniforms.reflections.value)
    if (falls.mesh.visible) falls.animate(time)
    if (river.mesh.visible) river.animate(time)
    if (fire.mesh.visible) fire.animate(time)
    if (bees.mesh.visible) bees.animate(time)
    // Farther off the cattle, woodpecker, cat, lights and smoke stay in view but hold their pose.
    for (const { mesh, animate } of [herd, woodlot, lakeside, smoke]) {
      if (mesh.visible && camera.position.distanceToSquared(mesh.position) < 70 ** 2) animate(time)
    }
    fish.animate(time, camera.position)
    const flickering = fire.mesh.visible && camera.position.distanceToSquared(fire.mesh.position) < 60 ** 2
    glow.w = 1 + .1 * Math.sin(9.4 * time) + .06 * Math.sin(22 * time + 2) + .04 * Math.sin(37 * time)
    // Both passes must see the same light, pose and shadow maps, even in a hover.
    updateShadows(shadows, lightChanged, lemur.animate(time, pose))
    if ((flight || lightChanged || phaseChanged || falls.mesh.visible || flickering) && uniforms.reflections.value) reflect()
    // Drive the same sine/cosine shape key pairs as the Blender timeline.
    for (const [i, { amplitude, period }] of waterSettings.waves.entries()) {
      const phase = time * 2 * Math.PI / period
      uniforms.sinWeights.value.setComponent(i, amplitude * Math.cos(phase))
      uniforms.cosWeights.value.setComponent(i, -amplitude * Math.sin(phase))
    }
    renderer.render(scene, camera)
  }
  quality(preset)
  return { resize, draw, measure, quality, selectPose, poses: lemur.poses }
}
