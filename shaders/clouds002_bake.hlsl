// Nuvens 002 = Nubis (Guerrilla Games; Schneider 2015 / 2017), the bake: the three tiling textures every density read of the
// look comes from, made once when the renderer first draws the look (render/Clouds002.cpp), never again.
//   CSShape    128^3 RGBA8: r = Perlin-Worley (the cumulus body), gba = inverted Worley at three rising frequencies
//   CSDetail   32^3  RGBA8: rgb = inverted Worley at three high frequencies (the edges' erosion)
//   CSWeather  512^2 RGBA8: r = macro cover, g = density / rain (absorption), b = type (0 stratus, 0.5 stratocumulus,
//                           1 cumulus), a = the distortion field that bends the detail read
// Every lattice wraps at its period (hash33p), so the textures tile with no seam. This is the ONLY place the look computes
// noise: the march (clouds002_raymarch.hlsl) reads these textures and nothing else.
#include "common.hlsli"

// The same storage table (engine/rhi/Bindless.h, binding 2) seen as 8-bit images.
[[vk::binding(2, 0)]] [[vk::image_format("rgba8")]] RWTexture3D<float4> gNubisVolumesRgba8[];
[[vk::binding(2, 0)]] [[vk::image_format("rgba8")]] RWTexture2D<float4> gNubisImagesRgba8[];

struct Push {
  uint destination;  // storage view of the texture written
  uint width, height, depth;
};
[[vk::push_constant]] Push push;

float3 hash33(float3 p) {
  p = frac(p * float3(0.1031, 0.1030, 0.0973));
  p += dot(p, p.yxz + 33.33);
  return frac((p.xxy + p.yxx) * p.zyx);
}
// The lattice wrapped at `period` cells on x, y and z: the noise repeats exactly at the texture's edge.
float3 hash33p(float3 cell, float3 period) { return hash33(fmod(cell + period, period)); }

// Inverted Worley: 1 at a feature point, 0 far from every one; `cells` lattice cells across the tile.
float worley(float3 p, float3 cells) {
  const float3 q = p * cells;
  const float3 cell = floor(q), fr = q - cell;
  float best = 1.0;
  [unroll] for (int z = -1; z <= 1; ++z)
    [unroll] for (int y = -1; y <= 1; ++y)
      [unroll] for (int x = -1; x <= 1; ++x) {
        const float3 n = float3(x, y, z);
        const float3 feature = n + hash33p(cell + n, cells);
        best = min(best, dot(feature - fr, feature - fr));
      }
  return 1.0 - saturate(sqrt(best));
}

// Periodic gradient noise, 0 .. 1.
float perlin(float3 p, float3 cells) {
  const float3 q = p * cells;
  const float3 cell = floor(q), fr = q - cell;
  const float3 u = fr * fr * fr * (fr * (fr * 6.0 - 15.0) + 10.0);
  float v[8];
  [unroll] for (int i = 0; i < 8; ++i) {
    const float3 corner = float3(i & 1, (i >> 1) & 1, (i >> 2) & 1);
    const float3 g = normalize(hash33p(cell + corner, cells) * 2.0 - 1.0);
    v[i] = dot(g, fr - corner);
  }
  const float x0 = lerp(v[0], v[1], u.x), x1 = lerp(v[2], v[3], u.x), x2 = lerp(v[4], v[5], u.x), x3 = lerp(v[6], v[7], u.x);
  const float y0 = lerp(x0, x1, u.y), y1 = lerp(x2, x3, u.y);
  return saturate(lerp(y0, y1, u.z) * 0.9 + 0.5);
}
float perlinFbm(float3 p, float3 cells) {
  return (perlin(p, cells) * 0.5 + perlin(p + 0.37, cells * 2.0) * 0.25 + perlin(p + 0.71, cells * 4.0) * 0.125 +
          perlin(p + 0.13, cells * 8.0) * 0.0625) / 0.9375;
}
float worleyFbm(float3 p, float3 cells) {
  return worley(p, cells) * 0.625 + worley(p + 0.31, cells * 2.0) * 0.25 + worley(p + 0.57, cells * 4.0) * 0.125;
}
float stretch(float x, float lo, float hi) { return saturate((x - lo) / (hi - lo)); }

[numthreads(4, 4, 4)]
void CSShape(uint3 id : SV_DispatchThreadID) {
  if (any(id >= uint3(push.width, push.height, push.depth))) return;
  const float3 p = (float3(id) + 0.5) / float3(push.width, push.height, push.depth);
  const float billows = worleyFbm(p, 4.0);
  // Perlin-Worley (Schneider): the Perlin body lifted by the inverted Worley, remap(perlin, 0, 1, worley, 1).
  // Spread over the whole 0 .. 1 (it comes out between 0.5 and 0.95): the billows then shape the cloud's rim as much as the
  // weather's cover does (a narrow range left smooth blobs).
  const float perlinWorley = stretch(billows + stretch(perlinFbm(p, 4.0), 0.22, 0.78) * (1.0 - billows), 0.45, 0.95);
  gNubisVolumesRgba8[NonUniformResourceIndex(push.destination)][id] =
      float4(perlinWorley, worleyFbm(p + 0.19, 4.0), worleyFbm(p + 0.43, 8.0), worleyFbm(p + 0.67, 16.0));
}

[numthreads(4, 4, 4)]
void CSDetail(uint3 id : SV_DispatchThreadID) {
  if (any(id >= uint3(push.width, push.height, push.depth))) return;
  const float3 p = (float3(id) + 0.5) / float3(push.width, push.height, push.depth);
  gNubisVolumesRgba8[NonUniformResourceIndex(push.destination)][id] =
      float4(worleyFbm(p, 2.0), worleyFbm(p + 0.23, 4.0), worleyFbm(p + 0.61, 8.0), 1.0);
}

[numthreads(8, 8, 1)]
void CSWeather(uint2 id : SV_DispatchThreadID) {
  if (any(id >= uint2(push.width, push.height))) return;
  // A slice of the periodic 3D noises: the lattice wraps on x and y, one cell deep on z.
  const float3 p = float3((float2(id) + 0.5) / float2(push.width, push.height), 0.5);
  const float3 flat = float3(1.0, 1.0, 0.0);
  // Cover: fields of cloud and clearings (Perlin) broken into cells (Worley), spread over 0 .. 1.
  const float fields = perlinFbm(p, float3(5.0, 5.0, 1.0));
  const float cells = worleyFbm(p + 0.11 * flat, float3(9.0, 9.0, 1.0));
  const float cover = stretch(fields * 0.72 + cells * 0.42, 0.30, 0.86);
  // Density / rain: thicker where the cover is deep.
  const float rain = stretch(perlinFbm(p + 0.41 * flat, float3(4.0, 4.0, 1.0)) * 0.6 + cover * 0.4, 0.25, 0.75);
  // Type: broad regions of stratus, stratocumulus and cumulus.
  const float type = stretch(perlinFbm(p + 0.73 * flat, float3(3.0, 3.0, 1.0)), 0.30, 0.70);
  // Distortion: a finer field that turns into an angle in the march.
  const float bend = stretch(perlinFbm(p + 0.29 * flat, float3(24.0, 24.0, 1.0)), 0.25, 0.75);
  gNubisImagesRgba8[NonUniformResourceIndex(push.destination)][id] = float4(cover, rain, type, bend);
}
