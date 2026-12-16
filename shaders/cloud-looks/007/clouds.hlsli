// Nuvens volumétricas, look 007 (Nubis / Horizon Zero Dawn architecture without deformations):
//   - Spherical atmospheric shell (world-space 3D coordinates, zero UV/polar stretching)
//   - Hierarchical 3-texture model: procedural 2D Weather Map (R=coverage, G=height, B=cloud type 0 Stratus / 0.5 Stratocumulus / 1 Cumulus),
//     128^3 base Perlin-Worley + 3x Worley, 32^3 detail 3x Worley
//   - Cloud-type height gradients, wind shear proportional to height, and anvil bias on high convective clouds
//   - Non-divergent 3D Curl displacement + edge-only detail erosion (never perforating cloud cores)
//   - Extended curved-shell shadows to prevent horizon shadow-map banding/streaks
#ifndef EMBER_CLOUDS_HLSLI
#define EMBER_CLOUDS_HLSLI

#include "scene.hlsli"

static const uint kDebugClouds = 20u;

struct CloudParams {
  float coverage;   // share of the sky covered (0 clear .. 1 overcast)
  float altitude;   // the sheet's world height
  float shadow;     // how dark its shadow gets on the board (0 none .. 1 full)
  float scale;      // world units per noise cell (the size of one cloud)
  float2 wind;      // drift, world units per second
  float thickness;  // optical depth of a full cover, seen straight up
};
static const uint kCloudParamsOffset = 276u;

float cloudMaterialBrightness(MeshFrame f) {
  return lerp(1.0, 0.3, saturate(vk::RawBufferLoad<float>(f.atmosphere + 300u)));
}

CloudParams loadCloudParams(MeshFrame f) {
  const float4 a = vk::RawBufferLoad<float4>(f.atmosphere + kCloudParamsOffset);
  const float2 w = vk::RawBufferLoad<float2>(f.atmosphere + kCloudParamsOffset + 16u);
  CloudParams c;
  c.coverage = a.x;
  c.altitude = a.y;
  c.shadow = a.z;
  c.scale = a.w;
  c.wind = w;
  c.thickness = 3.2;
  return c;
}

CloudParams highSheet(CloudParams c) {
  c.scale *= 2.6;
  c.coverage *= 0.6;
  c.wind = c.wind * 1.8 + float2(1.3, -0.7);
  c.thickness = 0.9;
  c.altitude *= 1.6;
  return c;
}

float cloudHash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
float cloudNoise(float2 p) {
  const float2 cell = floor(p), fr = frac(p);
  const float2 u = fr * fr * (3.0 - 2.0 * fr);
  return lerp(lerp(cloudHash(cell), cloudHash(cell + float2(1.0, 0.0)), u.x),
              lerp(cloudHash(cell + float2(0.0, 1.0)), cloudHash(cell + float2(1.0, 1.0)), u.x), u.y);
}

float cloudFbm(float2 p) {
  p += (float2(cloudNoise(p * 0.37 + 11.3), cloudNoise(p * 0.41 + 57.1)) - 0.5) * 1.6;
  float n = cloudNoise(p) * 0.5;
  n += cloudNoise(p * 2.03 + 19.7) * 0.25;
  n += cloudNoise(p * 4.11 + 7.2) * 0.125;
  n += cloudNoise(p * 8.27 + 3.9) * 0.0625;
  return n / 0.9375;
}

float cloudCover(CloudParams c, float time, float2 xz) {
  const float2 p = (xz + c.wind * time) / max(c.scale, 1.0);
  const float n = saturate((cloudFbm(p) - 0.2) / 0.6);
  const float threshold = 1.0 - saturate(c.coverage);
  return smoothstep(threshold - 0.12, threshold + 0.22, n);
}

float cloudCoverEroded(CloudParams c, float time, float2 xz) {
  const float cover = cloudCover(c, time, xz);
  if (cover <= 0.001) return 0.0;
  const float2 p = (xz + c.wind * time * 1.15) / max(c.scale, 1.0);
  const float detail = cloudNoise(p * 6.3 + 3.1) * 0.6 + cloudNoise(p * 13.7 - 5.2) * 0.4;
  return saturate(cover - (1.0 - cover) * detail * 0.55);
}

// --- Volumetric cloud layer constants & AtmosphereFrame offsets -------------------------------------------------------------
static const uint kCloudVolumetric = 4u;
static const uint kVolNoiseBaseOffset = 352u;
static const uint kVolNoiseDetailOffset = 356u;
static const uint kVolMarchOffset = 360u;
static const uint kVolSamplerOffset = 364u;
static const uint kVolBaseOffset = 368u;
static const uint kVolTopOffset = 372u;
static const uint kSunLookOffset = 376u;
static const uint kVolMarchSizeOffset = 384u;
static const float kCloudVolExtinction = 0.088;
static const float kCloudPlanet = 500000.0;

struct CloudVolume {
  float base, top;
  float gray;      // 0 fair-weather cumulus .. 1 rain/storm
  float coverage;  // 0 .. 1
  float scale;     // world units per weather cell
  float2 wind;     // world units per second
  float2 eye;      // camera xz
  uint noiseBase, noiseDetail, sampler;
};

CloudVolume loadCloudVolume(MeshFrame f) {
  CloudVolume v;
  const float4 a = vk::RawBufferLoad<float4>(f.atmosphere + kCloudParamsOffset);
  v.coverage = a.x;
  v.gray = saturate(vk::RawBufferLoad<float>(f.atmosphere + 300u));
  v.scale = a.w;
  v.wind = vk::RawBufferLoad<float2>(f.atmosphere + kCloudParamsOffset + 16u) * 2.5;
  v.eye = f.cameraPosition.xz;
  v.noiseBase = vk::RawBufferLoad<uint>(f.atmosphere + kVolNoiseBaseOffset);
  v.noiseDetail = vk::RawBufferLoad<uint>(f.atmosphere + kVolNoiseDetailOffset);
  v.sampler = vk::RawBufferLoad<uint>(f.atmosphere + kVolSamplerOffset);
  v.base = vk::RawBufferLoad<float>(f.atmosphere + kVolBaseOffset);
  const float thickness = vk::RawBufferLoad<float>(f.atmosphere + kVolTopOffset) - v.base;
  v.top = v.base + clamp(max(thickness, v.scale * 1.35), 340.0, 1500.0);
  return v;
}

float cloudVolumeExtinction(CloudVolume v) { return kCloudVolExtinction * lerp(1.0, 1.8, v.gray); }

float remap(float x, float lo0, float hi0, float lo1, float hi1) {
  return lo1 + ((x - lo0) / max(hi0 - lo0, 1e-5)) * (hi1 - lo1);
}

float remap01(float x, float a, float b) { return saturate((x - a) / max(b - a, 1e-5)); }

float4 cloudNoiseBaseAt(CloudVolume v, float3 uvw) {
  return gTextures3D[NonUniformResourceIndex(v.noiseBase)].SampleLevel(gSamplers[NonUniformResourceIndex(v.sampler)], uvw, 0);
}

float4 cloudNoiseDetailAt(CloudVolume v, float3 uvw) {
  return gTextures3D[NonUniformResourceIndex(v.noiseDetail)].SampleLevel(gSamplers[NonUniformResourceIndex(v.sampler)], uvw, 0);
}

float cloudAltitude(CloudVolume v, float3 p) {
  const float2 d = p.xz - v.eye;
  return p.y + dot(d, d) / (2.0 * kCloudPlanet);
}

// Procedural Nubis 2D Weather Map in world-space XZ:
//   r = regional coverage / base density
//   g = column height multiplier (0 = clear sky, 1 = full tower)
//   b = cloud type (0.0 Stratus, 0.5 Stratocumulus, 1.0 Cumulus)
float3 cloudWeather007(CloudVolume v, float time, float2 xz) {
  const float2 q = (xz + v.wind * time) / max(v.scale, 1.0);
  const float field = saturate((cloudFbm(q) - 0.18) / 0.64);
  // Keep breaks even at high coverage so clouds retain 3D relief instead of a flat ceiling.
  const float threshold = 1.0 - clamp(v.coverage, 0.0, 0.95);
  const float cover = smoothstep(threshold - 0.18, threshold + 0.18, field);
  const float heightFactor = saturate(0.25 + 0.75 * smoothstep(threshold - 0.12, threshold + 0.35, field));
  const float typeNoise = saturate((cloudNoise(q * 0.28 + 31.7) - 0.15) / 0.7);
  // Bias slightly toward cumulus/stratocumulus; overcast rain pulls toward stratocumulus/stratus.
  const float cloudType = lerp(typeNoise, typeNoise * 0.65, v.gray * 0.5);
  return float3(cover, heightFactor, cloudType);
}

// Smooth Nubis height gradient blended across Stratus (0.0), Stratocumulus (0.5), and Cumulus (1.0).
float cloudHeightGradient007(float h, float cloudType, float heightFactor, float gray) {
  const float maxH = lerp(0.32, 1.0, heightFactor);
  if (h <= 0.0 || h >= maxH) return 0.0;
  const float hNorm = h / max(maxH, 0.05);

  const float stratus = smoothstep(0.0, 0.08, hNorm) * (1.0 - smoothstep(0.22, 0.42, hNorm));
  const float stratocumulus = smoothstep(0.0, 0.10, hNorm) * (1.0 - smoothstep(0.45, 0.75, hNorm));
  const float cumulus = smoothstep(0.0, 0.08, hNorm) * (1.0 - smoothstep(0.65, 1.0, hNorm));

  const float w0 = saturate(1.0 - cloudType * 2.0);
  const float w2 = saturate((cloudType - 0.5) * 2.0);
  const float w1 = 1.0 - w0 - w2;
  float grad = stratus * w0 + stratocumulus * w1 + cumulus * w2;

  // Lumpy rain/storm bases without flat-ceiling artifacts.
  const float baseCut = smoothstep(0.0, 0.06 + 0.08 * gray, hNorm);
  return saturate(grad * baseCut);
}

// Lightweight divergence-free 3D Curl displacement for fluid billow distortion without tearing.
float3 curlDisplace3D(float3 uvw) {
  // Analytic curl of a smooth divergence-free vector potential psi = (sin(y)*cos(z), sin(z)*cos(x), sin(x)*cos(y)).
  const float3 a = uvw * 2.1 + float3(0.4, 1.7, 2.9);
  const float cx = cos(a.y) * cos(a.z) + sin(a.z) * sin(a.x);
  const float cy = cos(a.z) * cos(a.x) + sin(a.x) * sin(a.y);
  const float cz = cos(a.x) * cos(a.y) + sin(a.y) * sin(a.z);
  return float3(cx, cy, cz);
}

float cloudVolDensityLod(CloudVolume v, float time, float3 p, bool cheap, float lod) {
  const float altitude = cloudAltitude(v, p);
  const float h = (altitude - v.base) / max(v.top - v.base, 1.0);
  if (h <= 0.0 || h >= 1.0) return 0.0;

  const float3 weather = cloudWeather007(v, time, p.xz);
  float cover = weather.r;
  const float heightFactor = weather.g;
  const float cloudType = weather.b;
  if (cover <= 0.004 || heightFactor <= 0.004) return 0.0;

  const float gradient = cloudHeightGradient007(h, cloudType, heightFactor, v.gray);
  if (gradient <= 0.001) return 0.0;

  // Nubis anvil bias on high convective clouds (cumulus): widens upper crown between h=0.7..0.8.
  const float anvilBias = saturate((cloudType - 0.5) * 2.0) * heightFactor;
  const float anvilExp = saturate(remap(h, 0.7, 0.8, 1.0, lerp(1.0, 0.5, anvilBias)));
  cover = pow(max(cover, 1e-4), anvilExp);

  // Horizontal wind shear proportional to height fraction h.
  const float2 windDir = dot(v.wind, v.wind) > 1e-6 ? normalize(v.wind) : float2(1.0, 0.0);
  const float shear = h * h * 26.0;
  const float cell = max(v.scale * 0.95, 1.0);
  float3 uvw = float3(p.x + v.wind.x * time + windDir.x * shear,
                      altitude + time * 0.002 * cell,
                      p.z + v.wind.y * time + windDir.y * shear) / cell;

  // Base 128^3 Perlin-Worley (R) + 3 Worley octaves (GBA).
  const float4 base = cloudNoiseBaseAt(v, uvw);
  const float lowFreqFbm = base.g * 0.625 + base.b * 0.25 + base.a * 0.125;
  float baseCloud = remap01(base.r * 0.8 + lowFreqFbm * 0.45, 0.14, 0.65);
  baseCloud = saturate(baseCloud * gradient);

  // Carve shape with weather coverage.
  float density = remap01(baseCloud, 1.0 - cover, 1.0) * saturate(0.42 + 0.58 * cover);
  if (density <= 0.001) return 0.0;
  if (cheap) return density * 0.82;

  // Edge-only detail erosion + Curl distortion: never perforates dense cores, fades smoothly with distance LOD.
  if (lod < 1.0) {
    const float3 curl = curlDisplace3D(uvw) * 0.045 * (1.0 - lod);
    const float3 detailUvw = (uvw + curl) * (cell / max(v.scale * 0.11, 1.0));
    const float4 d = cloudNoiseDetailAt(v, detailUvw);
    const float highFreqFbm = d.r * 0.625 + d.g * 0.25 + d.b * 0.125;
    // Wispy at cloud base, puffy/billowy near the top.
    const float highFreqMod = lerp(highFreqFbm, 1.0 - highFreqFbm, saturate(h * 6.0));
    // Restrict erosion strictly to outer/low-density boundaries so the interior core stays solid.
    const float edgeMask = saturate(1.0 - density * 1.45) * (1.0 - lod);
    density = remap01(density, highFreqMod * 0.34 * edgeMask, 1.0);
  }
  return saturate(density);
}

float cloudVolDensity(CloudVolume v, float time, float3 p, bool cheap) {
  return cloudVolDensityLod(v, time, p, cheap, 0.0);
}

// Extended curved-shell shadow march so board shadows never clip at the horizon.
float cloudVolShadow(MeshFrame f, float3 position, float low) {
  const float3 sun = f.sunDirection;
  const CloudVolume v = loadCloudVolume(f);
  const float shadow = vk::RawBufferLoad<float4>(f.atmosphere + kCloudParamsOffset).z;
  const float sinSun = max(sun.y, 0.06);
  const float t0 = (v.base - position.y) / sinSun;
  const float t1 = (v.top - position.y) / sinSun;
  if (t1 <= t0) return 1.0;
  const float dt = (t1 - t0) / 8.0;
  float depth = 0.0;
  [loop] for (int i = 0; i < 8; ++i) {
    depth += cloudVolDensity(v, f.time, position + sun * (t0 + dt * (float(i) + 0.5)), true) * dt;
  }
  return 1.0 - shadow * low * (1.0 - exp(-depth * cloudVolumeExtinction(v)));
}

float cloudShadowCompute(MeshFrame f, float3 position) {
  const float3 sun = f.sunDirection;
  const float low = smoothstep(0.06, 0.2, sun.y);
  if (low <= 0.0) return 1.0;
  if (f.cloudFlags & kCloudVolumetric) return cloudVolShadow(f, position, low);
  const CloudParams c = loadCloudParams(f);
  const float h = max(c.altitude - position.y, 1.0);
  const float2 at = position.xz + sun.xz * (h / max(sun.y, 0.06));
  const float cover = cloudCoverEroded(c, f.time, at);
  return 1.0 - c.shadow * low * (1.0 - exp(-cover * c.thickness));
}

float cloudShadowSample(uint map, uint samplerIdx, float2 uv) {
  return gTextures[NonUniformResourceIndex(map)].SampleLevel(gSamplers[NonUniformResourceIndex(samplerIdx)], uv, 0).r;
}

float cloudShadow(MeshFrame f, float3 position) {
  if ((f.cloudFlags & kCloudShadows) == 0 || f.atmosphere == 0) return 1.0;
  const uint map = vk::RawBufferLoad<uint>(f.atmosphere + 320u);
  if (map == kNoTexture) return cloudShadowCompute(f, position);
  const float4 rect = vk::RawBufferLoad<float4>(f.atmosphere + 304u);
  float2 uv = (position.xz - rect.xy) * rect.zw;
  if (any(uv < 0.0) || any(uv > 1.0)) return cloudShadowCompute(f, position);
  uv = saturate(uv);
  return cloudShadowSample(map, f.volumeSampler, uv);
}

#endif
