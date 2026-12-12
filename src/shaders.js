// The key and sunset follow valley/daylight.py. Work in display RGB after
// shading the exported sRGB pigments so the reflection uses the same palette.
const atmosphere = /* glsl */ `
  const vec3 sun = normalize(vec3(.072, 1., .045));
  vec3 skyColor(vec3 ray) {
    float h = max(0., ray.z);
    vec3 sky = mix(vec3(1., .81, .68), vec3(.53, .69, .92), smoothstep(.02, .28, h));
    sky = mix(sky, vec3(.22, .49, .83), smoothstep(.24, .88, h));
    float d = distance(ray, sun);
    sky = mix(sky, vec3(1., .82, .57), .74 * exp(-6. * d));
    sky += vec3(.17, .12, .08) * exp(-13. * d);
    return mix(vec3(1., 1., .94), sky, smoothstep(.011, .0125, d));
  }
`

export const sky = {
  vertexShader: /* glsl */ `
    varying vec3 direction;
    void main() {
      direction = position;
      vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.);
      gl_Position = p.xyww;
    }
  `,
  fragmentShader: atmosphere + /* glsl */ `
    varying vec3 direction;
    void main() {
      gl_FragColor = vec4(skyColor(normalize(direction)), 1.);
    }
  `,
}

export const vertexShader = /* glsl */ `
  uniform mat4 lightMatrix;
  attribute vec4 pigment;
  varying vec4 tint;
  varying vec3 point;
  varying vec3 faceNormal;
  varying vec3 shadowCoord;
  void main() {
    mat4 transform = modelMatrix;
    #ifdef USE_INSTANCING
      transform *= instanceMatrix;
    #endif
    // Instanced boulders and clouds can have non-uniform scales.
    mat3 axes = mat3(transform);
    vec3 scale2 = vec3(dot(axes[0], axes[0]), dot(axes[1], axes[1]), dot(axes[2], axes[2]));
    faceNormal = normalize(axes * (normal / scale2));
    point = (transform * vec4(position, 1.)).xyz;
    tint = pigment;
    shadowCoord = (lightMatrix * vec4(point, 1.)).xyz * .5 + .5;
    gl_Position = projectionMatrix * viewMatrix * vec4(point, 1.);
  }
`

export const fragmentShader = atmosphere + /* glsl */ `
  uniform sampler2DShadow sunlight;
  uniform vec2 texel;
  uniform vec3 key;
  uniform bool mirrored;
  varying vec4 tint;
  varying vec3 point;
  varying vec3 faceNormal;
  varying vec3 shadowCoord;
  #ifdef WATER
    uniform vec2 resolution;
    uniform sampler2D lakeView;
    uniform bool reflections;
  #endif

  float visibility() {
    vec3 p = shadowCoord;
    if (any(lessThan(p, vec3(0.))) || any(greaterThan(p, vec3(1.)))) return 1.;
    p.z -= .000035;
    vec2 d = texel * .56;
    return .25 * (texture(sunlight, p + vec3(d, 0.)) + texture(sunlight, p - vec3(d, 0.))
                + texture(sunlight, p + vec3(d.x, -d.y, 0.)) + texture(sunlight, p + vec3(-d.x, d.y, 0.)));
  }

  void main() {
    if (mirrored && point.z < 0.) discard;
    vec3 delta = point - cameraPosition;
    vec3 ray = normalize(delta);
    float range = length(delta) * (1. - .84 * ray.z * ray.z);
    float light = max(dot(faceNormal, key), 0.);
    if (light > 0.) light *= visibility();
    vec3 ambient = mix(vec3(.21, .17, .21), vec3(.37, .46, .67), faceNormal.z * .5 + .5);
    vec3 rgb = tint.rgb * sqrt(ambient + vec3(2., 1.38, .94) * light + tint.a * 3.1875);
    // Compress highlights on the snowy faces, the clouds and the lit windows.
    vec3 bright = max(rgb - .81, 0.);
    rgb = min(rgb, .81) + bright / (1. + bright * 5.);
    #ifdef WATER
      vec3 reflected = reflect(ray, faceNormal);
      vec3 environment = skyColor(reflected);
      if (reflections) {
        vec2 uv = gl_FragCoord.xy / resolution;
        uv.y = 1. - uv.y;
        environment = texture2D(lakeView, uv + faceNormal.xy * vec2(.6, .93)).rgb;
      }
      float fresnel = pow(clamp(1. + ray.z, 0., 1.), 4.);
      rgb = mix(rgb * vec3(.88, 1.09, 1.13), environment, .115 + .81 * fresnel);
      rgb += vec3(.85, .57, .29) * exp(-47. * distance(reflected, sun));
    #endif
    vec3 haze = mix(vec3(.46, .55, .78), vec3(1., .81, .68), smoothstep(180., 520., range));
    float fog = min(1., .00049 * range + .77 * smoothstep(155., 570., range));
    gl_FragColor = vec4(mix(rgb, haze, fog), 1.);
  }
`
