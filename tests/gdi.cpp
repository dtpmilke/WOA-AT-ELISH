#include "../gpu-mesa/mesa-26.2.7/src/gallium/frontends/d3d10umd/ElishGdiPolicy.h"
#include <cassert>
#include <climits>
int main() {
   unsigned phase = 0, before = 0, after = 0;
   for (unsigned serial = 8; serial <= 64; serial += 8) {
      before |= 1u << (serial & 7u);
      after |= 1u << ElishGdiNextPhase(phase);
   }
   assert(before == 1 && after == 255);
   phase = UINT_MAX;
   assert(ElishGdiNextPhase(phase) == 7);
   assert(ElishGdiNextPhase(phase) == 0);
   assert(!ElishGdiAfterPause(200000000, 0));
   assert(!ElishGdiAfterPause(10, 11));
   assert(!ElishGdiAfterPause(100000000, 1));
   assert(ElishGdiAfterPause(100000001, 1));
   assert(!ElishGdiAfterPause(200000000, 192000000));
   assert(!ElishGdiShouldRefresh(1, 1, 0));
   assert(ElishGdiShouldRefresh(2, 1, 7));
   assert(!ElishGdiShouldRefresh(8, 1, 8));
   assert(ElishGdiShouldRefresh(9, 1, 8));
   assert(ElishGdiShouldRefresh(4, UINT_MAX - 3, 8));
   assert(ElishGdiCompareAll(-1, 256, 256, false));
   assert(!ElishGdiCompareAll(-1, 257, 256, false));
   assert(ElishGdiCompareAll(-1, 1600, 2560, true));
   assert(ElishGdiCompareAll(1, 1600, 2560, false));
   assert(!ElishGdiCompareAll(0, 1600, 2560, false));
}
