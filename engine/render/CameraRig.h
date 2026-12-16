#pragma once

// CameraRig: the camera pipeline of the user's spec of 2026-12-14 ("Especificação técnica: sistema de câmara cinemática e oclusão
// híbrida"), sections 2, 4 and 5. Evaluated once a frame AFTER the game's logic and animation moved everything, in this order:
//   Director (mode, parameter table, blends, cuts) -> stage 1 Body -> stage 2 Aim -> stage 3 Deoccluder -> stage 4 Trauma (render
//   view only) -> stage 5 SeeThrough.
// All the math is render/CameraMath.h: half-life dampers and the analytic critical spring; nothing depends on the frame rate.
// The rig never reads the avatar's mesh: it is handed a pivot (a point and its velocity) by whoever owns the game.

#include <algorithm>
#include <array>
#include <cmath>
#include <span>
#include <vector>

#include <glm/glm.hpp>

#include "render/CameraMath.h"

namespace ember::camerarig {

using namespace ember::cameramath;

// ---------------------------------------------------------------------------------------------------------------- Director
enum class Mode : int { Exploration = 0, CombatLock, AimOverShoulder, Climbing, Cutscene, Count };

// One table a mode. Half-lives in seconds.
struct ModeParams {
  float bodyHalflife = 0.07f;        // stage 1: the pivot's spring
  float orbitHalflife = 0.07f;       // yaw, pitch, roll, offsets
  float zoomHalflife = 0.07f;        // distance and FOV
  float fovGear = 0.0f;              // degrees of FOV added at the lowest pitch (worm's-eye), geared with the pitch
  float distanceGear = 0.0f;         // share of distance added at the steepest pitch (bird's-eye), geared with the pitch
  float airborneVerticalDeadzone = 1.2f;
  float poiStrength = 1.0f;          // stage 2: how much of a point of interest's pull is taken
  float collision = 1.0f;            // stage 3: 1 = the deoccluder acts, 0 = authored view, nothing shortens it
  float shake = 1.0f;                // stage 4: share of the trauma shown
  float seeThrough = 1.0f;           // stage 5: 1 = cutout / silhouette on
  float blendIn = 0.25f;             // half-life of the blend INTO this mode's table
  float blendOut = 0.25f;            // half-life of the blend OUT of it
};

struct Director {
  std::array<ModeParams, static_cast<size_t>(Mode::Count)> tables{};
  Mode mode = Mode::Exploration;
  ModeParams now{};        // the blended table of this frame
  bool started = false;
  bool cutPending = false; // a hard cut happened: the renderer resets its temporal accumulators (OnCameraCut)
  float blendHalflife = 0.25f;

  Director() {
    ModeParams& combat = tables[static_cast<size_t>(Mode::CombatLock)];
    combat.collision = 0.0f;  // an action's shot is authored: nothing pushes it
    ModeParams& aim = tables[static_cast<size_t>(Mode::AimOverShoulder)];
    aim.bodyHalflife = 0.04f, aim.orbitHalflife = 0.04f;
    ModeParams& climb = tables[static_cast<size_t>(Mode::Climbing)];
    climb.airborneVerticalDeadzone = 0.0f;
    ModeParams& scene = tables[static_cast<size_t>(Mode::Cutscene)];
    scene.collision = 0.0f, scene.poiStrength = 0.0f, scene.seeThrough = 0.0f;
  }
  void setMode(Mode next) {
    if (next == mode) return;
    blendHalflife = std::max(tables[static_cast<size_t>(mode)].blendOut, tables[static_cast<size_t>(next)].blendIn);
    mode = next;
  }
  // A hard cut: the view jumps this frame; everything temporal starts again.
  void cut() { cutPending = true, started = false; }
  bool consumeCut() { return std::exchange(cutPending, false); }
  const ModeParams& update(float dt) {
    const ModeParams& goal = tables[static_cast<size_t>(mode)];
    if (!started) {
      now = goal, started = true;
      return now;
    }
    const auto glide = [&](float ModeParams::*field) { now.*field = damperExact(now.*field, goal.*field, blendHalflife, dt); };
    glide(&ModeParams::bodyHalflife), glide(&ModeParams::orbitHalflife), glide(&ModeParams::zoomHalflife), glide(&ModeParams::fovGear);
    glide(&ModeParams::distanceGear), glide(&ModeParams::airborneVerticalDeadzone), glide(&ModeParams::poiStrength);
    glide(&ModeParams::collision), glide(&ModeParams::shake), glide(&ModeParams::seeThrough);
    now.blendIn = goal.blendIn, now.blendOut = goal.blendOut;
    return now;
  }
};

// ------------------------------------------------------------------------------------------------------------ Orbit (7 axes)
// Each degree of freedom keeps its own value and its own goal, and is glided on its own (so one rule never fights another on
// the same axis): yaw, pitch, roll, distance, lateral offset, vertical offset, FOV.
struct Axis {
  float value = 0.0f, goal = 0.0f;
  void snap() { value = goal; }
  void glide(float halflife, float dt) { value = damperExact(value, goal, halflife, dt); }
};
struct OrbitState {
  Axis yaw, pitch, roll, distance, lateralOffset, verticalOffset, fov;
  void snap() { yaw.snap(), pitch.snap(), roll.snap(), distance.snap(), lateralOffset.snap(), verticalOffset.snap(), fov.snap(); }
  void update(const ModeParams& p, float dt) {
    yaw.glide(p.orbitHalflife, dt), pitch.glide(p.orbitHalflife, dt), roll.glide(p.orbitHalflife, dt);
    lateralOffset.glide(p.orbitHalflife, dt), verticalOffset.glide(p.orbitHalflife, dt);
    // zoom glides evenly in scale: the damper runs on the logarithm
    if (distance.value > 1e-4f && distance.goal > 1e-4f) distance.value = std::exp(damperExact(std::log(distance.value), std::log(distance.goal), p.zoomHalflife, dt));
    else distance.snap();
    fov.glide(p.zoomHalflife, dt);
  }
  // FOV and distance geared to the pitch, moving together: the lens widens at low angles, the camera backs off at steep ones.
  // t = 0 at minPitch (worm's-eye), 1 at maxPitch (bird's-eye).
  float gearedFov(const ModeParams& p, float minPitch, float maxPitch) const {
    const float t = std::clamp((pitch.value - minPitch) / std::max(maxPitch - minPitch, 1e-4f), 0.0f, 1.0f);
    return fov.value + p.fovGear * (1.0f - t);
  }
  float gearedDistance(const ModeParams& p, float minPitch, float maxPitch) const {
    const float t = std::clamp((pitch.value - minPitch) / std::max(maxPitch - minPitch, 1e-4f), 0.0f, 1.0f);
    return distance.value * (1.0f + p.distanceGear * t);
  }
};

// ------------------------------------------------------------------------------------------------------------ Stage 1: Body
// The pivot follows its goal on the critical spring, with the goal's own velocity (no lag behind a steady move). Its height,
// while the goal is in the air, stays on the last firm ground until the goal leaves it by more than the dead zone.
struct Body {
  glm::vec3 position{0.0f}, velocity{0.0f};
  glm::vec3 lastGoal{0.0f};
  float groundY = 0.0f;
  bool started = false;
  void snap(glm::vec3 goal) { position = lastGoal = goal, velocity = glm::vec3(0.0f), groundY = goal.y, started = true; }
  void update(glm::vec3 goal, bool grounded, const ModeParams& p, float dt) {
    if (!started) return snap(goal);
    if (grounded || std::abs(goal.y - groundY) > p.airborneVerticalDeadzone) groundY = goal.y;
    const glm::vec3 held{goal.x, groundY, goal.z};
    const glm::vec3 goalVelocity = dt > 1e-5f ? (held - lastGoal) / dt : glm::vec3(0.0f);
    lastGoal = held;
    // (the goal's velocity is taken only while it moves steadily: a jump of the goal is a new place to go to, not a speed)
    const glm::vec3 lead = glm::length(goalVelocity) < 60.0f ? goalVelocity : glm::vec3(0.0f);
    springCritical(position, velocity, held, lead, p.bodyHalflife, dt);
  }
};

// ------------------------------------------------------------------------------------------------------------- Stage 2: Aim
struct PointOfInterest {
  glm::vec3 position{0.0f};
  float innerRadius = 2.0f;   // weight 1 inside
  float outerRadius = 8.0f;   // weight 0 outside
  float importance = 1.0f;
};
struct Aim {
  float manualOverride = 0.0f;                 // seconds left of the player's hand
  float manualInputOverrideDuration = 1.5f;
  glm::vec3 pull{0.0f};                        // the framing offset the points of interest ask for, gliding
  void noteManualInput() { manualOverride = manualInputOverrideDuration; }
  bool manual() const { return manualOverride > 0.0f; }
  // weight = proximity (feathered between the two radii) * importance; the offset leans the look point toward the points.
  static float weight(const PointOfInterest& poi, glm::vec3 pivot) {
    const float d = glm::distance(poi.position, pivot);
    const float proximity = 1.0f - std::clamp((d - poi.innerRadius) / std::max(poi.outerRadius - poi.innerRadius, 1e-4f), 0.0f, 1.0f);
    return proximity * poi.importance;
  }
  void update(glm::vec3 pivot, std::span<const PointOfInterest> pois, const ModeParams& p, float dt) {
    manualOverride = std::max(0.0f, manualOverride - dt);
    glm::vec3 goal{0.0f};
    if (!manual() && p.poiStrength > 0.0f) {
      float total = 0.0f;
      for (const PointOfInterest& poi : pois) {
        const float w = weight(poi, pivot);
        goal += (poi.position - pivot) * w, total += w;
      }
      if (total > 1.0f) goal /= total;
      goal *= 0.35f * p.poiStrength;  // the pivot stays the subject: the frame only leans
    }
    // the player's hand always wins: while it is on the camera the lean lets go, and nothing turns the view against it
    pull = damperExact(pull, goal, 0.35f, dt);
  }
};

// ------------------------------------------------------------------------------------------------------ Stage 3: Deoccluder
// Solid geometry as boxes. A thin thing (a post, a branch, a railing, a trunk) carries ignoreCameraCollision and never moves the
// camera: the visual occlusion (stage 5) deals with it.
struct Box {
  glm::vec3 lo{0.0f}, hi{0.0f};
  bool ignoreCameraCollision = false;
};
struct Deoccluder {
  float probeRadius = 0.25f;
  float nearClipPlane = 0.5f;
  float minOcclusionTime = 0.08f;
  float snapInHalflife = 0.02f;
  float recoveryHalflife = 0.23f;
  float maxSlopeAngle = glm::radians(50.0f);
  float whiskerAngle = glm::radians(14.0f);

  float distance = -1.0f;   // the distance in use (< 0: not started)
  float occludedFor = 0.0f; // seconds the main sweep has been blocked
  float lift = 0.0f;        // height added over a ramp or a low top, gliding
  int whiskerTurn = 0;      // one whisker a frame, its result kept (reused between frames)
  std::array<float, 3> whiskerHit{1.0f, 1.0f, 1.0f};
  float avatarFade = 1.0f;  // 1 whole; under 1 the pivot's figure fades because no room is left

  struct Hit {
    float t = 1.0f;         // share of the way from the pivot (1 = free)
    glm::vec3 normal{0.0f};
    bool inside = false;    // the start is already inside the box
  };
  // A sphere swept along a segment against a box = the segment against the box grown by the radius.
  static Hit sweep(glm::vec3 from, glm::vec3 to, const Box& box, float radius) {
    Hit hit;
    const glm::vec3 lo = box.lo - glm::vec3(radius), hi = box.hi + glm::vec3(radius);
    const glm::vec3 d = to - from;
    float tEnter = 0.0f, tExit = 1.0f;
    glm::vec3 normal{0.0f};
    for (int axis = 0; axis < 3; ++axis) {
      if (std::abs(d[axis]) < 1e-6f) {
        if (from[axis] < lo[axis] || from[axis] > hi[axis]) return hit;
        continue;
      }
      float t0 = (lo[axis] - from[axis]) / d[axis], t1 = (hi[axis] - from[axis]) / d[axis];
      float sign = -1.0f;
      if (t0 > t1) std::swap(t0, t1), sign = 1.0f;
      if (t0 > tEnter) tEnter = t0, normal = glm::vec3(0.0f), normal[axis] = sign;
      tExit = std::min(tExit, t1);
      if (tEnter > tExit) return hit;
    }
    hit.t = tEnter, hit.normal = normal, hit.inside = tEnter <= 0.0f;
    return hit;
  }
  Hit nearest(glm::vec3 from, glm::vec3 to, std::span<const Box> boxes, float radius) const {
    Hit best;
    for (const Box& box : boxes) {
      if (box.ignoreCameraCollision) continue;
      const Hit h = sweep(from, to, box, radius);
      if (h.inside) continue;  // the pivot stands inside it (a doorway's box): it cannot be backed away from
      if (h.t < best.t) best = h;
    }
    return best;
  }
  void reset() { distance = -1.0f, occludedFor = 0.0f, lift = 0.0f, whiskerHit = {1.0f, 1.0f, 1.0f}, avatarFade = 1.0f; }

  // The eye to use this frame. `strength` (the mode's collision, 0..1) blends the result with the asked eye.
  glm::vec3 resolve(glm::vec3 pivot, glm::vec3 desiredEye, std::span<const Box> boxes, bool manualInput, float strength, float dt) {
    const glm::vec3 arm = desiredEye - pivot;
    const float desired = glm::length(arm);
    if (desired < 1e-3f || strength <= 0.001f) {
      reset();
      return desiredEye;
    }
    const glm::vec3 dir = arm / desired;
    if (distance < 0.0f) distance = desired;

    // main sphere sweep, pivot -> asked eye
    const Hit main = nearest(pivot, desiredEye, boxes, probeRadius);
    float safe = desired;
    float liftGoal = 0.0f;
    bool direct = false;
    if (main.t < 1.0f) {
      // normal inspection: a floor, a ramp or a low top (its normal near the world's up) lifts the camera over it instead of
      // pulling it in
      const float slope = std::acos(std::clamp(main.normal.y, -1.0f, 1.0f));
      if (slope < maxSlopeAngle) liftGoal = probeRadius + 0.35f;
      else safe = std::max(desired * main.t - probeRadius * 0.5f, 0.0f);
      // direct collision: the camera's own sphere, where it is now, is already in the obstacle
      direct = desired * main.t < std::min(distance, desired) + probeRadius;
    }
    // whiskers: one a frame (two sideways, one above), its result kept. A whisker that is blocked nearer than the main ray
    // eases the camera in ahead of the corner; it never snaps.
    {
      const float angles[2] = {whiskerAngle, -whiskerAngle};
      glm::vec3 wdir = dir;
      if (whiskerTurn < 2) {
        const float c = std::cos(angles[whiskerTurn]), s = std::sin(angles[whiskerTurn]);
        wdir = glm::normalize(glm::vec3(dir.x * c - dir.z * s, dir.y, dir.x * s + dir.z * c));
      } else {
        wdir = glm::normalize(dir + glm::vec3(0.0f, std::tan(whiskerAngle), 0.0f));
      }
      const Hit w = nearest(pivot, pivot + wdir * desired, boxes, probeRadius * 0.5f);
      const bool wall = std::acos(std::clamp(w.normal.y, -1.0f, 1.0f)) >= maxSlopeAngle;
      whiskerHit[static_cast<size_t>(whiskerTurn)] = (w.t < 1.0f && wall) ? w.t : 1.0f;
      whiskerTurn = (whiskerTurn + 1) % 3;
    }
    float ahead = desired;
    if (!manualInput)  // the player's hand has priority: nothing anticipates against it
      for (float t : whiskerHit) ahead = std::min(ahead, desired * (0.5f + 0.5f * t));

    // minimum occlusion time: a passing obstruction is ignored, unless the camera's own sphere is in it
    if (safe < desired) occludedFor += dt;
    else occludedFor = 0.0f;
    const bool blocked = safe < desired && (occludedFor >= minOcclusionTime || direct);
    float goal = blocked ? safe : desired;
    goal = std::min(goal, std::max(ahead, safe));

    // asymmetric hysteresis: in at once, out gently
    distance = goal < distance ? damperExact(distance, goal, blocked ? snapInHalflife : recoveryHalflife, dt) : damperExact(distance, goal, recoveryHalflife, dt);
    if (blocked && distance > safe && direct) distance = safe;  // never inside the wall
    distance = std::clamp(distance, 0.0f, desired);
    lift = damperExact(lift, liftGoal, liftGoal > lift ? snapInHalflife * 4.0f : recoveryHalflife, dt);

    // the guaranteed gap to the figure: under it the figure fades instead of the lens entering it
    const float gap = nearClipPlane + probeRadius;
    avatarFade = damperExact(avatarFade, distance < gap ? std::clamp(distance / gap, 0.0f, 1.0f) : 1.0f, 0.08f, dt);

    const glm::vec3 resolved = pivot + dir * distance + glm::vec3(0.0f, lift, 0.0f);
    return desiredEye + (resolved - desiredEye) * std::clamp(strength, 0.0f, 1.0f);
  }
};

// ------------------------------------------------------------------------------------------------------ Stage 5: SeeThrough
// Detection by volume: the capsule from the eye to the figure against the pieces marked as visual occluders. Layer 1 is the
// cutout around that line (meshlet.hlsl, scene.hlsli ditherOccluded): its radius glides in and out. Layer 2 is the figure's
// silhouette over whatever still covers it (sprites.hlsl).
struct SeeThrough {
  float cutoutRadius = 2.2f;      // world units around the line of sight
  float fadeHalflife = 0.09f;
  float radius = 0.0f;            // the radius in use (0 = off)
  float silhouette = 0.0f;        // 0..1 strength of the silhouette
  // the segment eye -> focus against a box grown by the cutout radius
  static bool crosses(glm::vec3 eye, glm::vec3 focus, const Box& box, float radius) {
    const Deoccluder::Hit h = Deoccluder::sweep(eye, focus, box, radius);
    return h.t < 1.0f;
  }
  void update(bool anyOccluder, float strength, float dt) {
    radius = damperExact(radius, anyOccluder ? cutoutRadius * strength : 0.0f, fadeHalflife, dt);
    if (radius < 0.01f && !anyOccluder) radius = 0.0f;
    silhouette = damperExact(silhouette, strength, fadeHalflife, dt);
  }
};

// The whole rig: what a game owns.
struct Rig {
  Director director;
  OrbitState orbit;
  Body body;
  Aim aim;
  Deoccluder deoccluder;
  Trauma trauma;
  SeeThrough seeThrough;
};

// Stage 4: the trauma's rotation added to a finished view matrix (yaw, pitch, roll about the camera's own axes). The camera the
// game aims, picks and walks with is never touched: this goes to the renderer's copy only.
inline glm::mat4 shakenView(const glm::mat4& view, glm::vec3 yawPitchRoll) {
  if (yawPitchRoll == glm::vec3(0.0f)) return view;
  const auto rot = [](float a, int axis) {
    glm::mat4 m(1.0f);
    const float c = std::cos(a), s = std::sin(a);
    const int i = (axis + 1) % 3, j = (axis + 2) % 3;
    m[i][i] = c, m[j][j] = c, m[i][j] = s, m[j][i] = -s;
    return m;
  };
  return rot(yawPitchRoll.z, 2) * rot(yawPitchRoll.y, 0) * rot(yawPitchRoll.x, 1) * view;
}

}  // namespace ember::camerarig
