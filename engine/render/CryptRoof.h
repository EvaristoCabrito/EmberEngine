#pragma once

// Luz da cripta, look 002 (the user's spec of 2026-12-10): the closed room's ceiling as a shadow-only slab with the holes cut out,
// so the game's real directional light (sun by day, moon by night) lights a patch on the floor with each hole's shape and units
// and objects cast their normal shadows inside it. One record per hole in content/crypt/crypt-002.json "maps" (the ceiling's
// profile); this file reads the "roof" block and the same hole records and builds the slab's triangles. The hour's colour and
// level, the weather and the painted bright points come from CryptLightSystem (render/CryptLight.h) loaded from the same file.
//
// Stage (a): the light and the patch only (roof.shaft 0: no beam; no dust). looks/crypt/README.md.

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <string>
#include <vector>

#include <glm/glm.hpp>
#include <nlohmann/json.hpp>

#include "core/Log.h"

namespace ember {

struct CryptRoofLook {
  // A hole in the ceiling's plane: an ellipse (radii along and across `angle`, radians from +x towards +z).
  struct Opening {
    glm::vec2 centre{0.0f};
    float along = 1.0f, across = 1.0f, angle = 0.0f;
  };
  struct HoleRecord {
    std::string type = "oculo";
    int col = 0, row = 0;
    float radius = 1.0f, length = 2.0f, angle = 0.0f;
    // Look 003: the hole's own painted window (u, v in the picture, 0..1) and whether the record names the hexagon its light lands
    // on. A hole with a window and no hexagon lands where the painting puts it (the stage: the first hole's hexagon + the painted
    // vault's layout).
    bool hasCell = true, hasWindow = false;
    float u = 0.5f, v = 0.5f;
  };

  bool enabled = false;
  float strength = 9.0f;          // the patch's light at noon, clear sky (display units)
  float ceilingHeight = 6.0f;     // the slab above the floor
  float minDegrees = 5.0f, fullDegrees = 16.0f;  // the key fades in between these real altitudes
  float flattestDegrees = 22.0f;  // the ray never lies flatter than this
  float shaft = 0.0f;             // the atmosphere's share of this light; 0 = the beam is the look's own (crypt001.hlsl CSAir)
  float keyFloor = 0.15f;         // the least the light ever falls to, as a share of noon (it may darken, it never goes out)
  float beamHeight = 45.0f;       // how far up the visible beam runs towards the painted window, world units above the floor
  float vaultHeight = 36.0f;      // look 003: the painted vault's height over the floor, world units: how far apart its holes' patches land
  std::string look = "002";
  std::map<std::string, std::vector<HoleRecord>> maps;
  // The painted window the light comes out of, per map and per painting (image file): its place in the picture, 0..1.
  struct Source {
    float u = 0.5f, v = 0.5f;
  };
  std::map<std::string, std::map<std::string, Source>> sources;

  bool load(const std::string& file) {
    std::ifstream in(std::filesystem::path{file});
    if (!in) {
      logInfo("crypt roof: {} not found, its look stays off", file);
      return false;
    }
    const nlohmann::json j = nlohmann::json::parse(in, nullptr, false, true);
    if (j.is_discarded() || !j.is_object()) {
      logInfo("crypt roof: {} is not valid JSON, its look stays off", file);
      return false;
    }
    const auto num = [](const nlohmann::json& o, const char* key, float fallback) {
      const auto it = o.find(key);
      return it != o.end() && it->is_number() ? it->get<float>() : fallback;
    };
    if (const auto r = j.find("roof"); r != j.end() && r->is_object()) {
      strength = std::max(num(*r, "strength", strength), 0.0f);
      ceilingHeight = std::clamp(num(*r, "ceilingHeight", ceilingHeight), 2.0f, 40.0f);
      minDegrees = num(*r, "minDegrees", minDegrees), fullDegrees = num(*r, "fullDegrees", fullDegrees);
      flattestDegrees = std::clamp(num(*r, "flattestDegrees", flattestDegrees), 5.0f, 85.0f);
      shaft = std::max(num(*r, "shaft", shaft), 0.0f);
      beamHeight = std::clamp(num(*r, "beamHeight", beamHeight), 4.0f, 200.0f);
      keyFloor = std::clamp(num(*r, "keyFloor", keyFloor), 0.0f, 1.0f);
      vaultHeight = std::clamp(num(*r, "vaultHeight", vaultHeight), 4.0f, 200.0f);
    }
    look = j.value("look", look);
    maps.clear();
    sources.clear();
    size_t count = 0;
    if (const auto m = j.find("maps"); m != j.end() && m->is_object())
      for (auto it = m->begin(); it != m->end(); ++it) {
        if (!it->is_object()) continue;
        std::vector<HoleRecord> holes;
        if (const auto h = it->find("holes"); h != it->end() && h->is_array())
          for (const nlohmann::json& e : *h) {
            if (!e.is_object()) continue;
            HoleRecord hole;
            hole.type = e.value("type", std::string("oculo"));
            hole.col = e.value("col", 0), hole.row = e.value("row", 0);
            hole.radius = std::max(num(e, "radius", 1.0f), 0.05f), hole.length = std::max(num(e, "length", 2.0f), 0.1f);
            hole.angle = glm::radians(num(e, "angle", 0.0f));
            hole.hasCell = e.contains("col") && e.contains("row");
            hole.hasWindow = e.contains("u") && e.contains("v");
            hole.u = num(e, "u", 0.5f), hole.v = num(e, "v", 0.5f);
            holes.push_back(hole);
          }
        count += holes.size();
        if (const auto s = it->find("sources"); s != it->end() && s->is_object())
          for (auto p = s->begin(); p != s->end(); ++p)
            if (p->is_object()) sources[it.key()][p.key()] = {num(*p, "u", 0.5f), num(*p, "v", 0.5f)};
        if (!holes.empty()) maps[it.key()] = std::move(holes);
      }
    enabled = j.value("enabled", true) && !maps.empty();
    logInfo("crypt roof: look {} loaded, {} maps, {} holes, stage {}, {}", look, maps.size(), count, j.value("stage", std::string("?")), enabled ? "on" : "off");
    return true;
  }

  bool has(const std::string& map) const { return enabled && maps.count(map) != 0; }

  // The painted window of `map` in the painting now shown (its name may carry a "#variant"); null when this painting has none.
  const Source* source(const std::string& map, const std::string& painting) const {
    const auto m = sources.find(map);
    if (m == sources.end()) return nullptr;
    const auto p = m->second.find(painting.substr(0, painting.find('#')));
    return p == m->second.end() ? nullptr : &p->second;
  }

  const std::vector<HoleRecord>* holes(const std::string& map) const {
    const auto it = maps.find(map);
    return it == maps.end() ? nullptr : &it->second;
  }

  // One hole record as ellipses in the ceiling's plane about `c` (its centre, relative to the slab's origin), the shapes
  // CryptLightSystem gives its beams. A lateral slit ("fresta") is not in the roof and gives none; a grate is three parallel slits; a
  // collapse an uneven oval.
  static void append(std::vector<Opening>& out, const HoleRecord& h, glm::vec2 c) {
    const float r = std::max(h.radius, 0.1f);
    if (h.type == "oculo") out.push_back({c, r, r, 0.0f});
    else if (h.type == "desabamento") {
      const float seed = std::sin(static_cast<float>(h.col * 31 + h.row) * 127.1f + 311.7f) * 43758.5453f;  // CryptLightSystem::hash
      out.push_back({c, r, 0.72f * r, (seed - std::floor(seed)) * 3.14159f});
    } else if (h.type == "rachadura") out.push_back({c, r, 0.5f * h.length, h.angle});
    else if (h.type == "grade") {
      const glm::vec2 side{std::cos(h.angle), std::sin(h.angle)};
      for (int k = -1; k <= 1; ++k) out.push_back({c + side * (0.6f * r * static_cast<float>(k)), 0.17f * r, (k == 0 ? 0.95f : 0.75f) * r, h.angle});
    }
  }

  // The slab: the square of half-side `half` about the origin with the openings cut out, as triangles (x, z; three points each).
  // Thin strips across z between every opening's own slices: inside an opening's range each strip is cut by its chord at both
  // edges, so the hole's rim is the ellipse itself (48 slices), not a staircase.
  static std::vector<glm::vec2> slab(const std::vector<Opening>& holes, float half) {
    struct Span { float z0, z1; };
    const auto reach = [](const Opening& o) {
      const float c = std::cos(o.angle), s = std::sin(o.angle);
      return std::sqrt(o.along * o.along * s * s + o.across * o.across * c * c);
    };
    // The opening's chord along x at depth z: false when the line misses it.
    const auto chord = [](const Opening& o, float z, float& left, float& right) {
      const float c = std::cos(o.angle), s = std::sin(o.angle), dz = z - o.centre.y;
      const float ia = 1.0f / (o.along * o.along), ib = 1.0f / (o.across * o.across);
      const float A = c * c * ia + s * s * ib, B = 2.0f * dz * c * s * (ia - ib), C = dz * dz * (s * s * ia + c * c * ib) - 1.0f;
      const float disc = B * B - 4.0f * A * C;
      if (disc < -1e-4f) return false;
      const float root = std::sqrt(std::max(disc, 0.0f));
      left = o.centre.x + (-B - root) / (2.0f * A), right = o.centre.x + (-B + root) / (2.0f * A);
      return true;
    };
    std::vector<float> cuts{-half, half};
    constexpr int kSlices = 48;
    for (const Opening& o : holes) {
      const float r = reach(o);
      for (int i = 0; i <= kSlices; ++i) {
        const float z = o.centre.y - r + 2.0f * r * static_cast<float>(i) / static_cast<float>(kSlices);
        if (z > -half && z < half) cuts.push_back(z);
      }
    }
    std::sort(cuts.begin(), cuts.end());
    std::vector<glm::vec2> triangles;
    const auto quad = [&](glm::vec2 a0, glm::vec2 b0, glm::vec2 a1, glm::vec2 b1) {  // a0..b0 on the near edge, a1..b1 on the far one
      if (b0.x - a0.x < 1e-5f && b1.x - a1.x < 1e-5f) return;
      triangles.insert(triangles.end(), {a0, b0, b1, a0, b1, a1});
    };
    for (size_t i = 0; i + 1 < cuts.size(); ++i) {
      const float z0 = cuts[i], z1 = cuts[i + 1];
      if (z1 - z0 < 1e-5f) continue;
      struct Cut { float l0, r0, l1, r1; };
      std::vector<Cut> cut;
      const float zm = 0.5f * (z0 + z1);
      for (const Opening& o : holes) {
        float lm, rm;
        if (!chord(o, zm, lm, rm)) continue;  // this strip is outside the opening
        Cut k{lm, rm, lm, rm};
        float l, r;
        if (chord(o, z0, l, r)) k.l0 = l, k.r0 = r; else k.l0 = k.r0 = 0.5f * (lm + rm);
        if (chord(o, z1, l, r)) k.l1 = l, k.r1 = r; else k.l1 = k.r1 = 0.5f * (lm + rm);
        cut.push_back(k);
      }
      std::sort(cut.begin(), cut.end(), [](const Cut& a, const Cut& b) { return a.l0 + a.l1 < b.l0 + b.l1; });
      float x0 = -half, x1 = -half;  // the solid part's left edge on each side of the strip
      for (const Cut& k : cut) {
        const float l0 = std::clamp(k.l0, x0, half), l1 = std::clamp(k.l1, x1, half);
        quad({x0, z0}, {l0, z0}, {x1, z1}, {l1, z1});
        x0 = std::clamp(k.r0, l0, half), x1 = std::clamp(k.r1, l1, half);
      }
      quad({x0, z0}, {half, z0}, {x1, z1}, {half, z1});
    }
    return triangles;
  }
};

}  // namespace ember
