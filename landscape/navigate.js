import { MathUtils, Vector3 } from 'three'

export function navigate(canvas, camera, renderer, draw) {
  const pivot = camera
    .getWorldDirection(new Vector3())
    .multiplyScalar(14)
    .add(camera.position)
  const initial = camera.position.clone().sub(pivot)
  const tilt = camera.rotation.x
  const clamp = MathUtils.clamp
  let yaw = 0,
    pitch = 0,
    zoom = 1
  const pointers = new Map()
  function redraw() {
    const aspect = canvas.clientWidth / canvas.clientHeight
    const portrait = clamp((1.2 - aspect) / 0.75, 0, 1)
    camera.aspect = aspect
    camera.fov = Math.min(
      44 + 7 * portrait,
      MathUtils.radToDeg(2 * Math.atan(0.93 / aspect)),
    )
    camera.zoom = zoom
    camera.updateProjectionMatrix()
    camera.rotation.set(tilt + pitch, yaw - portrait * 0.065, 0, 'YXZ')
    camera.position
      .copy(initial)
      .applyAxisAngle(new Vector3(0, 1, 0), yaw)
      .add(pivot)
    draw()
  }

  function resize() {
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
    renderer.setSize(canvas.clientWidth, canvas.clientHeight, false)
    redraw()
  }

  function reset() {
    pitch = yaw = 0
    zoom = 1
    redraw()
  }

  function separation() {
    const [a, b] = pointers.values()
    return Math.max(1, Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY))
  }

  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId)
    pointers.set(e.pointerId, e)
  })
  canvas.addEventListener('pointermove', (e) => {
    const prev = pointers.get(e.pointerId)
    if (!prev) return
    if (pointers.size === 2) {
      const before = separation()
      pointers.set(e.pointerId, e)
      zoom = clamp((zoom * separation()) / before, 1, 2.6)
    } else {
      const speed = 0.0013 / zoom
      yaw = clamp(yaw + (e.clientX - prev.clientX) * speed, -0.16, 0.16)
      pitch = clamp(pitch - (e.clientY - prev.clientY) * speed, -0.07, 0.095)
      pointers.set(e.pointerId, e)
    }
    redraw()
  })
  canvas.addEventListener('lostpointercapture', (e) =>
    pointers.delete(e.pointerId),
  )
  canvas.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault()
      zoom = clamp(zoom * Math.exp(-0.001 * e.deltaY), 1, 2.6)
      redraw()
    },
    { passive: false },
  )
  canvas.addEventListener('dblclick', reset)
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Home' || e.key === 'Escape') reset()
  })
  window.addEventListener('resize', resize)
  resize()
}
