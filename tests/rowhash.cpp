#include "../gpu-mesa/mesa-26.2.7/src/gallium/frontends/d3d10umd/ElishRowHash.h"
#include <cstdio>

int main()
{
   alignas(64) uint32_t row[2561];
   unsigned missed = 0, cases = 0;
   const unsigned widths[] = {1, 15, 16, 17, 31, 32, 33, 2560};
   for (unsigned w : widths) {
      memset(row, 0, sizeof row);
      const auto baseline = ElishRowHash(reinterpret_cast<const uint8_t *>(row), w);
      auto check = [&] {
         ++cases;
         if (ElishRowHash(reinterpret_cast<const uint8_t *>(row), w) == baseline)
            ++missed;
      };
      for (unsigned x = 0; x < w; ++x) {
         for (unsigned b = 0; b < 32; ++b) {
            row[x] = 1u << b;
            check();
         }
         row[x] = 0;
         if (x + 2 < w) {
            row[x] = 2;
            row[x + 2] = 1;
            check();
            row[x] = row[x + 2] = 0;
         }
      }
      row[w] = ~0u;
      if (ElishRowHash(reinterpret_cast<const uint8_t *>(row), w) != baseline)
         return 2;
   }
   std::printf("missed=%u cases=%u\n", missed, cases);
   return missed != 0;
}
