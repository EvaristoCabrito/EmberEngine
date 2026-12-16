#pragma once

#include <array>
#include <glm/glm.hpp>
#include "render/Camera.h"
#include "rhi/Image.h"

namespace ember {

class VulkanContext;
class Bindless;
class GpuTimer;

// Nuvens 002 = Nubis (Guerrilla Games; Schneider 2015 / 2017): volumetric clouds in a shell round the planet.
//   bake       once, the first frame the look is drawn (shaders/clouds002_bake.hlsl): the three tiling textures every density
//              read comes from. Shape 128^3, detail 32^3, weather 512^2, all RGBA8, linear + repeat.
//   CSMarch    every frame at half resolution (shaders/clouds002_raymarch.hlsl): in-scattering and transmittance, cut short by
//              the opaque scene's depth
//   CSResolve  half resolution (shaders/clouds002_resolve.hlsl): blended with last frame's through the previous view-projection,
//              the old sample clamped to this frame's 3 x 3 neighbours; two images take turns
//   CSUpsample to the screen's resolution, depth-aware; the sky composites it: sceneHDR * transmittance + inScattering
//              (atmosphere.hlsli skyBackground: after the sky, the stars and the moon, before the tone mapping)
// Nothing else of the frame changes: the world's lights, the exposure, the tone mapping, the bloom, the sprites and the
// moon are as they were.
class Clouds002 {
 public:
  // What can be changed while the game runs (Renderer::Clouds carries them; the cover, the grey and the wind are the ones
  // every cloud look shares).
  struct Params {
    float coverage = 0.32f;                  // global cover: 0 clear .. 1 overcast
    float extinction = 0.08f;                // density: extinction per metre inside a cloud
    float altMin = 1500.0f;                  // the layer's bottom, metres (world y)
    float altMax = 4500.0f;                  // its top
    glm::vec2 windDirection{1.0f, 0.0f};     // on x, z (unit length)
    float windSpeed = 20.0f;                 // metres per second
    float scattering = 1.0f;                 // scale of the light the cloud scatters from the sun and the moon
    float rain = 0.0f;                       // 0 fair weather .. 1 rain: thicker, greyer, flatter clouds with anvils
  };
  struct Output {
    uint32_t colour;  // sampled, full resolution: rgb in-scattering (raw), a transmittance
    glm::vec2 size;
  };
  Clouds002(VulkanContext&, Bindless&);
  ~Clouds002();
  // `sceneDepth`: the opaque scene's depth (sampled, reversed-Z, the screen's size) readable when record() runs; ~0u = none.
  Output prepare(VkCommandBuffer, uint32_t slot, const Camera&, glm::uvec2 framebuffer, const Params&, float time, uint32_t sceneDepth);
  void record(VkCommandBuffer, VkDeviceAddress frame, GpuTimer&);
  // The history is dropped (a resize, the look switched off): the next frame starts clean.
  void invalidate() { valid_ = false; }

 private:
  struct Texture {
    Image image;
    uint32_t sampled = ~0u;
    uint32_t storage = ~0u;
    bool ready = false;
  };
  Texture make(uint32_t x, uint32_t y, VkFormat format, uint32_t depth = 1, bool baked = false);
  void destroy(Texture&);
  void initialize(VkCommandBuffer, Texture&);
  void bake(VkCommandBuffer);

  VulkanContext& context_;
  Bindless& bindless_;
  Texture shape_, detail_, weather_;               // baked once
  Texture raw_, cloudDistance_, sceneDistance_;    // this frame's march (half resolution)
  Texture colour_[2], distance_[2];                // the history: this frame's and last frame's take turns (half resolution)
  Texture output_;                                 // full resolution
  VkSampler sampler_ = VK_NULL_HANDLE;             // linear, repeat
  uint32_t samplerIndex_ = ~0u;
  std::array<Buffer, kFramesInFlight> frames_{};
  std::array<VkPipeline, 6> pipelines_{};
  glm::uvec2 half_{0}, full_{0};
  glm::mat4 previousVP_{1.0f};
  glm::vec2 drift_{0.0f};                          // how far the wind has carried the layer (metres, wrapped at the weather's tile)
  float rise_ = 0.0f;
  uint32_t serial_ = 0, parity_ = 0;
  bool baked_ = false, valid_ = false;
  float time_ = -1.0f;
  VkDeviceAddress record_ = 0;
};

}  // namespace ember
