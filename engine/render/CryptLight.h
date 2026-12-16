#pragma once
// Luz da cripta, look 001 (the user, 2026-12-09; shaders/crypt001.hlsl, values content/crypt/crypt-001.json).
// Surface dungeons whose ceiling is full of holes (crypts, ruins, catacombs): the surface sky's light (sun, moon, stars, clouds,
// weather) comes in through the holes. Nothing of the sky is made here: the stage hands over where the sun and the moon stand
// at the game's own clock, the moon's lit share and the weather now; this header folds them into
//   - the colour and strength of the painted bright points of the scenery (the user, same day: "os furos são pontos mais claros
//     como pontos de luz no fundo e no teto do cenário, fazer com que essa luz siga o horário do jogo padrão"),
//   - one beam per hole: the lights that lay its patch on the floor (they move with the sun), the shaft in the air with its
//     dust, the weak light the lit floor throws back, the rain or the snow that falls under it,
//   - the look's record for the shader (Renderer::CryptLight::p, the indices below).
// Only the maps listed in the file's "maps" take it. The surface sky's files and shaders are not touched.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <numbers>
#include <string>
#include <vector>

#include <glm/glm.hpp>
#include <nlohmann/json.hpp>

#include "core/Log.h"
#include "render/Renderer.h"

namespace ember {

class CryptLightSystem {
 public:
  // Renderer::CryptLight::p (shaders/crypt001.hlsl reads the same indices).
  enum Record {
    kTint = 0,       // rgb: what a painted bright point is multiplied by (1 = as painted, the noon), w: unused
    kPaint = 1,      // x lumFrom, y lumTo, z warmCut, w the sine of the elevation the points start at
    kRay = 2,        // xyz: the way the key's beam travels (unit, y < 0), w: its strength in the air per unit crossed
    kBeam = 3,       // rgb: the beam's colour, w: the dust's amount
    kRoom = 4,       // x floor y, y ceiling y, z the sine range the painted points fade in over, w how many holes
    kFall = 5,       // x 0 nothing / 1 rain / 2 snow, y its strength, zw the wind's lean (x, z per unit fallen)
    kFallColor = 6,  // rgb, w the fall's speed
    kSky = 7,        // rgb: the sky's own light straight down the hole, in the air per unit crossed, w: its column's width (x the hole)
    kDust = 8,       // x mote size, y drift, z steps, w the streaks' share
    kHoles = 10,     // 2 x float4 a hole: (centre x, centre z, 1 / radius a, 1 / radius b), (cos, sin of its turn, the key's share, the fall's share)
  };
  static constexpr int kMaxHoles = 15;
  static constexpr int kMaxPlaced = 10;  // holes placed by the stage: 3 x float4 each (look 003)
  static constexpr size_t kParams = 40;

  struct Inputs {
    std::string map;                       // the map's name without its revision ("cemiterio-esquecidos-cripta")
    glm::vec3 sunDirection{0.0f, 1.0f, 0.0f}, moonDirection{0.0f, 1.0f, 0.0f};  // towards each, world
    float sunAltitude = 60.0f, moonAltitude = -30.0f;  // degrees
    bool morning = true;                   // the sun before its noon (dawn's colour) or after it (dusk's)
    float moonLit = 1.0f;                  // the moon's lit share, 0..1
    float coverage = 0.0f;                 // the clouds' cover, 0..1
    float rain = 0.0f, snow = 0.0f;        // what falls outside, 0..1 each
    float wind = 0.0f;                     // 0..1
    glm::vec2 windDirection{0.0f};         // unit, world xz
    float flash = 0.0f;                    // a lightning's flash, 0..1
    float time = 0.0f;
    int quality = 2;                       // 0 low, 1 medium, 2 high
    float exposure = 1.0f;                 // the frame's exposure (the lights are shown at a fixed strength on screen)
    float floorY = 0.0f, ceilingY = 4.0f;
    std::function<glm::vec2(int, int)> cell;  // a hexagon's centre, world xz
    // Look 002: the direction TOWARDS the painted window the light comes out of (unit, world); zero = the real key's own
    // direction (look 001). And how flat the real key's ray may lie (001: 9 degrees).
    glm::vec3 source{0.0f};
    float flattestDegrees = 9.0f;
    // Look 002: the key's own light on the floor is the game's directional light through the roof slab (shadows, the hole's shape):
    // no cone lights here, only the lit floor's light back into the room. And the least the key ever falls to, as a share of noon
    // (the user, 2026-12-10: "pode escurecer, mas a luz precisa existir de verdade").
    bool realKey = false;
    float keyFloor = 0.0f;
    // Look 003 (the user, 2026-12-10: "o teto é todo furado e só tem uma única luz?", "essa luz não tem raio, é só onde bate e
    // acabou?"): every hole placed by the stage, one entry per hole record of the map: its opening's centre in the plane of
    // ceilingY and its own ray (unit, downwards: each beam runs towards its own painted window; zero = the key's one ray); `on`
    // false leaves the hole out. Empty = in.cell and the one ray, as 001. And the patch's own light on the floor at full key
    // (display units): each patch's light into the room around it (the look's "spill") is a share of it.
    struct Placed {
      glm::vec2 centre{0.0f};
      glm::vec3 ray{0.0f};
      bool on = true;
    };
    std::vector<Placed> placed;
    float patchStrength = 0.0f;
    // The room's own top (world y; 0 = none): a light at it or above is outside the room and lights nothing in it (the light
    // probes' roof, lighting.hlsli probeRoom), so the spill light stays under it.
    float roomTop = 0.0f;
  };
  struct State {
    bool on = false;
    Renderer::CryptLight gpu;
    std::vector<LocalLight> lights;
    glm::vec3 tint{1.0f};      // the painted points' colour x strength
    float key = 0.0f;          // the beam's strength, a share of the noon's
    float fill = 1.0f;         // what the room's own fill light is multiplied by
    const char* source = "";  // "sol", "lua", "estrelas"
    int holes = 0;
  };

  bool enabled() const { return loaded_ && enabled_; }
  bool has(const std::string& map) const { return enabled() && maps_.count(map) != 0; }

  void load(const std::filesystem::path& file) {
    loaded_ = false;
    std::ifstream in(file);
    if (!in) {
      logWarn("crypt light: {} not found", file.string());
      return;
    }
    const nlohmann::json j = nlohmann::json::parse(in, nullptr, false);
    if (!j.is_object()) {
      logWarn("crypt light: {} is not valid JSON", file.string());
      return;
    }
    enabled_ = j.value("enabled", true);
    const auto block = [&j](const char* name) { return j.contains(name) && j[name].is_object() ? j[name] : nlohmann::json::object(); };
    const auto num = [](const nlohmann::json& o, const char* k, float fallback) {
      const auto it = o.find(k);
      return it != o.end() && it->is_number() ? it->get<float>() : fallback;
    };
    const auto rgb = [](const nlohmann::json& o, const char* k, glm::vec3 fallback) {
      const auto it = o.find(k);
      if (it == o.end() || !it->is_array() || it->size() != 3) return fallback;
      return glm::vec3((*it)[0].get<float>(), (*it)[1].get<float>(), (*it)[2].get<float>());
    };
    const nlohmann::json painted = block("painted"), hour = block("hour"), beam = block("beam"), dust = block("dust"), bounce = block("bounce"),
                         shadows = block("shadows"), weather = block("weather"), quality = block("quality");
    lumFrom_ = num(painted, "lumFrom", lumFrom_), lumTo_ = num(painted, "lumTo", lumTo_), warmCut_ = num(painted, "warmCut", warmCut_);
    fromDegrees_ = num(painted, "fromDegrees", fromDegrees_), fadeDegrees_ = num(painted, "fadeDegrees", fadeDegrees_);
    noon_ = rgb(hour, "noon", noon_), dawn_ = rgb(hour, "dawn", dawn_), dusk_ = rgb(hour, "dusk", dusk_), twilight_ = rgb(hour, "twilight", twilight_);
    moon_ = rgb(hour, "moon", moon_), stars_ = rgb(hour, "stars", stars_), overcast_ = rgb(hour, "overcast", overcast_);
    lightning_ = rgb(hour, "lightning", lightning_);
    lowSunDegrees_ = num(hour, "lowSunDegrees", lowSunDegrees_), lowSunLevel_ = num(hour, "lowSunLevel", lowSunLevel_);
    twilightLevel_ = num(hour, "twilightLevel", twilightLevel_), moonLevel_ = num(hour, "moonLevel", moonLevel_);
    starLevel_ = num(hour, "starLevel", starLevel_), overcastLevel_ = num(hour, "overcastLevel", overcastLevel_);
    lightningLevel_ = num(hour, "lightningLevel", lightningLevel_);
    strength_ = num(beam, "strength", strength_), width_ = num(beam, "width", width_), air_ = num(beam, "air", air_);
    topFade_ = std::clamp(num(beam, "topFade", topFade_), 0.0f, 1.0f);
    skyShare_ = num(beam, "skyShare", skyShare_), minDegrees_ = num(beam, "minDegrees", minDegrees_), fullDegrees_ = num(beam, "fullDegrees", fullDegrees_);
    frestaFrom_ = num(beam, "frestaFrom", frestaFrom_), frestaTo_ = num(beam, "frestaTo", frestaTo_), streaks_ = num(beam, "streaks", streaks_);
    dustAmount_ = num(dust, "amount", dustAmount_), dustSize_ = num(dust, "size", dustSize_), dustDrift_ = num(dust, "drift", dustDrift_);
    bounceStrength_ = num(bounce, "strength", bounceStrength_), bounceRange_ = num(bounce, "range", bounceRange_);
    const nlohmann::json spill = block("spill");
    spillShare_ = std::max(num(spill, "share", spillShare_), 0.0f), spillHeight_ = std::clamp(num(spill, "height", spillHeight_), 0.5f, 12.0f);
    spillReach_ = std::clamp(num(spill, "reach", spillReach_), 1.5f, 12.0f);
    fill_ = num(shadows, "fill", fill_);
    cloudPass_ = num(weather, "cloudPass", cloudPass_), cloudSeconds_ = std::max(num(weather, "cloudSeconds", cloudSeconds_), 1.0f);
    overcastBeam_ = num(weather, "overcastBeam", overcastBeam_), overcastSky_ = num(weather, "overcastSky", overcastSky_);
    rain_ = num(weather, "rain", rain_), rainColor_ = rgb(weather, "rainColor", rainColor_), rainSpeed_ = num(weather, "rainSpeed", rainSpeed_);
    snow_ = num(weather, "snow", snow_), snowColor_ = rgb(weather, "snowColor", snowColor_), snowSpeed_ = num(weather, "snowSpeed", snowSpeed_);
    windDust_ = num(weather, "windDust", windDust_), rainDim_ = num(weather, "rainDim", rainDim_);
    static constexpr const char* kTierNames[3] = {"low", "medium", "high"};
    for (int t = 0; t < 3; ++t) {
      const auto it = quality.find(kTierNames[t]);
      if (it == quality.end() || !it->is_object()) continue;
      Tier& q = tiers_[static_cast<size_t>(t)];
      q.air = it->value("air", q.air), q.bounce = it->value("bounce", q.bounce), q.streaks = it->value("streaks", q.streaks);
      q.precipitation = it->value("precipitation", q.precipitation);
      q.dust = num(*it, "dust", q.dust), q.dustSteps = static_cast<int>(num(*it, "dustSteps", static_cast<float>(q.dustSteps)));
    }
    maps_.clear();
    size_t count = 0;
    if (const auto m = j.find("maps"); m != j.end() && m->is_object())
      for (auto it = m->begin(); it != m->end(); ++it) {
        if (!it->is_object()) continue;
        std::vector<Hole> holes;
        if (const auto h = it->find("holes"); h != it->end() && h->is_array())
          for (const nlohmann::json& e : *h) {
            if (!e.is_object()) continue;
            Hole hole;
            const std::string type = e.value("type", std::string("oculo"));
            hole.type = type == "desabamento" ? Collapse : type == "rachadura" ? Crack : type == "grade" ? Grate : type == "fresta" ? Slit : Oculus;
            hole.col = e.value("col", 0), hole.row = e.value("row", 0);
            hole.radius = num(e, "radius", 1.0f), hole.length = num(e, "length", 2.0f);
            hole.angle = glm::radians(num(e, "angle", 0.0f)), hole.inward = glm::radians(num(e, "inward", 90.0f));
            holes.push_back(hole);
          }
        count += holes.size();
        maps_[it.key()] = std::move(holes);
      }
    loaded_ = true;
    logInfo("crypt light: look {} loaded, {} maps, {} holes, {}", j.value("look", std::string("001")), maps_.size(), count,
            enabled_ ? "on" : "OFF (enabled false)");
  }

  State update(const Inputs& in) const {
    State s;
    const auto found = maps_.find(in.map);
    if (!enabled() || found == maps_.end() || !in.cell) return s;
    const Tier& q = tiers_[static_cast<size_t>(std::clamp(in.quality, 0, 2))];
    const auto luminance = [](glm::vec3 c) { return 0.2126f * c.r + 0.7152f * c.g + 0.0722f * c.b; };

    // The clouds: a closed sky leaves a weak grey light; under a broken one a cloud passes in front of the key now and then
    // (the beams weaken and come back little by little).
    const float cover = std::clamp(in.coverage, 0.0f, 1.0f);
    const float closed = glm::smoothstep(0.55f, 0.95f, cover);
    const float turn = in.time / cloudSeconds_;
    const float n0 = hash(std::floor(turn)), n1 = hash(std::floor(turn) + 1.0f), nf = turn - std::floor(turn);
    const float drift = glm::mix(n0, n1, nf * nf * (3.0f - 2.0f * nf));
    const float passing = cloudPass_ * (1.0f - closed) * glm::smoothstep(0.12f, 0.3f, cover) * glm::smoothstep(1.0f - cover - 0.12f, 1.0f - cover + 0.12f, drift);
    const float falling = std::clamp(std::max(in.rain, in.snow), 0.0f, 1.0f);
    const float beamShare = (1.0f - passing) * glm::mix(1.0f, overcastBeam_, closed) * (1.0f - rainDim_ * falling);
    const float grey = std::max(closed, 0.6f * passing);

    // The hour: the sun's colour and strength by its height (the low sun's pink at dawn, gold at dusk; the noon's white), the dusk
    // glow after it sets, then the moon's blue by its lit share, and with no moon only the starlight.
    const float day = glm::smoothstep(-1.0f, 4.0f, in.sunAltitude);
    const float high = glm::smoothstep(2.0f, std::max(lowSunDegrees_, 3.0f), in.sunAltitude);
    const glm::vec3 sunColour = glm::mix(glm::mix(in.morning ? dawn_ : dusk_, noon_, high), overcast_, grey);
    const float sunLevel = glm::mix(lowSunLevel_, 1.0f, high);
    const glm::vec3 dayTint = sunColour * sunLevel * glm::mix(1.0f, overcastLevel_, closed) * (1.0f - 0.5f * passing);
    const float moonUp = glm::smoothstep(0.0f, 10.0f, in.moonAltitude);
    const float moonShare = moonLevel_ * moonUp * (0.12f + 0.88f * std::clamp(in.moonLit, 0.0f, 1.0f));
    const float dusk = glm::smoothstep(-12.0f, -2.0f, in.sunAltitude);
    const glm::vec3 nightTint = moon_ * moonShare * (1.0f - 0.85f * closed) + stars_ * starLevel_ * (1.0f - 0.8f * closed) +
                                twilight_ * twilightLevel_ * dusk * (1.0f - 0.5f * closed);
    const float flash = std::clamp(in.flash, 0.0f, 1.0f);
    s.tint = glm::mix(nightTint, dayTint, day) + lightning_ * lightningLevel_ * flash;

    // The key through the holes: the sun while its disc is up, else the moon when it is.
    const bool sunKey = day > 0.02f;
    const bool moonKey = !sunKey && moonUp > 0.0f && moonShare > 0.0f;
    const float keyAltitude = sunKey ? in.sunAltitude : in.moonAltitude;
    const glm::vec3 keyColour = sunKey ? sunColour : moon_;
    const float keyHour = sunKey ? sunLevel * day * beamShare : moonKey ? moonShare * beamShare * (1.0f - 0.85f * closed) : 0.0f;
    const float keyLevel = std::max(keyHour, std::clamp(in.keyFloor, 0.0f, 1.0f));
    // (the painted window never goes darker than the light that still comes out of it)
    if (const float lit = luminance(s.tint); lit < in.keyFloor) s.tint += keyColour * (in.keyFloor - lit);
    s.key = keyLevel;
    s.source = sunKey ? "sol" : moonKey ? "lua" : "estrelas";
    s.fill = fill_;
    // (a beam never lies flatter than 9 degrees: a ceiling hole lets nothing in from the horizon, and the patch stays in the room)
    const bool painted = glm::dot(in.source, in.source) > 0.25f;  // look 002: the light comes out of the painted window, whatever the hour
    const glm::vec3 towards = painted ? glm::normalize(in.source) : sunKey ? in.sunDirection : in.moonDirection;
    glm::vec2 flat{towards.x, towards.z};
    flat = glm::length(flat) > 1e-4f ? glm::normalize(flat) : glm::vec2(1.0f, 0.0f);
    const float geometry = painted ? std::asin(std::clamp(towards.y, 0.05f, 0.9999f)) : glm::radians(std::clamp(keyAltitude, in.flattestDegrees, 89.0f));
    const glm::vec3 ray = -glm::vec3(flat.x * std::cos(geometry), std::sin(geometry), flat.y * std::cos(geometry));
    const float roofGate = painted ? 1.0f : glm::smoothstep(minDegrees_, std::max(fullDegrees_, minDegrees_ + 0.5f), keyAltitude);
    const float slitGate = glm::smoothstep(frestaFrom_, frestaFrom_ + 4.0f, keyAltitude) * (1.0f - glm::smoothstep(frestaTo_ - 8.0f, frestaTo_, keyAltitude));

    // The sky's own light, straight down each hole: a share of the beam's, the colour and strength the painted points have.
    const float tintLevel = luminance(s.tint);
    const glm::vec3 skyColour = tintLevel > 1e-5f ? s.tint / tintLevel : glm::vec3(1.0f);
    const float skyLevel = skyShare_ * tintLevel * glm::mix(1.0f, overcastSky_, closed);

    // Every hole as one or more ellipses in the ceiling's plane (a grate: three slits; a collapse: an uneven oval).
    struct Opening {
      glm::vec2 centre;
      float a, b, turn, keyShare, fallShare;
      int lights;  // along its long side
      glm::vec3 ray{0.0f, -1.0f, 0.0f};  // its beam's own way down (look 003: towards its own painted window; else the key's)
    };
    std::vector<Opening> openings;
    const glm::vec2 rayFlat{ray.x, ray.z};
    const bool own = !in.placed.empty();
    for (size_t n = 0; n < found->second.size(); ++n) {
      const Hole& h = found->second[n];
      const Inputs::Placed* placed = own && n < in.placed.size() ? &in.placed[n] : nullptr;
      if (own && (!placed || !placed->on)) continue;
      const glm::vec2 c = placed ? placed->centre : in.cell(h.col, h.row);
      const size_t first = openings.size();
      const float r = std::max(h.radius * width_, 0.1f);
      switch (h.type) {
        case Oculus: openings.push_back({c, r, r, 0.0f, roofGate, 1.0f, 1}); break;
        case Collapse: openings.push_back({c, r, 0.72f * r, hash(static_cast<float>(h.col * 31 + h.row)) * 3.14159f, roofGate, 1.0f, 1}); break;
        case Crack: openings.push_back({c, r, 0.5f * h.length * width_, h.angle, roofGate, 0.25f, 3}); break;
        case Grate:
          for (int k = -1; k <= 1; ++k) {
            const glm::vec2 side{std::cos(h.angle), std::sin(h.angle)};
            openings.push_back({c + side * (0.6f * r * static_cast<float>(k)), 0.17f * r, (k == 0 ? 0.95f : 0.75f) * r, h.angle, roofGate, 0.7f, 2});
          }
          break;
        case Slit: {
          // high in a wall: only a low sun or moon on its outer side reaches in
          const glm::vec2 inward{std::cos(h.inward), std::sin(h.inward)};
          const float facing = glm::smoothstep(0.1f, 0.6f, glm::dot(glm::length(rayFlat) > 1e-4f ? glm::normalize(rayFlat) : inward, inward));
          openings.push_back({c, r, 0.5f * h.length * width_, h.inward, slitGate * facing, 0.0f, 2});
          break;
        }
      }
      const glm::vec3 holeRay = placed && glm::dot(placed->ray, placed->ray) > 0.25f ? glm::normalize(placed->ray) : ray;
      for (size_t k = first; k < openings.size(); ++k) openings[k].ray = holeRay;
    }
    // (placed holes carry a third float4 each, their own ray: 10 fit the record)
    const size_t most = static_cast<size_t>(own ? kMaxPlaced : kMaxHoles);
    if (openings.size() > most) openings.resize(most);
    s.holes = static_cast<int>(openings.size());

    // The lights: each opening's beam along the key's ray and the sky's light straight down, shown at a fixed strength on screen
    // (their candela over the frame's exposure, as the windows' and the fires' are), their cones sized so the patch on the floor
    // is the hole's own; on the high tier the lit floor's weak light back into the room.
    const float exposure = std::max(in.exposure, 1e-9f);
    const float top = in.ceilingY - 0.3f, height = std::max(top - in.floorY, 0.5f);
    const auto cone = [&](glm::vec3 at, glm::vec3 along, float radius, float reach, glm::vec3 colour, float level) {
      LocalLight l;
      l.position = at;
      l.range = reach * 1.45f + 1.5f;
      l.decay = 2.0f;
      l.facing = along;
      const float c = reach / std::sqrt(reach * reach + radius * radius);
      l.behind = -std::clamp(std::log(0.5f) / std::log(std::min(c, 0.9999f)), 2.0f, 95.0f);
      const float ratio = reach / l.range, window = 1.0f - ratio * ratio * ratio * ratio;
      l.color = colour * (level * (reach * reach + 0.25f) / std::max(window * window, 0.05f) / exposure);
      s.lights.push_back(l);
    };
    for (const Opening& o : openings) {
      const glm::vec2 longSide{-std::sin(o.turn), std::cos(o.turn)};
      const float radius = o.lights > 1 ? std::max(1.6f * o.a, 0.4f) : std::max(std::sqrt(o.a * o.b), 0.35f);
      for (int k = 0; k < o.lights; ++k) {
        const float along = o.lights > 1 ? (static_cast<float>(k) / static_cast<float>(o.lights - 1) * 2.0f - 1.0f) * 0.62f * o.b : 0.0f;
        const glm::vec2 xz = o.centre + longSide * along;
        const glm::vec3 at{xz.x, top, xz.y};
        const float keyHere = strength_ * keyLevel * o.keyShare;
        const float reach = height / std::max(-o.ray.y, 0.05f);
        if (keyHere > 0.004f && !in.realKey) cone(at, o.ray, radius, reach, keyColour, keyHere);
        const float skyHere = strength_ * skyLevel * (o.fallShare > 0.0f ? 1.0f : 0.35f);
        if (skyHere > 0.004f) cone(at, glm::vec3(0.0f, -1.0f, 0.0f), 1.5f * radius, height, skyColour, skyHere);
        if ((q.bounce || in.realKey) && k == o.lights / 2 && keyHere > 0.05f) {
          LocalLight b;
          b.position = glm::vec3(at.x + o.ray.x * reach, in.floorY + 0.7f, at.z + o.ray.z * reach);
          b.range = bounceRange_;
          b.decay = 2.0f;
          b.color = keyColour * glm::vec3(0.78f, 0.74f, 0.70f) * (keyHere * bounceStrength_ * (1.5f * 1.5f + 0.25f) / exposure);
          s.lights.push_back(b);
        }
        // Look 003, the patch's light into the room around it: a light over the patch's centre, shining every way, so the floor,
        // the pieces and the units AROUND the patch are lit too, fading out with the distance (never only where the beam lands).
        // `share`: its light on the floor at the patch's rim, as a share of the patch's own. Inside the room: under the room's
        // top (a light above it is outside the room and lights nothing in it; the first 003 stood at 3 radii, over the roof,
        // and lit nothing: capture of 2026-12-10 7:06 PM).
        const float spillHere = spillShare_ * in.patchStrength * keyLevel * o.keyShare;
        if (in.realKey && k == o.lights / 2 && spillHere > 0.004f) {
          const float rim = std::max(std::sqrt(o.a * o.b), 0.35f);
          float up = spillHeight_ * rim;
          if (in.roomTop > in.floorY + 1.0f) up = std::min(up, in.roomTop - in.floorY - 0.5f);
          LocalLight l;
          l.position = glm::vec3(at.x + o.ray.x * reach, in.floorY + up, at.z + o.ray.z * reach);
          l.range = std::max(spillReach_ * rim, 1.5f * up);
          l.decay = 2.0f;
          const float d2 = rim * rim + up * up, ratio2 = d2 / (l.range * l.range), window = 1.0f - ratio2 * ratio2;
          l.color = keyColour * (spillHere * (d2 + 0.25f) * std::sqrt(d2) / (up * std::max(window * window, 0.05f)) / exposure);
          s.lights.push_back(l);
        }
      }
    }

    // The record.
    Renderer::CryptLight& g = s.gpu;
    g.enabled = true;
    g.air = q.air;
    g.quality = static_cast<uint32_t>(std::clamp(in.quality, 0, 2));
    g.p[kTint] = glm::vec4(s.tint, 0.0f);
    g.p[kPaint] = glm::vec4(lumFrom_, std::max(lumTo_, lumFrom_ + 0.01f), std::max(warmCut_, 0.001f), std::sin(glm::radians(fromDegrees_)));
    g.p[kRay] = glm::vec4(ray, air_ * keyLevel);
    g.p[kBeam] = glm::vec4(keyColour, dustAmount_ * q.dust * (1.0f + windDust_ * std::clamp(in.wind, 0.0f, 1.0f)));
    g.p[kRoom] = glm::vec4(in.floorY, in.ceilingY, std::max(std::sin(glm::radians(fromDegrees_ + fadeDegrees_)) - std::sin(glm::radians(fromDegrees_)), 1e-3f),
                           static_cast<float>(openings.size()));
    const bool snowing = in.snow > in.rain;
    const float fall = q.precipitation ? (snowing ? in.snow * snow_ : in.rain * rain_) : 0.0f;
    const glm::vec2 lean = in.windDirection * (std::clamp(in.wind, 0.0f, 1.0f) * (snowing ? 0.5f : 0.18f));
    g.p[kFall] = glm::vec4(fall > 0.001f ? (snowing ? 2.0f : 1.0f) : 0.0f, std::clamp(fall, 0.0f, 1.5f), lean.x, lean.y);
    // (what falls is seen by the light that comes down with it)
    g.p[kFallColor] = glm::vec4((snowing ? snowColor_ : rainColor_) * std::max(tintLevel, 0.03f), snowing ? snowSpeed_ : rainSpeed_);
    g.p[kSky] = glm::vec4(skyColour * (air_ * skyLevel), 1.35f);
    g.p[9] = glm::vec4(topFade_, own ? 1.0f : 0.0f, 0.0f, 0.0f);  // y: every hole carries a third float4, its own ray
    g.p[kDust] = glm::vec4(std::max(dustSize_, 0.05f), dustDrift_, static_cast<float>(q.dustSteps), q.streaks ? streaks_ : 0.0f);
    const size_t stride = own ? 3 : 2;
    for (size_t i = 0; i < openings.size(); ++i) {
      const Opening& o = openings[i];
      g.p[kHoles + stride * i] = glm::vec4(o.centre.x, o.centre.y, 1.0f / std::max(o.a, 0.05f), 1.0f / std::max(o.b, 0.05f));
      g.p[kHoles + stride * i + 1] = glm::vec4(std::cos(o.turn), std::sin(o.turn), o.keyShare, o.fallShare);
      if (own) g.p[kHoles + stride * i + 2] = glm::vec4(o.ray, 0.0f);
    }
    s.on = true;
    return s;
  }

 private:
  enum Type { Oculus, Collapse, Crack, Grate, Slit };
  struct Hole {
    Type type = Oculus;
    int col = 0, row = 0;
    float radius = 1.0f, length = 2.0f, angle = 0.0f, inward = 0.0f;
  };
  struct Tier {
    bool air = true, bounce = true, streaks = true, precipitation = true;
    float dust = 1.0f;
    int dustSteps = 4;
  };
  static float hash(float v) {
    const float s = std::sin(v * 127.1f + 311.7f) * 43758.5453f;
    return s - std::floor(s);
  }

  bool loaded_ = false, enabled_ = true;
  std::map<std::string, std::vector<Hole>> maps_;
  std::array<Tier, 3> tiers_{Tier{false, false, false, false, 0.0f, 0}, Tier{true, false, false, false, 0.5f, 2}, Tier{}};
  float lumFrom_ = 0.20f, lumTo_ = 0.40f, warmCut_ = 0.12f, fromDegrees_ = -2.0f, fadeDegrees_ = 1.5f;
  glm::vec3 noon_{1.0f}, dawn_{1.0f, 0.74f, 0.72f}, dusk_{1.0f, 0.68f, 0.38f}, twilight_{0.52f, 0.58f, 0.82f}, moon_{0.62f, 0.72f, 1.0f},
      stars_{0.50f, 0.58f, 0.85f}, overcast_{0.80f, 0.82f, 0.86f}, lightning_{0.85f, 0.90f, 1.0f};
  float lowSunDegrees_ = 30.0f, lowSunLevel_ = 0.55f, twilightLevel_ = 0.16f, moonLevel_ = 0.26f, starLevel_ = 0.045f, overcastLevel_ = 0.50f,
        lightningLevel_ = 1.6f;
  float topFade_ = 0.0f;  // look 002: the share of the beam, from its top, over which it fades in (0 = none, as 001)
  float strength_ = 7.0f, width_ = 1.0f, air_ = 0.085f, skyShare_ = 0.22f, minDegrees_ = 5.0f, fullDegrees_ = 16.0f, frestaFrom_ = 2.0f,
        frestaTo_ = 32.0f, streaks_ = 0.45f;
  float dustAmount_ = 1.0f, dustSize_ = 0.30f, dustDrift_ = 0.05f;
  float bounceStrength_ = 0.07f, bounceRange_ = 6.0f;
  // Look 003, "spill": share 0 = none (001, 002). height: the light's height over the floor, x the hole's radius (never over the
  // room's top); reach: its range, x the hole's radius.
  float spillShare_ = 0.0f, spillHeight_ = 0.9f, spillReach_ = 4.5f;
  float fill_ = 1.0f;
  float cloudPass_ = 0.75f, cloudSeconds_ = 11.0f, overcastBeam_ = 0.14f, overcastSky_ = 2.2f;
  float rain_ = 1.0f, rainSpeed_ = 11.0f, snow_ = 1.0f, snowSpeed_ = 1.1f, windDust_ = 1.5f, rainDim_ = 0.30f;
  glm::vec3 rainColor_{0.60f, 0.66f, 0.78f}, snowColor_{0.92f, 0.95f, 1.0f};
};

}  // namespace ember
