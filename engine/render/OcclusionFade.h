#pragma once

// Oclusão da câmera, look 002 (the user's spec of 2026-12-10, "oclusão por objeto inteiro, no padrão da indústria"): the round
// screen holes of look 001 are gone. Only pieces flagged kInstanceOccluder (walls, columns, tall rocks, trees, structures; never
// the ground, water, units or effects) take part. Each frame, rays from the CAMERA to each of the player's units (head, chest,
// feet) mark the occluders they cross BEFORE reaching the unit; nothing else is ever marked. A marked piece fades WHOLE (its
// InstanceGpu flags bits kInstanceFadeShift.., shaders/scene.hlsli occluderFaded: a fine temporal dither, no alpha blending, no
// region), after being marked for startDelay seconds in a row, down to minOpacity in fadeOutSeconds; it comes back only after
// returnDelay seconds unmarked, in fadeInSeconds. The sun's shadow pass never reads the fade: the piece's shadow never changes.
// Values: content/occlusion/occlusion-002.json.

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <string>

#include <glm/glm.hpp>
#include <nlohmann/json.hpp>

#include "core/Log.h"

namespace ember {

struct OcclusionLook {
  bool enabled = false;       // false: the file is missing or says so; the game keeps the behaviour before the look
  float minHeight = 1.2f;     // a map object shorter than this never takes part
  float startDelay = 0.15f;   // marked this long in a row before it starts to fade
  float fadeOutSeconds = 0.25f;
  float minOpacity = 0.2f;
  float returnDelay = 0.5f;   // unmarked this long before it comes back
  float fadeInSeconds = 0.4f;
  float unitMargin = 0.3f;    // a ray stops this far before the unit's point (what stands at the unit is not in front of it)

  bool load(const std::string& file) {
    std::ifstream in(std::filesystem::path{file});
    if (!in) {
      logInfo("occlusion look: {} not found, the look stays off", file);
      return false;
    }
    const nlohmann::json j = nlohmann::json::parse(in, nullptr, false, true);
    if (j.is_discarded() || !j.is_object()) {
      logInfo("occlusion look: {} is not valid JSON, the look stays off", file);
      return false;
    }
    const auto block = [&](const char* name) { return j.contains(name) && j[name].is_object() ? j[name] : nlohmann::json::object(); };
    const nlohmann::json occluder = block("occluder"), time = block("time"), fade = block("fade");
    enabled = j.value("enabled", true);
    minHeight = std::max(occluder.value("minHeight", minHeight), 0.0f);
    unitMargin = std::clamp(occluder.value("unitMargin", unitMargin), 0.0f, 2.0f);
    startDelay = std::max(time.value("startDelay", startDelay), 0.0f);
    fadeOutSeconds = std::max(time.value("fadeOutSeconds", fadeOutSeconds), 0.01f);
    returnDelay = std::max(time.value("returnDelay", returnDelay), 0.0f);
    fadeInSeconds = std::max(time.value("fadeInSeconds", fadeInSeconds), 0.01f);
    minOpacity = std::clamp(fade.value("minOpacity", minOpacity), 0.0f, 1.0f);
    return true;
  }
};

// One occluder's timing (the spec's item 3), advanced once a frame.
struct OccluderFade {
  float blockedFor = 0.0f, clearFor = 1.0e9f;
  float opacity = 1.0f;
  // Returns true when the opacity changed.
  bool step(bool blocked, float dt, const OcclusionLook& look) {
    if (blocked) blockedFor += dt, clearFor = 0.0f;
    else clearFor += dt, blockedFor = 0.0f;
    const float before = opacity;
    if (blocked && blockedFor >= look.startDelay)
      opacity = std::max(look.minOpacity, opacity - dt * (1.0f - look.minOpacity) / look.fadeOutSeconds);
    else if (!blocked && clearFor >= look.returnDelay)
      opacity = std::min(1.0f, opacity + dt * (1.0f - look.minOpacity) / look.fadeInSeconds);
    return opacity != before;
  }
};

// Does the segment a -> b (in the occluder's own normalised space: its bounds = -1..1 on every axis) cross it? `round`: a vertical
// elliptic cylinder inscribed in the bounds (a tree's crown, a rock), else the box itself (a wall piece).
inline bool segmentCrossesBounds(glm::vec3 a, glm::vec3 b, bool round) {
  const glm::vec3 d = b - a;
  float t0 = 0.0f, t1 = 1.0f;
  for (int axis = 0; axis < 3; ++axis) {
    if (round && axis != 1) continue;
    if (std::abs(d[axis]) < 1e-6f) {
      if (a[axis] < -1.0f || a[axis] > 1.0f) return false;
      continue;
    }
    float u = (-1.0f - a[axis]) / d[axis], v = (1.0f - a[axis]) / d[axis];
    if (u > v) std::swap(u, v);
    t0 = std::max(t0, u), t1 = std::min(t1, v);
    if (t0 > t1) return false;
  }
  if (!round) return true;
  // x^2 + z^2 <= 1 along the segment
  const float qa = d.x * d.x + d.z * d.z, qb = 2.0f * (a.x * d.x + a.z * d.z), qc = a.x * a.x + a.z * a.z - 1.0f;
  if (qa < 1e-9f) return qc <= 0.0f;
  const float disc = qb * qb - 4.0f * qa * qc;
  if (disc < 0.0f) return false;
  const float s = std::sqrt(disc);
  const float u = (-qb - s) / (2.0f * qa), v = (-qb + s) / (2.0f * qa);
  return std::max(t0, u) <= std::min(t1, v);
}

}  // namespace ember
