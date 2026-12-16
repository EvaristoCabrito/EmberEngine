#pragma once

#include <cstdint>

#include <glm/glm.hpp>

namespace ember {

// GPU-side records of the mesh scene, read by shaders/scene.hlsli (same layout, scalar packing).

// One loaded mesh: device addresses of its cooked sections (MeshFormat.h) in the geometry buffer.
struct MeshGpu {
  uint64_t vertices;         // MeshVertex[]
  uint64_t clusterVertices;  // uint32_t[]
  uint64_t triangles;        // uint8_t[] (3 per triangle, 4-byte aligned per cluster)
  uint64_t clusters;         // MeshCluster[]
  uint64_t groups;           // MeshGroup[]
  uint64_t nodes;            // MeshNode[]
  uint32_t levelCount;       // nodes[0 .. levelCount) are the per-level BVH roots
  uint32_t materialBase;     // first entry in the scene's MaterialGpu[]
  uint32_t clusterCount;
  uint32_t ready;            // 0 until the geometry upload finished (instances of it are skipped)
  glm::vec4 sphere;          // mesh-space centre, radius
};
static_assert(sizeof(MeshGpu) == 80);

// One placed object.
struct InstanceGpu {
  glm::vec4 rows[3];  // world transform, rows of a 3x4 matrix: world = rows * (p, 1)
  uint32_t mesh;
  float scale;        // largest axis scale (bounds and LOD error)
  uint32_t flags;     // kInstance* below
  uint32_t pad;        // flipbook frame for meshes with kMaterialFlipbook
};
static_assert(sizeof(InstanceGpu) == 64);
// InstanceGpu::flags (shaders/cull.hlsl): drawn only into the sun's shadow map (a roof that darkens a room without hiding it from
// the camera: MapStage's window light), never dropped by the fog of war's never-seen test (it stands on no hex), wall faces faded
// by the visibility shader inside the camera's 5 m radius, or hidden from both camera and shadow passes by current fog visibility.
inline constexpr uint32_t kInstanceShadowOnly = 1u, kInstanceAlwaysSeen = 2u, kInstanceCameraFade = 4u, kInstanceFogHidden = 8u;
// A piece that may cover a unit (wall, column, tree, tall map object): Oclusão da câmera 002 (render/OcclusionFade.h) fades it
// whole by bits kInstanceFadeShift.. (0 opaque .. 255 gone; scene.hlsli occluderFaded). Never the ground. The shadow pass ignores it.
inline constexpr uint32_t kInstanceOccluder = 16u;
inline constexpr uint32_t kInstanceFadeShift = 24u;
// A plant the wind leans (world/WindField.h, shaders/wind.hlsli windLean; scene.hlsli transformWindPoint): bits 8..15 its height
// in 1/16 world units (to 15.9; a tree's, kInstanceWindTree, in 1/4: to 63.7), bits 16..23 its foot under or over the instance's origin in 1/32 world units (signed, -4..+3.97).
inline constexpr uint32_t kInstanceWind = 32u;
// ... a tree (it stands on a trunk: hardly leans, its branches swing), and a model whose vertex colours are the wind's three
// values (R edge, G phase, B branch: wind.hlsli WindDetail), not a tint.
inline constexpr uint32_t kInstanceWindTree = 64u, kInstanceWindPainted = 128u;
inline constexpr uint32_t kInstanceWindHeightShift = 8u, kInstanceWindFootShift = 16u;
inline uint32_t windPlantFlags(float height, float foot, bool tree, bool painted) {
  const int h = static_cast<int>(height * (tree ? 4.0f : 16.0f) + 0.5f), f = static_cast<int>(foot * 32.0f + (foot < 0.0f ? -0.5f : 0.5f));
  return kInstanceWind | (tree ? kInstanceWindTree : 0u) | (painted ? kInstanceWindPainted : 0u) | static_cast<uint32_t>(h < 1 ? 1 : h > 255 ? 255 : h) << kInstanceWindHeightShift |
         (static_cast<uint32_t>(f < -128 ? -128 : f > 127 ? 127 : f) & 0xFFu) << kInstanceWindFootShift;
}

inline constexpr uint32_t kNoTextureIndex = 0xFFFFFFFFu;

struct MaterialGpu {
  glm::vec4 baseColor;  // linear
  glm::vec3 emissive;
  float metallic;
  float roughness;
  float normalScale;
  float occlusionStrength;
  float alphaCutoff;
  uint32_t flags;          // MeshMaterialFlags
  uint32_t baseColorTexture;  // bindless indices; kNoTextureIndex until the texture is resident
  uint32_t normalTexture;
  uint32_t ormTexture;
  uint32_t emissiveTexture;
  uint32_t pad[3];
};
static_assert(sizeof(MaterialGpu) == 80);

}  // namespace ember
