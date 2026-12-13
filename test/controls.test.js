import assert from 'node:assert/strict'
import test from 'node:test'
import { bindControls } from '../src/controls.js'
import { Flight } from '../src/flight.js'

function send(target, type, props = {}) {
  const event = new Event(type)
  for (const [key, value] of Object.entries(props)) Object.defineProperty(event, key, { value })
  target.dispatchEvent(event)
}

// Only the DOM and pointer lock are simulated. Events drive the same Flight as the app.
function controls({ mobile = false } = {}) {
  const elements = new Map()
  function find(selector) {
    if (!elements.has(selector)) elements.set(selector, new EventTarget())
    return elements.get(selector)
  }
  const canvas = find('#world')
  canvas.setPointerCapture = () => {}
  const doc = new EventTarget()
  doc.body = { classList: { add() {}, remove() {}, toggle() {} } }
  const dialogs = ['atlas', 'guide', 'preferences'].map(id => {
    const dialog = find('#' + id)
    dialog.id = id
    dialog.showModal = () => { dialog.open = true }
    dialog.close = () => {
      dialog.open = false
      send(dialog, 'close')
    }
    return dialog
  })
  doc.activeElement = { blur() {} }
  doc.querySelector = selector => selector === 'dialog[open]' ? dialogs.find(d => d.open) : find(selector)
  doc.querySelectorAll = selector => selector === 'dialog' ? dialogs : []
  find('#stick span').style = {}
  find('#look-hint').querySelector = () => find('#look-hint span')
  const sun = find('#sun-panel')
  sun.matches = () => sun.open
  canvas.requestPointerLock = () => {
    doc.pointerLockElement = canvas
    send(doc, 'pointerlockchange')
  }
  doc.exitPointerLock = () => {
    doc.pointerLockElement = null
    send(doc, 'pointerlockchange')
  }
  Object.assign(globalThis, {
    document: doc, window: new EventTarget(), matchMedia: () => ({ matches: mobile }),
    HTMLSelectElement: class {}, HTMLButtonElement: class {},
  })
  const flight = new Flight({ size: 3, step: 100, heights: new Float32Array(9) })
  bindControls(flight, { poses: [] }, () => {}, place => flight.visit(place))
  const click = () => send(canvas, 'pointerdown', { button: 0, pointerType: 'mouse' })
  const move = () => send(canvas, 'mousemove', { movementX: 10, movementY: 5, buttons: 0 })
  const press = code => send(doc, 'keydown', { code })
  return { flight, doc, canvas, find, click, move, press }
}

test('mouse look works immediately and keeps sensitivity and inversion after locking', () => {
  const { flight, doc, canvas, find, click, move } = controls()
  find('#sensitivity').valueAsNumber = 2
  send(find('#sensitivity'), 'input')
  find('#invert').checked = true
  send(find('#invert'), 'change')
  const { heading, pitch } = flight
  move()
  assert.ok(!doc.pointerLockElement)
  assert.ok(Math.abs(flight.heading - heading - .046) < 1e-10)
  click()
  assert.equal(doc.pointerLockElement, canvas)
  move()
  assert.ok(Math.abs(flight.heading - heading - .092) < 1e-10)
  assert.ok(Math.abs(flight.pitch - pitch - .046) < 1e-10)
})

test('a flight key locks the mouse and Space ascends without an initial click', () => {
  const { flight, doc, canvas, press } = controls()
  const altitude = flight.position.z
  press('Space')
  assert.equal(doc.pointerLockElement, canvas)
  flight.advance(.1)
  assert.ok(flight.position.z > altitude)
})

test('Escape before the first lock disables both look and movement until a landscape click', () => {
  const { flight, doc, canvas, press, move, click } = controls()
  const { heading } = flight
  press('Escape')
  move()
  press('KeyW')
  flight.advance(.1)
  assert.ok(!doc.pointerLockElement)
  assert.equal(flight.speed, 0)
  assert.equal(flight.heading, heading)
  click()
  assert.equal(doc.pointerLockElement, canvas)
  assert.equal(flight.heading, heading)
  move()
  assert.ok(flight.heading > heading)
  press('KeyW')
  flight.advance(.1)
  assert.ok(flight.speed > 0)
})

test('Escape, focus loss and a browser unlock stop flight until the next landscape click', () => {
  const { doc, canvas, flight, click, move, press } = controls()
  for (const exit of [
    () => press('Escape'),
    () => send(window, 'blur'),
    () => doc.exitPointerLock(),
    () => {
      doc.hidden = true
      send(doc, 'visibilitychange')
      doc.hidden = false
      send(doc, 'visibilitychange')
    },
  ]) {
    click()
    assert.equal(doc.pointerLockElement, canvas)
    press('KeyW')
    flight.advance(.1)
    assert.ok(flight.speed > 0)
    const { heading } = flight
    exit()
    move()
    press('KeyD')
    flight.advance(.1)
    assert.ok(!doc.pointerLockElement)
    assert.equal(flight.speed, 0)
    assert.equal(flight.heading, heading)
  }
})

test('closing the map, guide, sun controls or pose picker leaves the cursor free', () => {
  const { doc, canvas, flight, find, click, move, press } = controls()
  const sun = find('#sun-panel')
  const pose = find('#pose')
  for (const [open, close] of [
    [() => press('KeyM'), () => find('#atlas').close()],
    [() => press('KeyH'), () => press('KeyH')],
    [() => { sun.open = true; send(sun, 'toggle') }, () => { sun.open = false; send(sun, 'toggle') }],
    [() => send(pose, 'focus'), () => send(pose, 'blur')],
  ]) {
    click()
    press('KeyW')
    const { heading } = flight
    open()
    assert.ok(!doc.pointerLockElement)
    assert.equal(flight.keys.size, 0)
    move()
    close()
    move()
    assert.ok(!doc.pointerLockElement)
    assert.equal(flight.heading, heading)
    click()
    assert.equal(doc.pointerLockElement, canvas)
    move()
    assert.ok(flight.heading > heading)
  }
})

test('a late lock after Escape is released and a denied lock still allows mouse look and retry', () => {
  const { doc, canvas, flight, click, move, press } = controls()
  const grant = canvas.requestPointerLock
  canvas.requestPointerLock = () => {}
  click()
  press('Escape')
  grant()
  assert.ok(!doc.pointerLockElement)
  const { heading } = flight
  move()
  assert.equal(flight.heading, heading)
  click()
  send(doc, 'pointerlockerror')
  move()
  assert.ok(flight.heading > heading)
  canvas.requestPointerLock = grant
  click()
  assert.equal(doc.pointerLockElement, canvas)
})

test('touch drags turn the view only while captured and never lock the cursor', () => {
  const { doc, canvas, flight, move } = controls({ mobile: true })
  const touch = { pointerId: 2, pointerType: 'touch', clientX: 50, clientY: 50 }
  const { heading } = flight
  move()
  assert.equal(flight.heading, heading)
  send(canvas, 'pointerdown', { ...touch, button: 0 })
  send(canvas, 'pointermove', { ...touch, clientX: 70 })
  const turned = flight.heading
  assert.ok(turned > heading)
  send(canvas, 'pointerup', touch)
  send(canvas, 'lostpointercapture', touch)
  send(canvas, 'pointermove', touch)
  assert.equal(flight.heading, turned)
  assert.ok(!doc.pointerLockElement)
})
