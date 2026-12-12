import * as THREE from 'three'
import { populate } from './valley.js'
import { fragmentShader, sky, vertexShader } from './shaders.js'
import waterSettings from '../landscape/model/valley/water.json'

// The scenery and lighting are fixed. Cache a single orthographic depth pass
// for the whole playable valley, including trees outside the current view.
function sunlight(renderer, scene, key) {
  const width = Math.min(3072, renderer.capabilities.maxTextureSize)
  const height = Math.floor(width * 2 / 3)
  const depth = new THREE.DepthTexture(width, height)
  depth.compareFunction = THREE.LessEqualCompare
  depth.minFilter = depth.magFilter = THREE.LinearFilter
  const target = new THREE.WebGLRenderTarget(width, height, { depthTexture: depth })
  const light = new THREE.OrthographicCamera(-239, 239, 174, -138, 1, 1150)
  light.position.copy(key).multiplyScalar(570)
  light.up.set(0, 0, 1)
  light.lookAt(0, 0, 0)
  const material = new THREE.MeshBasicMaterial({ side: THREE.BackSide, colorWrite: false })
  scene.overrideMaterial = material
  renderer.setRenderTarget(target)
  renderer.render(scene, light)
  renderer.setRenderTarget(null)
  scene.overrideMaterial = null
  material.dispose()
  return {
    sunlight: { value: depth },
    texel: { value: new THREE.Vector2(1 / width, 1 / height) },
    lightMatrix: { value: new THREE.Matrix4().multiplyMatrices(light.projectionMatrix, light.matrixWorldInverse) },
  }
}

export function createRenderer(canvas, meshes) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(49, 1, .08, 1100)
  const mirror = new THREE.PerspectiveCamera()
  const reflection = new THREE.WebGLRenderTarget(1, 1)
  const key = new THREE.Vector3(1, -.28, .54).normalize()
  const uniforms = {
    key: { value: key },
    mirrored: { value: false },
    lakeView: { value: reflection.texture },
    reflections: { value: true },
    resolution: { value: new THREE.Vector2() },
    sinWeights: { value: new THREE.Vector4() },
    cosWeights: { value: new THREE.Vector4() },
    waterOpacity: { value: waterSettings.opacity },
    fadeDepth: { value: waterSettings.fadeDepth },
  }
  const land = new THREE.ShaderMaterial({ vertexShader, fragmentShader, uniforms })
  const water = new THREE.ShaderMaterial({
    vertexShader, fragmentShader, uniforms, defines: { WATER: 1 },
    transparent: true, depthWrite: false,
  })
  const valley = populate(scene, meshes, land, water)
  valley.clouds.visible = valley.lake.visible = false
  valley.update()
  Object.assign(uniforms, sunlight(renderer, scene, key))
  valley.clouds.visible = valley.lake.visible = true

  const dome = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16),
    new THREE.ShaderMaterial({ ...sky, side: THREE.BackSide, depthWrite: false }))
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
  let level = 2
  let mode = 'auto'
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

  function updateView(flight) {
    camera.position.copy(flight.position)
    camera.rotation.set(Math.PI / 2 + flight.pitch, 0, -flight.heading, 'ZXY')
    valley.update(camera, levels[level].detail)
    if (uniforms.reflections.value) {
      // Mirror the camera across z=0. Hide water and clip submerged geometry.
      mirror.copy(camera)
      mirror.position.z *= -1
      mirror.rotation.x = Math.PI / 2 - flight.pitch
      uniforms.mirrored.value = true
      valley.lake.visible = false
      renderer.setRenderTarget(reflection)
      renderer.render(scene, mirror)
      renderer.setRenderTarget(null)
      valley.lake.visible = true
      uniforms.mirrored.value = false
    }
  }

  function draw(time) {
    // Drive the same sine/cosine shape key pairs as the Blender timeline.
    for (const [i, { amplitude, period }] of waterSettings.waves.entries()) {
      const phase = time * 2 * Math.PI / period
      uniforms.sinWeights.value.setComponent(i, amplitude * Math.cos(phase))
      uniforms.cosWeights.value.setComponent(i, -amplitude * Math.sin(phase))
    }
    renderer.render(scene, camera)
  }
  resize()
  return { resize, updateView, draw, measure, quality }
}
