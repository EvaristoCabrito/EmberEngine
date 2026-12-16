#pragma once

#include <algorithm>
#include <climits>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <span>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include "core/Log.h"

namespace ember {

// The scenery's streaming cells (the user's specs of 2026-12-10: "sistema de streaming de cenário", stage a, "divisão em chunks +
// overlay de debug"; then "sistema de streaming no modelo World Partition + texture streaming", this file's stage b: the grid, the
// per-object flag and the streaming sources): the board cut into cells of cellHexes x cellHexes hexes.
// The game's rules never read this (the spec's central rule: "a lógica do jogo fica sempre carregada, e só o visual entra e sai da
// memória"): the hex grid, the paths, the line of sight, the units and the fog live whole in memory on every map. A cell only
// groups what is DRAWN on its hexes (the placed pieces flagged as spatial; its far version in the later stage), so that it comes
// and goes as one. One system: every map, every mode, the same cells and the same sources.
inline constexpr int kChunkHexes = 16;  // the cell's side when content/streaming.json does not say

// content/streaming.json. The spec's numbers: "tamanho configurável, inicial = 16x16 hexes", "alcance de carga configurável
// (inicial = 2 células em volta de cada fonte)", "alcance de descarga = alcance de carga + 1 célula (histerese)", "fade de dither
// de 0,25 s".
struct StreamingConfig {
  int cellHexes = kChunkHexes;
  int loadRange = 2;
  float fadeSeconds = 0.25f;
  int unloadRange() const { return loadRange + 1; }

  bool load(const std::string& file) {
    std::ifstream in(std::filesystem::path{file});
    if (!in) {
      logInfo("streaming: {} not found, cells of {} hexes, load range {}", file, cellHexes, loadRange);
      return false;
    }
    const nlohmann::json j = nlohmann::json::parse(in, nullptr, false, true);
    if (j.is_discarded() || !j.is_object()) {
      logInfo("streaming: {} is not valid JSON, cells of {} hexes, load range {}", file, cellHexes, loadRange);
      return false;
    }
    cellHexes = std::clamp(j.value("cellHexes", cellHexes), 4, 256);
    loadRange = std::clamp(j.value("loadRange", loadRange), 0, 64);
    fadeSeconds = std::clamp(j.value("fadeSeconds", fadeSeconds), 0.01f, 5.0f);
    return true;
  }
};

// What a cell shows on the debug overlay. Hlod waits for the far versions (the spec's item 4, a later stage). Partial: a loaded
// cell some of whose meshes the card has no room for.
enum class ChunkState : uint8_t { Unloaded, Queued, Loading, Hlod, Complete, Partial };

// Where a cell stands. Loading: wanted, its meshes being read; none of its pieces is drawn until all of them are on the GPU, so
// it enters whole. FadingIn / FadingOut: drawn, its pieces dithered by `shown` (the spec: "sem objeto surgindo de repente").
enum class CellPhase : uint8_t { Unloaded, Loading, FadingIn, Loaded, FadingOut };

struct MapChunk {
  int cx = 0, cz = 0;                  // its column and row among the cells
  int c0 = 0, r0 = 0, c1 = 0, r1 = 0;  // its hexes, inclusive
  uint32_t pieces = 0;                 // the spatial pieces anchored on its hexes
  std::vector<uint32_t> meshes;        // the distinct meshes those pieces draw (MeshId)
  CellPhase phase = CellPhase::Unloaded;
  float shown = 0.0f;                  // 0 gone .. 1 whole (FadingIn / FadingOut)
  int distance = INT_MAX;              // cells to the nearest streaming source, the last time it was measured
};

// How many of a cell's meshes stand where in the streamer (render/MeshScene.h MeshScene::residency).
struct ChunkCount {
  uint32_t absent = 0, queued = 0, loading = 0, resident = 0, failed = 0;
};

// A cell's colour on the overlay, from its phase and its meshes. A mesh whose file is missing counts for nothing: it never comes.
inline ChunkState chunkState(const MapChunk& k, const ChunkCount& n) {
  if (k.phase == CellPhase::Unloaded) return ChunkState::Unloaded;
  if (n.loading) return ChunkState::Loading;
  if (n.queued || k.phase == CellPhase::Loading) return ChunkState::Queued;
  return n.absent ? ChunkState::Partial : ChunkState::Complete;
}

// A streaming source: a hex. The spec's item 3: the camera's focus (always), the selected unit, the destination of a movement or
// a teleport (there before the camera arrives). A cell within the load range of any source stays loaded.
struct StreamSource {
  int c = 0, r = 0;
};

class MapChunks {
 public:
  // The cells of a board of cols x rows hexes; the last column and row of cells take what is left.
  void build(int cols, int rows, int cellHexes = kChunkHexes) {
    cols_ = std::max(cols, 0), rows_ = std::max(rows, 0), cell_ = std::max(cellHexes, 1);
    nx_ = (cols_ + cell_ - 1) / cell_, nz_ = (rows_ + cell_ - 1) / cell_;
    chunks_.assign(static_cast<size_t>(nx_) * static_cast<size_t>(nz_), {});
    for (int z = 0; z < nz_; ++z)
      for (int x = 0; x < nx_; ++x) {
        MapChunk& k = chunks_[static_cast<size_t>(z) * static_cast<size_t>(nx_) + static_cast<size_t>(x)];
        k.cx = x, k.cz = z;
        k.c0 = x * cell_, k.r0 = z * cell_;
        k.c1 = std::min(k.c0 + cell_, cols_) - 1, k.r1 = std::min(k.r0 + cell_, rows_) - 1;
      }
  }
  bool empty() const { return chunks_.empty(); }
  int hexCols() const { return cols_; }
  int hexRows() const { return rows_; }
  int cellHexes() const { return cell_; }
  const std::vector<MapChunk>& chunks() const { return chunks_; }
  // The cell of a hex. A piece standing past the board's edge belongs to the cell nearest to it.
  int at(int c, int r) const {
    if (chunks_.empty()) return -1;
    return std::clamp(r, 0, rows_ - 1) / cell_ * nx_ + std::clamp(c, 0, cols_ - 1) / cell_;
  }
  void clearPieces() {
    for (MapChunk& k : chunks_) k.pieces = 0, k.meshes.clear();
  }
  // A spatial piece anchored on hex (c, r), drawing `mesh`. Returns its cell.
  int addPiece(int c, int r, uint32_t mesh) {
    const int i = at(c, r);
    if (i < 0) return -1;
    MapChunk& k = chunks_[static_cast<size_t>(i)];
    ++k.pieces;
    if (std::find(k.meshes.begin(), k.meshes.end(), mesh) == k.meshes.end()) k.meshes.push_back(mesh);
    return i;
  }

  // A board just cut: the cells in range of a source start whole and the others unloaded, with no fade (the loading screen brings
  // the first ones; nothing is on show yet).
  void settle(std::span<const StreamSource> sources, const StreamingConfig& config) {
    measure(sources);
    for (MapChunk& k : chunks_) {
      const bool in = sources.empty() || k.distance <= config.loadRange;
      k.phase = in ? CellPhase::Loaded : CellPhase::Unloaded, k.shown = in ? 1.0f : 0.0f;
    }
  }

  // Once a frame. A cell within loadRange cells of a source loads; one farther than unloadRange leaves; in between it keeps what
  // it has (the hysteresis: a source walking along a cell's edge never makes it come and go). `resident(cell)`: all its meshes are
  // on the GPU. Returns true when some cell's phase or fade changed.
  template <class Resident>
  bool stream(std::span<const StreamSource> sources, float dt, const StreamingConfig& config, Resident&& resident) {
    if (sources.empty()) return false;
    measure(sources);
    const float step = dt / std::max(config.fadeSeconds, 0.01f);
    bool changed = false;
    for (MapChunk& k : chunks_) {
      const CellPhase before = k.phase;
      const float shownBefore = k.shown;
      const bool has = k.phase == CellPhase::Loading || k.phase == CellPhase::FadingIn || k.phase == CellPhase::Loaded;
      const bool want = k.distance <= config.loadRange || (k.distance <= config.unloadRange() && has);
      switch (k.phase) {
        case CellPhase::Unloaded:
          if (want) k.phase = CellPhase::Loading, k.shown = 0.0f;
          break;
        case CellPhase::Loading:
          if (!want) k.phase = CellPhase::Unloaded;
          else if (resident(k)) k.phase = CellPhase::FadingIn;
          break;
        case CellPhase::FadingIn:
          if (!want) k.phase = CellPhase::FadingOut;
          else if ((k.shown = std::min(k.shown + step, 1.0f)) >= 1.0f) k.phase = CellPhase::Loaded;
          break;
        case CellPhase::Loaded:
          k.shown = 1.0f;
          if (!want) k.phase = CellPhase::FadingOut;
          break;
        case CellPhase::FadingOut:
          if (want) k.phase = CellPhase::FadingIn;
          else if ((k.shown = std::max(k.shown - step, 0.0f)) <= 0.0f) k.phase = CellPhase::Unloaded;
          break;
      }
      changed = changed || k.phase != before || k.shown != shownBefore;
    }
    return changed;
  }

  // Every cell whole: the instance list is the placed list as it is.
  bool allWhole() const {
    return std::all_of(chunks_.begin(), chunks_.end(), [](const MapChunk& k) { return k.phase == CellPhase::Loaded; });
  }
  // Its meshes are wanted on the GPU (everything but unloaded).
  bool held(int cell) const { return valid(cell) && chunks_[static_cast<size_t>(cell)].phase != CellPhase::Unloaded; }
  // Its pieces are in the picture (whole or fading).
  bool drawn(int cell) const {
    if (!valid(cell)) return false;
    const CellPhase p = chunks_[static_cast<size_t>(cell)].phase;
    return p == CellPhase::FadingIn || p == CellPhase::Loaded || p == CellPhase::FadingOut;
  }
  // How far its pieces have faded, as the instance's fade bits take it: 0 whole .. 255 gone (render/MeshGpu.h kInstanceFadeShift).
  uint32_t fadeByte(int cell) const {
    if (!valid(cell)) return 0;
    const MapChunk& k = chunks_[static_cast<size_t>(cell)];
    if (k.phase != CellPhase::FadingIn && k.phase != CellPhase::FadingOut) return 0;
    return static_cast<uint32_t>(std::clamp((1.0f - k.shown) * 255.0f + 0.5f, 0.0f, 255.0f));
  }

 private:
  bool valid(int cell) const { return cell >= 0 && static_cast<size_t>(cell) < chunks_.size(); }
  // Each cell's distance to the nearest source, in cells ("2 células em volta de cada fonte": the square of cells round its own).
  void measure(std::span<const StreamSource> sources) {
    for (MapChunk& k : chunks_) {
      k.distance = INT_MAX;
      for (const StreamSource& s : sources) {
        const int sx = std::clamp(s.c, 0, std::max(cols_ - 1, 0)) / cell_, sz = std::clamp(s.r, 0, std::max(rows_ - 1, 0)) / cell_;
        k.distance = std::min(k.distance, std::max(std::abs(sx - k.cx), std::abs(sz - k.cz)));
      }
    }
  }

  int cols_ = 0, rows_ = 0, nx_ = 0, nz_ = 0, cell_ = kChunkHexes;
  std::vector<MapChunk> chunks_;
};

}  // namespace ember
