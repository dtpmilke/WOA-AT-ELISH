// SPDX-License-Identifier: MIT
#include "gmem_plan.h"
#include <cassert>
#include <cstdio>
static_assert(sizeof(void*) == 4);
static_assert(sizeof(elish_adapter_info) == 32);

int main() {
   const elish_adapter_info good = {0x454c4750u, 1, 0x06050002u, 0x100000u,
                                   0x40000000ull, 0x100000000ull};
   auto check = [](const elish_adapter_info &i) {
      auto p = elish_gmem(i, "1", false);
      assert(!p.allow_tiles && p.bytes == 0x100000u);
   };
   const char *off[] = {nullptr, "", "true", "0", "10", "1 "};
   for (auto s : off) assert(!elish_gmem(good, s, false).allow_tiles);
   assert(!elish_gmem(good, "1", true).allow_tiles);
   auto p = elish_gmem(good, "1", false);
   assert(p.allow_tiles && p.base == 0 && p.bytes == good.gmem_size);
   auto x = good; x.gmem_size = 0x120000;
   p = elish_gmem(x, "1", false);
   assert(p.allow_tiles && p.base == 0 && p.bytes == x.gmem_size);
   x = good; x.magic = 0; check(x);
   x = good; x.version++; check(x);
   x = good; x.chip_id--; check(x);
   x = good; x.gmem_size = 0; check(x);
   x = good; x.gmem_size = 0x100001; check(x);
   x = good; x.gmem_size = 0x200000; check(x);
   x = good; x.va_min++; check(x);
   x = good; x.va_max = (unsigned)x.va_max; check(x);
   puts("A650 GMEM: opt-in, ABI, 64-bit VA, size, sysmem override OK");
}
