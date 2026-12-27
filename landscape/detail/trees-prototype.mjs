// Run with node landscape/detail/trees-prototype.mjs. Compare forest depth
// on the same flight with ?variant=A through F. Only this dev server changes.
import { createServer } from 'vite'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const blender = process.env.BLENDER ?? 'E:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
const recipe = fileURLToPath(new URL('./trees-prototype.py', import.meta.url))
const output = execFileSync(blender, [
  '--background', '--factory-startup', '--python-exit-code', '1', '--python', recipe,
], { encoding: 'utf8' })
const crowns = output.split(/\r?\n/).find(line => line.startsWith('CROWNS ')).slice(7)
const middle = output.split(/\r?\n/).find(line => line.startsWith('MIDDLE ')).slice(7)
const outline = output.split(/\r?\n/).find(line => line.startsWith('OUTLINE ')).slice(8)

function switcher({ lighting, redraw, flight }) {
  const options = [
    ['A', 'Original', 1, 0, false],
    ['B', 'Valley mist', 1, .42, false],
    ['C', 'Later tree transition', 1.3, 0, false],
    ['D', 'Soft mist + later branches', 1, .24, true],
    ['E', 'Notched trees + soft mist', 1, .24, true],
    ['F', 'Layered crowns', 1, .24, false],
  ]
  const url = new URL(location.href)
  let i = Math.max(0, options.findIndex(([key]) => key === url.searchParams.get('variant')))
  const bar = document.body.appendChild(document.createElement('div'))
  bar.style.cssText = 'position:fixed;z-index:20;bottom:calc(var(--bottom) + 54px);left:50%;transform:translateX(-50%);display:flex;align-items:center;padding:4px;background:#162623ef;color:white;border:1px solid #ffffff66;border-radius:30px;font:bold 14px system-ui;text-align:center'
  bar.innerHTML = '<button aria-label="Previous forest">←</button><span style="width:min(250px,60vw)"></span><button aria-label="Next forest">→</button>'
  function select(index) {
    i = (index + options.length) % options.length
    const [key, label, reach, mist, ease] = options[i]
    window.forest = { reach, mist, ease, notched: key === 'E', layered: key === 'F' }
    bar.children[1].textContent = key + ' · ' + label
    url.searchParams.set('variant', key)
    history.replaceState(null, '', url)
    redraw()
  }
  for (const [j, button] of [...bar.querySelectorAll('button')].entries()) {
    button.style.cssText = 'background:#ffffff1a;color:inherit;width:38px;height:38px;border-radius:50%;font-size:21px'
    button.onclick = () => select(i + j * 2 - 1)
  }
  let close = false
  function island() {
    flight.visit({ eye: close ? [-.72, 44, 8.116] : [-9, 21, 9.2], aim: [16.2, 91, 5.9] })
    redraw()
  }
  document.addEventListener('keydown', e => {
    if (e.target.matches?.('input, textarea, select, [contenteditable]') || document.querySelector('dialog[open]')) return
    if (e.altKey || e.ctrlKey || e.metaKey || e.repeat) return
    if (e.code === 'KeyI') {
      close = !close
      island()
    }
    if (e.key === 'ArrowRight') select(i + 1)
    if (e.key === 'ArrowLeft') select(i - 1)
    if (/^[1-6]$/.test(e.key)) select(Number(e.key) - 1)
  })
  lighting.sun.seek(30)
  if (url.searchParams.has('island')) island()
  select(i)
}

// Batch the middle distance across species. Its surviving faces are a
// subset of the original and a superset of those in the distant draw.
function middleTrees(THREE, meshes, data, transition, batches) {
  const trees = meshes.filter(m => data[m.name])
  const count = trees.reduce((sum, m) => sum + m.instances, 0)
  const vertices = trees.reduce((sum, m) => sum + m.count * 3, 0)
  const mesh = new THREE.BatchedMesh(count, vertices, vertices, transition)
  mesh.sortObjects = false
  mesh.frustumCulled = false
  const active = []
  const color = new THREE.Vector4()
  batches.push({
    reset() {
      for (const id of active) mesh.setVisibleAt(id, false)
      active.length = 0
    },
    upload() { mesh.visible = active.length > 0 },
  })
  function decode(bytes, n) {
    const buffer = Uint8Array.from(atob(bytes), c => c.charCodeAt(0)).buffer
    const model = new THREE.BufferGeometry()
    model.setAttribute('position', new THREE.BufferAttribute(new Float32Array(buffer, 0, n), 3))
    model.computeVertexNormals()
    model.setIndex(new THREE.BufferAttribute(new Uint32Array(buffer, n * 4), 1))
    return model
  }
  function register({ name, geometry, low }, near, distant) {
    const mid = decode(data[name], geometry.attributes.position.array.length)
    const kept = new Set(mid.index.array)
    if (!distant.index.array.every(i => kept.has(i))) throw Error('Missing distant faces in ' + name)
    mid.setAttribute('pigment', geometry.attributes.pigment)
    mid.setAttribute('bakedSun', geometry.attributes.bakedSun)
    mid.setAttribute('coarsePosition', distant.attributes.position)
    mid.setAttribute('coarseNormal', distant.attributes.normal)
    const type = mesh.addGeometry(mid)
    return {
      choose(layered) {
        const dest = layered ? mid : low
        near.setAttribute('coarsePosition', dest.attributes.position)
        near.setAttribute('coarseNormal', dest.attributes.normal)
      },
      pack(copy, blend) {
        if (copy.middleId === undefined) {
          copy.middleId = mesh.addInstance(type)
          mesh.setMatrixAt(copy.middleId, copy.matrix)
        }
        const id = copy.middleId
        active.push(id)
        mesh.setVisibleAt(id, true)
        mesh.setColorAt(id, color.set(...copy.tint, blend))
      },
    }
  }
  return { mesh, register, decode }
}

// Extra air near the valley floor. The mirrored camera already accounts for
// the reflected ray length. Avoid adding this layer twice on the lake surface.
const mist = `
  #ifndef WATER
    float lowAir = 1. - smoothstep(10., 68., .5 * (abs(cameraPosition.z) + max(point.z, 0.)));
    float air = valleyMist * smoothstep(15., 115., range) * lowAir;
    vec3 scatterColor = mix(haze, horizon(), .48);
    rgb = mix(rgb, scatterColor, air);
  #endif
`

export const prototype = {
  name: 'tree-comparison',
  transform(code, id) {
    if (id.endsWith('/src/main.js')) return code.replace('const syncLighting',
      '(' + switcher.toString() + ')({ lighting, redraw, flight });\n  const syncLighting')
    if (id.endsWith('/src/renderer.js')) return code
      .replace('const uniforms = {', 'const uniforms = { valleyMist: { value: 0 },')
      .replace('const lightChanged =', 'uniforms.valleyMist.value = window.forest.mist; const lightChanged =')
    if (id.endsWith('/src/shaders.js')) return code
      .replace('attribute float lodBlend;', `
        #ifndef USE_BATCHING
          attribute float lodBlend;
        #endif`)
      .replace('p = mix(p, coarsePosition', `
        #ifdef USE_BATCHING
          int id = int(getIndirectIndex(gl_DrawID));
          int width = textureSize(batchingColorTexture, 0).x;
          vec4 treeColor = texelFetch(batchingColorTexture, ivec2(id % width, id / width), 0);
          float lodBlend = treeColor.a;
        #endif
        p = mix(p, coarsePosition`)
      .replace('tint = pigment;', `tint = pigment;
        #if defined(USE_BATCHING) && defined(LOD)
          tint = vec4(pigment.rgb * mix(treeColor.rgb, vec3(1.), pigment.a), 0.);
        #endif`)
      .replace('uniform float fadeDepth;', 'uniform float valleyMist; uniform float fadeDepth;')
      .replace('gl_FragColor = vec4(mix(rgb, haze, fog)', mist + 'gl_FragColor = vec4(mix(rgb, haze, fog)')
    if (id.endsWith('/src/valley.js')) return code
      .replace('const batches = []', 'const batches = []; const middle = (' + middleTrees.toString() + ')(THREE, meshes, ' + middle + ', transition, batches)')
      .replace('return { lake, landscape', 'scene.add(middle.mesh); return { lake, landscape')
      .replaceAll('transition, cells, batches)', 'transition, cells, batches, middle)')
      .replace('const near = low ? batch(scene, transitionGeometry(geometry, low, instances),', `
        const nearGeometry = low && transitionGeometry(geometry, low, instances)
        const layer = tree && middle.register(source, nearGeometry, distant)
        if (tree) swaps.push(() => layer.choose(window.forest.layered))
        const near = low ? batch(scene, nearGeometry,`)
      .replace('copy.distant = diameter', `
        if (tree && window.forest.layered) {
          const size = diameter / Math.sqrt(Math.min(detail, 1))
          // Keep small trees beside their taller neighbours in the middle
          // draw. A lower pixel budget should not strip a nearby crown.
          const canopy = Math.max(size, 8.5 / Math.sqrt(d2))
          if (size >= .27) near.pack(copy, visible, reflected, 1 - THREE.MathUtils.smoothstep(size, .27, .42))
          else if (canopy > .09) layer.pack(copy, 1 - THREE.MathUtils.smoothstep(canopy, .09, .123))
          else far.pack(copy, visible, reflected, 0)
          return
        }
        copy.distant = diameter`)
      .replace('const tree = trees.test(name)', `
        const tree = trees.test(name)
        const bytes = crowns[name]
        let distant = low
        if (bytes) {
          const n = geometry.attributes.position.array.length
          const original = { attributes: { ...low.attributes }, index: low.index }
          const notched = middle.decode(bytes, n)
          distant = middle.decode(outline[name], n)
          swaps.push(enabled => {
            const model = enabled ? notched : window.forest.layered ? distant : original
            low.setAttribute('position', model.attributes.position)
            low.setAttribute('normal', model.attributes.normal)
            low.setIndex(model.index)
          })
        }
      `)
      .replace('function family(', 'const crowns = ' + crowns + '; const outline = ' + outline + '; const swaps = []; function family(')
      .replace('let lastDetail,', 'let lastForest, lastDetail,')
      .replace('if (detail !== lastDetail', 'if (lastForest !== window.forest || detail !== lastDetail')
      .replace('lastDetail = detail', 'lastForest = window.forest; for (const swap of swaps) swap(lastForest.notched); lastDetail = detail')
      // Keep full branches longer. Below Auto we can also move the end
      // of the transition out without exceeding Auto's detail setting.
      .replace('const diameter = scale', `
        const later = tree && window.forest.reach > 1
        const reach = later ? Math.min(window.forest.reach, 1 / Math.sqrt(Math.min(detail, 1))) : 1
        const diameter = reach * scale`)
      .replace('coarse * 1.8', 'coarse * (later ? 1.55 : 1.8)')
      .replace('const target = copy.distant', 'if (tree && window.forest.ease) amount *= amount; const target = copy.distant')
  },
}

if (import.meta.main || process.argv[1]?.endsWith('trees-prototype.mjs')) {
  const server = await createServer({ plugins: [prototype], server: { host: '127.0.0.1', port: 5196 } })
  await server.listen()
  server.printUrls()
}
