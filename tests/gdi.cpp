#include "../gpu-mesa/mesa-26.2.7/src/gallium/frontends/d3d10umd/ElishGdiPolicy.h"
#include <cassert>
#include <climits>
static void retained_views() {
   struct Texture { unsigned serial, locks, source, mirror; };
   struct FakeDevice {
      unsigned ngdi, present_serial, gdi_draw_serial;
      bool gdi_draw_valid;
      Texture *gdi_ps[4];
      struct { Texture *res; int y0, y1; } edirty[2];
   } d{};
   Texture window{0,0,1,0}, other{};
   auto refresh = [](FakeDevice *dev, Texture *tex) {
      unsigned frame = dev->present_serial + 1;
      if (ElishGdiShouldRefresh(frame, tex->serial, 0)) {
         tex->serial = frame;
         tex->mirror = tex->source;
         ++tex->locks;
      }
   };
   d.ngdi = 1;
   d.gdi_ps[0] = d.gdi_ps[3] = &window;
   refresh(&d, &window);
   ElishRefreshRetainedViews(&d, refresh);
   assert(window.locks == 1 && window.mirror == 1);
   ++d.present_serial;
   window.source = 2;
   // No SetShaderResources on the next frame.
   assert(window.mirror != window.source);
   ElishRefreshRetainedViews(&d, refresh);
   ElishRefreshRetainedViews(&d, refresh);
   assert(window.locks == 2 && window.mirror == 2);
   d.gdi_ps[1] = &other;
   d.edirty[0] = {&window,0,0};
   d.edirty[1] = {&other,4,8};
   ElishForgetTexture(&d, &window);
   assert(!d.edirty[0].res && d.edirty[1].res == &other && d.edirty[1].y1 == 8);
   assert(!d.gdi_ps[0] && !d.gdi_ps[3] && d.gdi_ps[1] == &other);
   ++d.present_serial;
   ElishRefreshRetainedViews(&d, refresh);
   assert(window.locks == 2 && other.locks == 1);
   d.present_serial = UINT_MAX;
   ElishRefreshRetainedViews(&d, refresh);
   ++d.present_serial;
   ElishRefreshRetainedViews(&d, refresh);
   assert(other.locks == 3);
}
int main() {
   retained_views();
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
