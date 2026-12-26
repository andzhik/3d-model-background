// Rebuild the scene, try the quick checks, then run everything else in parallel.
//
//   npm run verify -- woodlot            build, quick checks, then the full set
//   npm run verify -- woodlot --quick    stop after the quick checks
//   npm run verify -- --no-build         check and export the saved scene
//
// Site names are the check_ functions in model/check_flyover.py. Prints one line
// per step and only the useful end of a failed log. Full logs: reviews/verify.
import { spawn } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { landmarks, minimumAltitude } from '../src/flight.js'
import trails from '../test/trail-clearance.json' with { type: 'json' }

const root = fileURLToPath(new URL('..', import.meta.url))
const logs = new URL('reviews/verify/', import.meta.url)
const blender = process.env.BLENDER ?? 'E:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
const args = process.argv.slice(2)
const flags = args.filter(a => a.startsWith('--'))
const sites = args.filter(a => !a.startsWith('--'))
const unknown = flags.filter(f => !['--quick', '--no-build'].includes(f))
if (unknown.length) {
  console.error(`Unknown option ${unknown.join(' ')}. Use --quick or --no-build.`)
  process.exit(2)
}
mkdirSync(logs, { recursive: true })

function run(name, command, parameters) {
  const start = performance.now()
  return new Promise(resolve => {
    const child = spawn(command, parameters, { cwd: root })
    let log = ''
    child.stdout.on('data', data => { log += data })
    child.stderr.on('data', data => { log += data })
    child.on('error', error => { log += error.message })
    child.on('close', code => {
      writeFileSync(new URL(`${name}.log`, logs), log)
      const seconds = ((performance.now() - start) / 1000).toFixed(0)
      console.log(`${code === 0 ? 'ok  ' : 'FAIL'} ${name} ${seconds}s`)
      if (code !== 0) console.log(summary(name, log))
      resolve({ ok: code === 0, log })
    })
  })
}

// Keep the reason for a failure and leave the rest in the log file.
function summary(name, log) {
  const lines = log.split(/\r?\n/)
  let kept
  if (name === 'web-tests') {
    kept = lines.filter(l => /^\s*not ok|^\s+(location|error|expected|actual):|^\s+at .*test\.js/.test(l))
  } else {
    const start = lines.findLastIndex(l => l.startsWith('Traceback'))
    kept = start < 0 ? lines.filter(l => l.trim() && !/^(FLOORS |Blender |\d\d:\d\d\.\d+ )/.test(l)).slice(-12) : lines.slice(start).filter(l => !/^\s*[~^]+\s*$/.test(l))
  }
  return kept.slice(0, 24).map(l => `     ${l.slice(0, 240)}`).join('\n')
}

const blend = (name, script, options, scene = ['landscape/flyover.blend']) => run(name, blender, [
  '--background', '--factory-startup', '--python-exit-code', '1', ...scene,
  '--python', `landscape/model/${script}.py`, ...(options ? ['--', JSON.stringify(options)] : []),
])
const part = (name, checks, points) => blend(name, 'check_part', { checks, points })

// The same trail and landing limits as test/flight.test.js, before exporting.
function clearance(log) {
  const line = log.split(/\r?\n/).find(l => l.startsWith('FLOORS '))
  if (!line) return false
  const { causes, ...grid } = JSON.parse(line.slice(7))
  const places = [
    ...trails.map(([x, y, limit]) => ({ name: 'trail', x, y, limit })),
    ...landmarks.map(({ name, eye: [x, y, limit] }) => ({ name, x, y, limit })),
  ]
  const high = places.flatMap(({ name, x, y, limit }, i) => {
    const floor = minimumAltitude(grid, x, y)
    return floor < limit ? [] : [`     ${name} (${x}, ${y}): floor ${floor.toFixed(2)}, limit ${limit}. Raised by ${causes[i]}`]
  })
  console.log(`${high.length ? 'FAIL' : 'ok  '} flight clearance at ${places.length} points`)
  if (high.length) console.log(high.join('\n'))
  return !high.length
}

function finish(ok) {
  console.log(ok ? 'PASSED' : 'FAILED. Full logs are in landscape/reviews/verify.')
  process.exit(ok ? 0 : 1)
}

if (!flags.includes('--no-build') && !(await blend('build', 'flyover', null, [])).ok) finish(false)

const points = [...trails, ...landmarks.map(l => l.eye)].map(([x, y]) => [x, y])
const quick = await part('quick', [...new Set([...sites, 'trails'])], points)
if (!clearance(quick.log) || !quick.ok) finish(false)
if (flags.includes('--quick')) finish(true)

// Let every step finish so that one round reports all the failures.
const node = (name, ...parameters) => run(name, process.execPath, parameters)
const results = await Promise.all([
  part('sites', 'sites'),
  part('rest', 'rest'),
  blend('map', 'render_atlas'),
  blend('export', 'export_web').then(async exported => exported.ok ? Promise.all([
    node('web-tests', '--test', '--test-reporter=tap'),
    node('web-build', 'node_modules/vite/bin/vite.js', 'build'),
  ]) : exported),
])
finish(results.flat().every(r => r.ok))
