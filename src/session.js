const storageKey = 'alpenglow.flight.v1'

function load() {
  try {
    return JSON.parse(window.localStorage.getItem(storageKey)) ?? {}
  } catch {
    // Storage can be blocked, or the saved JSON may be incomplete.
    return {}
  }
}

export function rememberFlight(flight) {
  const saved = load()
  if (saved.view) flight.restore(saved.view)
  const settings = {
    quality: ['auto', 'performance', 'high'].includes(saved.quality) ? saved.quality : 'auto',
    sensitivity: Number.isFinite(saved.sensitivity) && saved.sensitivity >= .3 && saved.sensitivity <= 2.5
      ? saved.sensitivity : 1,
    invert: saved.invert === true,
    showFps: saved.showFps === true,
  }

  function snapshot() {
    const { position: { x, y, z }, heading, pitch } = flight
    return JSON.stringify({ view: { x, y, z, heading, pitch }, ...settings })
  }

  let previous = snapshot()
  let timer
  function save() {
    clearTimeout(timer)
    timer = null
    const current = snapshot()
    if (current === previous) return
    try {
      window.localStorage.setItem(storageKey, current)
      previous = current
    } catch {
      // A full or disabled store should never interrupt flight.
    }
  }

  // Sample the latest view during continuous motion, including the last
  // frame of coasting. A reload may happen before the timer or next frame.
  function schedule() {
    timer ??= setTimeout(save, 500)
  }
  window.addEventListener('pagehide', save)
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) save()
  })
  return { settings, save, schedule }
}
