// Unit tests of render/CameraMath.h (the camera spec's section 6, items 1, 2 and 5). No engine, no window: plain console.
#include <cmath>
#include <cstdio>

#include "render/CameraMath.h"

using namespace ember::cameramath;

static int failures = 0;
static void check(bool ok, const char* what, double a = 0.0, double b = 0.0) {
  std::printf("%s  %s  (%.6f / %.6f)\n", ok ? "PASS" : "FAIL", what, a, b);
  if (!ok) ++failures;
}

int main() {
  // 1. Time invariance: one second at 30, 60 and 144 frames a second ends at the same value (tolerance 0.001).
  {
    const int rates[3] = {30, 60, 144};
    float damper[3], springX[3], springV[3];
    for (int r = 0; r < 3; ++r) {
      const float dt = 1.0f / static_cast<float>(rates[r]);
      float x = 0.0f;
      float sx = 0.0f, sv = 0.0f;
      for (int i = 0; i < rates[r]; ++i) {
        x = damperExact(x, 10.0f, 0.23f, dt);
        springCritical(sx, sv, 10.0f, 0.0f, 0.23f, dt);
      }
      damper[r] = x, springX[r] = sx, springV[r] = sv;
    }
    check(std::abs(damper[0] - damper[1]) < 0.001f && std::abs(damper[1] - damper[2]) < 0.001f, "damperExact 30/60/144", damper[0], damper[2]);
    check(std::abs(springX[0] - springX[1]) < 0.001f && std::abs(springX[1] - springX[2]) < 0.001f, "springCritical x 30/60/144", springX[0], springX[2]);
    check(std::abs(springV[0] - springV[1]) < 0.001f && std::abs(springV[1] - springV[2]) < 0.001f, "springCritical v 30/60/144", springV[0], springV[2]);
    // the half-life is a half-life
    check(std::abs(damperExact(0.0f, 1.0f, 0.5f, 0.5f) - 0.5f) < 0.001f, "damperExact halves in one half-life", damperExact(0.0f, 1.0f, 0.5f, 0.5f), 0.5);
    // a critical spring never overshoots a still goal
    float x = 0.0f, v = 0.0f, top = 0.0f;
    for (int i = 0; i < 600; ++i) springCritical(x, v, 1.0f, 0.0f, 0.2f, 1.0f / 60.0f), top = std::fmax(top, x);
    check(top <= 1.0001f, "springCritical does not overshoot", top, 1.0);
    // chasing a goal at constant speed, the lag settles at halflife / ln 2
    float gx = 0.0f, cx = 0.0f, cv = 0.0f;
    for (int i = 0; i < 1200; ++i) gx += 2.0f / 60.0f, springCritical(cx, cv, gx, 2.0f, 0.2f, 1.0f / 60.0f);
    // (without the goal's velocity the spring would trail by halflife / ln 2 * speed = 0.58 here; with it, a frame's step at most)
    check(std::abs(gx - cx) < 2.0f / 60.0f, "springCritical with goal velocity keeps up", gx, cx);
    float lx = 0.0f, lv = 0.0f, lg = 0.0f;
    for (int i = 0; i < 1200; ++i) lg += 2.0f / 60.0f, springCritical(lx, lv, lg, 0.0f, 0.2f, 1.0f / 60.0f);
    check(std::abs((lg - lx) - 2.0f * 0.2f / kLn2) < 0.03f, "springCritical lag without it = halflife / ln 2 * speed", lg - lx, 2.0f * 0.2f / kLn2);
  }
  // 2. Shortest path: +170 to -170 degrees about one axis is 20 degrees, never 340.
  {
    const glm::vec3 axis{0.0f, 1.0f, 0.0f};
    glm::quat q = glm::angleAxis(glm::radians(170.0f), axis);
    const glm::quat target = glm::angleAxis(glm::radians(-170.0f), axis);
    float travelled = 0.0f;
    bool through180 = true;
    for (int i = 0; i < 600; ++i) {
      const glm::quat next = damperQuat(q, target, 0.1f, 1.0f / 60.0f);
      travelled += 2.0f * std::acos(std::fmin(1.0f, std::abs(glm::dot(q, next))));
      const glm::vec3 fwd = next * glm::vec3(0.0f, 0.0f, 1.0f);
      if (fwd.z > 0.0f) through180 = false;  // it went round the long way, through 0 degrees
      q = next;
    }
    check(glm::degrees(travelled) < 21.0f && through180, "quaternion +170 -> -170 goes the short way", glm::degrees(travelled), 20.0);
    check(std::abs(std::abs(glm::dot(q, target)) - 1.0f) < 1e-5f, "quaternion lands on the target", std::abs(glm::dot(q, target)), 1.0);
  }
  // 5. Trauma: paused (dt = 0) it freezes; in slow motion the noise only advances by as much; it decays in a straight line.
  {
    Trauma t;
    t.add(1.0f);
    const glm::vec3 a = t.rotation();
    t.update(0.0f);
    const glm::vec3 b = t.rotation();
    check(a == b && t.trauma == 1.0f, "trauma frozen while paused", a.x, b.x);
    Trauma full, slow;
    full.add(1.0f), slow.add(1.0f);
    for (int i = 0; i < 6; ++i) full.update(1.0f / 60.0f);          // 0.1 s
    for (int i = 0; i < 60; ++i) slow.update(0.1f / 60.0f);         // one second of play at timeScale 0.1 = 0.1 s
    check(std::abs(full.noiseTime - slow.noiseTime) < 1e-3f && std::abs(full.trauma - slow.trauma) < 1e-3f, "trauma in slow motion", full.trauma, slow.trauma);
    Trauma lin;
    lin.add(1.0f);
    lin.update(0.25f);
    check(std::abs(lin.trauma - (1.0f - lin.decayRate * 0.25f)) < 1e-5f, "trauma decays linearly", lin.trauma, 1.0f - lin.decayRate * 0.25f);
    check(std::abs(lin.shake() - lin.trauma * lin.trauma) < 1e-6f, "shake = trauma squared", lin.shake(), lin.trauma * lin.trauma);
    // continuous: two samples a small step apart are close
    Trauma c;
    c.add(1.0f), c.decayRate = 0.0f;
    const glm::vec3 r0 = c.rotation();
    c.update(1.0f / 1000.0f);
    const glm::vec3 r1 = c.rotation();
    check(glm::length(r1 - r0) < 0.004f, "trauma noise is continuous", glm::length(r1 - r0), 0.0);
  }
  std::printf("%s (%d failed)\n", failures == 0 ? "ALL PASS" : "FAILED", failures);
  return failures == 0 ? 0 : 1;
}
