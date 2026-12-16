// Nuvens 002 = Nubis, the march: once a frame at half resolution, rgb = the light the cloud sends to the eye (in-scattering,
// raw: before the exposure), a = what it lets through (transmittance). The sky then shows sky * a + rgb (atmosphere.hlsli
// skyBackground, after the sky, the stars and the moon, before the tone mapping).
//   - the shell round the planet (clouds002_nubis.hlsli): no stretching at the horizon or the zenith
//   - the opaque scene's depth (reversed-Z, infinite far plane) cuts the ray short: what is nearer than the cloud hides it
//   - the first step moved by interleaved gradient noise, a new offset each of 16 frames (the resolve averages it away)
//   - long steps (2.2 x) through clear air on the shape texture alone; at the first cloud one long step back, then fine
//     steps with the detail; long steps again after 3 empty samples
//   - light: 6 cone taps towards the sun on the shape texture, a two-lobe Henyey-Greenstein phase, three octaves of
//     multiple scattering, Beer-Powder, the sky's own colour as the ambient light, each step integrated exactly
#include "clouds002_nubis.hlsli"

struct Push {
  uint64_t frame;   // MeshFrame
  uint64_t record;  // NubisFrame
  uint colour;      // storage, RGBA16F: in-scattering, transmittance
  uint distance;    // storage, R32F: the cloud's mean distance along the ray (the reprojection)
  uint scene;       // storage, R32F: the opaque scene's distance along the ray (the upsample)
  uint width, height;
};
[[vk::push_constant]] Push push;

// The light march's cone: six taps spreading round the direction to the light.
static const float3 kNubisCone[6] = {
    float3(0.38, 0.92, -0.02), float3(-0.51, -0.04, -0.86), float3(-0.33, -0.95, 0.01),
    float3(0.09, -0.27, 0.96), float3(0.28, 0.42, -0.86),   float3(-0.16, 0.14, 0.51),
};

float nubisIgn(float2 pixel, float frame) {
  const float2 p = pixel + 5.588238 * fmod(frame, 16.0);
  return frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));
}

// The cloud between `p` and the light: density x metres, six taps on the shape texture alone, each longer than the last.
float nubisLightDepth(NubisFrame s, float2 eye, float3 p, float3 toLight) {
  float depth = 0.0, at = 0.0;
  float segment = max((s.shell.z - s.shell.y) / 72.0, 1.0);
  [loop] for (int i = 0; i < 6; ++i) {
    float h;
    depth += nubisDensity(s, eye, p + toLight * (at + segment * 0.5) + kNubisCone[i] * (segment * 0.3), false, 1.0, h) * segment;
    at += segment;
    segment *= 1.6;
  }
  return depth;
}

// The light scattered towards the eye after `tau` of cloud: a forward lobe (the silver lining round the sun) and a soft
// backward one, three octaves (each with less attenuation, less weight and a rounder phase: the glow inside a cumulus).
float nubisScatter(float tau, float cosTheta) {
  float sum = 0.0, attenuation = 1.0, contribution = 1.0, phaseScale = 1.0;
  [unroll] for (int o = 0; o < 3; ++o) {
    const float phase = 0.65 * phaseHG(cosTheta, 0.72 * phaseScale) + 0.35 * phaseHG(cosTheta, -0.25 * phaseScale);
    sum += contribution * phase * exp(-tau * attenuation);
    attenuation *= 0.45;
    contribution *= 0.55;
    phaseScale *= 0.5;
  }
  // Beer-Powder: thin lit edges against the light stand out.
  return sum * lerp(0.65, 1.35, 1.0 - exp(-tau * 2.0));
}

[numthreads(8, 8, 1)]
void CSMarch(uint2 pixel : SV_DispatchThreadID) {
  if (any(pixel >= uint2(push.width, push.height))) return;
  const MeshFrame f = loadFrame(push.frame);
  const AtmosphereFrame a = loadAtmosphere(f);
  const NubisFrame s = loadNubis(push.record);
  const float2 uv = (float2(pixel) + 0.5) / float2(push.width, push.height);
  const float3 origin = f.cameraPosition;
  const float3 dir = skyDirection(f, a, uv * f.screenSize);
  const float2 eye = origin.xz;

  // The opaque scene along this ray: the farthest depth of this texel's 2 x 2 pixels (reversed-Z: the smallest), as a distance.
  float sceneDistance = kNubisNoScene;
  if (s.march.w >= 0.0) {
    const uint depthTexture = nubisIndex(s.march.w);
    const int2 last = int2(s.size.zw) - 1;
    const int2 corner = int2(pixel) * 2;
    float depth = 1.0;
    [unroll] for (int k = 0; k < 4; ++k)
      depth = min(depth, gTextures[NonUniformResourceIndex(depthTexture)].Load(int3(min(corner + int2(k & 1, k >> 1), last), 0)).r);
    if (depth > 0.0) {
      const float4 world = mul(float4(uv * 2.0 - 1.0, depth, 1.0), a.inverseViewProjection);
      sceneDistance = min(length(world.xyz / world.w - origin), kNubisNoScene);
    }
  }

  float4 result = float4(0.0, 0.0, 0.0, 1.0);
  float cloudDistance = s.shell.w;
  float t0, t1;
  if (nubisShell(s, origin, dir, t0, t1)) {
    cloudDistance = min(t0, s.shell.w);
    const float tEnd = min(min(t1, sceneDistance), s.shell.w);
    if (tEnd > t0) {
      const float3 sun = a.sunDirection;
      const float3 moon = atmoMoonDirection(f.atmosphere);
      const float3 moonLight = atmoMoonLight(f.atmosphere);
      const bool moonOn = dot(moonLight, 1.0) > 0.0 && moon.y > -0.1;
      // The lights on top of the layer (through the air above the board), fading as they set.
      const float3 sunOnTop = a.sunIlluminance * transmittanceToTop(a, a.viewHeight, sun.y) * saturate(sun.y * 8.0 + 0.2);
      const float3 moonOnTop = moonOn ? moonLight * transmittanceToTop(a, a.viewHeight, moon.y) * saturate(moon.y * 8.0 + 0.2) : 0.0;
      // The ambient light: the sky's own colour now, horizon at the base to zenith at the top, as bright as the sky's
      // irradiance (CSAmbient) makes a white surface; a little of the lit ground from below.
      const float3 skyUp = float3(vk::RawBufferLoad<float4>(a.ambient + 16).w, vk::RawBufferLoad<float4>(a.ambient + 32).w,
                                  vk::RawBufferLoad<float4>(a.ambient + 48).w);
      const float2 heading = dot(dir.xz, dir.xz) > 1e-6 ? normalize(dir.xz) : float2(1.0, 0.0);
      float3 skyHorizon = skyRadiance(a, normalize(float3(heading.x, 0.12, heading.y)));
      float3 skyZenith = skyRadiance(a, float3(0.0, 1.0, 0.0));
      const float3 luma = float3(0.2126, 0.7152, 0.0722);
      const float skyLuma = dot((skyHorizon + skyZenith) * 0.5, luma);
      if (skyLuma > 1e-7) {
        const float fit = dot(skyUp, luma) / (kPi * skyLuma);
        skyHorizon *= fit;
        skyZenith *= fit;
      } else {
        skyHorizon = skyZenith = skyUp / kPi;
      }
      const float3 sunOnGround = a.sunIlluminance * transmittanceToTop(a, a.viewHeight, sun.y) * saturate(sun.y);
      const float3 groundUp = a.groundAlbedo * (skyUp + sunOnGround) / kPi;

      const float cosSun = dot(dir, sun), cosMoon = dot(dir, moon);
      const float layer = max(s.shell.z - s.shell.y, 1.0);
      const float albedo = lerp(0.97, 0.86, s.weather.w);
      const float baseStep = max(layer / 64.0, 1.0);

      float3 light = 0.0;
      float transmittance = 1.0;
      float depthSum = 0.0, depthWeight = 0.0;
      float t = t0 + max(baseStep, t0 * 0.005) * nubisIgn(float2(pixel), s.wind.w);
      bool fine = false;
      uint empty = 0;
      float back = 0.0;  // the long step just taken through clear air (what "one long step back" undoes)

      for (uint i = 0; i < 160u && t < tEnd; ++i) {
        const float stepFine = max(baseStep, t * 0.005) * (transmittance < 0.25 ? 1.6 : 1.0);
        float h;
        if (!fine) {
          if (nubisDensity(s, eye, origin + dir * t, false, 1.0, h) <= 0.0005) {
            back = stepFine * 2.2;
            t += back;
            continue;
          }
          t = max(t - back, t0);
          back = 0.0;
          fine = true;
          empty = 0;
        }
        const float dt = min(stepFine, tEnd - t);
        const float3 p = origin + dir * (t + dt * 0.5);
        t += dt;
        const float lod = saturate((t - 4000.0) / 14000.0);
        const float cloud = nubisDensity(s, eye, p, true, lod, h);
        if (cloud <= 0.0005) {
          if (++empty >= 3) fine = false;
          continue;
        }
        empty = 0;

        const float sigma = cloud * s.weather.y;
        float3 radiance = sunOnTop * nubisScatter(nubisLightDepth(s, eye, p, sun) * s.weather.y, cosSun);
        if (moonOn) radiance += moonOnTop * nubisScatter(nubisLightDepth(s, eye, p, moon) * s.weather.y, cosMoon);
        radiance *= s.weather.z;
        radiance += lerp(skyHorizon, skyZenith, h) * lerp(0.35, 1.0, h) + groundUp * (0.3 * (1.0 - h));

        // The step integrated exactly: S = what a metre of this cloud scatters, Sint its share that reaches the step's near side.
        const float3 scattered = radiance * (albedo * sigma);
        const float through = exp(-sigma * dt);
        const float3 integrated = (scattered - scattered * through) / max(sigma, 1e-6);
        light += transmittance * integrated;
        depthSum += t * transmittance * (1.0 - through);
        depthWeight += transmittance * (1.0 - through);
        transmittance *= through;
        if (transmittance < 0.01) {
          transmittance = 0.0;
          break;
        }
      }

      if (depthWeight > 0.0) {
        cloudDistance = depthSum / depthWeight;
        // The air between: a far cloud takes the sky's own colour there, and the layer ends in the haze, never at an edge.
        const float3 clear = skyRadiance(a, dir) * a.skyScale;
        const float covered = 1.0 - transmittance;
        const float haze = 1.0 - exp(-cloudDistance / max(s.state.y, 1.0));
        const float fade = 1.0 - smoothstep(s.shell.w * 0.7, s.shell.w, cloudDistance);
        result.rgb = lerp(light, clear * covered, haze) * fade;
        result.a = lerp(1.0, transmittance, fade);
      }
    }
  }

  gStorageImagesRgba16f[NonUniformResourceIndex(push.colour)][pixel] = result;
  gStorageImagesR32f[NonUniformResourceIndex(push.distance)][pixel] = cloudDistance;
  gStorageImagesR32f[NonUniformResourceIndex(push.scene)][pixel] = sceneDistance;
}
