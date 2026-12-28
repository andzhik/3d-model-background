import { lampRadius } from './lamps.js'
import { shadowRange } from './daylight.js'

// The sky, land and water share the shadow cameras' direction. Work in display RGB after
// shading the exported sRGB pigments so the reflection uses the same palette.
const atmosphere = /* glsl */ `
  uniform vec3 sun;
  uniform bool night;
  uniform float moonlight;
  uniform float waxing;
  float skyBrightness() { return mix(.43, 1., moonlight); }
  // Keep the Blender sunset palette near the horizon. Above the ridges
  // the light gets less amber and the distant haze follows the sky.
  float daylight() { return smoothstep(.07, .72, sun.z); }
  vec3 horizon() {
    if (night) return vec3(.22, .31, .47) * skyBrightness();
    return mix(vec3(1., .81, .68), vec3(.82, .89, .97), daylight());
  }

  vec3 scatter(vec2 cell) {
    vec3 p = fract(cell.xyx * vec3(.1031, .1030, .0973));
    p += dot(p, p.yzx + 33.33);
    return fract((p.xxy + p.yzz) * p.zyx);
  }

  vec3 nightSky(vec3 ray, float h) {
    vec3 sky = mix(horizon(), vec3(.055, .105, .235) * skyBrightness(), smoothstep(.01, .38, h));
    sky = mix(sky, vec3(.012, .023, .081) * skyBrightness(), smoothstep(.32, .95, h));
    float d = distance(ray, sun);
    // Project the sky onto a plane from the nadir. The star field stays
    // fixed in world space across the compass seam and in reflections.
    vec2 field = ray.xy * 48. / (1. + h);
    vec3 star = scatter(floor(field));
    float r = length(fract(field) - (.14 + .72 * star.xy));
    float size = .035 + .04 * star.z;
    float sparkle = smoothstep(.72, 1., star.z) * (1. - smoothstep(.0, size, r));
    sky += vec3(.78, .87, 1.) * sparkle * smoothstep(.08, .28, h) * mix(1., smoothstep(.06, .22, d), moonlight);
    sky += moonlight * (vec3(.19, .28, .37) * exp(-8. * d) + vec3(.36, .43, .46) * exp(-52. * d));

    // Light a hemisphere before perturbing the coordinates for the lunar seas.
    const float radius = .026;
    float edge = clamp(.55 * fwidth(d), .0004, .002);
    if (d < radius + edge) {
      // Reflect the east axis onto the tangent plane, including at the zenith.
      vec3 right = reflect(vec3(1., 0., 0.), normalize(sun + vec3(0., 0., 1.)));
      vec2 p = vec2(dot(ray, right), dot(ray, cross(right, sun))) / radius;
      float depth = sqrt(max(.001, 1. - dot(p, p)));
      float incidence = waxing * p.x + (2. * moonlight - 1.) * depth;
      float lit = smoothstep(-edge / radius, edge / radius, incidence);
      vec3 grain = scatter(floor(p * 11.));
      p += .18 * (grain.xy - .5) + .21 * (scatter(floor(p * 4.)).xy - .5);
      float sea = min(length(p - vec2(-.25, .36)) - .32, length(p - vec2(-.6, -.03)) - .29);
      sea = min(sea, min(length(p - vec2(.26, .13)) - .2, length(p - vec2(.48, -.16)) - .18));
      sea = min(sea, min(length(p - vec2(.7, .24)) - .12, length(p - vec2(-.29, -.35)) - .13));
      vec3 moon = mix(vec3(.75, .84, .95), vec3(1., 1., .97), smoothstep(-.16, .1, sea));
      moon -= .065 * grain.z;
      vec3 earthshine = sky * .68 + moon * .025;
      moon = mix(sky, mix(earthshine, moon, lit), smoothstep(0., .025, moonlight));
      sky = mix(moon, sky, smoothstep(radius - edge, radius + edge, d));
    }
    return sky;
  }
  vec3 skyColor(vec3 ray) {
    float h = max(0., ray.z);
    if (night) return nightSky(ray, h);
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
    #ifndef USE_BATCHING
      attribute float lodBlend;
    #endif
  #endif
  #ifdef WATER
    attribute vec4 waveSin;
    attribute vec4 waveCos;
    uniform vec4 sinWeights;
    uniform vec4 cosWeights;
  #endif
  attribute vec4 pigment;
  attribute float bakedSun;
  attribute float occlusion;
  varying float obstruction;
  #ifndef WATER
    attribute vec4 rim;
    varying vec4 edgeLight;
  #endif
  uniform bool night;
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
      #ifdef USE_BATCHING
        // The middle tree batch stores its blend alongside the per-copy tint.
        int id = int(getIndirectIndex(gl_DrawID));
        int width = textureSize(batchingColorTexture, 0).x;
        vec4 treeColor = texelFetch(batchingColorTexture, ivec2(id % width, id / width), 0);
        float lodBlend = treeColor.a;
      #endif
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
      edgeLight = vec4(axes * (rim.xyz / scale2), rim.w);
      // Mark only the sunlit summit triangles, using their original rose weight.
      if (bakedSun > 1.5 && pigment.a > 0. && !night) {
        edgeLight = vec4(landNormal, 2. + pigment.a * (255. / 124.));
      }
    #endif
    tint = pigment;
    obstruction = occlusion;
    #if defined(USE_BATCHING) && defined(LOD)
      tint = vec4(pigment.rgb * mix(treeColor.rgb, vec3(1.), pigment.a), 0.);
    #elif defined(USE_INSTANCING_COLOR)
      // Plants and stones never glow. Their strength marks bark and berries,
      // which keep their own color.
      tint = vec4(pigment.rgb * mix(instanceColor, vec3(1.), pigment.a), 0.);
    #endif
    if (night && bakedSun > .5) tint.a = 0.;
    shadowCoord = (lightMatrix * vec4(point, 1.)).xyz * .5 + .5;
    nextShadowCoord = (nextLightMatrix * vec4(point, 1.)).xyz * .5 + .5;
    gl_Position = projectionMatrix * viewMatrix * vec4(point, 1.);
  }
`

export const fragmentShader = atmosphere + /* glsl */ `
  uniform sampler2DShadow sunlight;
  uniform sampler2DShadow nextSunlight;
  uniform float shadowMix;
  uniform bool softShadows;
  uniform float landscapeWidth;
  uniform float lemurWidth;
  uniform sampler2DShadow lemurShadow;
  uniform mat4 lemurMatrix;
  uniform vec2 texel;
  uniform bool mirrored;
  uniform float fadeDepth;
  uniform vec4 firelight; // Position and flickering strength.
  uniform highp sampler2D lamps;
  uniform vec4 lampBounds;
  varying float obstruction;
  varying vec4 tint;
  varying vec3 point;
  varying vec3 landNormal;
  varying vec3 shadowCoord;
  varying vec3 nextShadowCoord;
  #ifdef WATER
    uniform float waterOpacity;
    uniform float waterIOR;
    uniform vec2 resolution;
    uniform sampler2D lakeView;
    uniform bool reflections;

    // Unpolarized air-to-water Fresnel, matching the Cycles Fresnel node.
    float waterFresnel(float cosine) {
      float transmitted = sqrt(waterIOR * waterIOR - 1. + cosine * cosine);
      float parallel = waterIOR * waterIOR * cosine;
      vec2 r = (vec2(cosine, parallel) - transmitted) / (vec2(cosine, parallel) + transmitted);
      return .5 * dot(r, r);
    }
  #else
    varying vec4 edgeLight;
    uniform sampler2D feetContact;
    uniform sampler2D benchContact;
    uniform mat4 feetMatrix;
    uniform mat4 benchMatrix;

    float contact(sampler2D underside, mat4 projection, float limit) {
      vec3 q = (projection * vec4(point, 1.)).xyz * .5 + .5;
      if (any(lessThan(q, vec3(0.))) || any(greaterThan(q, vec3(1., 1., limit)))) return 0.;
      vec2 stepSize = 1.4 / vec2(textureSize(underside, 0));
      float shade = 0.;
      for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
          shade += texture2D(underside, q.xy + vec2(x, y) * stepSize).r;
        }
      }
      return shade / 9. * (1. - smoothstep(limit - .08, limit, q.z));
    }

    vec3 rimLight(vec3 ray, vec3 toFire) {
      float weight = edgeLight.w;
      if (weight == 0.) return vec3(0.);
      vec3 n = edgeLight.xyz * inversesqrt(max(dot(edgeLight.xyz, edgeLight.xyz), .00001));
      float edge = clamp(1. - abs(dot(n, ray)), 0., 1.);
      float rim = edge * edge * edge;
      if (weight < 0.) {
        // Aim at the bed of coals 35 cm below the flame tips.
        vec3 coals = normalize(toFire - vec3(0., 0., .35));
        float side = clamp(.65 + .65 * dot(n, coals), 0., 1.);
        return vec3(.67, .24, .055) * (-weight * edge * edge * side * firelight.w);
      }
      float side = clamp(.56 + dot(n, sun) + .55 * n.z, 0., 1.);
      float backlight = .6 + .4 * dot(ray, sun);
      if (weight > 1.) {
        return vec3(.34, .09, .13) * ((weight - 2.) * edge * edge * side * backlight * (1. - daylight()));
      }
      vec3 color = night ? vec3(.19, .32, .51) * moonlight
                         : mix(vec3(.53, .31, .135), vec3(.23, .21, .18), daylight());
      // A slightly wider edge than Cycles keeps thin tufts visible at web resolution.
      return color * (weight * rim * edge * side * backlight);
    }
  #endif

  vec3 lamplight(vec3 normal) {
    const float radius = ${lampRadius.toFixed(1)};
    vec2 cell = floor(point.xy / radius) - lampBounds.xy;
    if (any(lessThan(cell, vec2(0.))) || any(greaterThanEqual(cell, lampBounds.zw))) return vec3(0.);
    int row = int(cell.y * lampBounds.z + cell.x);
    vec3 total = vec3(0.);
    for (int i = 0; i < textureSize(lamps, 0).x; i += 2) {
      vec4 lamp = texelFetch(lamps, ivec2(i, row), 0);
      if (lamp.w == 0.) break;
      vec3 delta = lamp.xyz - point;
      float d2 = dot(delta, delta);
      if (d2 >= radius * radius) continue;
      float fade = 1. - d2 / (radius * radius);
      float facing = max(dot(normal, delta) * inversesqrt(d2 + .01), 0.);
      vec4 color = texelFetch(lamps, ivec2(i + 1, row), 0);
      float shape = 1.;
      if (color.a > 0.) {
        // A capped bulb drops most of its light in a pool and washes the rest around.
        float down = max(delta.z * inversesqrt(d2 + .01), 0.);
        shape = .25 + 2. * pow(down, color.a);
      }
      total += color.rgb * lamp.w * shape * facing * fade * fade / (1. + d2);
    }
    return total;
  }

  float pcf(sampler2DShadow map, vec3 p, vec2 d) {
    return .25 * (texture(map, p + vec3(d, 0.)) + texture(map, p - vec3(d, 0.))
                + texture(map, p + vec3(d.x, -d.y, 0.)) + texture(map, p + vec3(-d.x, d.y, 0.)));
  }

  // Estimate mean blocker separation from the area still blocked at
  // successive depths. This keeps hardware PCF and needs no raw depth copy.
  float softVisibility(sampler2DShadow map, vec3 p, float width) {
    vec2 pixel = 1. / vec2(textureSize(map, 0));
    vec2 search = pixel * 1.25;
    float blocked = 1. - pcf(map, p, search);
    if (blocked < .01) return pcf(map, p, pixel * .42);
    // Stop the search where the Cycles sun (.0063 rad radius) would
    // produce a penumbra two texels wide on either side of the edge.
    float reach = 2. * width * pixel.x / .0063;
    vec3 dz = vec3(0., 0., reach / ${(2 * shadowRange - 1).toFixed(1)});
    float farArea = 0.;
    for (int i = 0; i < 4; i++) {
      farArea += 1. - pcf(map, p - dz * ((float(i) + .5) * .25), search);
    }
    float fraction = .25 * farArea / max(blocked, .25);
    vec2 radius = pixel * (.42 + 2. * fraction);
    return .5 * (pcf(map, p, radius * .72) +
      .25 * (texture(map, p + vec3(radius.x, 0., 0.)) + texture(map, p - vec3(radius.x, 0., 0.))
           + texture(map, p + vec3(0., radius.y, 0.)) + texture(map, p - vec3(0., radius.y, 0.))));
  }

  float landscapeVisibility(sampler2DShadow map, vec3 p) {
    if (any(lessThan(p, vec3(0.))) || any(greaterThan(p, vec3(1.)))) return 1.;
    p.z -= .000035;
    if (softShadows && !mirrored) return softVisibility(map, p, landscapeWidth);
    return pcf(map, p, texel * .56);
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
      q.z -= .000004;
      lit *= softShadows && !mirrored ? softVisibility(lemurShadow, q, lemurWidth)
                                     : texture(lemurShadow, q);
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
    // Cool open sky above, warm reflected sunlight under eaves and branches.
    float skyWeight = faceNormal.z * .5 + .5;
    float day = daylight();
    vec3 bounce = mix(vec3(.17, .082, .046), vec3(.17, .12, .07), day);
    vec3 skylight = mix(vec3(.34, .405, .66), vec3(.46, .56, .78), day);
    vec3 ambient = mix(bounce, skylight, skyWeight);
    // The bright part of the sky stays above the disc even while the
    // mountains hide the low sun. Let its broad light pick out facing facets.
    vec3 skyAxis = normalize(sun + vec3(0., 0., .55));
    float facingSky = max(0., dot(faceNormal, skyAxis));
    ambient += mix(vec3(.86, .45, .18), vec3(.18, .15, .10), day) * facingSky * facingSky;
    vec3 direct = mix(vec3(2.45, 1.72, 1.21), vec3(1.34, 1.26, 1.14), day) * light;
    if (night) {
      ambient = mix(vec3(.018, .025, .065), vec3(.064, .107, .29), skyWeight);
      ambient *= mix(.18, 1., moonlight);
      light *= moonlight;
      direct = vec3(.34, .56, 1.08) * light + lamplight(faceNormal);
    }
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
      float closeShade = 0.;
      if (faceNormal.z > .5) {
        closeShade = max(contact(feetContact, feetMatrix, .23), contact(benchContact, benchMatrix, .63));
        closeShade *= smoothstep(.5, .95, faceNormal.z);
      }
      // Keep the stronger obstruction at a joint instead of stacking both.
      ambient *= 1. - max(.75 * obstruction, .85 * closeShade);
      direct *= 1. - .48 * closeShade;
    #endif
    vec3 rgb = pigmentColor * sqrt(ambient + direct + tint.a * 3.1875);
    #ifndef WATER
      rgb += rimLight(ray, toFire);
    #endif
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
      float fresnel = waterFresnel(clamp(-dot(ray, faceNormal), 0., 1.));
      alpha = mix(waterOpacity, 1., fresnel);
      // Catch sunlight on upturned facets, even when looking straight down.
      float glint = smoothstep(.0, .05, dot(faceNormal.xy, sun.xy));
      rgb += (night ? vec3(.045, .09, .16) : vec3(.21, .29, .32)) * glint * light;
      rgb = mix(rgb * vec3(.88, 1.09, 1.13), environment, mix(.10, 1., fresnel));
      vec3 highlight = night ? vec3(.68, .86, 1.) * moonlight : vec3(.85, .57, .29);
      rgb += highlight * visible * exp(-47. * distance(reflected, sun));
    #endif
    vec3 haze = mix(night ? vec3(.09, .16, .31) * skyBrightness() : vec3(.46, .55, .78), horizon(), smoothstep(180., 520., range));
    float fog = min(1., .00049 * range + .77 * smoothstep(155., 570., range));
    #ifndef WATER
      // The reflected view already includes the mist along its entire ray.
      float lowAir = 1. - smoothstep(10., 68., .5 * (abs(cameraPosition.z) + max(point.z, 0.)));
      float mist = .24 * smoothstep(15., 115., range) * lowAir;
      rgb = mix(rgb, mix(haze, horizon(), .48), mist);
    #endif
    gl_FragColor = vec4(mix(rgb, haze, fog), alpha);
  }
`
