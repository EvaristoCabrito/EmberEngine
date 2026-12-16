// Nuvens 002 = Nubis, after the march (clouds002_raymarch.hlsl):
//   CSResolve   half resolution: this frame's march blended with last frame's (two images taking turns), which averages the
//               march's 16 offsets into a clean picture. The cloud's world position goes back through last frame's
//               view-projection; the old sample is held inside the 3 x 3 neighbours' range of this frame (no trails when the
//               camera turns fast); 90 % old + 10 % new, all new where the old one is off screen or at another depth.
//   CSUpsample  to the screen's resolution, each pixel taking only the half-resolution texels at its own depth (no cloud
//               bleeding over a silhouette, no clear rim round one). The sky composites the result:
//               finalHDR = sceneHDR * transmittance + inScattering (atmosphere.hlsli skyBackground).
#include "clouds002_nubis.hlsli"

struct Push {
  uint64_t frame;   // MeshFrame
  uint64_t record;  // NubisFrame
  uint colour;      // storage, RGBA16F: CSResolve this frame's history; CSUpsample the full-resolution result
  uint distance;    // storage, R32F: CSResolve this frame's cloud distance
  uint unused;
  uint width, height;
};
[[vk::push_constant]] Push push;

float4 nubisLoad(float index, int2 pixel) { return gTextures[NonUniformResourceIndex(nubisIndex(index))].Load(int3(pixel, 0)); }
float4 nubisLinear(MeshFrame f, float index, float2 uv) {
  return gTextures[NonUniformResourceIndex(nubisIndex(index))].SampleLevel(gSamplers[f.volumeSampler], uv, 0);
}

[numthreads(8, 8, 1)]
void CSResolve(uint2 pixel : SV_DispatchThreadID) {
  if (any(pixel >= uint2(push.width, push.height))) return;
  const MeshFrame f = loadFrame(push.frame);
  const AtmosphereFrame a = loadAtmosphere(f);
  const NubisFrame s = loadNubis(push.record);
  const int2 last = int2(push.width, push.height) - 1;

  const float4 current = nubisLoad(s.march.x, int2(pixel));
  const float distance = nubisLoad(s.march.y, int2(pixel)).r;
  // This frame's 3 x 3 neighbours: their range (the clamp) and their mean (what shows where there is no history).
  float4 lo = current, hi = current, mean = 0.0;
  [unroll] for (int y = -1; y <= 1; ++y)
    [unroll] for (int x = -1; x <= 1; ++x) {
      const float4 n = nubisLoad(s.march.x, clamp(int2(pixel) + int2(x, y), int2(0, 0), last));
      lo = min(lo, n);
      hi = max(hi, n);
      mean += n * ((x == 0 ? 2.0 : 1.0) * (y == 0 ? 2.0 : 1.0) / 16.0);
    }

  float keep = 0.0;
  float4 old = current;
  if (s.state.x > 0.5) {
    const float2 uv = (float2(pixel) + 0.5) / float2(push.width, push.height);
    const float3 dir = skyDirection(f, a, uv * f.screenSize);
    const float3 world = f.cameraPosition + dir * max(distance, 1.0);
    const float4 clip = mul(float4(world, 1.0), s.prevViewProj);
    if (clip.w > 1e-4) {
      const float2 prevUv = clip.xy / clip.w * 0.5 + 0.5;
      if (all(prevUv >= 0.0) && all(prevUv <= 1.0)) {
        old = clamp(nubisLinear(f, s.history.x, prevUv), lo, hi);
        const float oldDistance = nubisLinear(f, s.history.y, prevUv).r;
        const float jump = abs(distance - oldDistance) / max(distance, 1.0);
        keep = 0.90 * (1.0 - smoothstep(0.12, 0.35, jump));
      }
    }
  }
  // 90 % history + 10 % this frame; with no history, the neighbours' mean stands in for the frames not yet averaged.
  const float4 fresh = lerp(mean, current, keep / 0.90);
  gStorageImagesRgba16f[NonUniformResourceIndex(push.colour)][pixel] = lerp(fresh, old, keep);
  gStorageImagesR32f[NonUniformResourceIndex(push.distance)][pixel] = distance;
}

[numthreads(8, 8, 1)]
void CSUpsample(uint2 pixel : SV_DispatchThreadID) {
  if (any(pixel >= uint2(push.width, push.height))) return;
  const MeshFrame f = loadFrame(push.frame);
  const AtmosphereFrame a = loadAtmosphere(f);
  const NubisFrame s = loadNubis(push.record);

  // This pixel's own opaque distance.
  float sceneDistance = kNubisNoScene;
  if (s.march.w >= 0.0) {
    const float depth = nubisLoad(s.march.w, int2(pixel)).r;
    if (depth > 0.0) {
      const float2 uv = (float2(pixel) + 0.5) / float2(push.width, push.height);
      const float4 world = mul(float4(uv * 2.0 - 1.0, depth, 1.0), a.inverseViewProjection);
      sceneDistance = min(length(world.xyz / world.w - f.cameraPosition), kNubisNoScene);
    }
  }

  // The four half-resolution texels round it, weighed by their distance on screen and by how close their depth is to its own.
  const int2 last = int2(s.size.xy) - 1;
  const float2 at = (float2(pixel) + 0.5) * (s.size.xy / float2(push.width, push.height)) - 0.5;
  const int2 corner = int2(floor(at));
  const float2 fr = at - floor(at);
  float4 sum = 0.0;
  float weight = 0.0;
  [unroll] for (int k = 0; k < 4; ++k) {
    const int2 o = int2(k & 1, k >> 1);
    const int2 texel = clamp(corner + o, int2(0, 0), last);
    const float bilinear = (o.x == 1 ? fr.x : 1.0 - fr.x) * (o.y == 1 ? fr.y : 1.0 - fr.y);
    const float texelDistance = nubisLoad(s.march.z, texel).r;
    const float apart = abs(texelDistance - sceneDistance) / max(sceneDistance, 1.0);
    const float w = max(bilinear, 1e-3) * max(exp(-apart * apart * 24.0), 1e-4);
    sum += nubisLoad(s.history.z, texel) * w;
    weight += w;
  }
  gStorageImagesRgba16f[NonUniformResourceIndex(push.colour)][pixel] = sum / weight;
}
