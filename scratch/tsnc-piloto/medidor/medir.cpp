// Piloto TSNC: mede BC7(base) + BC5(normal) + BC7(ORM) com mips, com os mesmos codificadores e a mesma redução de mip do
// tools/TextureCooker.cpp (bc7e_scalar Slow, rgbcx encode_bc5_hq, halve()), Zstd no nível do PakWriter (9), e PSNR.
// Só lê arquivos; grava só onde o chamador manda (scratch/tsnc-piloto).
//   medir bcn <base.png> <normal.png> <orm.png> <threads>   -> JSON com bytes crus, bytes zstd e PSNR por mapa
//   medir zstd <arquivo>                                     -> JSON com bytes crus e zstd
//   medir psnr <ref.png> <teste.png> <canais>                -> JSON com PSNR dos primeiros <canais> canais
#define STB_IMAGE_IMPLEMENTATION
#include <stb_image.h>
#include <basisu_bc7e_scalar.h>
#include <bc7decomp.h>
#include <rgbcx.h>
#include <zstd.h>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

static const int kZstdLevel = 9;  // tools/PakWriter.h zstdLevel

enum Fmt { Bc7Srgb, Bc7Unorm, Bc5 };

struct Img {
  uint32_t w = 0, h = 0;
  std::vector<uint8_t> px;  // RGBA8
};

static bool load(const char* p, Img& o) {
  int w, h, c;
  uint8_t* d = stbi_load(p, &w, &h, &c, 4);
  if (!d) return false;
  o.w = w; o.h = h;
  o.px.assign(d, d + size_t(w) * h * 4);
  stbi_image_free(d);
  return true;
}

static float s2l(float c) { return c <= 0.04045f ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f); }
static float l2s(float c) { return c <= 0.0031308f ? c * 12.92f : 1.055f * std::pow(c, 1.0f / 2.4f) - 0.055f; }
static uint8_t tb(float v) { return (uint8_t)std::clamp(std::lround(v * 255.0f), 0l, 255l); }

// cópia da halve() do TextureCooker.cpp
static Img halve(const Img& in, Fmt f) {
  Img out;
  out.w = std::max(1u, in.w / 2);
  out.h = std::max(1u, in.h / 2);
  out.px.resize(size_t(out.w) * out.h * 4);
  static float dec[256];
  static bool once = false;
  if (!once) { for (int i = 0; i < 256; ++i) dec[i] = s2l(i / 255.0f); once = true; }
  for (uint32_t y = 0; y < out.h; ++y)
    for (uint32_t x = 0; x < out.w; ++x) {
      float s[4] = {};
      int n = 0;
      for (uint32_t dy = 0; dy < 2; ++dy)
        for (uint32_t dx = 0; dx < 2; ++dx) {
          const uint32_t sx = std::min(x * 2 + dx, in.w - 1), sy = std::min(y * 2 + dy, in.h - 1);
          const uint8_t* p = &in.px[(size_t(sy) * in.w + sx) * 4];
          for (int c = 0; c < 4; ++c) {
            float v = p[c] / 255.0f;
            if (f == Bc7Srgb && c < 3) v = dec[p[c]];
            else if (f == Bc5 && c < 2) v = v * 2.0f - 1.0f;
            s[c] += v;
          }
          ++n;
        }
      uint8_t* o = &out.px[(size_t(y) * out.w + x) * 4];
      for (int c = 0; c < 4; ++c) s[c] /= float(n);
      if (f == Bc5) {
        const float z2 = std::max(0.0f, 1.0f - s[0] * s[0] - s[1] * s[1]);
        const float len = std::sqrt(s[0] * s[0] + s[1] * s[1] + z2);
        const float nx = len > 0 ? s[0] / len : 0, ny = len > 0 ? s[1] / len : 0;
        o[0] = tb(nx * 0.5f + 0.5f); o[1] = tb(ny * 0.5f + 0.5f); o[2] = 255; o[3] = 255;
      } else {
        for (int c = 0; c < 4; ++c) o[c] = tb(f == Bc7Srgb && c < 3 ? l2s(s[c]) : s[c]);
      }
    }
  return out;
}

static void blocksOf(const Img& l, uint32_t first, uint32_t count, uint32_t bx0, std::vector<uint32_t>& tex) {
  for (uint32_t b = 0; b < count; ++b) {
    const uint32_t bx = (first + b) % bx0, by = (first + b) / bx0;
    for (uint32_t py = 0; py < 4; ++py)
      for (uint32_t px = 0; px < 4; ++px) {
        const uint32_t x = std::min(bx * 4 + px, l.w - 1), y = std::min(by * 4 + py, l.h - 1);
        std::memcpy(&tex[size_t(b) * 16 + py * 4 + px], &l.px[(size_t(y) * l.w + x) * 4], 4);
      }
  }
}

// Comprime uma textura com todos os mips; devolve os blocos e o mip 0 decodificado.
static std::vector<uint8_t> cook(const Img& img, Fmt f, int threads, Img& decoded0) {
  bc7e_scalar::bc7e_compress_block_params params;
  bc7e_scalar::bc7e_compress_block_params_init_slow(&params, f == Bc7Srgb);
  std::vector<uint8_t> out;
  Img level = img;
  for (uint32_t m = 0;; ++m) {
    if (m > 0) level = halve(level, f);
    const uint32_t bx = (level.w + 3) / 4, by = (level.h + 3) / 4, blocks = bx * by;
    const size_t base = out.size();
    out.resize(base + size_t(blocks) * 16);
    const uint32_t per = 256, tasks = (blocks + per - 1) / per;
    std::atomic<uint32_t> next{0};
    std::vector<std::thread> pool;
    for (int t = 0; t < threads; ++t)
      pool.emplace_back([&] {
        std::vector<uint32_t> tex(size_t(per) * 16);
        for (uint32_t k; (k = next++) < tasks;) {
          const uint32_t first = k * per, count = std::min(per, blocks - first);
          blocksOf(level, first, count, bx, tex);
          uint8_t* dst = out.data() + base + size_t(first) * 16;
          if (f == Bc5)
            for (uint32_t b = 0; b < count; ++b)
              rgbcx::encode_bc5_hq(dst + size_t(b) * 16, reinterpret_cast<const uint8_t*>(&tex[size_t(b) * 16]), 0, 1, 4);
          else
            bc7e_scalar::bc7e_compress_blocks(count, reinterpret_cast<uint64_t*>(dst), tex.data(), &params);
        }
      });
    for (auto& t : pool) t.join();
    if (m == 0) {
      decoded0.w = level.w; decoded0.h = level.h;
      decoded0.px.assign(size_t(level.w) * level.h * 4, 255);
      for (uint32_t b = 0; b < blocks; ++b) {
        uint8_t pix[16 * 4];
        const uint8_t* blk = out.data() + size_t(b) * 16;
        if (f == Bc5) { std::memset(pix, 255, sizeof pix); rgbcx::unpack_bc5(blk, pix, 0, 1, 4); }
        else bc7decomp::unpack_bc7(blk, reinterpret_cast<bc7decomp::color_rgba*>(pix));
        const uint32_t x0 = (b % bx) * 4, y0 = (b / bx) * 4;
        for (uint32_t py = 0; py < 4; ++py)
          for (uint32_t px = 0; px < 4; ++px) {
            const uint32_t x = x0 + px, y = y0 + py;
            if (x < level.w && y < level.h) std::memcpy(&decoded0.px[(size_t(y) * level.w + x) * 4], &pix[(py * 4 + px) * 4], 4);
          }
      }
    }
    if (level.w == 1 && level.h == 1) break;
  }
  return out;
}

static double psnr(const Img& a, const Img& b, int ch) {
  if (a.w != b.w || a.h != b.h) return -1;
  double se = 0;
  const size_t n = size_t(a.w) * a.h;
  for (size_t i = 0; i < n; ++i)
    for (int c = 0; c < ch; ++c) {
      const double d = double(a.px[i * 4 + c]) - double(b.px[i * 4 + c]);
      se += d * d;
    }
  const double mse = se / (double(n) * ch);
  return mse <= 0 ? 99.0 : 10.0 * std::log10(255.0 * 255.0 / mse);
}

static size_t zsize(const std::vector<uint8_t>& raw) {
  std::vector<char> packed(ZSTD_compressBound(raw.size()));
  const size_t s = ZSTD_compress(packed.data(), packed.size(), raw.data(), raw.size(), kZstdLevel);
  return ZSTD_isError(s) ? raw.size() : std::min(s, raw.size());
}

int main(int argc, char** argv) {
  if (argc >= 6 && std::string(argv[1]) == "bcn") {
    bc7e_scalar::bc7e_compress_block_init();
    rgbcx::init();
    const int threads = std::max(1, atoi(argv[5]));
    const Fmt fm[3] = {Bc7Srgb, Bc5, Bc7Unorm};
    const char* nm[3] = {"base", "normal", "orm"};
    const int ch[3] = {3, 2, 3};
    printf("{");
    for (int i = 0; i < 3; ++i) {
      Img src, dec;
      if (!load(argv[2 + i], src)) { fprintf(stderr, "nao abriu %s\n", argv[2 + i]); return 1; }
      const std::vector<uint8_t> blocks = cook(src, fm[i], threads, dec);
      printf("%s\"%s\":{\"raw\":%zu,\"zstd\":%zu,\"psnr\":%.3f}", i ? "," : "", nm[i], blocks.size(), zsize(blocks), psnr(src, dec, ch[i]));
      fflush(stdout);
    }
    printf("}\n");
    return 0;
  }
  if (argc >= 3 && std::string(argv[1]) == "zstd") {
    FILE* f = fopen(argv[2], "rb");
    if (!f) return 1;
    std::vector<uint8_t> raw;
    uint8_t buf[1 << 16];
    for (size_t r; (r = fread(buf, 1, sizeof buf, f)) > 0;) raw.insert(raw.end(), buf, buf + r);
    fclose(f);
    printf("{\"raw\":%zu,\"zstd\":%zu}\n", raw.size(), zsize(raw));
    return 0;
  }
  if (argc >= 5 && std::string(argv[1]) == "psnr") {
    Img a, b;
    if (!load(argv[2], a) || !load(argv[3], b)) return 1;
    printf("{\"psnr\":%.3f}\n", psnr(a, b, atoi(argv[4])));
    return 0;
  }
  fprintf(stderr, "uso: medir bcn|zstd|psnr ...\n");
  return 2;
}
