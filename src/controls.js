import { landmarks } from './flight.js'

const movement = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyE', 'KeyQ', 'KeyC',
  'Space', 'ShiftLeft', 'ShiftRight'])
const find = selector => document.querySelector(selector)

export function bindSun(sun) {
  const tool = find('#sun-tool')
  const panel = find('#sun-panel')
  const toggle = find('#sun-toggle')
  const path = find('#sun-path')
  const arc = find('#sun-arc')
  const arcAngle = find('#arc-angle')
  const azimuth = find('#azimuth')
  const elevation = find('#elevation')
  const bearing = find('#bearing')
  const elevationAngle = find('#angle')
  let action
  function sync() {
    const northbound = sun.path === 'south-north'
    const replay = northbound && sun.phase === 180
    const next = replay ? 'Replay' : sun.paused ? 'Resume' : 'Pause'
    if (action !== next) {
      action = next
      tool.classList.toggle('paused', sun.paused)
      tool.title = sun.paused ? `Sun paused (P to ${action.toLowerCase()})` : 'Sun controls (P to pause)'
      toggle.title = `${action} the sun (P)`
      toggle.querySelector('span').textContent = action
      toggle.querySelector('use').setAttribute('href', sun.paused ? '#play' : '#pause')
    }
    if (!panel.matches(':popover-open')) return
    if (northbound) {
      arc.valueAsNumber = sun.phase
      const angle = Math.round(sun.elevation * 10) / 10
      const side = angle === 90 ? 'Zenith' : sun.azimuth === 180 ? 'South' : 'North'
      arcAngle.textContent = `${angle}° · ${side}`
      arc.setAttribute('aria-valuetext', angle === 90 ? '90° overhead' : `${angle}° above the horizon, ${side}`)
      return
    }
    azimuth.valueAsNumber = sun.azimuth
    elevation.valueAsNumber = sun.elevation
    bearing.textContent = azimuth.value + '°'
    elevationAngle.textContent = elevation.value + '°'
    azimuth.setAttribute('aria-valuetext', bearing.textContent + ' clockwise from north')
    elevation.setAttribute('aria-valuetext', elevationAngle.textContent + ' above the horizon')
  }
  panel.addEventListener('toggle', sync)
  toggle.addEventListener('click', () => {
    sun.toggle()
    sync()
  })
  path.addEventListener('change', () => {
    sun.setPath(path.value)
    find('#clockwise-controls').hidden = sun.path !== 'clockwise'
    find('#northbound-controls').hidden = sun.path !== 'south-north'
    path.blur()
    sync()
  })
  arc.addEventListener('input', () => {
    sun.seek(arc.valueAsNumber)
    sync()
  })
  azimuth.addEventListener('input', () => {
    sun.place(azimuth.valueAsNumber, sun.elevation)
    sync()
  })
  elevation.addEventListener('input', () => {
    sun.place(sun.azimuth, elevation.valueAsNumber)
    sync()
  })
  sync()
  return sync
}

function bindSettings(flight, renderer, redraw, { settings, save }) {
  const quality = find('#quality')
  const sensitivity = find('#sensitivity')
  const invert = find('#invert')
  const showFps = find('#show-fps')
  const stats = find('#stats')

  quality.value = settings.quality
  sensitivity.valueAsNumber = settings.sensitivity
  invert.checked = settings.invert
  showFps.checked = settings.showFps

  function sync() {
    if (settings.quality !== quality.value) renderer.quality(quality.value)
    settings.quality = quality.value
    settings.sensitivity = sensitivity.valueAsNumber
    settings.invert = invert.checked
    settings.showFps = showFps.checked
    flight.sensitivity = settings.sensitivity
    flight.invert = settings.invert
    stats.hidden = !settings.showFps
  }
  function change() {
    sync()
    save()
    redraw()
  }
  quality.addEventListener('change', change)
  sensitivity.addEventListener('input', change)
  invert.addEventListener('change', change)
  showFps.addEventListener('change', change)
  sync()
}

export function bindControls(flight, renderer, redraw, visit, session) {
  bindSettings(flight, renderer, redraw, session)
  const canvas = find('#world')
  const body = document.body.classList
  const fullscreen = find('#fullscreen')
  const pose = find('#pose')
  const sunPanel = find('#sun-panel')
  const hint = find('#look-hint')
  const mobile = matchMedia('(pointer: coarse)').matches
  let drag = null
  // Mouse look starts immediately. Only a user gesture can lock the pointer
  // for continuous turns beyond the edges of the window.
  let mouseLook = !mobile
  let lockPending = false

  function syncMouse() {
    body.toggle('looking', mouseLook)
    hint.hidden = mouseLook && (!canvas.requestPointerLock || document.pointerLockElement === canvas)
    hint.querySelector('span').textContent = mouseLook ? 'Click to lock' : 'Click to fly'
  }
  function lockMouse() {
    if (!canvas.requestPointerLock || lockPending || document.pointerLockElement === canvas) return
    lockPending = true
    try {
      canvas.requestPointerLock()?.catch(lockFailed)
    } catch {
      lockFailed()
    }
  }
  function lockFailed() {
    // Keep using ordinary mouse movement and allow another click to retry.
    lockPending = false
  }
  document.addEventListener('pointerlockerror', lockFailed)
  document.addEventListener('pointerlockchange', () => {
    lockPending = false
    if (document.pointerLockElement === canvas) {
      if (!mouseLook) document.exitPointerLock() // A request finished after we left.
      else syncMouse()
    } else if (mouseLook) {
      // The browser can consume Escape without sending a keydown.
      leaveFlight()
    }
  })
  syncMouse()

  function leaveFlight() {
    mouseLook = false
    syncMouse()
    if (document.pointerLockElement === canvas) document.exitPointerLock()
    drag = null
    flight.stop()
    body.remove('flying')
    find('#stick span').style.transform = ''
    redraw()
  }
  function releaseKey(code) {
    flight.keys.delete(code)
    if (!flight.keys.size && !drag) body.remove('flying')
  }

  canvas.addEventListener('pointerdown', event => {
    if (event.button !== 0 || drag) return
    if (event.pointerType === 'mouse') {
      if (sunPanel.matches(':popover-open')) sunPanel.hidePopover()
      mouseLook = true
      syncMouse()
      lockMouse()
      return
    }
    canvas.setPointerCapture(event.pointerId)
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY }
    body.add('flying')
  })
  canvas.addEventListener('mousemove', event => {
    if (!mouseLook) return
    flight.look(event.movementX, event.movementY)
    redraw()
  })
  canvas.addEventListener('pointermove', event => {
    if (drag?.id !== event.pointerId) return
    const dx = event.clientX - drag.x
    const dy = event.clientY - drag.y
    drag.x = event.clientX
    drag.y = event.clientY
    const scale = event.pointerType === 'touch' ? 2 : 1
    flight.look(dx * scale, dy * scale)
    redraw()
  })
  canvas.addEventListener('lostpointercapture', event => {
    if (drag?.id !== event.pointerId) return
    drag = null
    if (!flight.keys.size) body.remove('flying')
  })
  window.addEventListener('blur', leaveFlight)
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) leaveFlight()
    else redraw()
  })

  function openPanel(id) {
    leaveFlight()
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
  sunPanel.addEventListener('toggle', () => {
    if (sunPanel.matches(':popover-open')) leaveFlight()
  })
  pose.addEventListener('focus', leaveFlight)
  for (const name of renderer.poses) pose.add(new Option(name, name))
  pose.addEventListener('change', () => {
    renderer.selectPose(pose.value)
    pose.blur()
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
    if (code === 'Escape') return leaveFlight()
    if (event.altKey || event.metaKey || event.ctrlKey) return
    const dialog = find('dialog[open]')
    if (dialog) {
      if (!event.repeat && (code === 'KeyM' && dialog.id === 'atlas' ||
          code === 'KeyH' && dialog.id === 'guide')) dialog.close()
      return
    }
    if (event.target instanceof HTMLSelectElement) return
    if (movement.has(code)) {
      if (!mouseLook || event.target instanceof HTMLButtonElement) return
      event.preventDefault()
      if (event.repeat) return
      if (!code.startsWith('Shift')) lockMouse()
      flight.keys.add(code)
      body.add('flying')
      redraw()
    } else if (!event.repeat) {
      if (code === 'KeyH') openPanel('guide')
      if (code === 'KeyM') openPanel('atlas')
      if (code === 'KeyP') find('#sun-toggle').click()
      if (code === 'KeyR') visit(landmarks[0])
      if (code === 'KeyF' && !fullscreen.hidden) fullscreen.click()
    }
  })
  document.addEventListener('keyup', event => releaseKey(event.code))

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
      button.addEventListener('lostpointercapture', () => releaseKey(button.dataset.key))
    }
  }
}
