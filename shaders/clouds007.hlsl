// Nuvens 007 GPU pipeline:
//   CSWeather  512x512 2D Weather Map (R = coverage, G = height, B = cloud type)
//   CSBsm      512x512 orthographic Beer Shadow Map (R = transmittance, G = optical depth)
//   CSMarch    half-res raymarch with Spatiotemporal Blue Noise (STBN), coarse-to-fine skipping, 2-octave Dual HG & Beer-Powder
//   CSResolve  half-res Temporal Reprojection (TAAU) with previousVP & 3x3 neighborhood clamping
#include "cloud-looks/007/cloudsvol.hlsli"
#include "clouds007_data.hlsli"

struct Push {
  uint64_t frame;
  uint destination;
  uint extra;
  uint width;
  uint height;
};
[[vk::push_constant]] Push push;

float3 weatherSample007(MeshFrame f, Cloud007Frame s, float2 xz) {
  const float2 tileSize = max(s.windTime.w, 1.0) * 16.0;
  const float2 uv = frac((xz + s.windTime.xy * 2.5 * s.windTime.z) / tileSize);
  return gTextures[NonUniformResourceIndex(s.fields.x)].SampleLevel(gSamplers[f.volumeSampler], uv, 0).rgb;
}

float density007(MeshFrame f, Cloud007Frame s, CloudVolume v, float3 p, bool cheap, float lod) {
  const float altitude = cloudAltitude(v, p);
  const float h = (altitude - v.base) / max(v.top - v.base, 1.0);
  if (h <= 0.0 || h >= 1.0) return 0.0;

  const float3 weather = weatherSample007(f, s, p.xz);
  float cover = weather.r;
  const float heightFactor = weather.g;
  const float cloudType = weather.b;
  if (cover <= 0.004 || heightFactor <= 0.004) return 0.0;

  const float gradient = cloudHeightGradient007(h, cloudType, heightFactor, v.gray);
  if (gradient <= 0.001) return 0.0;

  const float anvilBias = saturate((cloudType - 0.5) * 2.0) * heightFactor;
  const float anvilExp = saturate(remap(h, 0.7, 0.8, 1.0, lerp(1.0, 0.5, anvilBias)));
  cover = pow(max(cover, 1e-4), anvilExp);

  const float2 windDir = dot(v.wind, v.wind) > 1e-6 ? normalize(v.wind) : float2(1.0, 0.0);
  const float shear = h * h * 26.0;
  const float cell = max(v.scale * 0.95, 1.0);
  const float3 uvw = float3(p.x + v.wind.x * s.windTime.z + windDir.x * shear,
                            altitude + s.windTime.z * 0.002 * cell,
                            p.z + v.wind.y * s.windTime.z + windDir.y * shear) / cell;

  const float4 base = cloudNoiseBaseAt(v, uvw);
  const float lowFreqFbm = base.g * 0.625 + base.b * 0.25 + base.a * 0.125;
  float baseCloud = remap01(base.r * 0.8 + lowFreqFbm * 0.45, 0.14, 0.65);
  baseCloud = saturate(baseCloud * gradient);

  float density = remap01(baseCloud, 1.0 - cover, 1.0) * saturate(0.42 + 0.58 * cover);
  if (density <= 0.001) return 0.0;
  if (cheap) return density * 0.82;

  if (lod < 1.0) {
    const float3 curl = curlDisplace3D(uvw) * 0.045 * (1.0 - lod);
    const float3 detailUvw = (uvw + curl) * (cell / max(v.scale * 0.11, 1.0));
    const float4 d = cloudNoiseDetailAt(v, detailUvw);
    const float highFreqFbm = d.r * 0.625 + d.g * 0.25 + d.b * 0.125;
    const float highFreqMod = lerp(highFreqFbm, 1.0 - highFreqFbm, saturate(h * 6.0));
    const float edgeMask = saturate(1.0 - density * 1.45) * (1.0 - lod);
    density = remap01(density, highFreqMod * 0.34 * edgeMask, 1.0);
  }
  return saturate(density);
}

// Periodic 2D value noise for seamless 512x512 Weather Map tiling.
float periodicNoise2D(float2 p, float period) {
  const float2 i = floor(p);
  float2 f = frac(p);
  f = f * f * (3.0 - 2.0 * f);
  const float2 i0 = fmod(fmod(i, period) + period, period);
  const float2 i1 = fmod(fmod(i + 1.0, period) + period, period);
  const float a = cloudHash(i0);
  const float b = cloudHash(float2(i1.x, i0.y));
  const float c = cloudHash(float2(i0.x, i1.y));
  const float d = cloudHash(i1);
  return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
}

float periodicFbm2D(float2 uv, float basePeriod) {
  float sum = 0.0;
  float amp = 0.5;
  float per = basePeriod;
  [unroll] for (int o = 0; o < 4; ++o) {
    sum += amp * periodicNoise2D(uv * per + float2(float(o) * 7.0, float(o) * 13.0), per);
    amp *= 0.5;
    per *= 2.0;
  }
  return sum / 0.9375;
}

[numthreads(8, 8, 1)]
void CSWeather(uint2 pixel : SV_DispatchThreadID) {
  if (any(pixel >= uint2(push.width, push.height))) return;
  const MeshFrame f = loadFrame(push.frame);
  const Cloud007Frame s = cloud007Frame(f);
  const float2 uv = (float2(pixel) + 0.5) / float2(push.width, push.height);
  const float2 warp = float2(periodicFbm2D(uv + 0.17, 4.0), periodicFbm2D(uv + 0.53, 4.0)) - 0.5;
  const float field = saturate((periodicFbm2D(frac(uv + warp * 0.12), 6.0) - 0.18) / 0.64);
  const float threshold = 1.0 - clamp(s.low.z, 0.0, 0.95);
  const float cover = smoothstep(threshold - 0.18, threshold + 0.18, field);
  const float heightFactor = saturate(0.25 + 0.75 * smoothstep(threshold - 0.12, threshold + 0.35, field));
  const float typeNoise = saturate((periodicFbm2D(uv + 0.31, 4.0) - 0.15) / 0.7);
  const float weatherKind = saturate(asfloat(s.blue.z));
  const float cloudType = lerp(typeNoise * 0.45, 0.55 + typeNoise * 0.45, weatherKind);
  gStorageImagesRgba16f[NonUniformResourceIndex(push.destination)][pixel] = float4(cover, heightFactor, cloudType, 1.0);
}

[numthreads(8, 8, 1)]
void CSBsm(uint2 pixel : SV_DispatchThreadID) {
  if (any(pixel >= uint2(push.width, push.height))) return;
  const MeshFrame f = loadFrame(push.frame);
  const Cloud007Frame s = cloud007Frame(f);
  const CloudVolume v = loadCloudVolume(f);
  const float3 sun = normalize(f.sunDirection);
  if (sun.y <= 0.01) {
    gStorageImagesRgba16f[NonUniformResourceIndex(push.destination)][pixel] = float4(1.0, 0.0, 0.0, 1.0);
    return;
  }
  const float2 uv = (float2(pixel) + 0.5) / float2(push.width, push.height);
  const float2 worldXZ = s.bsmRect.xy + uv / max(s.bsmRect.zw, 1e-7);
  const float sinSun = max(sun.y, 0.06);
  const float layer = max(v.top - v.base, 1.0);
  const float span = layer / sinSun;
  const float dt = span / 8.0;
  float depth = 0.0;
  [loop] for (int i = 0; i < 8; ++i) {
    const float3 p = float3(worldXZ.x, v.base, worldXZ.y) + sun * (dt * (float(i) + 0.5));
    depth += density007(f, s, v, p, true, 0.5) * dt;
  }
  const float optical = depth * cloudVolumeExtinction(v);
  const float trans = exp(-optical);
  gStorageImagesRgba16f[NonUniformResourceIndex(push.destination)][pixel] = float4(trans, optical, 0.0, 1.0);
}

[numthreads(8, 8, 1)]
void CSMarch(uint2 pixel : SV_DispatchThreadID) {
  if (any(pixel >= uint2(push.width, push.height))) return;
  const MeshFrame f = loadFrame(push.frame);
  const AtmosphereFrame a = loadAtmosphere(f);
  const Cloud007Frame s = cloud007Frame(f);
  const CloudVolume v = loadCloudVolume(f);

  const float2 uv = (float2(pixel) + 0.5) / float2(push.width, push.height);
  const float3 dir = skyDirection(f, a, uv * f.screenSize);

  float4 result = float4(0.0, 0.0, 0.0, 1.0);
  float outDepth = kCloudFar;

  if (dir.y > 0.004 && f.cameraPosition.y < v.base) {
    const float t0 = cloudShellHit(f.cameraPosition, dir, v.base);
    const float t1 = min(cloudShellHit(f.cameraPosition, dir, v.top), kCloudFar);
    if (t1 > t0) {
      // Spatiotemporal Blue Noise (STBN): 64x64 Blue Noise + Golden Ratio frame animation.
      const uint idx = ((pixel.y & 63u) << 6) | (pixel.x & 63u);
      const uint64_t blueAddr = (uint64_t(s.blue.y) << 32u) | uint64_t(s.blue.x);
      const uint word = vk::RawBufferLoad<uint>(blueAddr + (idx >> 2u) * 4u);
      const float bn = float((word >> ((idx & 3u) << 3u)) & 255u) / 255.0;
      const float dither = frac(bn + float(s.settings.x & 63u) * 0.61803398875);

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

      const float dtMin = layer / 32.0, dtMax = layer * 0.5;
      float t = t0 + clamp(t0 * 0.01, dtMin, dtMax) * dither;
      uint empty = 0;

      for (uint i = 0; i < 80u && t < t1; ++i) {
        const float fine = clamp(t * 0.01, dtMin, dtMax) * (transmittance < 0.3 ? 2.0 : 1.0);
        if (empty >= 2) {
          const float stride = min(fine * 3.0, t1 - t);
          if (density007(f, s, v, f.cameraPosition + dir * (t + stride * 0.5), true, 1.0) <= 0.0 &&
              density007(f, s, v, f.cameraPosition + dir * (t + stride), true, 1.0) <= 0.0) {
            t += stride;
            continue;
          }
          empty = 0;
        }

        const float dt = min(fine, t1 - t);
        const float3 p = f.cameraPosition + dir * (t + dt * 0.5);
        t += dt;

        const float lod = saturate((t - 2500.0) / 8500.0);
        const float density = density007(f, s, v, p, false, lod);
        if (density <= 0.001) {
          ++empty;
          continue;
        }
        empty = 0;

        // Beer Shadow Map (BSM) inside 12 km + full 5-tap cone optical depth outside BSM so distant clouds never blow out.
        float sunDepth = 0.0;
        const float2 bsmAt = p.xz + sun.xz * (max(v.top - p.y, 0.0) / max(sun.y, 0.08));
        const float2 bsmUv = (bsmAt - s.bsmRect.xy) * s.bsmRect.zw;
        if (all(bsmUv >= 0.0) && all(bsmUv <= 1.0)) {
          const float bsmOpt = gTextures[NonUniformResourceIndex(s.fields.y)].SampleLevel(gSamplers[f.volumeSampler], bsmUv, 0).g;
          const float heightShare = saturate((v.top - p.y) / layer);
          sunDepth = bsmOpt * heightShare * 0.75;
          sunDepth += (density007(f, s, v, p + sun * (layer * 0.08), true, 1.0) * (layer * 0.12) +
                       density007(f, s, v, p + sun * (layer * 0.22), true, 1.0) * (layer * 0.20) +
                       density007(f, s, v, p + sun * (layer * 0.45), true, 1.0) * (layer * 0.30)) * extinction;
        } else {
          const float first = layer / 14.0;
          float dOpt = 0.0, at = 0.0;
          [loop] for (int k = 0; k < 5; ++k) {
            const float seg = first * (1.0 + float(k) * 0.75);
            dOpt += density007(f, s, v, p + sun * (at + seg * 0.5) + kCloudCone[k] * (seg * 0.35), true, 1.0) * seg;
            at += seg;
          }
          const float far = layer * 0.9;
          dOpt += density007(f, s, v, p + sun * (at + far * 0.5), true, 1.0) * far * 0.5;
          sunDepth = dOpt * extinction;
        }

        float3 direct = sunOnTop * cloudVolScatter007(sunDepth, cosSun);
        if (moonOn) {
          const float firstM = layer / 14.0;
          float dMoon = 0.0, atM = 0.0;
          [loop] for (int km = 0; km < 5; ++km) {
            const float segM = firstM * (1.0 + float(km) * 0.75);
            dMoon += density007(f, s, v, p + moon * (atM + segM * 0.5) + kCloudCone[km] * (segM * 0.35), true, 1.0) * segM;
            atM += segM;
          }
          direct += moonOnTop * cloudVolScatter007(dMoon * extinction, cosMoon);
        }

        const float3 up = float3(0.0, 1.0, 0.0);
        const float topD = density007(f, s, v, p + up * (layer * 0.35), true, 1.0);
        const float baseD = density007(f, s, v, p - up * (layer * 0.18), true, 1.0);
        const float fromAbove = 1.0 / (1.0 + 0.35 * topD * layer * extinction);
        const float fromBelow = cloudVolSkyShade(baseD * layer * 0.28 * extinction);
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

      const float meanDepth = depthWeight > 0.0 ? depthSum / depthWeight : kCloudFar;
      const float3 clear = skyRadiance(a, dir) * a.skyScale;
      const float haze = depthWeight > 0.0 ? 1.0 - exp(-meanDepth / kCloudHaze) : 0.0;
      const float covered = 1.0 - transmittance;
      float3 color = lerp(light, clear * covered, haze);
      const float horizon = smoothstep(0.004, 0.025, dir.y);
      color *= horizon;
      transmittance = lerp(1.0, transmittance, horizon);
      result = float4(color, transmittance);
      outDepth = meanDepth;
    }
  }

  gStorageImagesRgba16f[NonUniformResourceIndex(push.destination)][pixel] = result;
  gStorageImagesR32f[NonUniformResourceIndex(push.extra)][pixel] = outDepth;
}

[numthreads(8, 8, 1)]
void CSResolve(uint2 pixel : SV_DispatchThreadID) {
  if (any(pixel >= uint2(push.width, push.height))) return;
  const MeshFrame f = loadFrame(push.frame);
  const AtmosphereFrame a = loadAtmosphere(f);
  const Cloud007Frame s = cloud007Frame(f);

  const float2 uv = (float2(pixel) + 0.5) / float2(push.width, push.height);
  const float4 cur = gTextures[NonUniformResourceIndex(s.fields.z)].Load(int3(pixel, 0));
  const float depth = gTextures[NonUniformResourceIndex(s.fields.w)].Load(int3(pixel, 0)).r;

  // 3x3 neighborhood min/max color clamping to eliminate ghosting on rapid camera motion.
  float4 lo = cur, hi = cur;
  [unroll] for (int dy = -1; dy <= 1; ++dy) {
    [unroll] for (int dx = -1; dx <= 1; ++dx) {
      const int2 q = clamp(int2(pixel) + int2(dx, dy), int2(0, 0), int2(push.width, push.height) - 1);
      const float4 n = gTextures[NonUniformResourceIndex(s.fields.z)].Load(int3(q, 0));
      lo = min(lo, n);
      hi = max(hi, n);
    }
  }

  float4 resolved = cur;
  if (s.settings.y != 0u) {
    const float3 dir = skyDirection(f, a, uv * f.screenSize);
    const float3 worldPos = f.cameraPosition + dir * clamp(depth, 50.0, kCloudFar);
    const float4 prevClip = mul(float4(worldPos, 1.0), s.previousVP);
    if (prevClip.w > 1e-4) {
      const float2 prevUV = prevClip.xy / prevClip.w * 0.5 + 0.5;
      if (all(prevUV >= 0.0) && all(prevUV <= 1.0)) {
        const float4 hist = gTextures[NonUniformResourceIndex(s.history.x)].SampleLevel(gSamplers[f.volumeSampler], prevUV, 0);
        const float4 clampedHist = clamp(hist, lo, hi);
        const float prevDepth = gTextures[NonUniformResourceIndex(s.history.y)].SampleLevel(gSamplers[f.volumeSampler], prevUV, 0).r;
        const float depthDiff = abs(depth - prevDepth) / max(depth, 100.0);
        const float weight = lerp(0.82, 0.25, saturate(depthDiff * 4.0));
        resolved = lerp(cur, clampedHist, weight);
      }
    }
  }

  gStorageImagesRgba16f[NonUniformResourceIndex(push.destination)][pixel] = resolved;
  gStorageImagesR32f[NonUniformResourceIndex(push.extra)][pixel] = depth;
}
