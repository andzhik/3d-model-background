// The sky, land and water share the shadow cameras' direction. Work in display RGB after
// shading the exported sRGB pigments so the reflection uses the same palette.
const atmosphere = /* glsl */ `
  uniform vec3 sun;
  // Keep the Blender sunset palette near the horizon. Above the ridges
  // the light gets less amber and the distant haze follows the sky.
  float daylight() { return smoothstep(.07, .72, sun.z); }
  vec3 horizon() { return mix(vec3(1., .81, .68), vec3(.82, .89, .97), daylight()); }
  vec3 skyColor(vec3 ray) {
    float h = max(0., ray.z);
    vec3 sky = mix(horizon(), vec3(.53, .69, .92), smoothstep(.02, .28, h));
    sky = mix(sky, vec3(.22, .49, .83), smoothstep(.24, .88, h));
    float d = distance(ray, sun);
    vec3 glow = mix(vec3(1., .82, .57), vec3(1., .97, .87), daylight());
    sky = mix(sky, glow, .74 * exp(-6. * d));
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
  #include <batching_pars_vertex>
  uniform mat4 lightMatrix;
  uniform mat4 nextLightMatrix;
  #ifdef LOD
    attribute vec3 coarsePosition;
    attribute vec3 coarseNormal;
    attribute float lodBlend;
  #endif
  #ifdef WATER
    attribute vec4 waveSin;
    attribute vec4 waveCos;
    uniform vec4 sinWeights;
    uniform vec4 cosWeights;
  #endif
  attribute vec4 pigment;
  varying vec4 tint;
  varying vec3 point;
  varying vec3 landNormal;
  varying vec3 shadowCoord;
  varying vec3 nextShadowCoord;
  void main() {
    mat4 transform = modelMatrix;
    #ifdef USE_BATCHING
      #include <batching_vertex>
      transform *= batchingMatrix;
    #endif
    #ifdef USE_INSTANCING
      transform *= instanceMatrix;
    #endif
    vec3 p = position;
    vec3 n = normal;
    #ifdef LOD
      p = mix(p, coarsePosition, lodBlend);
      n = mix(n, coarseNormal, lodBlend);
    #endif
    point = (transform * vec4(p, 1.)).xyz;
    #ifdef WATER
      point.z += dot(waveSin, sinWeights) + dot(waveCos, cosWeights);
    #else
      // Instanced boulders and clouds can have non-uniform scales.
      mat3 axes = mat3(transform);
      vec3 scale2 = vec3(dot(axes[0], axes[0]), dot(axes[1], axes[1]), dot(axes[2], axes[2]));
      landNormal = normalize(axes * (n / scale2));
    #endif
    tint = pigment;
    shadowCoord = (lightMatrix * vec4(point, 1.)).xyz * .5 + .5;
    nextShadowCoord = (nextLightMatrix * vec4(point, 1.)).xyz * .5 + .5;
    gl_Position = projectionMatrix * viewMatrix * vec4(point, 1.);
  }
`

export const fragmentShader = atmosphere + /* glsl */ `
  uniform sampler2DShadow sunlight;
  uniform sampler2DShadow nextSunlight;
  uniform float shadowMix;
  uniform sampler2DShadow lemurShadow;
  uniform mat4 lemurMatrix;
  uniform vec2 texel;
  uniform bool mirrored;
  uniform float fadeDepth;
  uniform vec4 firelight; // Position and flickering strength.
  varying vec4 tint;
  varying vec3 point;
  varying vec3 landNormal;
  varying vec3 shadowCoord;
  varying vec3 nextShadowCoord;
  #ifdef WATER
    uniform float waterOpacity;
    uniform vec2 resolution;
    uniform sampler2D lakeView;
    uniform bool reflections;
  #endif

  float landscapeVisibility(sampler2DShadow map, vec3 p) {
    if (any(lessThan(p, vec3(0.))) || any(greaterThan(p, vec3(1.)))) return 1.;
    p.z -= .000035;
    vec2 d = texel * .56;
    return .25 * (texture(map, p + vec3(d, 0.)) + texture(map, p - vec3(d, 0.))
                + texture(map, p + vec3(d.x, -d.y, 0.)) + texture(map, p + vec3(-d.x, d.y, 0.)));
  }

  float visibility() {
    // Compare each depth in its own projection before blending the light.
    float lit = landscapeVisibility(sunlight, shadowCoord);
    if (shadowMix > 0.) {
      lit = mix(lit, landscapeVisibility(nextSunlight, nextShadowCoord), shadowMix);
    }
    vec3 q = (lemurMatrix * vec4(point, 1.)).xyz * .5 + .5;
    if (all(lessThan(abs(q - .5), vec3(.5)))) {
      // About 5 mm in the shared valley depth range.
      lit *= texture(lemurShadow, q - vec3(0., 0., .000004));
    }
    return lit;
  }

  void main() {
    if (mirrored && point.z < 0.) discard;
    float alpha = 1.;
    vec3 pigmentColor = tint.rgb;
    #ifdef WATER
      // Use the displaced triangle for both lighting and reflection.
      vec3 faceNormal = normalize(cross(dFdx(point), dFdy(point)));
    #else
      vec3 faceNormal = landNormal;
      // Match the submerged material in daylight.py, here in display RGB.
      pigmentColor = mix(pigmentColor, vec3(.05, .32, .45), clamp(-point.z / fadeDepth, 0., 1.));
    #endif
    vec3 delta = point - cameraPosition;
    vec3 ray = normalize(delta);
    float range = length(delta) * (1. - .84 * ray.z * ray.z);
    float incidence = max(dot(faceNormal, sun), 0.);
    float visible = incidence > 0. ? visibility() : 0.;
    // Keep grazing light distinct from shade on the level valley floor.
    float light = mix(incidence, sqrt(incidence), .5) * visible;
    // Diffuse sky and ground bounce in the shade of the mountains.
    vec3 ambient = mix(vec3(.17, .14, .18), vec3(.69, .68, .82), faceNormal.z * .5 + .5);
    vec3 direct = mix(vec3(2.86, 1.97, 1.35), vec3(1.55, 1.46, 1.32), daylight()) * light;
    #ifndef WATER
      // The shadow map omits water. Filter sunlight reaching the bed here.
      if (point.z < 0.) direct *= vec3(.22, .68, .84);
      vec3 toFire = firelight.xyz - point;
      float d2 = dot(toFire, toFire);
      if (d2 < 36.) {
        // Fade to nothing at 6 m, the edge of the level ground around the camp.
        float fade = 1. - d2 / 36.;
        float facing = max(dot(faceNormal, toFire) / sqrt(d2 + .01), 0.);
        direct += vec3(2.9, 1.15, .32) * firelight.w * facing * fade * fade / (1. + d2);
      }
    #endif
    vec3 rgb = pigmentColor * sqrt(ambient + direct + tint.a * 3.1875);
    // Compress highlights on the snowy faces, the clouds and the lit windows.
    vec3 bright = max(rgb - .81, 0.);
    rgb = min(rgb, .81) + bright / (1. + bright * 5.);
    #ifdef WATER
      vec3 reflected = reflect(ray, faceNormal);
      vec3 environment = skyColor(reflected);
      if (reflections) {
        vec2 uv = gl_FragCoord.xy / resolution;
        uv.y = 1. - uv.y;
        vec2 right = vec2(viewMatrix[0].x, viewMatrix[1].x);
        vec2 forward = vec2(-right.y, right.x);
        vec2 tilt = vec2(dot(faceNormal.xy, right), dot(faceNormal.xy, forward));
        environment = texture2D(lakeView, uv + tilt * vec2(.6, -.93)).rgb;
      }
      float fresnel = pow(clamp(1. + dot(ray, faceNormal), 0., 1.), 4.);
      alpha = mix(waterOpacity, 1., fresnel);
      // Catch sunlight on upturned facets, even when looking straight down.
      float glint = smoothstep(.0, .05, dot(faceNormal.xy, sun.xy));
      rgb += vec3(.21, .29, .32) * glint * light;
      rgb = mix(rgb * vec3(.88, 1.09, 1.13), environment, .115 + .81 * fresnel);
      rgb += vec3(.85, .57, .29) * visible * exp(-47. * distance(reflected, sun));
    #endif
    vec3 haze = mix(vec3(.46, .55, .78), horizon(), smoothstep(180., 520., range));
    float fog = min(1., .00049 * range + .77 * smoothstep(155., 570., range));
    gl_FragColor = vec4(mix(rgb, haze, fog), alpha);
  }
`
