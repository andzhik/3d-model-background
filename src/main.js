import { Flight } from './flight.js'
import { rememberFlight } from './session.js'
import { Lighting } from './daylight.js'
import { loadValley } from './valley.js'
import { createRenderer } from './renderer.js'
import { createHud } from './hud.js'
import { bindControls, bindLighting } from './controls.js'

const status = document.querySelector('#status')
const stats = document.querySelector('#stats')
const canvas = document.querySelector('#world')

async function start() {
  const { grid, meshes } = await loadValley()
  const flight = new Flight(grid)
  const session = rememberFlight(flight)
  const lighting = new Lighting(matchMedia('(max-aspect-ratio: 3/5)').matches)
  const renderer = createRenderer(canvas, meshes, session.settings.quality)
  const hud = createHud(visit)
  let viewDirty = true
  let last = 0
  let frames = 0
  let seconds = 0

  function visit(place) {
    flight.visit(place)
    session.save()
    redraw()
  }
  function redraw() {
    viewDirty = true
    if (document.hidden) last = frames = seconds = 0
  }
  function frame(now) {
    requestAnimationFrame(frame)
    if (document.hidden) return
    // Hover at up to 30 FPS. Lighting changes don't count as camera motion.
    const moving = viewDirty || flight.keys.size || flight.stick.x || flight.stick.y || flight.velocity.lengthSq()
    if (!moving && now - last < 1000 / 30 - 1) return
    const dt = last ? (now - last) / 1000 : 0
    last = now
    if (lighting.active.advance(dt)) syncLighting()
    renderer.measure(moving ? dt : 0)
    if (moving) {
      flight.advance(Math.min(dt, .08))
      hud(flight)
      session.schedule()
      viewDirty = false
    }
    renderer.draw(now / 1000, lighting, moving ? flight : null)
    if (!stats.hidden) {
      if (dt) {
        seconds += dt
        frames++
      }
      if (seconds >= .5) {
        stats.textContent = Math.round(frames / seconds) + ' FPS'
        frames = seconds = 0
      }
    }
  }
  const syncLighting = bindLighting(lighting)
  bindControls(flight, renderer, redraw, visit, session)
  window.addEventListener('resize', () => {
    renderer.resize()
    redraw()
  })
  canvas.addEventListener('webglcontextrestored', () => location.reload())
  frame(performance.now())
  status.hidden = true
  document.body.classList.add('ready')
}

start().catch(error => {
  console.error(error)
  status.textContent = 'Unable to load the valley. Check that WebGL 2 is enabled and reload the page.'
  canvas.style.background = 'center / cover url(' + new URL('../images/yoga-lemur.png', import.meta.url) + ')'
})
