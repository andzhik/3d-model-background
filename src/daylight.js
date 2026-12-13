import { OrthographicCamera, Vector3 } from 'three'
import daylight from '../landscape/model/valley/daylight.json' with { type: 'json' }

// Toward the visible disc in Blender world coordinates (+Z up).
export const sun = new Vector3(...daylight.sunDirection).normalize()

export function shadowCameras(lemurPosition) {
  // At sunset even a 3 m figure can cast a 67 m shadow. Crop only the
  // moving map's width and height, keeping the valley's full depth range.
  function light(center, halfWidth, top, bottom) {
    const camera = new OrthographicCamera(-halfWidth, halfWidth, top, bottom, 1, 1280)
    camera.position.copy(center).addScaledVector(sun, 640)
    camera.up.set(0, 0, 1)
    camera.lookAt(center)
    camera.updateMatrixWorld()
    return camera
  }
  const world = light(new Vector3(), 239, 174, -36)
  const center = lemurPosition.clone()
  center.z += 1.5
  const local = light(center, 2.6, 2.6, -2.6)
  return { world, local }
}
