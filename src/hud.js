import { bounds, edge, landmarks, locationName } from './flight.js'

const find = selector => document.querySelector(selector)
const bearings = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
const degrees = 180 / Math.PI
const spacing = 13

function compass() {
  const dial = find('#dial')
  // Repeat beyond both ends so north scrolls past without a seam.
  for (let i = -18; i <= 90; i++) {
    const tick = document.createElement('i')
    tick.style.left = i * spacing + 'px'
    if (i % 9 === 0) {
      tick.className = 'major'
      const label = document.createElement('b')
      label.textContent = bearings[(i / 9 + 8) % 8]
      tick.append(label)
    }
    dial.append(tick)
  }
  return heading => {
    dial.style.transform = `translateX(${-((heading + 360) % 360) * spacing / 5}px)`
  }
}

// The Blender Atlas camera spans 629 metres horizontally in the 4:3 render.
const mapWidth = 629
const mapHeight = mapWidth * .75
const miniSpan = 120
const percent = fraction => fraction * 100 + '%'

export function createHud(visit) {
  const turn = compass()
  const place = find('#place')
  const yoga = find('#yoga')
  const hints = find('.hints')
  const height = find('#height')
  const speed = find('#speed-value')
  const miniature = find('.minimap img')
  miniature.style.width = percent(mapWidth / miniSpan)
  const arrow = find('.minimap .pointer')
  const limit = find('#limit')
  const map = find('#map')
  const pins = find('#pins')
  const player = find('#map .pointer')
  const perimeter = find('#perimeter')
  // Drawn around a unit circle. The layout stretches it over the valley.
  const outline = Array.from({ length: 180 }, (_, i) => {
    const bearing = i * Math.PI / 90
    return [Math.cos(bearing), -Math.sin(bearing)].map(n => (n * edge(bearing)).toFixed(4)).join(' ')
  })
  find('#perimeter path').setAttribute('d', `M${outline.join('L')}Z`)
  const square = matchMedia('(max-width: 690px)')
  const width = () => square.matches ? mapHeight : mapWidth
  const markers = landmarks.map(landmark => {
    // Labels occupy two staggered columns. Only the geographic endpoint
    // of each leader moves when the Atlas is cropped to a square.
    const [left, top] = landmark.label.map(n => n + '%')
    const line = document.createElementNS(pins.namespaceURI, 'line')
    const dot = document.createElementNS(pins.namespaceURI, 'circle')
    line.setAttribute('x1', left)
    line.setAttribute('y1', top)
    dot.setAttribute('r', 5)
    pins.append(line, dot)
    const button = document.createElement('button')
    button.style.left = left
    button.style.top = top
    button.textContent = landmark.name
    function jump() {
      find('#atlas').close()
      visit(landmark)
    }
    button.addEventListener('click', jump)
    dot.addEventListener('click', jump)
    map.append(button)
    return { line, dot, pin: landmark.pin ?? landmark.aim }
  })
  function layout() {
    perimeter.style.width = percent(bounds.east * 2 / width())
    perimeter.style.height = percent(bounds.north * 2 / mapHeight)
    for (const { line, dot, pin: [x, y] } of markers) {
      const left = percent(.5 + x / width())
      const top = percent(.5 - y / mapHeight)
      line.setAttribute('x2', left)
      line.setAttribute('y2', top)
      dot.setAttribute('cx', left)
      dot.setAttribute('cy', top)
    }
  }
  square.addEventListener('change', layout)
  layout()

  function setText(node, value) {
    if (node.textContent !== value) node.textContent = value
  }
  return flight => {
    const { x, y, z } = flight.position
    const heading = flight.heading * degrees
    turn(heading)
    // Stop panning at the edge of the Atlas, sliding the arrow instead.
    const edge = (mapHeight - miniSpan) / 2
    const center = Math.max(-edge, Math.min(edge, y))
    const dx = percent((miniSpan / 2 - x) / mapWidth - .5)
    const dy = percent((miniSpan / 2 + center) / mapHeight - .5)
    miniature.style.transform = `translate(${dx}, ${dy})`
    player.style.left = percent(.5 + x / width())
    player.style.top = percent(.5 - y / mapHeight)
    player.style.transform = `rotate(${heading}deg)`
    arrow.style.top = percent(.5 + (center - y) / miniSpan)
    arrow.style.transform = `translateY(-50%) rotate(${heading}deg)`
    limit.hidden = !flight.limit
    setText(limit, flight.limit)
    setText(height, Math.round(z).toString())
    setText(speed, Math.round(flight.speed * 3.6).toString())
    const location = locationName(flight.position)
    setText(place, location)
    yoga.hidden = location !== 'Lotus Point'
    hints.hidden = !yoga.hidden
  }
}
