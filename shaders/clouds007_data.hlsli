#ifndef EMBER_CLOUDS007_DATA_HLSLI
#define EMBER_CLOUDS007_DATA_HLSLI

struct Cloud007Frame {
  float4x4 previousVP;
  float4 bsmRect;    // minX, minZ, invWidth, invDepth
  float4 low;        // base, thickness, coverage, gray
  float4 windTime;   // wind.x, wind.y, time, scale
  uint4 fields;      // weather, bsm, raw, depth
  uint4 history;     // prevColour, prevDepth, curColour, curDepth
  uint4 settings;    // serial, historyValid, width, height
  uint4 blue;        // blueAddrLow, blueAddrHigh, unused, unused
};

bool clouds007On(MeshFrame f) {
  return (f.cloudFlags & 32u) != 0 && f.atmosphere != 0;
}

Cloud007Frame cloud007Frame(MeshFrame f) {
  const uint64_t address = vk::RawBufferLoad<uint64_t>(f.atmosphere + 512u);
  return vk::RawBufferLoad<Cloud007Frame>(address);
}

// 1-tap orthographic Beer Shadow Map lookup with soft receiver falloff and zero horizon stretching.
float cloud007Shadow(MeshFrame f, float3 p) {
  const Cloud007Frame s = cloud007Frame(f);
  const float3 light = normalize(f.sunDirection);
  if (light.y <= 0.01) return 1.0;
  const float shadow = vk::RawBufferLoad<float4>(f.atmosphere + 276u).z;
  const float low = smoothstep(0.06, 0.2, light.y);
  if (low <= 0.0) return 1.0;
  const float farHeight = s.low.x + s.low.y * 0.5;
  const float2 at = p.xz + light.xz * (max(farHeight - p.y, 0.0) / max(light.y, 0.06));
  const float2 uv = (at - s.bsmRect.xy) * s.bsmRect.zw;
  if (any(uv < 0.0) || any(uv > 1.0)) return 1.0;
  const float trans = gTextures[NonUniformResourceIndex(s.fields.y)].SampleLevel(gSamplers[f.volumeSampler], uv, 0).r;
  return lerp(1.0, trans, shadow * low);
}

#endif
