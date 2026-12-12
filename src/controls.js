import { landmarks } from './flight.js'

const movement = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyE', 'KeyQ', 'KeyC',
  'Space', 'ShiftLeft', 'ShiftRight'])
const find = selector => document.querySelector(selector)

export function bindControls(flight, renderer, redraw, visit) {
  const canvas = find('#world')
  const body = document.body.classList
  const start = find('#start')
  const fullscreen = find('#fullscreen')
  const mobile = matchMedia('(pointer: coarse)').matches
  let drag = null

  function stop() {
    drag = null
    flight.stop()
    body.remove('flying', 'dragging')
    find('#stick span').style.transform = ''
    redraw()
  }
  function unlock() {
    if (document.pointerLockElement) document.exitPointerLock()
    stop()
  }
  function useDrag() {
    body.add('dragging')
    start.blur()
  }
  async function capture() {
    if (mobile || document.pointerLockElement) return
    start.blur()
    try {
      await canvas.requestPointerLock()
    } catch {
      useDrag()
    }
  }
  start.addEventListener('click', capture)
  document.addEventListener('pointerlockerror', useDrag)
  document.addEventListener('pointerlockchange', () => {
    const locked = document.pointerLockElement === canvas
    body.toggle('locked', locked)
    if (locked) {
      body.remove('dragging')
      body.add('flying')
    } else stop()
  })
  document.addEventListener('mousemove', event => {
    if (document.pointerLockElement === canvas) {
      flight.look(event.movementX, event.movementY)
      redraw()
    }
  })
  canvas.addEventListener('pointerdown', event => {
    if (document.pointerLockElement || event.button !== 0 || drag) return
    canvas.setPointerCapture(event.pointerId)
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY, moved: false }
  })
  canvas.addEventListener('pointermove', event => {
    if (drag?.id !== event.pointerId) return
    const dx = event.clientX - drag.x
    const dy = event.clientY - drag.y
    if (!drag.moved && Math.hypot(dx, dy) < 3) return
    drag.moved = true
    drag.x = event.clientX
    drag.y = event.clientY
    const scale = event.pointerType === 'touch' ? 2 : 1
    flight.look(dx * scale, dy * scale)
    redraw()
  })
  canvas.addEventListener('pointerup', event => {
    if (drag?.id !== event.pointerId) return
    if (!drag.moved && event.pointerType === 'mouse') capture()
    drag = null
  })
  canvas.addEventListener('pointercancel', () => { drag = null })
  window.addEventListener('blur', unlock)
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) unlock()
    else redraw()
  })

  function openPanel(id) {
    unlock()
    find('#' + id).showModal()
  }
  for (const button of document.querySelectorAll('[data-dialog]')) {
    button.addEventListener('click', () => openPanel(button.dataset.dialog))
  }
  for (const dialog of document.querySelectorAll('dialog')) {
    dialog.addEventListener('click', event => {
      if (event.target !== dialog) return
      const rect = dialog.getBoundingClientRect()
      if (event.clientX < rect.left || event.clientX > rect.right ||
          event.clientY < rect.top || event.clientY > rect.bottom) dialog.close()
    })
    dialog.addEventListener('close', () => document.activeElement.blur())
  }
  find('#reset').addEventListener('click', () => {
    find('#preferences').close()
    visit(landmarks[0])
  })
  find('#quality').addEventListener('change', event => {
    renderer.quality(event.target.value)
    redraw()
  })
  find('#sensitivity').addEventListener('input', event => { flight.sensitivity = event.target.valueAsNumber })
  find('#invert').addEventListener('change', event => { flight.invert = event.target.checked })
  find('#show-fps').addEventListener('change', event => {
    find('#stats').hidden = !event.target.checked
    redraw()
  })

  fullscreen.hidden = !document.fullscreenEnabled
  fullscreen.addEventListener('click', async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else await document.documentElement.requestFullscreen()
    } catch {
      fullscreen.hidden = true
    }
    fullscreen.blur()
  })
  document.addEventListener('fullscreenchange', () => {
    const full = !!document.fullscreenElement
    fullscreen.querySelector('use').setAttribute('href', full ? '#shrink' : '#expand')
    fullscreen.title = full ? 'Exit fullscreen (F)' : 'Enter fullscreen (F)'
    fullscreen.setAttribute('aria-label', fullscreen.title)
  })

  document.addEventListener('keydown', event => {
    const code = event.code
    if (event.altKey || event.metaKey || event.ctrlKey) return
    const dialog = find('dialog[open]')
    if (dialog) {
      if (!event.repeat && (code === 'KeyM' && dialog.id === 'atlas' ||
          code === 'KeyH' && dialog.id === 'guide')) dialog.close()
      return
    }
    if (code === 'Space' && event.target instanceof HTMLButtonElement) return
    if (movement.has(code)) {
      event.preventDefault()
      flight.keys.add(code)
      body.add('flying')
      redraw()
    } else if (!event.repeat) {
      if (code === 'Escape') unlock()
      if (code === 'KeyH') openPanel('guide')
      if (code === 'KeyM') openPanel('atlas')
      if (code === 'KeyR') visit(landmarks[0])
      if (code === 'KeyF' && !fullscreen.hidden) fullscreen.click()
    }
  })
  document.addEventListener('keyup', event => {
    flight.keys.delete(event.code)
    if (!flight.keys.size && !document.pointerLockElement) body.remove('flying')
  })

  if (mobile) {
    body.add('mobile')
    find('#touch').hidden = false
    const stick = find('#stick')
    const steer = event => {
      const rect = stick.getBoundingClientRect()
      const dx = event.clientX - rect.left - rect.width / 2
      const dy = event.clientY - rect.top - rect.height / 2
      const length = Math.max(34, Math.hypot(dx, dy))
      flight.stick.x = dx / length
      flight.stick.y = -dy / length
      stick.firstElementChild.style.transform = `translate(${34 * dx / length}px,${34 * dy / length}px)`
      redraw()
    }
    stick.addEventListener('pointerdown', event => { stick.setPointerCapture(event.pointerId); steer(event) })
    stick.addEventListener('pointermove', event => { if (stick.hasPointerCapture(event.pointerId)) steer(event) })
    stick.addEventListener('lostpointercapture', () => {
      flight.stick.x = flight.stick.y = 0
      stick.firstElementChild.style.transform = ''
    })
    for (const button of document.querySelectorAll('[data-key]')) {
      button.addEventListener('pointerdown', event => {
        button.setPointerCapture(event.pointerId)
        flight.keys.add(button.dataset.key)
        redraw()
      })
      button.addEventListener('lostpointercapture', () => flight.keys.delete(button.dataset.key))
    }
  }
}
