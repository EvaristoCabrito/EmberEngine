// Luz da cripta, look 001 (looks/crypt/001; the user, 2026-12-09). Surface dungeons whose ceiling is full of holes: the surface
// sky's light comes in through them. Nothing of the sky is drawn here and its shaders are not touched: engine/render/CryptLight.h
// folds the game's clock (where the sun and the moon stand), the moon's lit share, the clouds and the weather into CryptFrame.p.
// Values: content/crypt/crypt-001.json.
//
//   CSPaint  right after the resolve, over the background's pixels only: the painted bright points of the scenery (the lit oculus,
//            its painted beam, the stone it lights, on the panorama and on the ceiling) take the hour's colour and strength (the
//            user: "os furos são pontos mais claros como pontos de luz no fundo e no teto do cenário, fazer com que essa luz siga
//            o horário do jogo padrão"). The painting as it was painted is the noon; candles (warm points) are left alone.
//   CSAir    over the finished scene, depth-tested: each hole's beam in the air along the key's ray (the sun's, the moon's), the
//            sky's weak light straight down the hole, the dust that shows only inside the beams, and the rain or the snow falling
//            under the holes. The patches on the floor are lights (CryptLight.h), not drawn here.
#include "lighting.hlsli"

static const uint kCrParams = 40;
static const uint kCrHoles = 10;     // first hole (2 x float4 each)
static const uint kCrMaxHoles = 15;

struct CryptFrame {
  float4x4 inverseViewProjection;
  float4 p[kCrParams];
  uint visibility;  // storage r32ui: ~0 = nothing drawn there (the background)
  uint color;       // storage rgba16f: the scene's colour
  uint depth;       // sampled scene depth (reversed Z)
  uint quality;     // 0 low, 1 medium, 2 high
};

struct Push {
  uint64_t frame;  // MeshFrame
  uint64_t crypt;  // CryptFrame
};
[[vk::push_constant]] Push push;

CryptFrame loadCrypt() { return vk::RawBufferLoad<CryptFrame>(push.crypt); }

float crHash1(float2 v) {
  float3 q = frac(float3(v.xyx) * float3(0.1031, 0.1030, 0.0973));
  q += dot(q, q.yzx + 33.33);
  return frac((q.x + q.y) * q.z);
}
float3 crHash33(float3 v) {
  float3 q = frac(v * float3(0.1031, 0.1030, 0.0973));
  q += dot(q, q.yxz + 33.33);
  return frac((q.xxy + q.yxx) * q.zyx);
}
float crNoise(float2 v) {
  const float2 i = floor(v), f = frac(v);
  const float2 u = f * f * (3.0 - 2.0 * f);
  return lerp(lerp(crHash1(i), crHash1(i + float2(1, 0)), u.x), lerp(crHash1(i + float2(0, 1)), crHash1(i + float2(1, 1)), u.x), u.y);
}

float3 crDirection(MeshFrame f, CryptFrame c, uint2 pixel) {
  const float2 uv = (float2(pixel) + 0.5) / f.screenSize;
  const float4 far = mul(float4(uv * 2.0 - 1.0, f.zNear / 1.0, 1.0), c.inverseViewProjection);
  return normalize(far.xyz / far.w - f.cameraPosition);
}

[numthreads(8, 8, 1)]
void CSPaint(uint3 id : SV_DispatchThreadID) {
  const MeshFrame f = loadFrame(push.frame);
  if (any(id.xy >= uint2(f.screenSize))) return;
  const CryptFrame c = loadCrypt();
  if (gStorageImagesR32ui[NonUniformResourceIndex(c.visibility)][id.xy] != ~0u) return;
  RWTexture2D<float4> color = gStorageImagesRgba16f[NonUniformResourceIndex(c.color)];
  const float4 scene = color[id.xy];
  // only the scenery above the floor's line: the painted floor and the ground image stay as they are
  const float3 dir = crDirection(f, c, id.xy);
  const float above = saturate((dir.y - c.p[1].w) / c.p[4].z);
  if (above <= 0.0) return;
  const float lum = dot(scene.rgb, float3(0.2126, 0.7152, 0.0722));
  if (lum <= 1e-5) return;
  // how bright the point looks in the picture (0..1), and how warm it is: a painted candle keeps its flame
  const float seen = sqrt(lum);
  const float warm = (scene.r - scene.b) / lum;
  const float share = smoothstep(c.p[1].x, c.p[1].y, seen) * (1.0 - smoothstep(c.p[1].z, 2.0 * c.p[1].z, warm)) * above;
  // Only the light above the threshold (lumFrom) follows the hour: a bright point dims down to the painting's own mid-tones and never
  // below them (the user, 2026-12-10, the Cripta at 18:08, the bright points scaled to 2% and darker than the rest: "parece que está
  // em negativo ... deveria estar normal"). At noon (1, 1, 1) the painting stays exactly as painted.
  const float base = min(c.p[1].x * c.p[1].x, lum);
  const float3 keep = lerp(float3(1.0, 1.0, 1.0), c.p[0].rgb, share);
  color[id.xy] = float4(scene.rgb / lum * (base + (lum - base) * keep), scene.a);
}

// The stretch (x from, y to) a view ray runs inside one opening's beam: the opening is an ellipse in the ceiling's plane (h0: its
// centre xz and 1 / its two radii; h1.xy: the cosine and sine of its turn), swept along `along` (y < 0) down to the floor. `nearest`:
// how close the ray comes to the beam's axis (0 the middle, 1 its edge).
float2 crChord(float3 o, float3 d, float3 along, float4 h0, float4 h1, float widen, float floorY, float ceilY, float reach, out float nearest) {
  nearest = 2.0;
  const float k0 = (o.y - ceilY) / along.y, k1 = d.y / along.y;  // how far down the beam a point lies (0 on the ceiling)
  const float2 a = o.xz - along.xz * k0 - h0.xy, b = d.xz - along.xz * k1;
  const float2 scale = h0.zw / widen;
  const float2 across = float2(-h1.y, h1.x);
  const float2 ua = float2(dot(a, h1.xy), dot(a, across)) * scale, ub = float2(dot(b, h1.xy), dot(b, across)) * scale;
  const float A = dot(ub, ub), B = dot(ua, ub), C = dot(ua, ua) - 1.0;
  if (A < 1e-8) return float2(0.0, -1.0);
  const float disc = B * B - A * C;
  if (disc <= 0.0) return float2(0.0, -1.0);
  const float root = sqrt(disc);
  float t0 = (-B - root) / A, t1 = (-B + root) / A;
  if (abs(d.y) > 1e-5) {
    const float ta = (ceilY - o.y) / d.y, tb = (floorY - o.y) / d.y;
    t0 = max(t0, min(ta, tb));
    t1 = min(t1, max(ta, tb));
  } else if (o.y > ceilY || o.y < floorY) {
    return float2(0.0, -1.0);
  }
  nearest = sqrt(max(C + 1.0 - B * B / A, 0.0));
  return float2(max(t0, 0.0), min(t1, reach));
}

[numthreads(8, 8, 1)]
void CSAir(uint3 id : SV_DispatchThreadID) {
  const MeshFrame f = loadFrame(push.frame);
  if (any(id.xy >= uint2(f.screenSize))) return;
  const CryptFrame c = loadCrypt();
  // (look 003, p[9].y: every hole carries a third float4, its own ray: each beam runs towards its own painted window; 10 fit)
  const uint stride = c.p[9].y > 0.5 ? 3 : 2;
  const uint count = min(uint(c.p[4].w + 0.5), stride == 3 ? 10u : kCrMaxHoles);
  if (count == 0) return;
  RWTexture2D<float4> color = gStorageImagesRgba16f[NonUniformResourceIndex(c.color)];
  const float4 scene = color[id.xy];
  const float2 uv = (float2(id.xy) + 0.5) / f.screenSize;
  const float d = gTextures[NonUniformResourceIndex(c.depth)].Load(int3(id.xy, 0)).r;
  const float3 dir = crDirection(f, c, id.xy);
  const float pixelAngle = length(crDirection(f, c, id.xy + uint2(1, 0)) - dir);
  float surface = 2000.0;
  if (d > 0.0) {
    const float4 s = mul(float4(uv * 2.0 - 1.0, d, 1.0), c.inverseViewProjection);
    surface = length(s.xyz / s.w - f.cameraPosition);
  }
  const float3 o = f.cameraPosition;
  const float time = f.time;
  const float floorY = c.p[4].x, ceilY = c.p[4].y;
  const float3 keyRay = c.p[2].xyz;
  const float keyAir = c.p[2].w;
  const float3 keyColour = c.p[3].rgb;
  const float dust = c.p[3].w;
  const int dustSteps = int(c.p[8].z + 0.5);
  const float moteCell = c.p[8].x, moteDrift = c.p[8].y, streaks = c.p[8].w;
  const float3 skyAir = c.p[7].rgb;
  const float skyWide = max(c.p[7].w, 1.0);
  const float fallKind = c.p[5].x, fallAmount = c.p[5].y;
  const float3 fallWay = normalize(float3(c.p[5].z, -1.0, c.p[5].w));
  const float3 fallColour = c.p[6].rgb;
  const float fallSpeed = c.p[6].w;
  const float room = max(ceilY - floorY, 0.1);

  float3 add = 0.0;
  for (uint i = 0; i < count; ++i) {
    const float4 h0 = c.p[kCrHoles + stride * i], h1 = c.p[kCrHoles + stride * i + 1];
    float3 ray = keyRay;
    if (stride == 3) ray = c.p[kCrHoles + stride * i + 2].xyz;
    float nearest;
    // the key's beam (the sun's, the moon's) along its ray
    const float key = keyAir * h1.z;
    if (key > 1e-4) {
      const float2 t = crChord(o, dir, ray, h0, h1, 1.0, floorY, ceilY, surface, nearest);
      if (t.y > t.x) {
        const float len = t.y - t.x;
        const float soft = smoothstep(1.0, 0.45, nearest);
        const float3 mid = o + dir * (0.5 * (t.x + t.y));
        const float down = (mid.y - ceilY) / ray.y;
        // where the chord's middle lies in the opening: the same all along the beam, so the streaks run with it
        const float2 q = mid.xz - ray.xz * down - h0.xy;
        float streak = 1.0;
        if (streaks > 0.0) streak = lerp(1.0, 0.35 + 1.3 * crNoise(q * 5.0 + float2(time * 0.03, 0.0)), streaks);
        float deep = lerp(1.0, 0.6, saturate(down * -ray.y / room));  // weaker towards the floor
        // (look 002, p[9].x: the beam fades in from its far top, towards the painted window it comes out of, never a hard cut in the air)
        if (c.p[9].x > 0.0) deep = smoothstep(0.0, c.p[9].x, saturate(down * -ray.y / room));
        add += keyColour * (key * len * soft * streak * deep);
        // the dust: seen only where the light passes
        if (dust > 0.0 && dustSteps > 0) {
          const float stepLength = len / float(dustSteps);
          float3 motes = 0.0;
          for (int k = 0; k < dustSteps; ++k) {
            const float tm = t.x + (float(k) + 0.5) * stepLength;
            const float3 p = o + dir * tm;
            const float3 cell = floor(p / moteCell);
            const float3 rnd = crHash33(cell + 7.0), rnd2 = crHash33(cell + 41.0);
            if (rnd2.z >= 0.55 * dust) continue;
            float3 centre = 0.25 + 0.5 * rnd;
            centre += 0.2 * float3(sin(time * moteDrift * 6.0 + rnd.x * 6.28), sin(time * moteDrift * 4.0 + rnd.y * 6.28), cos(time * moteDrift * 5.0 + rnd.z * 6.28));
            const float3 at = (cell + centre) * moteCell;
            const float tc = dot(at - o, dir);
            if (tc <= 0.3 || tc > surface) continue;
            const float3 off = at - (o + dir * tc);
            const float r = 0.03 * (0.6 + 0.8 * rnd2.x);
            const float s = max(r, tc * pixelAngle * 0.9);
            motes += (0.4 + 0.6 * rnd2.y) * exp(-dot(off, off) / (s * s)) * (r * r) / (s * s);
          }
          add += keyColour * motes * (key * 14.0 * soft);
        }
      }
    }
    // the sky's own light straight down the hole: weak, wide, soft
    if (any(skyAir > 1e-5)) {
      const float2 t = crChord(o, dir, float3(0.0, -1.0, 0.0), h0, h1, skyWide, floorY, ceilY, surface, nearest);
      if (t.y > t.x) add += skyAir * ((t.y - t.x) * smoothstep(1.0, 0.3, nearest) * (h1.w > 0.0 ? 1.0 : 0.35));
    }
    // what falls outside falls under the hole, in a column: the rain's streaks, the snow's flakes
    if (fallKind > 0.5 && fallAmount > 0.0 && h1.w > 0.0) {
      const float2 t = crChord(o, dir, fallWay, h0, h1, 1.0, floorY, ceilY, surface, nearest);
      if (t.y > t.x) {
        const bool snow = fallKind > 1.5;
        const int samples = 6;
        const float lines = snow ? 6.0 : 9.0;  // falling lines per unit across the opening
        const float stepLength = (t.y - t.x) / float(samples);
        float fall = 0.0;
        for (int k = 0; k < samples; ++k) {
          const float3 p = o + dir * (t.x + (float(k) + 0.5) * stepLength);
          const float down = (p.y - ceilY) / fallWay.y;
          float2 q = (p.xz - fallWay.xz * down - h0.xy) * lines;
          if (snow) q += 0.35 * float2(sin(p.y * 2.1 + time * 0.8), cos(p.y * 1.7 + time * 0.6));  // the flakes sway
          const float2 lineCell = floor(q);
          const float3 rnd = crHash33(float3(lineCell, 3.0));
          if (rnd.z >= 0.25 + 0.65 * saturate(fallAmount)) continue;
          const float2 in2 = frac(q) - 0.25 - 0.5 * rnd.xy;
          const float across = exp(-dot(in2, in2) / (snow ? 0.045 : 0.012));
          const float height = room + 1.0;
          const float at = ceilY - frac(rnd.x * 7.0 + time * fallSpeed * (0.7 + 0.6 * rnd.y) / height) * height;
          const float span = snow ? 0.06 : 0.38;
          const float along = (p.y - at) / span;
          fall += across * exp(-along * along) * (snow ? 1.0 : 0.6);
        }
        add += fallColour * (fall * stepLength * h1.w * saturate(fallAmount) * 1.6);
      }
    }
  }
  if (!any(add > 0.0)) return;
  color[id.xy] = float4(scene.rgb + add, scene.a);
}
