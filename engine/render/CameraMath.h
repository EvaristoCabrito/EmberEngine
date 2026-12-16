#pragma once

// CameraMath: the mathematical contracts of the camera spec (the user's "Especificação técnica: sistema de câmara cinemática e
// oclusão híbrida", 2026-12-14, section 3). Nothing here depends on the frame rate: every glide is an exponential decay by
// half-life or the closed-form critically damped spring. No lerp(a, b, constant), no lerp(a, b, speed * dt), anywhere.

#include <algorithm>
#include <cmath>

#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>

namespace ember::cameramath {

inline constexpr float kLn2 = 0.69314718056f;
inline constexpr float kEps = 1e-5f;

// 3.1 damper_exact: the distance to the goal halves every `halflife` seconds, whatever the step.
template <typename T>
inline T damperExact(const T& current, const T& goal, float halflife, float dt) {
  const float alpha = 1.0f - std::exp((-kLn2 * dt) / (halflife + kEps));
  return current + (goal - current) * alpha;
}

// 3.2 Critically damped spring, analytic, with the goal's velocity. x and v are updated in place.
template <typename T>
inline void springCritical(T& x, T& v, const T& goal, const T& goalVelocity, float halflife, float dt) {
  const float d = (4.0f * kLn2) / (halflife + kEps);
  const float y = d * 0.5f;
  const float s = y * y;  // s - d^2 / 4 == 0: critically damped
  const T c = goal + goalVelocity * (d / s);
  const T j0 = x - c;
  const T j1 = v + j0 * y;
  const float eydt = std::exp(-y * dt);
  x = j0 * eydt + j1 * (dt * eydt) + c;
  v = j0 * (-y * eydt) - j1 * (y * dt * eydt) + j1 * eydt;
}

// 3.3 Quaternions: always the short way round.
inline glm::quat shortestTarget(const glm::quat& current, glm::quat target) {
  if (glm::dot(current, target) < 0.0f) target = -target;
  return target;
}
// A rotation gliding to its target by half-life, the short way; under the epsilon it IS the target (and the caller's angular
// velocity, if it keeps one, is zero).
inline glm::quat damperQuat(const glm::quat& current, const glm::quat& target, float halflife, float dt, float epsilonRadians = 1e-4f) {
  const glm::quat goal = shortestTarget(current, target);
  const float cosHalf = std::clamp(std::abs(glm::dot(current, goal)), 0.0f, 1.0f);
  if (2.0f * std::acos(cosHalf) < epsilonRadians) return goal;
  const float alpha = 1.0f - std::exp((-kLn2 * dt) / (halflife + kEps));
  return glm::normalize(glm::slerp(current, goal, alpha));
}

// Continuous noise in -1..1 (value noise, smooth, the same for the same time: never a random number per frame).
inline float noise1(float t, float seed) {
  const auto hash = [](float n) {
    const float s = std::sin(n * 127.1f) * 43758.5453f;
    return s - std::floor(s);
  };
  const float i = std::floor(t), f = t - i;
  const float u = f * f * (3.0f - 2.0f * f);
  const float a = hash(i + seed * 57.0f), b = hash(i + 1.0f + seed * 57.0f);
  return (a + (b - a) * u) * 2.0f - 1.0f;
}
// Two octaves (fractal), still -1..1.
inline float fractalNoise(float t, float seed) { return (noise1(t, seed) + 0.5f * noise1(t * 2.03f, seed + 11.0f)) / 1.5f; }

// 3.4 Trauma: 0..1, decays in a straight line, the shake is trauma squared (or cubed), sampled from continuous noise whose
// clock advances by dt * frequency (so a pause freezes it and slow motion slows it). Rotation only, for the RENDER view only.
struct Trauma {
  float trauma = 0.0f;
  float noiseTime = 0.0f;
  float decayRate = 1.6f;   // per second
  float frequency = 22.0f;  // noise cycles per second
  float maxYaw = 0.020f, maxPitch = 0.016f, maxRoll = 0.012f;  // radians at full shake
  bool cubic = false;

  void add(float amount) { trauma = std::clamp(trauma + amount, 0.0f, 1.0f); }
  void update(float dt) {
    trauma = std::max(0.0f, trauma - decayRate * dt);
    noiseTime += dt * frequency;
  }
  float shake() const { return cubic ? trauma * trauma * trauma : trauma * trauma; }
  // yaw, pitch, roll to ADD to the render view, radians
  glm::vec3 rotation() const {
    const float s = shake();
    if (s <= 0.0f) return glm::vec3(0.0f);
    return {maxYaw * s * fractalNoise(noiseTime, 1.0f), maxPitch * s * fractalNoise(noiseTime, 2.0f), maxRoll * s * fractalNoise(noiseTime, 3.0f)};
  }
};

}  // namespace ember::cameramath
