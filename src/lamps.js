import { DataTexture, FloatType, Matrix4, RGBAFormat, Vector3, Vector4 } from 'three'

// One row per square of ground, one texel per nearby light. A light reaches
// exactly one cell width, so only its own cell and eight neighbours need it.
export const lampRadius = 5

export function lampGrid(meshes) {
  const lights = []
  for (const { lamps, matrices } of meshes) {
    if (!lamps) continue
    for (let i = 0; i < matrices.length; i += 16) {
      const transform = new Matrix4().fromArray(matrices, i)
      for (const [x, y, z, power] of lamps) {
        const p = new Vector3(x, y, z).applyMatrix4(transform)
        lights.push(new Vector4(p.x, p.y, p.z, power))
      }
    }
  }
  const xs = lights.map(p => Math.floor(p.x / lampRadius))
  const ys = lights.map(p => Math.floor(p.y / lampRadius))
  const left = Math.min(0, ...xs) - 1, bottom = Math.min(0, ...ys) - 1
  const width = Math.max(0, ...xs) - left + 2, height = Math.max(0, ...ys) - bottom + 2
  const cells = Array.from({ length: width * height }, () => [])
  lights.forEach((light, i) => {
    for (let y = ys[i] - 1; y <= ys[i] + 1; y++) {
      for (let x = xs[i] - 1; x <= xs[i] + 1; x++) {
        cells[(y - bottom) * width + x - left].push(light)
      }
    }
  })
  const stride = Math.max(1, ...cells.map(cell => cell.length))
  const data = new Float32Array(cells.length * stride * 4)
  cells.forEach((cell, row) => {
    cell.forEach((light, i) => light.toArray(data, (row * stride + i) * 4))
  })
  const texture = new DataTexture(data, stride, cells.length, RGBAFormat, FloatType)
  texture.needsUpdate = true
  return { texture, bounds: new Vector4(left, bottom, width, height) }
}
