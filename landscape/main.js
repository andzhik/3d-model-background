import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { atmosphere, reflectiveLake } from './atmosphere.js'
import { navigate } from './navigate.js'

function lightLandscape(world, renderer) {
  world.fog = new THREE.Fog(0x677999, 24, 120)
  world.add(new THREE.HemisphereLight(0xb9ccff, 0xc58b9c, 1.02))
  // Direction and intensities come from the two Blender sun lamps.
  const key = world.getObjectByName('Sunset')
  // Slide the directional light along its axis to include both banks in
  // the shadow camera without altering the authored angle.
  key.position.setLength(106)
  key.castShadow = true
  const resolution = Math.min(4096, renderer.capabilities.maxTextureSize)
  key.shadow.mapSize.set(resolution, resolution / 2)
  Object.assign(key.shadow.camera, {
    left: -14,
    right: 90,
    top: 15,
    bottom: -39,
    near: 0.1,
    far: 133,
  })
  key.shadow.camera.updateProjectionMatrix()
  key.shadow.normalBias = 0.042
  key.shadow.bias = -0.0002
  key.shadow.radius = 1

  const stone = new THREE.MeshLambertMaterial({
    vertexColors: true,
    side: THREE.DoubleSide,
  })
  world.traverse((obj) => {
    if (!obj.isMesh) return
    if (obj.material.name === 'AlpineHaze') {
      obj.material.fog = false
    } else if (obj.material.name === 'GraniteAndFir') {
      obj.material = stone
      obj.castShadow = true
      obj.receiveShadow = true
    }
  })
}

// Retain each rooted Blender transform as the source of its instance.
// After changing tree rotations, call sync() before drawing the next frame.
function batchForest(forest) {
  const variants = new Map()
  forest.traverse((tree) => {
    if (!tree.isMesh) return
    if (!variants.has(tree.geometry)) variants.set(tree.geometry, [])
    variants.get(tree.geometry).push(tree)
  })
  const batches = []
  for (const [geometry, trees] of variants) {
    const batch = new THREE.InstancedMesh(
      geometry,
      trees[0].material,
      trees.length,
    )
    batch.name = geometry.name + '_Stand'
    batch.castShadow = batch.receiveShadow = true
    for (const tree of trees) tree.visible = false
    forest.add(batch)
    batches.push({ batch, trees })
  }
  function sync() {
    forest.updateWorldMatrix(true, true)
    const inverse = forest.matrixWorld.clone().invert()
    const transform = new THREE.Matrix4()
    for (const { batch, trees } of batches) {
      trees.forEach((tree, i) => {
        batch.setMatrixAt(
          i,
          transform.multiplyMatrices(inverse, tree.matrixWorld),
        )
      })
      batch.instanceMatrix.needsUpdate = true
      batch.computeBoundingSphere()
    }
  }
  sync()
  return { batches, sync }
}

async function start() {
  const canvas = document.querySelector('canvas')
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true })
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFShadowMap
  const {
    scene: world,
    cameras: [camera],
  } = await new GLTFLoader().loadAsync(
    import.meta.env.BASE_URL + 'alpenglow.glb',
  )
  lightLandscape(world, renderer)
  const sunlight = atmosphere(world, camera)
  const lake = reflectiveLake(world, sunlight)
  const forest = batchForest(world.getObjectByName('Forest'))
  const clouds = world.getObjectByName('Clouds')
  const draw = () => renderer.render(world, camera)
  canvas.addEventListener('webglcontextrestored', draw)
  navigate(canvas, camera, renderer, draw)
  document.querySelector('output').remove()
  return { world, camera, renderer, forest, clouds, lake, sunlight, draw }
}

export const landscape = start().catch((error) => {
  document.querySelector('output').textContent =
    'Unable to open the landscape. Check WebGL 2 support and the scene file.'
  console.error(error)
})
