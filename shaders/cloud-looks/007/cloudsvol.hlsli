// Nuvens volumétricas, look 007 (Lightweight Nubis without deformations):
//   - 2-octave multi-scattering approximation
//   - Dual Henyey-Greenstein phase function (max operator for silver lining without 90-deg darkening)
//   - Beer-Powder micro-contrast effect
//   - Fast 2-sample ambient fill (top + base x 2)
//   - Empty-space skipping, early ray termination, Blue Noise initial jitter, distance LOD & aerial haze
#ifndef EMBER_CLOUDSVOL_HLSLI
#define EMBER_CLOUDSVOL_HLSLI

#include "atmosphere.hlsli"

static const float kCloudFar = 32000.0;
static const float kCloudHaze = 14000.0;

// Short 5-tap light march along a widening cone toward the key light (sun or moon).
static const float3 kCloudCone[5] = {
    float3(0.38, 0.92, -0.02),
    float3(-0.51, -0.04, -0.86),
    float3(-0.33, -0.95, 0.01),
    float3(0.09, -0.27, 0.96),
    float3(0.28, 0.42, -0.86),
};

float cloudVolLightDepth(CloudVolume v, float time, float3 p, float3 toLight) {
  const float layer = max(v.top - v.base, 1.0);
  const float first = layer / 14.0;
  float depth = 0.0, at = 0.0;
  [loop] for (int i = 0; i < 5; ++i) {
    const float segment = first * (1.0 + float(i) * 0.75);
    depth += cloudVolDensityLod(v, time, p + toLight * (at + segment * 0.5) + kCloudCone[i] * (segment * 0.35), true, 1.0) * segment;
    at += segment;
  }
  const float far = layer * 0.9;
  depth += cloudVolDensityLod(v, time, p + toLight * (at + far * 0.5), true, 1.0) * far * 0.5;
  return depth * cloudVolumeExtinction(v);
}

// Dual Henyey-Greenstein using max() so silver lining near the sun stays crisp without darkening clouds at 90 degrees.
float dualHG(float cosTheta, float eccentricity, float silverIntensity, float silverSpread) {
  const float gForward = clamp(eccentricity, -0.95, 0.95);
  const float gSilver = clamp(0.99 - silverSpread, 0.0, 0.96);
  return max(phaseHG(cosTheta, gForward), silverIntensity * phaseHG(cosTheta, gSilver));
}

// 2-octave multiple-scattering approximation + Dual HG + Beer-Powder.
// Keeps forward peak controlled so clouds near a low sun never blow out into a flat white/yellow blot.
float cloudVolScatter007(float lightDepth, float cosTheta) {
  float sum = 0.0;
  float attenuation = 1.0;
  float contribution = 1.0;
  float eccScale = 1.0;
  [unroll] for (int o = 0; o < 2; ++o) {
    const float dual = dualHG(cosTheta, 0.55 * eccScale, 0.35 * contribution, 0.45 + 0.15 * float(o));
    const float phase = lerp(dual, phaseHG(cosTheta, -0.25 * eccScale), 0.30);
    const float beer = exp(-lightDepth * attenuation);
    // Beer-Powder effect: accentuates creases and sunlit outer folds without blowing out bright crowns.
    const float powder = 1.0 - exp(-2.0 * lightDepth * attenuation);
    const float beerPowder = beer * lerp(1.0, powder * 1.15, 0.55);
    sum += contribution * phase * beerPowder;
    attenuation *= 0.5;
    contribution *= 0.5;
    eccScale *= 0.5;
  }
  return sum * 2.2;
}

float cloudVolSkyShade(float depth) { return 0.82 * exp(-depth) + 0.18 * exp(-0.2 * depth); }

struct CloudVolHit {
  float3 color;
  float transmittance;
  float depth;
};

float cloudShellHit(float3 origin, float3 dir, float height) {
  const float a = (1.0 - dir.y * dir.y) / (2.0 * kCloudPlanet), c = origin.y - height;
  if (a < 1e-9) return -c / max(dir.y, 1e-4);
  return (-dir.y + sqrt(max(dir.y * dir.y - 4.0 * a * c, 0.0))) / (2.0 * a);
}

CloudVolHit cloudVolMarch(MeshFrame f, AtmosphereFrame a, CloudVolume v, float3 origin, float3 dir, float3 clear, uint steps, float dither) {
  CloudVolHit none;
  none.color = 0.0;
  none.transmittance = 1.0;
  none.depth = 0.0;
  if (dir.y <= 0.004 || origin.y >= v.base) return none;

  const float t0 = cloudShellHit(origin, dir, v.base);
  const float t1 = min(cloudShellHit(origin, dir, v.top), kCloudFar);
  if (t1 <= t0) return none;

  const float3 sun = a.sunDirection;
  const float3 moon = atmoMoonDirection(f.atmosphere);
  const float3 moonLight = atmoMoonLight(f.atmosphere);
  const bool moonOn = dot(moonLight, 1.0) > 0.0 && moon.y > -0.1;

  const float3 sunOnTop = a.sunIlluminance * transmittanceToTop(a, a.viewHeight, sun.y) * saturate(sun.y * 8.0 + 0.2);
  const float3 moonOnTop = moonOn ? moonLight * transmittanceToTop(a, a.viewHeight, moon.y) * saturate(moon.y * 8.0 + 0.2) : 0.0;

  const float3 skyUp = float3(vk::RawBufferLoad<float4>(a.ambient + 16).w, vk::RawBufferLoad<float4>(a.ambient + 32).w,
                              vk::RawBufferLoad<float4>(a.ambient + 48).w);
  const float3 sunOnGround = a.sunIlluminance * transmittanceToTop(a, a.viewHeight, sun.y) * saturate(sun.y);
  const float3 groundUp = a.groundAlbedo * (skyUp + sunOnGround);

  const float cosSun = dot(dir, sun), cosMoon = dot(dir, moon);
  const float layer = max(v.top - v.base, 1.0);
  const float extinction = cloudVolumeExtinction(v);

  float3 light = 0.0;
  float transmittance = 1.0;
  float depthSum = 0.0, depthWeight = 0.0;

  const float dtMin = layer / 36.0, dtMax = layer * 0.5;
  float t = t0 + clamp(t0 * 0.009, dtMin, dtMax) * dither;
  uint empty = 0;

  for (uint i = 0; i < steps && t < t1; ++i) {
    const float fine = clamp(t * 0.009, dtMin, dtMax) * (transmittance < 0.3 ? 2.0 : 1.0);
    if (empty >= 2) {
      // Empty-space skipping: test midpoint and endpoint with cheap base density before committing to a 3x stride.
      const float stride = min(fine * 3.0, t1 - t);
      if (cloudVolDensity(v, f.time, origin + dir * (t + stride * 0.5), true) <= 0.0 &&
          cloudVolDensity(v, f.time, origin + dir * (t + stride), true) <= 0.0) {
        t += stride;
        continue;
      }
      empty = 0;
    }

    const float dt = min(fine, t1 - t);
    const float3 p = origin + dir * (t + dt * 0.5);
    t += dt;

    const float lod = saturate((t - 2500.0) / 8500.0);
    const float density = cloudVolDensityLod(v, f.time, p, false, lod);
    if (density <= 0.001) {
      ++empty;
      continue;
    }
    empty = 0;

    // Direct sun & moon scattering with 2-octave Dual HG + Beer-Powder.
    const float sunDepth = cloudVolLightDepth(v, f.time, p, sun);
    float3 direct = sunOnTop * cloudVolScatter007(sunDepth, cosSun);
    if (moonOn) {
      const float moonDepth = cloudVolLightDepth(v, f.time, p, moon);
      direct += moonOnTop * cloudVolScatter007(moonDepth, cosMoon);
    }

    // Fast 2-sample ambient fill (top + base) x 2 energy balance.
    const float3 up = float3(0.0, 1.0, 0.0);
    const float topDensity = cloudVolDensityLod(v, f.time, p + up * (layer * 0.35), true, 1.0);
    const float baseDensity = cloudVolDensityLod(v, f.time, p - up * (layer * 0.18), true, 1.0);
    const float fromAbove = 1.0 / (1.0 + 0.35 * topDensity * layer * extinction);
    const float fromBelow = cloudVolSkyShade(baseDensity * layer * 0.28 * extinction);
    const float3 fill = (skyUp * (0.48 * fromAbove) + groundUp * (0.24 * fromBelow)) * 2.0 * 0.68;

    const float albedo = lerp(0.96, 0.86, v.gray);
    const float3 radiance = (direct + fill / kPi) * albedo;

    const float slab = exp(-density * extinction * dt);
    light += transmittance * (radiance - radiance * slab);
    depthSum += t * transmittance * (1.0 - slab);
    depthWeight += transmittance * (1.0 - slab);
    transmittance *= slab;
    if (transmittance < 0.01) break;
  }

  CloudVolHit hit;
  hit.transmittance = transmittance;
  hit.depth = depthWeight > 0.0 ? depthSum / depthWeight : 0.0;
  const float haze = depthWeight > 0.0 ? 1.0 - exp(-hit.depth / kCloudHaze) : 0.0;
  const float covered = 1.0 - transmittance;
  hit.color = lerp(light, clear * covered, haze);
  const float horizon = smoothstep(0.004, 0.025, dir.y);
  hit.color *= horizon;
  hit.transmittance = lerp(1.0, hit.transmittance, horizon);
  return hit;
}

#endif
