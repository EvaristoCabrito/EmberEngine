// The wind field, the shaders' side (engine/world/WindField.h is the CPU's, value for value; the user's spec of 2026-12-12,
// "sistema de vento": one buffer read by every shader, one function wind(point) that everything answering the wind uses).
// The buffer is WindGpu, reached by its device address: a header of 64 bytes, the local forces' fixed list (stage c, empty
// until then), and the gust picture, a tiling table of 64 x 64 values.
#ifndef EMBER_WIND_HLSLI
#define EMBER_WIND_HLSLI

struct WindHeader {  // WindGpu's first 64 bytes
  float2 direction;  // where the wind blows to, world x and z, length 1
  float strength;    // world units a second
  float gustDepth;   // a gust moves the strength by this part of it, up and down
  float gustTravel;  // how far the gust picture has slid down the wind, world units
  float gustScale;   // world units the picture covers along the wind
  float gustStretch; // ... and this many times that across it
  uint forceCount;
  float lean;        // a soft plant's top never leans further than this part of its height
  float leanRate;    // the lean nears that as 1 - exp(-speed * leanRate)
  float time;        // the field's own seconds
  float treeLean;    // a tree's whole lean, as a part of a soft plant's
  float branchSway;  // a branch swings by this part of the plant's height
  float branchRate;  // ... this many times a second
  float flutter;     // a leaf's edge trembles by this many world units
  float flutterRate; // ... this many times a second
};

static const int kWindGustSize = 64;
static const uint kWindGustOffset = 832;  // WindGpu::gust

WindHeader windHeader(uint64_t wind) { return vk::RawBufferLoad<WindHeader>(wind); }

float windGustValue(uint64_t wind, int x, int y) {
  const uint index = uint(y & (kWindGustSize - 1)) * uint(kWindGustSize) + uint(x & (kWindGustSize - 1));
  return vk::RawBufferLoad<float>(wind + uint64_t(kWindGustOffset + index * 4u));
}

// The picture at uv, in pictures (it tiles): the four values round the point, blended (WindField.h windGust, the same).
float windGust(uint64_t wind, float2 uv) {
  const float2 p = (uv - floor(uv)) * float(kWindGustSize) - 0.5;
  const float2 base = floor(p), part = p - base;
  const int x = int(base.x), y = int(base.y);
  return lerp(lerp(windGustValue(wind, x, y), windGustValue(wind, x + 1, y), part.x),
              lerp(windGustValue(wind, x, y + 1), windGustValue(wind, x + 1, y + 1), part.x), part.y);
}

// A local force (WindForceGpu, 48 bytes; WindField.h): Radial pushes away from its position, Linear along its axis, Rotational
// turns the air round its axis, Capsule pushes away from the segment position .. position + axis (a unit in the grass).
struct WindForce {
  float3 position;
  float radius;
  float3 axis;
  float strength;
  uint type;
  float age, duration, decay;
};
static const uint kWindRadial = 0, kWindLinear = 1, kWindRotational = 2, kWindCapsule = 3;
static const uint kWindForcesOffset = 64;  // WindGpu::forces

float3 windForce(WindForce f, float3 p) {
  float3 from = f.position;
  if (f.type == kWindCapsule) from += f.axis * saturate(dot(p - f.position, f.axis) / max(dot(f.axis, f.axis), 1.0e-6));
  const float3 d = p - from;
  const float distance = length(d);
  if (distance >= f.radius) return 0.0;
  const float inside = 1.0 - distance / f.radius;
  const float life = f.duration > 0.0 ? pow(saturate(1.0 - f.age / f.duration), f.decay) : 1.0;
  const float s = f.strength * inside * inside * life;
  if (f.type == kWindLinear) return f.axis * s;
  if (f.type == kWindRotational) {
    const float3 around = cross(f.axis, d);
    const float len = length(around);
    return len > 1.0e-4 ? around / len * s : 0.0;
  }
  return (distance > 1.0e-4 ? d / distance : float3(0.0, 1.0, 0.0)) * s;
}

// THE function: the air's velocity at a point, world units a second = the global wind x the gust there + the local forces.
float3 windAt(uint64_t wind, WindHeader w, float3 p) {
  const float2 side = float2(-w.direction.y, w.direction.x);
  const float2 uv = float2((dot(p.xz, w.direction) - w.gustTravel) / w.gustScale, dot(p.xz, side) / (w.gustScale * w.gustStretch));
  const float gust = 1.0 + w.gustDepth * (2.0 * windGust(wind, uv) - 1.0);
  float3 air = float3(w.direction.x, 0.0, w.direction.y) * (w.strength * gust);
  for (uint i = 0; i < w.forceCount; ++i) air += windForce(vk::RawBufferLoad<WindForce>(wind + uint64_t(kWindForcesOffset + i * 48u)), p);
  return air;
}
float3 windAt(uint64_t wind, float3 p) { return windAt(wind, windHeader(wind), p); }

// A plant's main movement (the spec's item 6): the vertex moves down the wind by how high it stands on its plant (the foot
// still, the top most, as the square of the height), and sinks a little as it leans so the stem keeps its length.
// up: the vertex's height over the plant's foot. height: the plant's whole height. scale: 1 a soft plant, treeLean a tree.
float3 windLean(WindHeader w, float3 air, float3 world, float up, float height, float scale) {
  const float speed = length(air.xz);
  if (speed < 1.0e-4 || height <= 0.0 || up <= 0.0) return world;
  const float t = saturate(up / height);
  const float reach = scale * w.lean * (1.0 - exp(-speed * w.leanRate)) * height * t * t;
  world.xz += air.xz / speed * reach;
  world.y -= min(reach * reach / (2.0 * max(up, 1.0e-3)), up * 0.5);
  return world;
}

// The detail movement's three values, Crytek's vertex colour convention (the spec's item 7): R = how freely the leaf's edge
// trembles (1 trembles, 0 rigid), G = the phase (one value over a whole leaf or branch), B = how much its branch swings.
struct WindDetail {
  float edge, phase, branch;
};

float windHash3(int3 q) {
  uint n = uint(q.x) * 374761393u + uint(q.y) * 668265263u + uint(q.z) * 2147483647u;
  n = (n ^ (n >> 13)) * 1274126177u;
  return float((n ^ (n >> 16)) & 0xffffffu) / 16777215.0;
}
// Smooth noise, 0..1, one cell a unit.
float windNoise3(float3 p) {
  const float3 base = floor(p);
  float3 part = p - base;
  part = part * part * (3.0 - 2.0 * part);
  const int3 q = int3(base);
  const float x00 = lerp(windHash3(q), windHash3(q + int3(1, 0, 0)), part.x);
  const float x10 = lerp(windHash3(q + int3(0, 1, 0)), windHash3(q + int3(1, 1, 0)), part.x);
  const float x01 = lerp(windHash3(q + int3(0, 0, 1)), windHash3(q + int3(1, 0, 1)), part.x);
  const float x11 = lerp(windHash3(q + int3(0, 1, 1)), windHash3(q + int3(1, 1, 1)), part.x);
  return lerp(lerp(x00, x10, part.y), lerp(x01, x11, part.y), part.z);
}

// The three values of a model nobody painted (every model of the game today), read off its shape. rel: the vertex from the
// plant's foot, world units. leaf: its material is a cut-out card (leaves, blades). seed: sets two plants of one model apart.
//  - phase: smooth noise over the plant, so the vertices of one leaf or twig (close together) share a value and no face tears;
//  - branch: a soft plant swings whole by its height; a tree by how far the vertex is from its trunk, and none at its foot;
//  - edge: a leaf trembles freely; bark hardly, and only out on the branches.
WindDetail windDetailOf(float3 rel, float height, bool leaf, bool tree, float2 seed) {
  WindDetail d;
  const float t = saturate(rel.y / height);
  // (a tree: one slow phase over nearly the whole of it and a quarter of the swing; with a phase per branch its limbs waved against
  // each other: the user, 2026-12-13, "as arvores que se movem feito tentaculos numa velocidade absurda")
  d.phase = windNoise3(rel * (tree ? 0.12 : 2.5) + float3(seed.x, 0.0, seed.y));
  if (tree) {
    d.branch = 0.25 * saturate(length(rel.xz) / (0.3 * height)) * smoothstep(0.15, 0.6, t);
    d.edge = leaf ? 1.0 : 0.2 * d.branch;
  } else {
    d.branch = t;
    d.edge = t;
  }
  return d;
}

// The detail movement itself: the branch's slow swing down the wind and up and down, and the leaf edge's quick tremble, both
// as hard as the air blows there and each at its own phase.
float3 windDetailMove(WindHeader w, float3 air, WindDetail d, float height) {
  static const float kTurn = 6.2831853;
  const float speed = length(air.xz);
  const float push = 1.0 - exp(-speed * 0.15);
  const float2 dir = speed > 1.0e-4 ? air.xz / speed : w.direction;
  const float a = kTurn * d.phase;
  const float swing = 0.65 * sin(w.time * kTurn * w.branchRate + a) + 0.35 * sin(w.time * kTurn * w.branchRate * 2.3 + a * 1.7);
  float3 move = float3(dir.x, 0.35, dir.y) * (swing * d.branch * w.branchSway * height * push);
  const float tremble = sin(w.time * kTurn * w.flutterRate * (0.8 + 0.4 * d.phase) + a * 5.0) * sin(w.time * kTurn * w.flutterRate * 0.37 + a * 3.0);
  move += float3(-dir.y * 0.5, 1.0, dir.x * 0.5) * (tremble * d.edge * min(w.flutter, 0.12 * height) * push);
  return move;
}

#endif
