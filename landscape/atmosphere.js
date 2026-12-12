import * as THREE from 'three'
import { Reflector } from 'three/addons/objects/Reflector.js'

// The GLB includes the sky shell and solar sphere. Tie the glow and
// specular path to the same direction so the sun can move later.
export function atmosphere(world, camera) {
  const sun = world.getObjectByName('SolarDisc')
  const sky = world.getObjectByName('Firmament')
  const sunlight = sun.position.clone().sub(camera.position).normalize()
  sun.material = new THREE.MeshBasicMaterial({ color: 0xfffef3, fog: false })
  sky.material = new THREE.ShaderMaterial({
    uniforms: { sunlight: { value: sunlight } },
    vertexShader: `
      varying vec3 direction;
      void main() {
        direction = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }
    `,
    fragmentShader: `
      uniform vec3 sunlight;
      varying vec3 direction;
      void main() {
        vec3 ray = normalize(direction);
        float d = distance(ray, sunlight);
        float altitude = smoothstep(-.005, .36, ray.y);
        vec3 sky = mix(vec3(1.,.73,.59), vec3(.29,.44,.72), altitude);
        sky = mix(sky, vec3(1.,.74,.46), .92 * exp(-4.8*d));
        sky += vec3(.2,.12,.014)*exp(-12.*d) + vec3(.6,.53,.31)*exp(-69.*d);
        gl_FragColor = vec4(sky,1.);
        #include <colorspace_fragment>
      }
    `,
  })
  return sunlight
}

export function reflectiveLake(world, sunlight) {
  const mesh = world.getObjectByName('Lake')
  // Reflector expects a local +Z surface normal. Preserve the Blender grid
  // in world space while changing its local axes.
  const water = new Reflector(mesh.geometry.rotateX(Math.PI / 2), {
    textureWidth: 1280,
    textureHeight: 768,
    multisample: 0,
    shader: lakeShader,
  })
  water.material.uniforms.sunlight.value = sunlight
  water.name = mesh.name
  water.rotation.x = -Math.PI / 2
  mesh.parent.add(water)
  mesh.removeFromParent()
  return water
}

const lakeShader = {
  name: 'Lake ripples',
  uniforms: {
    ...Reflector.ReflectorShader.uniforms,
    sunlight: { value: null },
    time: { value: 0 },
  },
  vertexShader: `
    uniform mat4 textureMatrix;
    uniform float time;
    varying vec4 mirror;
    varying vec3 point;
    void main() {
      vec3 p = position;
      p.z += .014*sin(2.6*p.y+.8*p.x+time) + .009*cos(3.3*p.x-1.4*p.y-.8*time);
      mirror = textureMatrix * vec4(p, 1.);
      point = (modelMatrix * vec4(p, 1.)).xyz;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.);
    }
  `,
  fragmentShader: `
    uniform sampler2D tDiffuse;
    uniform float time;
    uniform vec3 sunlight;
    varying vec4 mirror;
    varying vec3 point;

    float hash(vec2 p) {
      vec3 p3 = fract(vec3(p.xyx) * .1031);
      p3 += dot(p3, p3.yzx + 33.33);
      return fract((p3.x + p3.y) * p3.z);
    }

    float noise(vec2 p) {
      vec2 i = floor(p);
      vec2 f = fract(p);
      f = f*f*(3.-2.*f);
      return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
                 mix(hash(i+vec2(0,1)),hash(i+1.),f.x), f.y);
    }

    void main() {
      vec3 ray = normalize(point-cameraPosition);
      vec3 n = normalize(cross(dFdx(point),dFdy(point)));
      float near = smoothstep(.035,.31,-ray.y);
      vec2 uv = mirror.xy / mirror.w;
      vec2 p = point.xz;
      float facet = clamp((n.x*.62+n.z)*13.,-1.,1.);
      float ripple = noise(p*vec2(2.,11.) + time*.7)-.5;
      float wave = noise(p*vec2(1.2,4.7) - time*.5)-.5;
      float broken = ripple+.78*wave;
      vec2 offset = vec2(broken*.016,broken*.041) + n.xz*vec2(.11,.31);
      uv += offset * (.37+.63*near);
      vec3 reflection = texture2D(tDiffuse,uv).rgb;
      vec3 deep = mix(vec3(.012,.072,.192),vec3(.012,.339,.51),near);
      deep *= .9 + (.49*facet + wave*.12) * near;
      float shore = smoothstep(.17,.63,abs(ray.x));
      vec3 lake = mix(deep,reflection*vec3(.93,.96,1.),
                      mix(.59,.06,sqrt(near)) + .17*shore);
      lake *= 1.-shore*.4;
      float across = abs(ray.x - sunlight.x + offset.x*1.4);
      float streak = exp(-across*(180.-158.*near));
      float scatter = exp(-across*(36.-23.*near));
      lake += vec3(.39,.17,.045)*scatter*(1.-near*.68);
      lake += vec3(1.,.52,.19)*streak*(.68+broken*.79+facet*.22)*(1.-near*.9);
      float flash = smoothstep(.38,.57,broken+facet*.17);
      lake += vec3(1.,.91,.74)*flash*(2.2*streak+.26*scatter+.046);
      gl_FragColor = vec4(lake,1.);
      #include <colorspace_fragment>
    }
  `,
}
