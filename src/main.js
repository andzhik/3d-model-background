import { Flight } from './flight.js'
import { loadValley } from './valley.js'
import { createRenderer } from './renderer.js'
import { createHud } from './hud.js'
import { bindControls } from './controls.js'

const status = document.querySelector('#status')
const stats = document.querySelector('#stats')
const canvas = document.querySelector('#world')

async function start() {
  const { grid, meshes } = await loadValley()
  const flight = new Flight(grid)
  const renderer = createRenderer(canvas, meshes)
  const hud = createHud(visit)
  let queued = false
  let lastInput = 0
  let last = 0
  let frames = 0
  let seconds = 0

  function visit(place) {
    flight.visit(place)
    redraw()
  }
  function redraw() {
    lastInput = performance.now()
    schedule()
  }
  function schedule() {
    if (!queued) requestAnimationFrame(frame)
    queued = true
  }
  function frame(now) {
    queued = false
    const dt = last ? (now - last) / 1000 : 0
    flight.advance(Math.min(dt, .08))
    renderer.measure(dt)
    renderer.draw(flight)
    hud(flight)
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
    // The entire scene is static at rest. Wake up on input or resize.
    if (flight.keys.size || flight.stick.x || flight.stick.y || flight.velocity.lengthSq() || now - lastInput < 100) {
      last = now
      schedule()
    } else {
      last = frames = seconds = 0
      if (!stats.hidden) stats.textContent = 'Idle'
    }
  }
  bindControls(flight, renderer, redraw, visit)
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
  status.textContent = 'Unable to start the flight. Check that WebGL 2 is enabled and reload the page.'
  canvas.style.background = 'center / cover url(' + new URL('../images/yoga-lemur.png', import.meta.url) + ')'
})
