#include "render/Clouds007.h"

#include "render/Clouds006BlueNoise.inl"
#include "rhi/Bindless.h"
#include "rhi/GpuTimer.h"
#include "rhi/Pipeline.h"
#include "rhi/VulkanContext.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace ember {
namespace {

struct Record {
  glm::mat4 previousVP;
  glm::vec4 bsmRect;    // minX, minZ, invWidth, invDepth
  glm::vec4 low;        // base, thickness, coverage, gray
  glm::vec4 windTime;   // wind.x, wind.y, time, scale
  glm::uvec4 fields;    // weather, bsm, raw, depth
  glm::uvec4 history;   // prevColour, prevDepth, curColour, curDepth
  glm::uvec4 settings;  // serial, historyValid, width, height
  glm::uvec4 blue;      // blueAddrLow, blueAddrHigh, unused, unused
};
static_assert(sizeof(Record) == 176);

struct Push {
  VkDeviceAddress frame;
  uint32_t destination;
  uint32_t extra;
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

}  // namespace

Clouds007::Texture Clouds007::make(uint32_t x, uint32_t y, VkFormat format) {
  Texture t;
  t.image = createImage(context_, {.format = format,
                                   .extent = {x, y},
                                   .usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT});
  t.sampled = bindless_.addSampledImage(t.image.view, VK_IMAGE_LAYOUT_GENERAL);
  VkImageViewCreateInfo info{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
  info.image = t.image.image;
  info.viewType = VK_IMAGE_VIEW_TYPE_2D;
  info.format = format;
  info.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
  VK_CHECK(vkCreateImageView(context_.device, &info, nullptr, &t.view));
  t.storage = bindless_.addStorageImage(t.view);
  return t;
}

void Clouds007::destroy(Texture& t) {
  if (!t.image.image) return;
  bindless_.removeSampledImage(t.sampled);
  bindless_.removeStorageImage(t.storage);
  vkDestroyImageView(context_.device, t.view, nullptr);
  destroyImage(context_, t.image);
  t = {};
}

void Clouds007::initialize(VkCommandBuffer cmd, Texture& t) {
  if (t.ready) return;
  t.ready = true;
  VkImageMemoryBarrier2 b{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER_2};
  b.oldLayout = VK_IMAGE_LAYOUT_UNDEFINED;
  b.newLayout = VK_IMAGE_LAYOUT_GENERAL;
  b.srcQueueFamilyIndex = b.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
  b.dstStageMask = VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT;
  b.dstAccessMask = VK_ACCESS_2_TRANSFER_WRITE_BIT;
  b.image = t.image.image;
  b.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
  VkDependencyInfo d{VK_STRUCTURE_TYPE_DEPENDENCY_INFO};
  d.imageMemoryBarrierCount = 1;
  d.pImageMemoryBarriers = &b;
  vkCmdPipelineBarrier2(cmd, &d);
  VkClearColorValue clear{{0, 0, 0, 1}};
  if (t.image.format == VK_FORMAT_R16G16_SFLOAT) clear = {{1.0f, 0.0f, 0.0f, 1.0f}};
  vkCmdClearColorImage(cmd, t.image.image, VK_IMAGE_LAYOUT_GENERAL, &clear, 1, &b.subresourceRange);
  sync(cmd);
}

Clouds007::Clouds007(VulkanContext& c, Bindless& b) : context_(c), bindless_(b) {
  const char* names[] = {"clouds007.CSWeather", "clouds007.CSBsm", "clouds007.CSMarch", "clouds007.CSResolve"};
  for (uint32_t i = 0; i < 4; ++i) pipelines_[i] = createComputePipeline(c, b.pipelineLayout(), names[i]);
  blue_ = createHostBuffer(c, sizeof(kCloud006BlueNoise), VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
  std::memcpy(blue_.mapped, kCloud006BlueNoise, sizeof(kCloud006BlueNoise));
  for (auto& f : frames_) f = createDeviceBuffer(c, sizeof(Record), VK_BUFFER_USAGE_TRANSFER_DST_BIT | VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
}

Clouds007::~Clouds007() {
  for (auto p : pipelines_) vkDestroyPipeline(context_.device, p, nullptr);
  for (auto& f : frames_) destroyBuffer(context_, f);
  destroyBuffer(context_, blue_);
  for (Texture* t : {&weather_, &bsm_, &raw_, &depth_, &colour_[0], &colour_[1], &historyDepth_[0], &historyDepth_[1]}) destroy(*t);
}

Clouds007::Output Clouds007::prepare(VkCommandBuffer cmd, uint32_t slot, const Camera& camera, glm::uvec2 framebuffer,
                                     const Weather& weather, float time) {
  const glm::uvec2 wanted = glm::max((framebuffer + 1u) / 2u, glm::uvec2(1));
  if (!weather_.image.image) {
    weather_ = make(512, 512, VK_FORMAT_R16G16B16A16_SFLOAT);
    bsm_ = make(512, 512, VK_FORMAT_R16G16B16A16_SFLOAT);
  }
  if (wanted != size_) {
    if (size_.x) VK_CHECK(vkDeviceWaitIdle(context_.device));
    for (Texture* t : {&raw_, &depth_, &colour_[0], &colour_[1], &historyDepth_[0], &historyDepth_[1]}) destroy(*t);
    raw_ = make(wanted.x, wanted.y, VK_FORMAT_R16G16B16A16_SFLOAT);
    depth_ = make(wanted.x, wanted.y, VK_FORMAT_R32_SFLOAT);
    for (auto& t : colour_) t = make(wanted.x, wanted.y, VK_FORMAT_R16G16B16A16_SFLOAT);
    for (auto& t : historyDepth_) t = make(wanted.x, wanted.y, VK_FORMAT_R32_SFLOAT);
    size_ = wanted;
    valid_ = false;
  }
  const bool reset = !valid_ || glm::length(camera.position - eye_) > 10.0f || glm::dot(camera.forward, forward_) < 0.88f ||
                     time < time_ || time - time_ > 0.5f;
  parity_ = serial_ & 1u;
  const float bsmHalf = 12000.0f;
  const VkDeviceAddress blueAddress = bufferAddress(context_, blue_);
  const Record r{
      previousVP_,
      {camera.position.x - bsmHalf, camera.position.z - bsmHalf, 0.5f / bsmHalf, 0.5f / bsmHalf},
      {weather.base, weather.thickness, weather.coverage, weather.gray},
      {weather.wind.x, weather.wind.y, time, weather.scale},
      {weather_.sampled, bsm_.sampled, raw_.sampled, depth_.sampled},
      {colour_[parity_ ^ 1u].sampled, historyDepth_[parity_ ^ 1u].sampled, colour_[parity_].sampled, historyDepth_[parity_].sampled},
      {serial_, reset ? 0u : 1u, size_.x, size_.y},
      {static_cast<uint32_t>(blueAddress), static_cast<uint32_t>(blueAddress >> 32), glm::floatBitsToUint(weather.kind), 0u},
  };
  sync(cmd);
  vkCmdUpdateBuffer(cmd, frames_[slot].buffer, 0, sizeof(r), &r);
  sync(cmd);
  record_ = bufferAddress(context_, frames_[slot]);
  previousVP_ = camera.viewProjection();
  eye_ = camera.position;
  forward_ = camera.forward;
  time_ = time;
  return {record_, colour_[parity_].sampled, glm::vec2(size_)};
}

void Clouds007::record(VkCommandBuffer cmd, VkDeviceAddress frame, GpuTimer& timer) {
  for (Texture* t : {&weather_, &bsm_, &raw_, &depth_, &colour_[0], &colour_[1], &historyDepth_[0], &historyDepth_[1]})
    initialize(cmd, *t);
  const auto pass = [&](uint32_t pipeline, const char* name, Texture& t, uint32_t extra = 0) {
    const uint32_t scope = timer.begin(cmd, name);
    sync(cmd);
    const uint32_t x = std::max(1u, t.image.extent.width), y = std::max(1u, t.image.extent.height);
    const Push p{frame, t.storage, extra, x, y};
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipelines_[pipeline]);
    vkCmdPushConstants(cmd, bindless_.pipelineLayout(), Bindless::kStages, 0, sizeof(p), &p);
    vkCmdDispatch(cmd, (x + 7) / 8, (y + 7) / 8, 1);
    sync(cmd);
    timer.end(cmd, scope);
  };
  pass(0, "cloud 007 weather", weather_);
  pass(1, "cloud 007 bsm", bsm_);
  pass(2, "cloud 007 march", raw_, depth_.storage);
  pass(3, "cloud 007 taau", colour_[parity_], historyDepth_[parity_].storage);
  valid_ = true;
  ++serial_;
}

}  // namespace ember
