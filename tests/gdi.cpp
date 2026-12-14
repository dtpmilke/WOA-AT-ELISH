#include "../gpu-mesa/mesa-26.2.7/src/gallium/frontends/d3d10umd/ElishGdiPolicy.h"
#include <cassert>
#include <climits>
int main() {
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
