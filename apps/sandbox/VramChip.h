#pragma once

// The video card's memory, discreet at the top of every screen (the user, 2026-12-10: "ele me mostrar quanto eu to usando de quanto
// tem disponivel em números precisos e não porcentagens, eu quero poder fechar e abrir esse botão. ele deve ser discreto no topo da
// tela, ele pode ser até uma opção para os jogadores ativarem ou desligarem nas opções"). A small chip: closed it reads "VRAM"; a
// click opens it to the megabytes the game holds on the card, of the budget the driver gives it (other programs counted), and what
// is left. Opções > Gráficos > "Memória da placa de vídeo no topo" takes it off the screen (GamePrefs::vramChip; open or closed is
// GamePrefs::vramChipOpen). Drawn by main.cpp's Services::frame, over every stage.

#include <algorithm>
#include <cstdint>
#include <map>
#include <string>
#include <utility>

#include <imgui.h>
#include <imgui_internal.h>

#include "GamePrefs.h"
#include "rhi/VulkanContext.h"

namespace ember {

// 5812 -> "5.812" (pt) / "5,812" (en)
inline std::string vramChipThousands(uint64_t value) {
  std::string digits = std::to_string(value);
  const char separator = uiEnglish() ? ',' : '.';
  for (int at = static_cast<int>(digits.size()) - 3; at > 0; at -= 3) digits.insert(static_cast<size_t>(at), 1, separator);
  return digits;
}

// Call right after Begin: once the player has dragged the current window and let go, its place is saved (GamePrefs::windows).
inline void keepDraggedWindow(const char* name) {
  static std::map<std::string, bool> dragging;
  bool& was = dragging[name];
  if (GImGui->MovingWindow == ImGui::GetCurrentWindow()) was = true;
  if (was && !ImGui::IsMouseDown(ImGuiMouseButton_Left)) {
    const ImVec2 at = ImGui::GetWindowPos();
    keepWindowAt(name, at.x, at.y, false);
    was = false;
  }
}

// Set by the battle map's turn plate on every frame of a fight (MapStage drawTurnPlate): the chip shows only in combat (the user,
// 2026-12-11: "E SÓ NO COMBATE PARA EU TER IDEIA DO ORÇAMENTO"). drawVramChip clears it each frame.
inline bool& vramChipInCombat() {
  static bool inCombat = false;
  return inCombat;
}

// The sprite quality the fight is really drawing, set by the battle map every frame next to vramChipInCombat (the user, 2026-12-14:
// "eu preciso saber em qual eu estou rodando senao eu nunca vou saber como sao os graficos"): "Personagens Alta · ..." and, when the
// card was short and the game fell back, "Alta -> Cinemática Leve" for that group; fallbackActive makes the closed chip say so too.
inline std::string& vramChipArt() {
  static std::string art;
  return art;
}
inline bool& vramChipFallback() {
  static bool active = false;
  return active;
}

inline void drawVramChip(const VulkanContext& context) {
  GamePrefs& prefs = gamePrefs();
  // 2026-12-14: shown on every screen while the Choices checkbox "Video card memory (VRAM)" is ticked, hidden when it is not (the
  // user: "só visivel quando eu ligar no choices"); the combat flag is only cleared here, it no longer gates the chip.
  std::exchange(vramChipInCombat(), false);
  if (!prefs.vramChip) return;
  // Read twice a second: the driver's numbers move slowly, and a figure that flickers every frame cannot be read.
  static GpuMemoryBudget memory;
  static double readAt = -1.0;
  if (readAt < 0.0 || ImGui::GetTime() - readAt > 0.5) memory = gpuMemoryBudget(context), readAt = ImGui::GetTime();
  constexpr uint64_t kMb = 1024ull * 1024ull;
  const uint64_t used = (memory.used + kMb / 2) / kMb, budget = (memory.budget + kMb / 2) / kMb;
  const uint64_t left = budget > used ? budget - used : 0;
  const std::string text = !prefs.vramChipOpen ? std::string("VRAM") + (vramChipFallback() ? tr("  ·  FALLBACK", "  ·  FALLBACK") : std::string())
                                               : "VRAM " + vramChipThousands(used) + " / " + vramChipThousands(budget) + " MB  ·  " +
                                                     tr("livre", "free") + " " + vramChipThousands(left) + " MB" +
                                                     (vramChipArt().empty() ? std::string() : "  ·  " + vramChipArt());
  const ImGuiIO& io = ImGui::GetIO();
  // Dragged anywhere with the mouse, the place kept between games (the user, 2026-12-10: "I need to be able to move around all GPU
  // stats"); a plain click still opens and closes it.
  if (float x = 0.0f, y = 0.0f; savedWindowAt("vramChip", io.DisplaySize.x, io.DisplaySize.y, x, y)) ImGui::SetNextWindowPos({x, y}, ImGuiCond_Appearing);
  else ImGui::SetNextWindowPos({io.DisplaySize.x * 0.5f, 3.0f}, ImGuiCond_Appearing, {0.5f, 0.0f});
  ImGui::SetNextWindowBgAlpha(0.45f);
  ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, {9.0f, 2.0f});
  ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 6.0f);
  ImGui::PushStyleVar(ImGuiStyleVar_WindowBorderSize, 0.0f);
  ImGui::PushStyleVar(ImGuiStyleVar_WindowMinSize, {8.0f, 8.0f});
  if (ImGui::Begin("##vramchip", nullptr,
                   ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoSavedSettings |
                       ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoNav)) {
    keepDraggedWindow("vramChip");
    // (the budget's last tenth in red: past it the driver starts moving memory out of the card)
    const bool tight = memory.budget != 0 && memory.used * 10 > memory.budget * 9;
    const bool hovered = ImGui::IsWindowHovered();
    ImGui::PushStyleColor(ImGuiCol_Text, tight ? ImVec4(1.0f, 0.43f, 0.35f, 1.0f) : ImVec4(1.0f, 1.0f, 1.0f, hovered ? 0.95f : 0.62f));
    ImGui::TextUnformatted(text.c_str());
    ImGui::PopStyleColor();
    // its X: off again (Opções > Gráficos > Memória da placa de vídeo turns it back on)
    ImGui::SameLine(0.0f, 10.0f);
    ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(0.0f, 0.0f, 0.0f, 0.0f));
    ImGui::PushStyleVar(ImGuiStyleVar_FramePadding, {3.0f, 0.0f});
    const bool closed = ImGui::SmallButton("x##vramchipclose");
    const bool onClose = ImGui::IsItemHovered();
    ImGui::PopStyleVar();
    ImGui::PopStyleColor();
    if (closed) prefs.vramChip = false, prefs.save();
    if (hovered && !onClose && !closed) {
      ImGui::SetTooltip("%s", tr("Memória da placa de vídeo: o que o jogo usa / o que a placa tem para ele. Clique para abrir ou fechar.",
                                 "Video card memory: what the game uses / what the card has for it. Click to open or close.")
                                  .c_str());
      // a click, not the end of a drag
      const ImVec2 moved = ImGui::GetMouseDragDelta(ImGuiMouseButton_Left, 0.0f);
      if (ImGui::IsMouseReleased(ImGuiMouseButton_Left) && moved.x * moved.x + moved.y * moved.y < 16.0f)
        prefs.vramChipOpen = !prefs.vramChipOpen, prefs.save();
    }
    // 2026-12-14: the whole line always inside the screen (the user: "NAO E O BOTAO, É A INFORMAÇÃO": at a dragged place near the
    // right edge the quality text ran off the screen, "Pers. Alta -> Cinemática L..."); the window is pulled back by what sticks out.
    const ImVec2 at = ImGui::GetWindowPos(), size = ImGui::GetWindowSize();
    const ImVec2 fit{std::clamp(at.x, 0.0f, std::max(0.0f, io.DisplaySize.x - size.x)), std::clamp(at.y, 0.0f, std::max(0.0f, io.DisplaySize.y - size.y))};
    if (fit.x != at.x || fit.y != at.y) ImGui::SetWindowPos(fit);
  }
  ImGui::End();
  ImGui::PopStyleVar(4);
}

}  // namespace ember
