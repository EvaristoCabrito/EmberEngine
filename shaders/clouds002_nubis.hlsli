// Nuvens 002 = Nubis (Guerrilla Games; Schneider 2015 / 2017): what the march and the resolve share.
// The cloud layer is a spherical shell round the planet, between two altitudes. Its density is read ONLY from the three
// baked textures (clouds002_bake.hlsl): no noise is computed here. Every read is at a world position scaled uniformly on x, y
// and z, so nothing stretches towards the horizon or the zenith.
//   NubisFrame        this frame's numbers (render/Clouds002.cpp writes the same record)
//   nubisShell()      where a ray enters and leaves the shell
//   nubisDensity()    the density at a world point, 0 .. 1 (with or without the detail's erosion)
#ifndef EMBER_CLOUDS_NUBIS_HLSLI
#define EMBER_CLOUDS_NUBIS_HLSLI

#include "atmosphere.hlsli"

// std140: float4x4 and float4 only, the same in C++ (glm::mat4 / glm::vec4). Texture indices travel as floats.
struct NubisFrame {
  float4x4 prevViewProj;  // last frame's view-projection (the temporal reprojection)
  float4 shell;     // planet radius, the layer's bottom and top (world y over the camera), the farthest distance marched
  float4 weather;   // global cover 0 .. 1, extinction per metre at density 1, scattering scale, rain / grey 0 .. 1
  float4 wind;      // the drift so far (x, z, metres), time (s), frame index
  float4 flow;      // wind direction (x, z), the tops' lead over the bases (metres), the billows' rise (metres)
  float4 scale;     // 1 / tile in metres: shape, detail, weather, fine detail
  float4 textures;  // sampled: shape (3D), detail (3D), weather (2D); the sampler (linear, repeat)
  float4 march;     // sampled: this frame's march, its cloud distance, its scene distance (half res); the scene depth (< 0 none)
  float4 history;   // sampled: last frame's colour and distance, this frame's colour and distance (half res)
  float4 size;      // half-resolution width and height, full-resolution width and height
  float4 state;     // 1 = the history holds last frame; haze distance (metres); unused; unused
};

NubisFrame loadNubis(uint64_t address) { return vk::RawBufferLoad<NubisFrame>(address); }
uint nubisIndex(float v) { return uint(v + 0.5); }

static const float kNubisNoScene = 1.0e6;  // "nothing opaque along this ray"

// (each sample in its own helper, the coordinate finished first: the DXC gotcha of volumeSampleAt)
float4 nubisShapeAt(NubisFrame s, float3 uvw) {
  return gTextures3D[NonUniformResourceIndex(nubisIndex(s.textures.x))].SampleLevel(
      gSamplers[NonUniformResourceIndex(nubisIndex(s.textures.w))], uvw, 0);
}
float4 nubisDetailAt(NubisFrame s, float3 uvw) {
  return gTextures3D[NonUniformResourceIndex(nubisIndex(s.textures.y))].SampleLevel(
      gSamplers[NonUniformResourceIndex(nubisIndex(s.textures.w))], uvw, 0);
}
float4 nubisWeatherAt(NubisFrame s, float2 uv) {
  return gTextures[NonUniformResourceIndex(nubisIndex(s.textures.z))].SampleLevel(
      gSamplers[NonUniformResourceIndex(nubisIndex(s.textures.w))], uv, 0);
}

// The altitude of `p` over the planet (its centre straight under `eye`), exact and stable in 32-bit floats:
// |q| - R = (|q|^2 - R^2) / (|q| + R), q = p - centre.
float nubisAltitude(NubisFrame s, float2 eye, float3 p) {
  const float radius = s.shell.x;
  const float2 d = p.xz - eye;
  const float k = dot(d, d) + p.y * (p.y + 2.0 * radius);
  return k / (sqrt(k + radius * radius) + radius);
}

// The ray's stretch inside the shell (the camera under the layer, or inside it). False: no cloud along this ray.
bool nubisShell(NubisFrame s, float3 origin, float3 dir, out float t0, out float t1) {
  t0 = 0.0;
  t1 = 0.0;
  const float radius = s.shell.x;
  const float b = (radius + origin.y) * dir.y;
  const float cTop = (origin.y - s.shell.z) * (2.0 * radius + origin.y + s.shell.z);
  if (cTop >= 0.0) return false;  // above the layer: the game's camera never is
  // The planet in the way (a sphere two metres under the camera).
  const float cGround = 2.0 * (2.0 * radius + 2.0 * origin.y - 2.0);
  if (b < 0.0 && b * b - cGround >= 0.0) return false;
  t1 = -cTop / (b + sqrt(b * b - cTop));
  const float cBase = (origin.y - s.shell.y) * (2.0 * radius + origin.y + s.shell.y);
  if (cBase < 0.0) t0 = -cBase / (b + sqrt(b * b - cBase));
  return t1 > t0;
}

// The dimensional profile: where in its column a cloud lives, by its type. A flat base for all three; the top low and
// flat (stratus), mid (stratocumulus) or tall and rounded (cumulus). Thin cover reaches less high, so a cloud's rim is a
// dome and never a wall.
float nubisProfile(float h, float type, float cover) {
  const float base = smoothstep(0.0, 0.12, h);
  const float stratus = saturate(1.0 - type * 2.0), cumulus = saturate(type * 2.0 - 1.0);
  const float strato = 1.0 - stratus - cumulus;
  const float reach = lerp(0.55, 1.0, cover);
  const float lo = (0.12 * stratus + 0.28 * strato + 0.42 * cumulus) * reach;
  const float hi = (0.30 * stratus + 0.62 * strato + 1.00 * cumulus) * reach;
  return base * (1.0 - smoothstep(lo, hi, h));
}

// The density at `p`, 0 .. 1, and its height in the layer (0 base .. 1 top). `detailed` false = the shape texture alone
// (the light march, the coarse steps: always at least the detailed density, so a coarse step never skips a cloud).
// `lod` 0 near .. 1 far: the finest erosion fades out with the distance.
float nubisDensity(NubisFrame s, float2 eye, float3 p, bool detailed, float lod, out float h) {
  const float altitude = nubisAltitude(s, eye, p);
  h = (altitude - s.shell.y) / max(s.shell.z - s.shell.y, 1.0);
  if (h <= 0.0 || h >= 1.0) return 0.0;

  const float4 weather = nubisWeatherAt(s, (p.xz + s.wind.xy) * s.scale.z);
  // The global cover moves the threshold the weather's cover is cut at: 0 no cloud, a third = scattered cumulus, 0.85 a
  // deck with thin spots, 1 overcast.
  const float threshold = 1.3 - 1.15 * pow(saturate(s.weather.x), 0.45);
  float cover = smoothstep(threshold - 0.25, threshold + 0.25, weather.r);
  if (cover <= 0.01) return 0.0;
  // Rain pulls the type down towards stratocumulus and stratus (a grey deck), fair weather keeps the cumulus.
  const float type = saturate(weather.b * lerp(1.15, 0.55, s.weather.w) + lerp(0.12, 0.0, s.weather.w));
  const float profile = nubisProfile(h, type, cover);
  if (profile <= 0.001) return 0.0;
  // The anvil of a tall rain cloud: its crown spreads between 70 % and 80 % of the layer.
  const float anvil = saturate(type * 2.0 - 1.0) * s.weather.w;
  cover = pow(cover, lerp(1.0, lerp(1.0, 0.5, anvil), smoothstep(0.7, 0.8, h)));

  // The shape: world space, drifting with the wind, the tops leading the bases, the billows rising slowly.
  const float3 q = p + float3(s.wind.x + s.flow.x * s.flow.z * h, -s.flow.w, s.wind.y + s.flow.y * s.flow.z * h);
  const float4 shape = nubisShapeAt(s, q * s.scale.x);
  const float fbm = shape.g * 0.625 + shape.b * 0.25 + shape.a * 0.125;
  const float lift = (1.0 - fbm) * 0.55;
  const float body = saturate((shape.r + lift) / (1.0 + lift));  // remap(shape.r, -(1 - fbm) * 0.55, 1, 0, 1)
  float cloud = saturate((body * profile - (1.0 - cover)) / max(cover, 1e-4)) * cover;
  // The weather's density (its green): thin where the map is dry, thick where it carries rain.
  const float wet = lerp(0.75, 1.25, weather.g);
  if (!detailed || cloud <= 0.0 || cloud >= 0.45) return saturate(cloud * wet);

  // The edge zone alone is eroded (the core stays whole): wispy at the base (detail), billowy at the top (1 - detail).
  const float edge = 1.0 - cloud / 0.45;
  const float turn = nubisWeatherAt(s, q.xz * s.scale.z * 9.0).a * 12.566371;
  const float3 bent = q + float3(cos(turn), 0.4 * sin(turn * 1.7), sin(turn)) * ((1.0 - h) * 0.12 / s.scale.y);
  const float4 d = nubisDetailAt(s, bent * s.scale.y);
  float detail = d.r * 0.625 + d.g * 0.25 + d.b * 0.125;
  if (lod < 1.0) {
    const float4 fine = nubisDetailAt(s, bent * s.scale.w);
    detail = lerp(detail, detail * 0.65 + (fine.r * 0.625 + fine.g * 0.25 + fine.b * 0.125) * 0.35, 1.0 - lod);
  }
  const float erosion = lerp(detail, 1.0 - detail, saturate(h * 5.0)) * 0.6 * edge;
  return saturate((cloud - erosion) / (1.0 - erosion) * wet);
}

#endif
