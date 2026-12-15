#pragma once
#include <stdint.h>
#include <string.h>
#if defined(__aarch64__)
#include <arm_neon.h>
#endif
// Mix both halves separately. Shifting the second half used to drop
// bit 63 and let paired edits in pixels two positions apart cancel.
static inline uint64_t
ElishHashPair(uint64_t h, uint64_t a, uint64_t b)
{
   const uint64_t x = (h ^ a) * 0x9E3779B185EBCA87ull;
   return (((x << 27) | (x >> 37)) ^ b) * 0xC2B2AE3D27D4EB4Full;
}

static inline uint32_t
ElishRowHash(const uint8_t *row, unsigned width, uint8_t *dst = nullptr)
{
   const unsigned bytes = width * 4u;   /* rows are 4-byte pixels, pitch 256-aligned */
   uint64_t h0 = 0x9E3779B97F4A7C15ull, h1 = 0xC2B2AE3D27D4EB4Full, h2 = 0x165667B19E3779F9ull,
            h3 = 0x27D4EB2F165667C5ull;
   const uint64_t m = 0x100000001B3ull;
   unsigned i = 0;
#if defined(__aarch64__)
   auto mix = [&](const uint64x2x4_t &v) {
      h0 = ElishHashPair(h0, vgetq_lane_u64(v.val[0], 0), vgetq_lane_u64(v.val[0], 1));
      h1 = ElishHashPair(h1, vgetq_lane_u64(v.val[1], 0), vgetq_lane_u64(v.val[1], 1));
      h2 = ElishHashPair(h2, vgetq_lane_u64(v.val[2], 0), vgetq_lane_u64(v.val[2], 1));
      h3 = ElishHashPair(h3, vgetq_lane_u64(v.val[3], 0), vgetq_lane_u64(v.val[3], 1));
   };
   // Issue adjacent reads together before writing the mapped mirror.
   // Keep the same mixing order as the scalar implementation.
   for (; bytes - i >= 128; i += 128) {
      const auto a = vld1q_u64_x4((const uint64_t *)(row + i));
      const auto b = vld1q_u64_x4((const uint64_t *)(row + i + 64));
      if (dst) {
         vst1q_u64_x4((uint64_t *)(dst + i), a);
         vst1q_u64_x4((uint64_t *)(dst + i + 64), b);
      }
      mix(a);
      mix(b);
   }
   if (bytes - i >= 64) {
      const auto v = vld1q_u64_x4((const uint64_t *)(row + i));
      if (dst)
         vst1q_u64_x4((uint64_t *)(dst + i), v);
      mix(v);
      i += 64;
   }
#else
   for (; i + 64 <= bytes; i += 64) {
      uint64_t v[8];
      memcpy(v, row + i, 64);
      if (dst)
         memcpy(dst + i, v, 64);
      h0 = ElishHashPair(h0, v[0], v[1]);
      h1 = ElishHashPair(h1, v[2], v[3]);
      h2 = ElishHashPair(h2, v[4], v[5]);
      h3 = ElishHashPair(h3, v[6], v[7]);
   }
#endif
   for (; bytes - i >= 16; i += 16) {
      uint32_t pixels[4];
      memcpy(pixels, row + i, 16);
      if (dst)
         memcpy(dst + i, pixels, 16);
      for (unsigned j = 0; j < 4; ++j)
         h0 = (h0 ^ pixels[j]) * m;
   }
   for (; i < bytes; i += 4) {
      uint32_t pixel;
      memcpy(&pixel, row + i, 4);
      if (dst)
         memcpy(dst + i, &pixel, 4);
      h0 = (h0 ^ pixel) * m;
   }
   uint64_t h = (h0 ^ (h1 * 31) ^ (h2 * 1009) ^ (h3 * 65537)) * m;
   return (uint32_t)(h ^ (h >> 32));
}
