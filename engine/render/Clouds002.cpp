#include "render/Clouds002.h"

#include "rhi/Bindless.h"
#include "rhi/GpuTimer.h"
#include "rhi/Pipeline.h"
#include "rhi/VulkanContext.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>

namespace ember {
namespace {

// The look's fixed numbers, metres. The weather's tile is a whole multiple of the others, so the wind's drift wraps there
// with no jump in any texture.
constexpr float kPlanetRadius = 6371000.0f;
constexpr float kMaxDistance = 60000.0f;   // the march stops here; the layer fades into the haze before it
constexpr float kHazeDistance = 45000.0f;  // a cloud this far has taken about two thirds of the sky's colour
constexpr float kShapeTile = 4000.0f, kDetailTile = 600.0f, kFineTile = 150.0f, kWeatherTile = 24000.0f;
constexpr float kTopLead = 500.0f;         // the tops run this far ahead of the bases (wind shear)
constexpr float kRiseSpeed = 3.0f;         // the billows rise through the shape, metres per second
constexpr float kSunScale = 2.4f;          // puts a sunlit cumulus at the brightness of the engine's other cloud looks
constexpr uint32_t kShapeSize = 128, kDetailSize = 32, kWeatherSize = 512;

// The frame's record (shaders/clouds002_nubis.hlsli NubisFrame). std140: mat4 and vec4 only, texture indices as floats.
struct Record {
  glm::mat4 prevViewProj;
  glm::vec4 shell;     // planet radius, bottom, top, farthest distance
  glm::vec4 weather;   // cover, extinction, scattering, rain
  glm::vec4 wind;      // drift x, drift z, time, frame index
  glm::vec4 flow;      // wind direction x, z, tops' lead, billows' rise
  glm::vec4 scale;     // 1 / tile: shape, detail, weather, fine detail
  glm::vec4 textures;  // shape, detail, weather, sampler
  glm::vec4 march;     // raw colour, cloud distance, scene distance, scene depth (< 0 none)
  glm::vec4 history;   // previous colour, previous distance, current colour, current distance
  glm::vec4 size;      // half width, half height, full width, full height
  glm::vec4 state;     // history valid, haze distance, unused, unused
};
static_assert(sizeof(Record) == 224);

struct BakePush {
  uint32_t destination;
  uint32_t width, height, depth;
};

struct Push {
  VkDeviceAddress frame;
  VkDeviceAddress record;
  uint32_t colour;
  uint32_t distance;
  uint32_t scene;
  uint32_t width;
  uint32_t height;
};

void sync(VkCommandBuffer cmd) {
  VkMemoryBarrier2 b{VK_STRUCTURE_TYPE_MEMORY_BARRIER_2};
  b.srcStageMask = VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT;
  b.srcAccessMask = VK_ACCESS_2_MEMORY_READ_BIT | VK_ACCESS_2_MEMORY_WRITE_BIT;
  b.dstStageMask = VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT | VK_PIPELINE_STAGE_2_FRAGMENT_SHADER_BIT;
  b.dstAccessMask = VK_ACCESS_2_SHADER_SAMPLED_READ_BIT | VK_ACCESS_2_SHADER_STORAGE_READ_BIT | VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT;
  VkDependencyInfo d{VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
  d.memoryBarrierCount = 1;
  d.pMemoryBarriers = &b;
  vkCmdPipelineBarrier2(cmd, &d);
}

float asIndex(uint32_t index) { return static_cast<float>(index); }

}  // namespace

Clouds002::Texture Clouds002::make(uint32_t x, uint32_t y, VkFormat format, uint32_t depth, bool baked) {
  Texture t;
  ImageDesc desc;
  desc.format = format;
  desc.extent = {x, y};
  desc.usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
  desc.depth = depth;
  t.image = createImage(context_, desc);
  // The baked textures are read in SHADER_READ_ONLY_OPTIMAL once made; the frame's targets stay in GENERAL (written and read
  // every frame).
  t.sampled = bindless_.addSampledImage(t.image.view, baked ? VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL : VK_IMAGE_LAYOUT_GENERAL);
  t.storage = bindless_.addStorageImage(t.image.view);
  return t;
}

void Clouds002::destroy(Texture& t) {
  if (!t.image.image) return;
  bindless_.removeSampledImage(t.sampled);
  bindless_.removeStorageImage(t.storage);
  destroyImage(context_, t.image);
  t = {};
}

void Clouds002::initialize(VkCommandBuffer cmd, Texture& t) {
  if (t.ready) return;
  t.ready = true;
  transition(cmd, t.image.image, t.image.aspect,
             {VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL, VK_PIPELINE_STAGE_2_NONE, VK_ACCESS_2_NONE,
              VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT, VK_ACCESS_2_TRANSFER_WRITE_BIT});
  const VkClearColorValue clear{{0.0f, 0.0f, 0.0f, 1.0f}};
  const VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
  vkCmdClearColorImage(cmd, t.image.image, VK_IMAGE_LAYOUT_GENERAL, &clear, 1, &range);
  sync(cmd);
}

Clouds002::Clouds002(VulkanContext& c, Bindless& b) : context_(c), bindless_(b) {
  const char* names[] = {"clouds002_bake.CSShape",     "clouds002_bake.CSDetail",     "clouds002_bake.CSWeather",
                         "clouds002_raymarch.CSMarch", "clouds002_resolve.CSResolve", "clouds002_resolve.CSUpsample"};
  for (uint32_t i = 0; i < pipelines_.size(); ++i) pipelines_[i] = createComputePipeline(c, b.pipelineLayout(), names[i]);
  VkSamplerCreateInfo info{VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};
  info.magFilter = info.minFilter = VK_FILTER_LINEAR;
  info.mipmapMode = VK_SAMPLER_MIPMAP_MODE_NEAREST;
  info.addressModeU = info.addressModeV = info.addressModeW = VK_SAMPLER_ADDRESS_MODE_REPEAT;
  VK_CHECK(vkCreateSampler(c.device, &info, nullptr, &sampler_));
  samplerIndex_ = b.addSampler(sampler_);
  for (auto& f : frames_) f = createDeviceBuffer(c, sizeof(Record), VK_BUFFER_USAGE_TRANSFER_DST_BIT | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
}

Clouds002::~Clouds002() {
  for (auto p : pipelines_) vkDestroyPipeline(context_.device, p, nullptr);
  for (auto& f : frames_) destroyBuffer(context_, f);
  for (Texture* t : {&shape_, &detail_, &weather_, &raw_, &cloudDistance_, &sceneDistance_, &colour_[0], &colour_[1],
                     &distance_[0], &distance_[1], &output_})
    destroy(*t);
  vkDestroySampler(context_.device, sampler_, nullptr);
}

Clouds002::Output Clouds002::prepare(VkCommandBuffer cmd, uint32_t slot, const Camera& camera, glm::uvec2 framebuffer,
                                     const Params& params, float time, uint32_t sceneDepth) {
  const glm::uvec2 full = glm::max(framebuffer, glm::uvec2(1));
  const glm::uvec2 half = glm::max((framebuffer + 1u) / 2u, glm::uvec2(1));
  if (!shape_.image.image) {
    shape_ = make(kShapeSize, kShapeSize, VK_FORMAT_R8G8B8A8_UNORM, kShapeSize, true);
    detail_ = make(kDetailSize, kDetailSize, VK_FORMAT_R8G8B8A8_UNORM, kDetailSize, true);
    weather_ = make(kWeatherSize, kWeatherSize, VK_FORMAT_R8G8B8A8_UNORM, 1, true);
  }
  // A new screen size (the swapchain's resize): the frame's targets are made again and the history starts over.
  if (full != full_) {
    if (full_.x) VK_CHECK(vkDeviceWaitIdle(context_.device));
    for (Texture* t : {&raw_, &cloudDistance_, &sceneDistance_, &colour_[0], &colour_[1], &distance_[0], &distance_[1], &output_})
      destroy(*t);
    raw_ = make(half.x, half.y, VK_FORMAT_R16G16B16A16_SFLOAT);
    cloudDistance_ = make(half.x, half.y, VK_FORMAT_R32_SFLOAT);
    sceneDistance_ = make(half.x, half.y, VK_FORMAT_R32_SFLOAT);
    for (auto& t : colour_) t = make(half.x, half.y, VK_FORMAT_R16G16B16A16_SFLOAT);
    for (auto& t : distance_) t = make(half.x, half.y, VK_FORMAT_R32_SFLOAT);
    output_ = make(full.x, full.y, VK_FORMAT_R16G16B16A16_SFLOAT);
    full_ = full;
    half_ = half;
    valid_ = false;
    // Cleared now (no cloud: nothing scattered, everything let through), so whatever reads the picture before this frame's
    // march has run finds a valid one.
    for (Texture* t : {&raw_, &cloudDistance_, &sceneDistance_, &colour_[0], &colour_[1], &distance_[0], &distance_[1], &output_})
      initialize(cmd, *t);
  }

  // The wind carries the layer: the drift is summed frame by frame, so a change of wind never makes the clouds jump.
  float step = time_ < 0.0f ? 0.0f : time - time_;
  if (step < 0.0f || step > 0.5f) {  // the clock went back or leapt (a new map, a pause): the old picture is not this one's
    step = 0.0f;
    valid_ = false;
  }
  const float length = glm::length(params.windDirection);
  const glm::vec2 direction = length > 1e-4f ? params.windDirection / length : glm::vec2(1.0f, 0.0f);
  drift_ += direction * (params.windSpeed * step);
  drift_.x = std::fmod(drift_.x, kWeatherTile);
  drift_.y = std::fmod(drift_.y, kWeatherTile);
  rise_ = std::fmod(rise_ + kRiseSpeed * step, kWeatherTile);

  parity_ = serial_ & 1u;
  const Texture& previousColour = colour_[parity_ ^ 1u];
  const Texture& previousDistance = distance_[parity_ ^ 1u];
  const float altMin = params.altMin, altMax = std::max(params.altMax, params.altMin + 100.0f);
  const float rain = std::clamp(params.rain, 0.0f, 1.0f);
  const Record r{
      previousVP_,
      {kPlanetRadius, altMin, altMax, kMaxDistance},
      {std::clamp(params.coverage, 0.0f, 1.0f), std::max(params.extinction, 0.0f), std::max(params.scattering, 0.0f) * kSunScale, rain},
      {drift_.x, drift_.y, time, static_cast<float>(serial_ & 0xFFFFu)},
      {direction.x, direction.y, kTopLead, rise_},
      {1.0f / kShapeTile, 1.0f / kDetailTile, 1.0f / kWeatherTile, 1.0f / kFineTile},
      {asIndex(shape_.sampled), asIndex(detail_.sampled), asIndex(weather_.sampled), asIndex(samplerIndex_)},
      {asIndex(raw_.sampled), asIndex(cloudDistance_.sampled), asIndex(sceneDistance_.sampled),
       sceneDepth == ~0u ? -1.0f : asIndex(sceneDepth)},
      {asIndex(previousColour.sampled), asIndex(previousDistance.sampled), asIndex(colour_[parity_].sampled),
       asIndex(distance_[parity_].sampled)},
      {static_cast<float>(half_.x), static_cast<float>(half_.y), static_cast<float>(full_.x), static_cast<float>(full_.y)},
      {valid_ ? 1.0f : 0.0f, kHazeDistance, 0.0f, 0.0f},
  };
  sync(cmd);
  vkCmdUpdateBuffer(cmd, frames_[slot].buffer, 0, sizeof(r), &r);
  sync(cmd);
  record_ = bufferAddress(context_, frames_[slot]);
  previousVP_ = camera.viewProjection();
  time_ = time;
  return {output_.sampled, glm::vec2(full_)};
}

// The three textures, once: written as storage images, then left in SHADER_READ_ONLY_OPTIMAL for every frame after.
void Clouds002::bake(VkCommandBuffer cmd) {
  for (Texture* t : {&shape_, &detail_, &weather_})
    transition(cmd, t->image.image, t->image.aspect,
               {VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL, VK_PIPELINE_STAGE_2_NONE, VK_ACCESS_2_NONE,
                VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT, VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT});
  const auto dispatch = [&](uint32_t pipeline, const Texture& t, uint32_t size, uint32_t depth) {
    const BakePush p{t.storage, size, size, depth};
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipelines_[pipeline]);
    vkCmdPushConstants(cmd, bindless_.pipelineLayout(), Bindless::kStages, 0, sizeof(p), &p);
    if (depth > 1) vkCmdDispatch(cmd, (size + 3) / 4, (size + 3) / 4, (depth + 3) / 4);
    else vkCmdDispatch(cmd, (size + 7) / 8, (size + 7) / 8, 1);
  };
  dispatch(0, shape_, kShapeSize, kShapeSize);
  dispatch(1, detail_, kDetailSize, kDetailSize);
  dispatch(2, weather_, kWeatherSize, 1);
  for (Texture* t : {&shape_, &detail_, &weather_}) {
    transition(cmd, t->image.image, t->image.aspect,
               {VK_IMAGE_LAYOUT_GENERAL, VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL, VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT,
                VK_ACCESS_2_SHADER_STORAGE_WRITE_BIT, VK_PIPELINE_STAGE_2_COMPUTE_SHADER_BIT | VK_PIPELINE_STAGE_2_FRAGMENT_SHADER_BIT,
                VK_ACCESS_2_SHADER_SAMPLED_READ_BIT});
    t->ready = true;
  }
  baked_ = true;
}

void Clouds002::record(VkCommandBuffer cmd, VkDeviceAddress frame, GpuTimer& timer) {
  const uint32_t scope = timer.begin(cmd, "cloud 002");
  if (!baked_) bake(cmd);
  const auto pass = [&](uint32_t pipeline, const Push& p) {
    sync(cmd);
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipelines_[pipeline]);
    vkCmdPushConstants(cmd, bindless_.pipelineLayout(), Bindless::kStages, 0, sizeof(p), &p);
    vkCmdDispatch(cmd, (p.width + 7) / 8, (p.height + 7) / 8, 1);
    sync(cmd);
  };
  pass(3, {frame, record_, raw_.storage, cloudDistance_.storage, sceneDistance_.storage, half_.x, half_.y});
  pass(4, {frame, record_, colour_[parity_].storage, distance_[parity_].storage, 0u, half_.x, half_.y});
  pass(5, {frame, record_, output_.storage, 0u, 0u, full_.x, full_.y});
  valid_ = true;
  ++serial_;
  timer.end(cmd, scope);
}

}  // namespace ember
