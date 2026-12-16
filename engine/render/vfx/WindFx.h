#pragma once

// Wind, ours, in 3D on the effect runtime (2026-12-12, the user's wind spell template: "fitas", "redemoinho"). Air has no colour of its
// own: it is read by what it carries, so everything here is the Wind material (shaders/vfx.hlsl) on real meshes, pale and half seen
// through:
//   ribbons    thin bands of moving air (a strip facing the eye along a waving path, thinning to both ends): streaks running along them
//              towards their head, out of two layers of texture at two speeds, eaten away from the tail through a flow map;
//   whirlwind  a funnel standing on the ground (two shells, the inner one tighter and faster) with ribbons climbing round it. ONE signed
//              number, `spin` (turns a second), turns the mesh AND scrolls its texture AND leads its ribbons: they can never disagree
//              (the template: "rotação da malha e rolagem da textura SEMPRE no mesmo sentido"). Its rim light is the surface's real
//              normal against the eye, so it reads from any height of the camera, straight above too.
//   debris     small chips of soil and straw (instanced flat chips, tumbling): carried round a whirlwind the way it turns, thrown low
//              and outward by a blast;
//   the bend   the air itself bends what is behind it (the scene read a few pixels aside): a ring racing out of a blast, a shimmer
//              over a whirlwind. No colour, no light;
//   pressure   a ring racing over the ground from a blast: a pale lip at its leading edge, dust streaks dragged behind it.
//
// The wind spells (the user's four of 2026-12-12) are these parts in the template's five phases, preparation > launch > travel > impact >
// aftermath, and each names the local forces it puts in the wind field (world/WindField.h) for as long as it blows: the grass, the
// leaves and the flames round it answer it.
//
// World space (y up), one hex radius = 1. Every part has its place by its age alone, so a frame at any moment is the same frame.

#include <cstdint>
#include <vector>

#include <glm/glm.hpp>

#include "render/Camera.h"
#include "render/VfxDraw.h"
#include "world/WindField.h"

namespace ember {

class WindFx {
 public:
  // Ribbons of wind streaming from `from` to `to` for `seconds`, `count` of them at a time, spread `spread` round the line.
  void ribbons(glm::vec3 from, glm::vec3 to, float start, float seconds, int count, float spread, uint32_t seed);
  // A whirlwind standing on `feet` for `seconds`: `radius` wide at its top, `height` tall. spin: turns a second; its sign is the way
  // it turns (seen from above: + with the clock), the mesh's, the texture's and the ribbons' alike.
  void whirl(glm::vec3 feet, float radius, float height, float start, float seconds, float spin, uint32_t seed);

  // A blast of air at `at` (on the ground) reaching `radius`: the pressure ring over the ground, the air bent in a ring racing out,
  // debris thrown low and outward. It lasts kBlast seconds.
  void blast(glm::vec3 at, float radius, float start, uint32_t seed);
  static constexpr float kBlast = 1.3f;

  // The four wind spells, whole. Cyclone Vortex: a whirlwind on the aimed hex, drawing in. Razor Squall: a blade of wind through one
  // foe, slamming straight back. Gust Buffet: a cone of wind from the caster. Howling Downdraft: wind falling on the aimed hex, then a
  // zone of it for `zoneSeconds` (the rules' two rounds).
  enum class Spell { CycloneVortex, RazorSquall, GustBuffet, HowlingDowndraft };
  struct Timed {
    WindForceGpu force;
    float delay = 0.0f;  // seconds after `start`
  };
  static float lead(Spell spell);  // seconds from the cast's start to its impact
  // Plays the spell from `start` and returns the forces it puts in the wind field (WindField::addForce(force, delay)).
  std::vector<Timed> cast(Spell spell, glm::vec3 casterFeet, float casterHeight, glm::vec3 target, float start, uint32_t seed, float zoneSeconds = 8.0f);
  // A standing zone of falling wind round `at` (Howling Downdraft's): air coming down, rings pressed out over the ground, again and again.
  void zone(glm::vec3 at, float radius, float start, float seconds, uint32_t seed);

  // The rules' zone (SpellEffects::zoneStart / zoneEnd): standing until zoneEnd, which lets it die over a second.
  void zoneStart(int id, glm::vec3 at, float radius, float now, uint32_t seed);
  void zoneEnd(int id, float now);

  bool active(float now) const;
  float latestEnd() const;
  void clear() { effects_.clear(); }
  void build(float now, const Camera& camera, VfxFrame& frame, std::vector<VfxLight>& lights);

 private:
  enum class Kind { Ribbons, Whirl, Blast, Zone };
  struct Effect {
    Kind kind = Kind::Ribbons;
    glm::vec3 from{0.0f}, to{0.0f};  // a whirl: from = its feet
    float start = 0.0f, end = 0.0f;
    float radius = 1.0f, height = 3.0f, spin = 1.0f, spread = 0.6f;
    int count = 6;
    uint32_t seed = 0;
    int id = 0;  // a standing zone's (zoneStart)
  };
  std::vector<Effect> effects_;
};

}  // namespace ember
