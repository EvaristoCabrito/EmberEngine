#pragma once

// The wind field (the user's spec of 2026-12-12, "sistema de vento + feitiços de vento": "Um único sistema, sem caminho
// alternativo por modo"). One set of global values (direction, strength, the gusts' speed and scale) and one function,
// wind(point) = global * gust(point) + the local forces, read by everything that answers the wind: the shaders through the one
// GPU buffer WindGpu (shaders/wind.hlsli holds the same function, value for value) and the CPU's systems through windAt below.
//
// Stage (a): the global field, the gusts and the plants' main bend (shaders/wind.hlsli windLean). Stage (b): the detail
// movement, a leaf edge's tremble and a branch's swing each at its own phase (wind.hlsli windDetailMove), and the trees. The
// local forces' list is in the buffer with its fixed limit and stays empty until stage (c).
//
// The gusts (the spec's item 2): a tiling noise picture laid over the world in the wind's own frame, sliding down the wind; what
// it holds at a point raises or lowers the strength there, so waves cross the map. The picture is a table of 64 x 64 values
// carried in the buffer itself, read with the same four-texel blend on both sides, so the CPU and the card agree exactly.
//
// A change of direction (item 3): the direction never turns while the wind is strong. The strength falls first, the direction
// turns at a steady rate, and only then the strength rises again (WindField::step).

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <map>
#include <span>
#include <string>
#include <string_view>
#include <vector>

#include <glm/glm.hpp>
#include <nlohmann/json.hpp>

#include "core/Log.h"

namespace ember {

inline constexpr int kWindGustSize = 64;   // the gust picture's side, in values
inline constexpr int kWindMaxForces = 16;  // the local forces' fixed limit (stage c)

// A local force's kind (the spec's item 4): Radial pushes away from its position; Linear pushes along its axis; Rotational turns
// the air round its axis; Capsule pushes away from the segment position .. position + axis (a unit walking through grass).
inline constexpr uint32_t kWindRadial = 0, kWindLinear = 1, kWindRotational = 2, kWindCapsule = 3;
// One local force. 48 bytes. radius: where it ends (it fades to there as the square of the way in). duration: its life in
// seconds (0 = held by whoever sets it each frame), age: how long it has lived, decay: the curve it dies by,
// (1 - age / duration) ^ decay.
struct WindForceGpu {
  glm::vec3 position{0.0f};
  float radius = 0.0f;
  glm::vec3 axis{0.0f};
  float strength = 0.0f;
  uint32_t type = 0;
  float age = 0.0f, duration = 0.0f, decay = 0.0f;
};

// The one buffer (shaders/wind.hlsli: WindHeader is its first 64 bytes, the forces follow, the gust picture after them).
struct WindGpu {
  glm::vec2 direction{1.0f, 0.0f};  // where the wind blows to, world x and z, length 1
  float strength = 0.0f;            // world units a second (the weather's metres a second)
  float gustDepth = 0.0f;           // a gust moves the strength by this part of it, up and down
  float gustTravel = 0.0f;          // how far the gust picture has slid down the wind, world units (kept inside one picture)
  float gustScale = 18.0f;          // world units the picture covers along the wind
  float gustStretch = 2.0f;         // ... and this many times that across it (a gust's front is wider than deep)
  uint32_t forceCount = 0;
  float lean = 0.7f;                // a plant's top never leans further than this part of its height
  float leanRate = 0.09f;           // how fast the lean nears that with the wind's speed: 1 - exp(-speed * leanRate)
  float time = 0.0f;                // the field's own seconds
  float treeLean = 0.08f;           // a tree's whole lean, as a part of a soft plant's
  float branchSway = 0.04f;         // a branch swings by this part of the plant's height ...
  float branchRate = 0.45f;         // ... this many times a second
  float flutter = 0.03f;            // a leaf's edge trembles by this many world units ...
  float flutterRate = 3.5f;         // ... this many times a second
  WindForceGpu forces[kWindMaxForces]{};
  float gust[kWindGustSize * kWindGustSize]{};
};
static_assert(sizeof(WindForceGpu) == 48 && offsetof(WindGpu, forces) == 64 && offsetof(WindGpu, gust) == 832 && sizeof(WindGpu) == 17216);

// The gust picture: two layers of smooth noise that tile (4 and 9 cells a side), stretched to the whole 0..1.
inline const std::array<float, kWindGustSize * kWindGustSize>& windGustTable() {
  static const std::array<float, kWindGustSize * kWindGustSize> table = [] {
    std::array<float, kWindGustSize * kWindGustSize> t{};
    const auto cell = [](int x, int y, int period, uint32_t seed) {
      x = ((x % period) + period) % period, y = ((y % period) + period) % period;
      uint32_t h = static_cast<uint32_t>(x) * 374761393u + static_cast<uint32_t>(y) * 668265263u + seed * 2246822519u;
      h = (h ^ (h >> 13)) * 1274126177u;
      h ^= h >> 16;
      return static_cast<float>(h & 0xffffffu) / 16777215.0f;
    };
    const auto layer = [&](float u, float v, int period, uint32_t seed) {
      const float x = u * static_cast<float>(period), y = v * static_cast<float>(period);
      const int ix = static_cast<int>(std::floor(x)), iy = static_cast<int>(std::floor(y));
      float fx = x - static_cast<float>(ix), fy = y - static_cast<float>(iy);
      fx = fx * fx * (3.0f - 2.0f * fx), fy = fy * fy * (3.0f - 2.0f * fy);
      const float a = glm::mix(cell(ix, iy, period, seed), cell(ix + 1, iy, period, seed), fx);
      const float b = glm::mix(cell(ix, iy + 1, period, seed), cell(ix + 1, iy + 1, period, seed), fx);
      return glm::mix(a, b, fy);
    };
    float low = 1.0f, high = 0.0f;
    for (int y = 0; y < kWindGustSize; ++y)
      for (int x = 0; x < kWindGustSize; ++x) {
        const float u = (static_cast<float>(x) + 0.5f) / kWindGustSize, v = (static_cast<float>(y) + 0.5f) / kWindGustSize;
        const float value = 0.65f * layer(u, v, 4, 1u) + 0.35f * layer(u, v, 9, 2u);
        t[static_cast<size_t>(y) * kWindGustSize + x] = value;
        low = std::min(low, value), high = std::max(high, value);
      }
    for (float& value : t) value = (value - low) / std::max(high - low, 1.0e-6f);
    return t;
  }();
  return table;
}

// The picture at (u, v), in pictures (it tiles): the four values round the point, blended (wind.hlsli windGust, the same).
inline float windGust(const float* table, float u, float v) {
  const float x = (u - std::floor(u)) * kWindGustSize - 0.5f, y = (v - std::floor(v)) * kWindGustSize - 0.5f;
  const float fx0 = std::floor(x), fy0 = std::floor(y);
  const int ix = static_cast<int>(fx0), iy = static_cast<int>(fy0);
  const float fx = x - fx0, fy = y - fy0;
  const auto at = [&](int cx, int cy) { return table[static_cast<size_t>(cy & (kWindGustSize - 1)) * kWindGustSize + (cx & (kWindGustSize - 1))]; };
  return glm::mix(glm::mix(at(ix, iy), at(ix + 1, iy), fx), glm::mix(at(ix, iy + 1), at(ix + 1, iy + 1), fx), fy);
}

// What one local force adds at a point (wind.hlsli windForce, the same).
inline glm::vec3 windForce(const WindForceGpu& f, glm::vec3 point) {
  glm::vec3 from = f.position;
  if (f.type == kWindCapsule) from += f.axis * std::clamp(glm::dot(point - f.position, f.axis) / std::max(glm::dot(f.axis, f.axis), 1.0e-6f), 0.0f, 1.0f);
  const glm::vec3 d = point - from;
  const float distance = glm::length(d);
  if (distance >= f.radius) return glm::vec3(0.0f);
  const float in = 1.0f - distance / f.radius;
  const float life = f.duration > 0.0f ? std::pow(std::clamp(1.0f - f.age / f.duration, 0.0f, 1.0f), f.decay) : 1.0f;
  const float s = f.strength * in * in * life;
  if (f.type == kWindLinear) return f.axis * s;
  if (f.type == kWindRotational) {
    const glm::vec3 round = glm::cross(f.axis, d);
    const float length = glm::length(round);
    return length > 1.0e-4f ? round / length * s : glm::vec3(0.0f);
  }
  return (distance > 1.0e-4f ? d / distance : glm::vec3(0.0f, 1.0f, 0.0f)) * s;
}

// THE function (the spec's item 5): the air's velocity at a point, world units a second. wind.hlsli windAt is the same.
inline glm::vec3 windAt(const WindGpu& w, glm::vec3 point) {
  const glm::vec2 xz{point.x, point.z}, side{-w.direction.y, w.direction.x};
  const float u = (glm::dot(xz, w.direction) - w.gustTravel) / w.gustScale, v = glm::dot(xz, side) / (w.gustScale * w.gustStretch);
  const float gust = 1.0f + w.gustDepth * (2.0f * windGust(w.gust, u, v) - 1.0f);
  glm::vec3 air = glm::vec3(w.direction.x, 0.0f, w.direction.y) * (w.strength * gust);
  for (uint32_t i = 0; i < w.forceCount; ++i) air += windForce(w.forces[i], point);
  return air;
}

// A world's or a biome's wind (content/wind.json): how the weather's wind becomes this map's.
struct WindProfile {
  float strength = 1.0f;       // the weather's wind speed times this (0 = still air: a closed room, a dungeon)
  float gustDepth = 0.55f;     // at the gustiest weather; calm weather keeps under half of it
  float gustScale = 18.0f;     // world units from one gust to the next, along the wind
  float gustStretch = 2.0f;    // a gust's front is this many times wider than deep
  float gustSpeed = 1.5f;      // the gusts cross the map at the wind's speed times this ...
  float gustSpeedMin = 1.0f;   // ... and never slower than this, world units a second
  float lean = 0.7f;           // a plant's top never leans further than this part of its height
  float leanRate = 0.09f;      // the lean nears that as 1 - exp(-speed * leanRate): 4 m/s = 30 % of it, 12 m/s = 66 %
  float treeLean = 0.08f;      // a tree's whole lean, as a part of a soft plant's (the trunk hardly bends)
  float branchSway = 0.04f;    // a branch swings by this part of the plant's height ...
  float branchRate = 0.45f;    // ... this many times a second
  float flutter = 0.03f;       // a leaf's edge trembles by this many world units ...
  float flutterRate = 3.5f;    // ... this many times a second
  float turnAbove = 12.0f;     // degrees the weather's direction may drift before the wind turns to it
  float turnStrength = 1.0f;   // the direction only turns with the wind at or under this
  float turnRate = 30.0f;      // degrees a second, while it turns
  float riseRate = 1.5f;       // how fast the strength rises, world units a second each second ...
  float fallRate = 3.0f;       // ... and falls
};

// content/wind.json: the default profile, the profiles by kind of map ("indoor", "underground") or by a map's own id, and the
// 3D models that sway (a part of the model's id; "notPlants" wins over "plants", "notTrees" over "trees"). "trees" stand on a
// trunk: they hardly lean, their branches swing and their leaves tremble. "painted" are models whose vertex colours hold the
// wind's three values (R edge, G phase, B branch) instead of a tint.
struct WindConfig {
  WindProfile base;
  std::map<std::string, WindProfile> profiles;
  std::vector<std::string> plants, notPlants, trees, notTrees, painted;

  static void read(const nlohmann::json& j, WindProfile& p) {
    if (!j.is_object()) return;
    const auto number = [&](const char* key, float& value, float low, float high) {
      if (const auto it = j.find(key); it != j.end() && it->is_number()) value = std::clamp(it->get<float>(), low, high);
    };
    number("strength", p.strength, 0.0f, 10.0f), number("gustDepth", p.gustDepth, 0.0f, 1.0f);
    number("gustScale", p.gustScale, 1.0f, 500.0f), number("gustStretch", p.gustStretch, 0.25f, 16.0f);
    number("gustSpeed", p.gustSpeed, 0.0f, 20.0f), number("gustSpeedMin", p.gustSpeedMin, 0.0f, 50.0f);
    number("lean", p.lean, 0.0f, 0.95f), number("leanRate", p.leanRate, 0.0f, 2.0f);
    number("treeLean", p.treeLean, 0.0f, 1.0f), number("branchSway", p.branchSway, 0.0f, 0.5f), number("branchRate", p.branchRate, 0.0f, 10.0f);
    number("flutter", p.flutter, 0.0f, 1.0f), number("flutterRate", p.flutterRate, 0.0f, 30.0f);
    number("turnAbove", p.turnAbove, 0.0f, 180.0f), number("turnStrength", p.turnStrength, 0.0f, 50.0f);
    number("turnRate", p.turnRate, 1.0f, 720.0f), number("riseRate", p.riseRate, 0.01f, 100.0f), number("fallRate", p.fallRate, 0.01f, 100.0f);
  }

  bool load(const std::string& file) {
    std::ifstream in(std::filesystem::path{file});
    if (!in) {
      logWarn("wind: {} not found: the built-in profile, no plant sways", file);
      return false;
    }
    const nlohmann::json j = nlohmann::json::parse(in, nullptr, false, true);
    if (j.is_discarded() || !j.is_object()) {
      logWarn("wind: {} is not valid JSON: the built-in profile, no plant sways", file);
      return false;
    }
    if (const auto it = j.find("default"); it != j.end()) read(*it, base);
    if (const auto it = j.find("profiles"); it != j.end() && it->is_object())
      for (const auto& [key, value] : it->items()) {
        WindProfile p = base;
        read(value, p);
        profiles[key] = p;
      }
    const auto words = [&](const char* key, std::vector<std::string>& out) {
      out.clear();
      if (const auto it = j.find(key); it != j.end() && it->is_array())
        for (const auto& word : *it)
          if (word.is_string() && !word.get_ref<const std::string&>().empty()) out.push_back(word.get<std::string>());
    };
    words("plants", plants), words("notPlants", notPlants), words("trees", trees), words("notTrees", notTrees), words("painted", painted);
    logInfo("wind: {} loaded, {} profiles, {} plant names, {} tree names", file, profiles.size(), plants.size(), trees.size());
    return true;
  }

  // The map's profile: its own id's first, then its kind's, then the default.
  const WindProfile& profile(std::string_view mapId, std::string_view kind) const {
    if (const auto it = profiles.find(std::string(mapId)); it != profiles.end()) return it->second;
    if (const auto it = profiles.find(std::string(kind)); it != profiles.end()) return it->second;
    return base;
  }

  static bool has(const std::vector<std::string>& words, std::string_view modelId) {
    for (const std::string& word : words)
      if (modelId.find(word) != std::string_view::npos) return true;
    return false;
  }
  bool tree(std::string_view modelId) const { return !has(notTrees, modelId) && has(trees, modelId); }
  // A soft plant or a tree: what the wind moves at all.
  bool sways(std::string_view modelId) const { return tree(modelId) || (!has(notPlants, modelId) && has(plants, modelId)); }
  bool paintedModel(std::string_view modelId) const { return has(painted, modelId); }
};

class WindField {
 public:
  WindField() {
    const auto& table = windGustTable();
    std::copy(table.begin(), table.end(), gpu_.gust);
  }

  void setProfile(const WindProfile& profile) { profile_ = profile; }

  // A local force with a life of its own (a spell, a blast): it ages here and leaves when its duration is over.
  // `delay`: it begins that many seconds from now (a spell names its impact's force when it is cast).
  void addForce(WindForceGpu force, float delay = 0.0f) {
    force.age = -std::max(delay, 0.0f);
    if (force.duration > 0.0f) timed_.push_back(force);
  }
  // The forces held frame by frame (the units' push capsules), the most important first: set again every frame.
  void setHeld(std::span<const WindForceGpu> forces) { held_.assign(forces.begin(), forces.end()); }
  void clearForces() { timed_.clear(), held_.clear(); }

  // One frame: the weather's wind over the ground (world x and z, units a second) and how gusty it is (0..1).
  void step(float dt, glm::vec2 weatherWind, float gustiness) {
    constexpr float kPi = 3.14159265358979f;
    const auto wrap = [&](float a) {
      while (a > kPi) a -= 2.0f * kPi;
      while (a < -kPi) a += 2.0f * kPi;
      return a;
    };
    const float targetStrength = glm::length(weatherWind) * profile_.strength;
    // (still air has no direction of its own: the wind keeps the one it had)
    const float targetAngle = glm::length(weatherWind) > 0.05f ? std::atan2(weatherWind.y, weatherWind.x) : angle_;
    if (!started_) started_ = true, angle_ = targetAngle, strength_ = targetStrength;
    const float off = wrap(targetAngle - angle_);
    if (!turning_ && std::abs(off) > glm::radians(profile_.turnAbove)) turning_ = true;
    float want = targetStrength;
    if (turning_) {
      // Never turned while strong: the strength falls to turnStrength first, the direction turns there, then the strength rises.
      want = std::min(targetStrength, profile_.turnStrength);
      if (strength_ <= profile_.turnStrength + 0.01f) {
        const float turn = glm::radians(profile_.turnRate) * dt;
        if (std::abs(off) <= turn) angle_ = targetAngle, turning_ = false;
        else angle_ = wrap(angle_ + (off > 0.0f ? turn : -turn));
      }
    }
    strength_ = strength_ < want ? std::min(want, strength_ + profile_.riseRate * dt) : std::max(want, strength_ - profile_.fallRate * dt);
    travel_ = std::fmod(travel_ + std::max(profile_.gustSpeedMin, strength_ * profile_.gustSpeed) * dt, profile_.gustScale);
    time_ = std::fmod(time_ + dt, 3600.0f);
    // The local forces' list, at its fixed limit: the timed ones first (the newest win), then the held ones in their order.
    for (WindForceGpu& force : timed_) force.age += dt;
    std::erase_if(timed_, [](const WindForceGpu& force) { return force.age >= force.duration; });
    gpu_.forceCount = 0;
    for (size_t i = timed_.size(); i-- > 0 && gpu_.forceCount < kWindMaxForces;)
      if (timed_[i].age >= 0.0f) gpu_.forces[gpu_.forceCount++] = timed_[i];  // (one still waiting for its moment: not yet)
    for (size_t i = 0; i < held_.size() && gpu_.forceCount < kWindMaxForces; ++i) gpu_.forces[gpu_.forceCount++] = held_[i];
    gpu_.direction = {std::cos(angle_), std::sin(angle_)};
    gpu_.strength = strength_;
    gpu_.gustDepth = profile_.gustDepth * glm::mix(0.45f, 1.0f, std::clamp(gustiness, 0.0f, 1.0f));
    gpu_.gustTravel = travel_, gpu_.gustScale = profile_.gustScale, gpu_.gustStretch = profile_.gustStretch;
    gpu_.lean = profile_.lean, gpu_.leanRate = profile_.leanRate, gpu_.time = time_, gpu_.treeLean = profile_.treeLean;
    gpu_.branchSway = profile_.branchSway, gpu_.branchRate = profile_.branchRate;
    gpu_.flutter = profile_.flutter, gpu_.flutterRate = profile_.flutterRate;
  }

  // wind(point): the air's velocity there, world units a second.
  glm::vec3 at(glm::vec3 point) const { return windAt(gpu_, point); }

  const WindGpu& gpu() const { return gpu_; }
  float strength() const { return strength_; }
  // Where it blows to, degrees from +x towards +z.
  float degrees() const { return glm::degrees(angle_); }
  bool turning() const { return turning_; }

 private:
  WindProfile profile_;
  WindGpu gpu_;
  float angle_ = 0.0f, strength_ = 0.0f, travel_ = 0.0f, time_ = 0.0f;
  bool started_ = false, turning_ = false;
  std::vector<WindForceGpu> timed_, held_;
};

}  // namespace ember
