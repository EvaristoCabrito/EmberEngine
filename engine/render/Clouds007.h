#pragma once

#include <array>
#include <glm/glm.hpp>
#include "render/Camera.h"
#include "rhi/Image.h"

namespace ember {

class VulkanContext;
class Bindless;
class GpuTimer;

// Nuvens 007 GPU pipeline:
//   CSWeather  512x512 2D Weather Map (R = coverage, G = height, B = cloud type)
//   CSBsm      512x512 orthographic Beer Shadow Map (R = sun transmittance, G = optical depth)
//   CSMarch    half-res raymarch with Spatiotemporal Blue Noise (STBN) & coarse-to-fine skipping
//   CSResolve  half-res Temporal Reprojection (TAAU) with previousVP & 3x3 neighborhood clamping
class Clouds007 {
 public:
  struct Weather {
    float base = 380.0f;
    float thickness = 260.0f;
    float coverage = 0.4f;
    float gray = 0.0f;
    float scale = 420.0f;
    float kind = 0.65f;
    glm::vec2 wind{8.0f, 3.0f};
  };
  struct Output {
    VkDeviceAddress record;
    uint32_t colour;
    glm::vec2 size;
  };
  Clouds007(VulkanContext&, Bindless&);
  ~Clouds007();
  Output prepare(VkCommandBuffer, uint32_t slot, const Camera&, glm::uvec2 framebuffer, const Weather&, float time);
  void record(VkCommandBuffer, VkDeviceAddress frame, GpuTimer&);
  void invalidate() { valid_ = false; }

 private:
  struct Texture {
    Image image;
    uint32_t sampled = ~0u;
    VkImageView view = VK_NULL_HANDLE;
    uint32_t storage = ~0u;
    bool ready = false;
  };
  Texture make(uint32_t x, uint32_t y, VkFormat format = VK_FORMAT_R16G16B16A16_SFLOAT);
  void destroy(Texture&);
  void initialize(VkCommandBuffer, Texture&);

  VulkanContext& context_;
  Bindless& bindless_;
  Texture weather_, bsm_, raw_, depth_, colour_[2], historyDepth_[2];
  Buffer blue_;
  std::array<Buffer, kFramesInFlight> frames_{};
  std::array<VkPipeline, 4> pipelines_{};
  glm::uvec2 size_{0};
  glm::mat4 previousVP_{1.0f};
  glm::vec3 eye_{0.0f}, forward_{0.0f, 0.0f, -1.0f};
  uint32_t serial_ = 0, parity_ = 0;
  bool valid_ = false;
  float time_ = -1.0f;
  VkDeviceAddress record_ = 0;
};

}  // namespace ember
