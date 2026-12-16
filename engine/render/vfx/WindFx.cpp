#include "render/vfx/WindFx.h"

#include <algorithm>
#include <cmath>
#include <numbers>

#include <glm/gtc/matrix_transform.hpp>

#include "render/vfx/IceParts.h"

namespace ember {

using namespace icefx;  // ease, hash01

namespace {

constexpr float kPi = std::numbers::pi_v<float>, kTau = 2.0f * kPi;
constexpr glm::vec3 kUp{0.0f, 1.0f, 0.0f};
constexpr glm::vec3 kAir{0.82f, 0.90f, 0.96f};  // the air's own pale tone (it takes the scene's light, never a colour of its own)
constexpr float kRibbon = 0.0f, kFunnel = 1.0f, kBend = 2.0f, kPressure = 3.0f, kChips = 4.0f;  // the Wind material's looks (shaders/vfx.hlsl)
constexpr int kRibbonSteps = 22;
constexpr float kFadeIn = 0.35f, kFadeOut = 0.6f;

// The funnel's radius at `v` of its height (0 the ground .. 1 the top), as a part of its top's.
float funnelRadius(float v) { return 0.16f + 0.84f * std::pow(std::clamp(v, 0.0f, 1.0f), 1.35f); }

struct Painter {
  VfxFrame& frame;
  const Camera& camera;
  float time;

  void wind(float mode, uint32_t first, size_t count, glm::vec3 sight, float intensity, float opacity, float repeats, float scroll, float seed, float gone) const {
    if (opacity <= 0.003f || count == 0) return;
    VfxDraw d;
    d.gpu.model = glm::mat4(1.0f);
    d.gpu.params0 = {time, mode, intensity, opacity};
    d.gpu.params1 = {repeats, scroll, seed, gone};
    d.gpu.color = {kAir, 1.0f};
    d.gpu.firstVertex = first;
    d.gpu.vertexCount = static_cast<uint32_t>(count);
    d.gpu.firstInstance = 0xFFFFFFFFu;
    d.gpu.material = static_cast<uint32_t>(VfxMaterial::Wind);
    d.gpu.sightAt = sight;
    d.cardAt = sight;
    d.blend = VfxBlend::Alpha;
    d.depthTest = true;
    frame.draws.push_back(d);
  }
  // The air bending what is behind it: a quad facing the eye at `at`, `size` across. kind 0 = a ring (a blast's front), 1 = a shimmer.
  void bend(glm::vec3 at, float size, float pixels, float kind, float opacity, float seed) const {
    if (opacity <= 0.003f || size <= 0.01f) return;
    const glm::vec3 right = camera.right * (size * 0.5f), up = glm::cross(camera.right, camera.forward) * (size * 0.5f);
    const glm::vec3 n = -camera.forward;
    const VfxVertex a{at - right - up, 0.0f, n, 0.0f}, b{at + right - up, 1.0f, n, 0.0f}, c{at + right + up, 1.0f, n, 1.0f}, e{at - right + up, 0.0f, n, 1.0f};
    wind(kBend, frame.addVertices({a, b, c, a, c, e}), 6, at, 1.0f, opacity, pixels, kind, seed, 0.0f);
  }
  // The pressure ring over the ground: a flat band round `at` from `inner` to `outer` (u round it, v from its inside to its lip).
  void pressure(glm::vec3 at, float inner, float outer, float opacity, float seed, float spent) const {
    if (opacity <= 0.003f || outer - inner < 0.01f) return;
    constexpr int kSegments = 40;
    std::vector<VfxVertex> out;
    out.reserve(kSegments * 6);
    for (int s = 0; s < kSegments; ++s) {
      const float u0 = static_cast<float>(s) / kSegments, u1 = static_cast<float>(s + 1) / kSegments;
      const glm::vec3 d0{std::cos(kTau * u0), 0.0f, std::sin(kTau * u0)}, d1{std::cos(kTau * u1), 0.0f, std::sin(kTau * u1)};
      const VfxVertex a{at + d0 * inner, u0, kUp, 0.0f}, b{at + d0 * outer, u0, kUp, 1.0f}, c{at + d1 * outer, u1, kUp, 1.0f}, e{at + d1 * inner, u1, kUp, 0.0f};
      out.insert(out.end(), {a, b, c, a, c, e});
    }
    const size_t from = frame.draws.size();
    wind(kPressure, frame.addVertices(out), out.size(), at, 1.0f, opacity, 6.0f, 0.0f, seed, spent);
    for (size_t k = from; k < frame.draws.size(); ++k) frame.draws[k].underCards = true;  // it lies on the ground, under the characters
  }
  // Debris: flat chips (b unused; c = straw (0 soil .. 1 straw), alpha, seed).
  void chips(const std::vector<VfxInstance>& list, glm::vec3 sight) const {
    if (list.empty()) return;
    const uint32_t first = frame.addVertices(quadGeometry());
    const size_t from = frame.draws.size();
    wind(kChips, first, quadGeometry().size(), sight, 1.0f, 1.0f, 0.0f, 0.0f, 0.0f, 0.0f);
    if (frame.draws.size() == from) return;
    VfxDraw& d = frame.draws.back();
    d.gpu.firstInstance = static_cast<uint32_t>(frame.instances.size());
    frame.instances.insert(frame.instances.end(), list.begin(), list.end());
    d.instances = static_cast<uint32_t>(list.size());
  }
  // A chip at `at`, `size` long, tumbling by `tumble` (radians) round its own axis.
  static VfxInstance chip(glm::vec3 at, float size, float tumble, uint32_t id, float alpha) {
    const glm::vec3 axis = glm::normalize(glm::vec3(hash01(id, 21) - 0.5f, hash01(id, 22) - 0.5f, hash01(id, 23) - 0.5f) + glm::vec3(0.0f, 0.0f, 0.01f));
    VfxInstance inst;
    inst.matrix = glm::translate(glm::mat4(1.0f), at) * glm::rotate(glm::mat4(1.0f), tumble + kTau * hash01(id, 24), axis) *
                  glm::scale(glm::mat4(1.0f), glm::vec3(size, size * (0.35f + 0.5f * hash01(id, 25)), size));
    inst.c = {hash01(id, 26), alpha, hash01(id, 27) * 40.0f, 0.0f};
    return inst;
  }
  // A band of air through `points` (the first = its head, where it is going), facing the eye, `width` wide at its middle and thinning
  // to both ends. u = 0 at the head .. 1 at the tail, v across it.
  void ribbon(const std::vector<glm::vec3>& points, float width, float opacity, float repeats, float scroll, float seed, float gone) const {
    const size_t n = points.size();
    if (n < 3 || opacity <= 0.003f) return;
    std::vector<VfxVertex> out;
    out.reserve((n - 1) * 6);
    std::vector<glm::vec3> left(n), right(n);
    for (size_t k = 0; k < n; ++k) {
      const glm::vec3 along = points[std::min(k + 1, n - 1)] - points[k > 0 ? k - 1 : 0];
      glm::vec3 across = glm::cross(along, camera.position - points[k]);
      const float length = glm::length(across);
      across = length > 1e-5f ? across / length : glm::vec3(1.0f, 0.0f, 0.0f);
      const float u = static_cast<float>(k) / static_cast<float>(n - 1);
      const float half = 0.5f * width * std::pow(std::sin(kPi * std::clamp(u * 0.92f + 0.04f, 0.0f, 1.0f)), 0.6f);
      left[k] = points[k] - across * half, right[k] = points[k] + across * half;
    }
    const glm::vec3 normal = glm::normalize(camera.position - points[n / 2]);
    for (size_t k = 0; k + 1 < n; ++k) {
      const float u0 = static_cast<float>(k) / static_cast<float>(n - 1), u1 = static_cast<float>(k + 1) / static_cast<float>(n - 1);
      const VfxVertex a{left[k], u0, normal, 0.0f}, b{right[k], u0, normal, 1.0f}, c{right[k + 1], u1, normal, 1.0f}, e{left[k + 1], u1, normal, 0.0f};
      out.insert(out.end(), {a, b, c, a, c, e});
    }
    wind(kRibbon, frame.addVertices(out), out.size(), points[n / 2], 1.0f, opacity, repeats, scroll, seed, gone);
  }
};

}  // namespace

void WindFx::ribbons(glm::vec3 from, glm::vec3 to, float start, float seconds, int count, float spread, uint32_t seed) {
  Effect e;
  e.kind = Kind::Ribbons, e.from = from, e.to = to, e.start = start, e.end = start + std::max(seconds, 0.2f);
  e.count = std::clamp(count, 1, 24), e.spread = spread, e.seed = seed;
  effects_.push_back(e);
}

void WindFx::whirl(glm::vec3 feet, float radius, float height, float start, float seconds, float spin, uint32_t seed) {
  Effect e;
  e.kind = Kind::Whirl, e.from = feet, e.to = feet, e.start = start, e.end = start + std::max(seconds, 0.2f);
  e.radius = radius, e.height = height, e.spin = spin, e.seed = seed;
  effects_.push_back(e);
}

void WindFx::blast(glm::vec3 at, float radius, float start, uint32_t seed) {
  Effect e;
  e.kind = Kind::Blast, e.from = at, e.to = at, e.start = start, e.end = start + kBlast, e.radius = radius, e.seed = seed;
  effects_.push_back(e);
}

void WindFx::zone(glm::vec3 at, float radius, float start, float seconds, uint32_t seed) {
  Effect e;
  e.kind = Kind::Zone, e.from = at, e.to = at, e.start = start, e.end = start + std::max(seconds, 0.5f), e.radius = radius, e.seed = seed;
  effects_.push_back(e);
}

void WindFx::zoneStart(int id, glm::vec3 at, float radius, float now, uint32_t seed) {
  zone(at, radius, now, 1.0e9f, seed);
  effects_.back().id = id;
}
void WindFx::zoneEnd(int id, float now) {
  for (Effect& e : effects_)
    if (e.kind == Kind::Zone && e.id == id && e.end > now + 1.0f) e.end = now + 1.0f;
}

float WindFx::lead(Spell spell) {
  switch (spell) {
    case Spell::CycloneVortex: return 1.0f;
    case Spell::RazorSquall: return 0.8f;
    case Spell::GustBuffet: return 0.65f;
    case Spell::HowlingDowndraft: return 1.35f;
  }
  return 1.0f;
}

std::vector<WindFx::Timed> WindFx::cast(Spell spell, glm::vec3 casterFeet, float casterHeight, glm::vec3 target, float start, uint32_t seed, float zoneSeconds) {
  std::vector<Timed> forces;
  auto force = [&](uint32_t type, glm::vec3 at, glm::vec3 axis, float radius, float strength, float duration, float decay, float delay) {
    Timed t;
    t.force.type = type, t.force.position = at, t.force.axis = axis, t.force.radius = radius, t.force.strength = strength;
    t.force.duration = duration, t.force.decay = decay, t.delay = delay;
    forces.push_back(t);
  };
  const glm::vec3 hand = casterFeet + kUp * (std::max(casterHeight, 1.0f) * 0.62f);
  glm::vec3 way = target - casterFeet;
  way.y = 0.0f;
  const float reach = glm::length(way);
  way = reach > 1e-3f ? way / reach : glm::vec3(1.0f, 0.0f, 0.0f);
  const glm::vec3 chest = target + kUp * 0.9f;
  const float impact = lead(spell);
  // 1 PREPARATION, every spell: the air gathers round the caster's hand (a small tight whirl) and tugs at what is near.
  const float gather = spell == Spell::GustBuffet ? 0.35f : spell == Spell::RazorSquall ? 0.5f : 0.6f;
  whirl(hand - kUp * 0.3f, 0.36f, 0.75f, start, gather + 0.25f, 2.2f, seed);
  force(kWindRotational, hand, {0.0f, -1.0f, 0.0f}, 1.8f, 6.0f, gather + 0.25f, 0.5f, 0.0f);
  // 2 LAUNCH, every spell: the hand lets go, a small blast of air there.
  blast(casterFeet, 1.1f, start + gather, seed + 1u);
  force(kWindRadial, hand, {0.0f, 1.0f, 0.0f}, 2.2f, 9.0f, 0.5f, 2.0f, gather);

  if (spell == Spell::CycloneVortex) {
    // 3 TRAVEL: ribbons run from the hand to the aimed hex.
    ribbons(hand, chest, start + gather, impact - gather + 0.3f, 6, 0.35f, seed + 2u);
    // 4 IMPACT: the whirlwind rises there and a ring of pressure leaves it; the air turns round it and is drawn to its middle.
    const float spin = 1.1f, life = 2.6f;
    whirl(target, 2.0f, 5.0f, start + impact, life, spin, seed + 3u);
    blast(target, 3.6f, start + impact, seed + 4u);
    force(kWindRotational, target + kUp * 0.5f, {0.0f, spin > 0.0f ? -1.0f : 1.0f, 0.0f}, 4.6f, 14.0f, life, 0.6f, impact);
    force(kWindRadial, target + kUp * 0.5f, {0.0f, 1.0f, 0.0f}, 4.6f, -8.0f, life, 0.6f, impact);  // (negative: inward, the pull)
    // 5 AFTERMATH: it lets go, a last soft ring, the debris falling.
    blast(target, 2.6f, start + impact + life - 0.5f, seed + 5u);
  } else if (spell == Spell::RazorSquall) {
    // 3 TRAVEL: a narrow, fast blade of ribbons from the hand through the foe and two hexes beyond (where it is thrown).
    const glm::vec3 beyond = chest + way * 3.5f;
    ribbons(hand, beyond, start + gather, impact - gather + 0.45f, 11, 0.16f, seed + 2u);
    // 4 IMPACT: the blast on the foe; the air thrown straight back along the blade.
    blast(target, 2.2f, start + impact, seed + 3u);
    force(kWindLinear, chest, way, 3.8f, 22.0f, 0.9f, 2.0f, impact);
    // 5 AFTERMATH: the wake, slower ribbons trailing where it passed, and the ring where the body stops.
    ribbons(chest, beyond, start + impact + 0.2f, 0.9f, 5, 0.4f, seed + 4u);
    blast(target + way * 3.4f, 1.6f, start + impact + 0.35f, seed + 5u);
  } else if (spell == Spell::GustBuffet) {
    // 3 TRAVEL: a cone, three streams of ribbons fanned from the hand, three hexes long.
    const float length = 5.2f;
    for (int k = -1; k <= 1; ++k) {
      const float a = 0.42f * static_cast<float>(k);
      const glm::vec3 dir{way.x * std::cos(a) - way.z * std::sin(a), 0.0f, way.x * std::sin(a) + way.z * std::cos(a)};
      ribbons(hand, hand + dir * length - kUp * 0.3f, start + gather, impact - gather + 0.5f, 5, 0.45f, seed + 2u + static_cast<uint32_t>(k + 1));
    }
    // 4 IMPACT: the gust lands across the cone; the air pushed along it.
    blast(casterFeet + way * (length * 0.6f), 2.6f, start + impact, seed + 6u);
    force(kWindLinear, hand + way * (length * 0.55f), way, 4.2f, 16.0f, 1.0f, 1.6f, impact - 0.15f);
    // 5 AFTERMATH: thin ribbons still running out of the cone's end.
    ribbons(hand + way * (length * 0.5f), hand + way * (length * 1.3f), start + impact + 0.15f, 0.8f, 4, 0.7f, seed + 7u);
  } else {
    // Howling Downdraft. 3 TRAVEL: the air goes up from the hand to high over the aimed hex, then falls on it.
    const glm::vec3 sky = target + kUp * 6.5f;
    ribbons(hand, sky, start + gather, 0.55f, 5, 0.3f, seed + 2u);
    ribbons(sky, target + kUp * 0.2f, start + impact - 0.4f, 0.75f, 10, 1.3f, seed + 3u);
    // 4 IMPACT: it hits the ground: the pressure ring, the air thrown outward.
    blast(target, 3.8f, start + impact, seed + 4u);
    force(kWindRadial, target + kUp * 0.4f, {0.0f, 1.0f, 0.0f}, 5.2f, 18.0f, 1.0f, 2.0f, impact);
    // 5 AFTERMATH: the zone, wind still falling there and pressing outward, for the rules' two rounds.
    // (zoneSeconds 0: the rules lay the zone and its effect stands by zoneStart)
    if (zoneSeconds > 0.0f) {
      zone(target, 3.5f, start + impact + 0.3f, zoneSeconds, seed + 5u);
      force(kWindRadial, target + kUp * 0.4f, {0.0f, 1.0f, 0.0f}, 4.6f, 7.0f, zoneSeconds, 0.3f, impact + 0.3f);
    }
  }
  return forces;
}

bool WindFx::active(float now) const {
  return std::any_of(effects_.begin(), effects_.end(), [&](const Effect& e) { return e.id == 0 && now < e.end; });  // (a standing zone is not "playing")
}

float WindFx::latestEnd() const {
  float end = 0.0f;
  for (const Effect& e : effects_)
    if (e.id == 0) end = std::max(end, e.end);
  return end;
}

void WindFx::build(float now, const Camera& camera, VfxFrame& frame, std::vector<VfxLight>&) {
  std::erase_if(effects_, [&](const Effect& e) { return now >= e.end; });
  std::vector<glm::vec3> pts(kRibbonSteps);
  for (const Effect& e : effects_) {
    if (now < e.start) continue;
    const float age = now - e.start, life = e.end - e.start;
    const float shown = ease(0.0f, kFadeIn, age) * (1.0f - ease(life - kFadeOut, life, age));
    const float gone = ease(life - kFadeOut * 1.6f, life, age);  // eaten away as it ends (the flow map's dissolve)
    const float seedAt = static_cast<float>(e.seed & 1023u) * 0.37f;
    const Painter paint{frame, camera, age};

    if (e.kind == Kind::Ribbons) {
      const glm::vec3 way = e.to - e.from;
      const float reach = glm::length(way);
      if (reach < 1e-3f) continue;
      const glm::vec3 dir = way / reach;
      glm::vec3 side = glm::cross(dir, kUp);
      side = glm::length(side) > 1e-4f ? glm::normalize(side) : glm::vec3(1.0f, 0.0f, 0.0f);
      const glm::vec3 lift = glm::cross(side, dir);
      for (int i = 0; i < e.count; ++i) {
        const uint32_t id = e.seed * 131u + static_cast<uint32_t>(i);
        const float period = 0.75f + 0.5f * hash01(id, 1);  // one crossing, seconds
        const float turnAt = age / period + hash01(id, 2);
        const uint32_t lap = static_cast<uint32_t>(std::floor(turnAt));
        const float head = (turnAt - std::floor(turnAt)) * 1.35f;  // 0 .. 1.35: it leaves past the far end
        const float length = 0.30f + 0.18f * hash01(id + lap * 7u, 3);  // its part of the way
        const float offSide = (hash01(id + lap * 7u, 4) - 0.5f) * 2.0f * e.spread, offLift = (hash01(id + lap * 7u, 5) - 0.3f) * e.spread;
        const float wave = 0.25f + 0.35f * hash01(id, 6), turns = 0.8f + 1.2f * hash01(id, 7), phase = kTau * hash01(id + lap * 7u, 8);
        for (int k = 0; k < kRibbonSteps; ++k) {
          const float s = std::clamp(head - length * static_cast<float>(k) / (kRibbonSteps - 1), 0.0f, 1.0f);
          const float open = std::sin(kPi * s);  // gathered at both ends, spread between
          pts[static_cast<size_t>(k)] = e.from + dir * (s * reach) + side * ((offSide + wave * std::sin(kTau * turns * s + phase)) * open) +
                                        lift * ((offLift + wave * 0.6f * std::cos(kTau * turns * s * 0.8f + phase)) * open);
        }
        if (glm::length(pts.front() - pts.back()) < 0.05f) continue;  // all of it past an end
        paint.ribbon(pts, 0.13f + 0.09f * hash01(id, 9), shown * (0.55f + 0.45f * hash01(id, 10)), 2.5f, 2.2f, seedAt + static_cast<float>(i) * 1.7f, gone);
      }
      continue;
    }

    if (e.kind == Kind::Zone) {
      // The standing zone: air coming down all over it (ribbons, each falling again and again), a ring pressed out over the ground
      // every beat, the air over it shimmering.
      const float there = ease(0.0f, 0.5f, age) * (1.0f - ease(life - 1.0f, life, age));
      for (int i = 0; i < 10; ++i) {
        const uint32_t id = e.seed * 173u + static_cast<uint32_t>(i);
        const float turnAt = age / (0.7f + 0.5f * hash01(id, 1)) + hash01(id, 2);
        const uint32_t lap = static_cast<uint32_t>(std::floor(turnAt));
        const float head = (turnAt - std::floor(turnAt)) * 1.3f;
        const float angle = kTau * hash01(id + lap * 5u, 3), far = e.radius * std::sqrt(hash01(id + lap * 5u, 4));
        const glm::vec3 foot = e.from + glm::vec3(std::cos(angle), 0.0f, std::sin(angle)) * far;
        for (int k = 0; k < kRibbonSteps; ++k) {
          const float s = std::clamp(head - 0.4f * static_cast<float>(k) / (kRibbonSteps - 1), 0.0f, 1.0f);
          // (it falls, and near the ground it bends outward)
          pts[static_cast<size_t>(k)] = foot + kUp * (4.5f * (1.0f - s) + 0.1f) + glm::vec3(std::cos(angle), 0.0f, std::sin(angle)) * (0.9f * s * s * s);
        }
        if (glm::length(pts.front() - pts.back()) < 0.05f) continue;
        paint.ribbon(pts, 0.10f + 0.07f * hash01(id, 5), there * 0.8f, 2.5f, 2.4f, seedAt + static_cast<float>(i) * 1.9f, 0.0f);
      }
      const float beat = age / 1.2f, part = beat - std::floor(beat), front = 1.0f - (1.0f - part) * (1.0f - part);
      paint.pressure(e.from + kUp * 0.04f, e.radius * std::max(front - 0.25f, 0.0f), e.radius * front, there * (1.0f - part) * 0.7f, seedAt + std::floor(beat), part);
      paint.bend(e.from + kUp * 1.2f, e.radius * 2.2f, 4.0f, 1.0f, there * 0.7f, seedAt);
      continue;
    }
    if (e.kind == Kind::Blast) {
      // The blast: its front races out fast and slows (most of the way in the first third of its life).
      const float part = age / life, front = 1.0f - std::pow(1.0f - std::min(part * 1.6f, 1.0f), 3.0f);
      const float fade = 1.0f - ease(0.45f, 1.0f, part);
      const float outer = e.radius * front;
      paint.pressure(e.from + kUp * 0.04f, std::max(outer - e.radius * 0.30f, 0.0f), outer, fade, seedAt, part);
      paint.bend(e.from + kUp * 0.7f, 2.3f * outer, 16.0f * fade, 0.0f, fade, seedAt);
      std::vector<VfxInstance> list;
      for (uint32_t i = 0; i < 34; ++i) {
        const uint32_t id = e.seed * 193u + i;
        const float way = kTau * hash01(id, 1), far = e.radius * (0.45f + 0.75f * hash01(id, 2)), peak = 0.25f + 0.9f * hash01(id, 3);
        const float span = 0.6f + 0.4f * hash01(id, 4);  // its flight, of the blast's life
        const float flown = std::min(part / span, 1.0f), reach = 1.0f - (1.0f - flown) * (1.0f - flown);
        const glm::vec3 at = e.from + glm::vec3(std::cos(way), 0.0f, std::sin(way)) * (far * reach) + kUp * (0.05f + peak * std::sin(kPi * flown));
        list.push_back(Painter::chip(at, 0.05f + 0.06f * hash01(id, 5), age * (6.0f + 9.0f * hash01(id, 6)) * (1.0f - 0.7f * flown), id, 1.0f - ease(0.75f, 1.0f, part)));
      }
      paint.chips(list, e.from);
      continue;
    }

    // The whirlwind. ONE signed number turns everything: the mesh (turned), the texture (its scroll, in the shader: scroll = spin) and
    // the ribbons (led round by it). way = +1 / -1.
    const float turned = kTau * e.spin * age;
    const float grown = ease(0.0f, 0.7f, age);  // it rises out of the ground
    const float height = e.height * (0.35f + 0.65f * grown);
    auto centreAt = [&](float v) {  // the funnel's axis sways a little, more the higher
      return e.from + glm::vec3(std::sin(age * 1.3f + v * 2.4f + seedAt), 0.0f, std::cos(age * 1.1f + v * 2.0f + seedAt)) * (0.10f * e.radius * v) + kUp * (v * height);
    };
    constexpr int kRings = 14, kSides = 28;
    for (int shell = 0; shell < 2; ++shell) {
      const float wide = e.radius * (shell == 0 ? 1.0f : 0.58f), rate = shell == 0 ? 1.0f : 1.6f;  // the inner shell: tighter, faster, the same way
      std::vector<VfxVertex> out;
      out.reserve(kRings * kSides * 6);
      auto at = [&](int ring, int sideIndex) {
        const float v = static_cast<float>(ring) / kRings, u = static_cast<float>(sideIndex) / kSides;
        const float angle = kTau * u + turned * rate;
        const float r = wide * funnelRadius(v) * (1.0f + 0.06f * std::sin(kTau * 3.0f * u + age * 2.0f + v * 5.0f));
        const float slope = wide * (funnelRadius(v + 0.02f) - funnelRadius(v - 0.02f)) / (0.04f * std::max(height, 0.1f));
        const glm::vec3 radial{std::cos(angle), 0.0f, std::sin(angle)};
        return VfxVertex{centreAt(v) + radial * r, u, glm::normalize(radial - kUp * slope), v};
      };
      for (int ring = 0; ring < kRings; ++ring)
        for (int s = 0; s < kSides; ++s) {
          const VfxVertex a = at(ring, s), b = at(ring, s + 1), c = at(ring + 1, s + 1), d = at(ring + 1, s);
          out.insert(out.end(), {a, b, c, a, c, d});
        }
      paint.wind(kFunnel, frame.addVertices(out), out.size(), e.from + kUp * (height * 0.5f), 1.0f, shown * (shell == 0 ? 0.8f : 0.6f), shell == 0 ? 3.0f : 2.0f,
                 e.spin * rate, seedAt + static_cast<float>(shell) * 5.3f, gone);
    }
    // Ribbons climbing round it, led the way it turns: the head ahead of the tail in the turning's own direction.
    const float way = e.spin < 0.0f ? -1.0f : 1.0f;
    for (int i = 0; i < 7; ++i) {
      const uint32_t id = e.seed * 157u + static_cast<uint32_t>(i);
      const float climb = 0.22f + 0.2f * hash01(id, 1);  // of the height a second
      const float lap = age * climb + hash01(id, 2);
      const float base = lap - std::floor(lap);
      const float round = turned * 1.25f + kTau * hash01(id, 3);  // a little ahead of the mesh, the same way
      const float arc = (0.9f + 0.9f * hash01(id, 4)) * way, out = 1.08f + 0.22f * hash01(id, 5);
      for (int k = 0; k < kRibbonSteps; ++k) {
        const float a = static_cast<float>(k) / (kRibbonSteps - 1);  // 0 its head .. 1 its tail
        const float v = std::clamp(base - a * 0.16f, 0.0f, 1.0f);
        const float angle = round - a * arc;
        pts[static_cast<size_t>(k)] = centreAt(v) + glm::vec3(std::cos(angle), 0.0f, std::sin(angle)) * (e.radius * funnelRadius(v) * out);
      }
      const float ends = std::sin(kPi * base);  // it leaves the ground and the top softly
      paint.ribbon(pts, 0.10f + 0.08f * hash01(id, 6), shown * ends, 2.5f, 2.6f, seedAt + static_cast<float>(i) * 2.9f, gone);
    }
    // The air over it shimmers, and it carries debris round it the way it turns (`turned` is signed), climbing.
    paint.bend(e.from + kUp * (height * 0.5f), std::max(height, 2.0f * e.radius) * 1.25f, 5.0f, 1.0f, shown * 0.8f, seedAt);
    std::vector<VfxInstance> list;
    for (uint32_t i = 0; i < 30; ++i) {
      const uint32_t id = e.seed * 211u + i;
      const float lap = age * (0.16f + 0.2f * hash01(id, 1)) + hash01(id, 2), v = lap - std::floor(lap);
      const float angle = turned * (0.7f + 0.5f * hash01(id, 3)) + kTau * hash01(id, 4);
      const glm::vec3 at = centreAt(v) + glm::vec3(std::cos(angle), 0.0f, std::sin(angle)) * (e.radius * funnelRadius(v) * (1.05f + 0.5f * hash01(id, 5)));
      list.push_back(Painter::chip(at, 0.05f + 0.06f * hash01(id, 6), age * (5.0f + 8.0f * hash01(id, 7)), id, shown * std::sin(kPi * v)));
    }
    paint.chips(list, e.from + kUp * (height * 0.5f));
  }
}

}  // namespace ember
