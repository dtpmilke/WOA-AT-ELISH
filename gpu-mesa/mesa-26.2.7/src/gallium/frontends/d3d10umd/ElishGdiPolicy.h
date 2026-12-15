// GDI mirror policy. No Windows dependencies so host tests can cover it.
#pragma once
#include <stdint.h>

// D3D can retain a PS binding across Present. The normal bind path still
// handles new views later in the frame. ElishGdiRefresh deduplicates locks.
template<class DeviceT, class Visit>
static inline void
ElishRefreshRetainedViews(DeviceT *dev, Visit visit)
{
   if (!dev->ngdi || (dev->gdi_draw_valid && dev->gdi_draw_serial == dev->present_serial))
      return;
   dev->gdi_draw_serial = dev->present_serial;
   dev->gdi_draw_valid = true;
   for (auto *texture : dev->gdi_ps)
      if (texture)
         visit(dev, texture);
}

// A recycled pipe_resource address must not inherit a clean scanout range
// or a binding belonging to the previous allocation.
template<class DeviceT, class TextureT>
static inline void
ElishForgetTexture(DeviceT *dev, TextureT *texture)
{
   if (!texture)
      return;
   for (auto &bound : dev->gdi_ps)
      if (bound == texture)
         bound = nullptr;
   for (auto &entry : dev->edirty)
      if (entry.res == texture)
         entry = {};
}

// Keep the sampling phase local to the mirror. A surface bound every
// eighth Present would otherwise always sample the same rows.
static inline unsigned
ElishGdiNextPhase(unsigned &phase)
{
   return phase++ & 7u;
}

// Measure from completion so a slow upload cannot alone trigger the next scan.
static inline bool
ElishGdiAfterPause(int64_t now, int64_t lastCompletion)
{
   return lastCompletion > 0 && now >= lastCompletion &&
          now - lastCompletion >= 100000000LL;
}

// Retry a persistently inaccessible surface at most once every 8 presents.
// Unsigned subtraction also works when present_serial wraps.
static inline bool
ElishGdiShouldRefresh(unsigned serial, unsigned last, unsigned consecutiveFailures)
{
   return serial != last && (consecutiveFailures < 8 || serial - last >= 8);
}

static inline bool
ElishGdiCompareAll(int measuredMode, unsigned width, unsigned height, bool recovering)
{
   // Thin controls can change entirely between two sampled rows. Limit the
   // additional per-refresh reads to surfaces no larger than 256 KiB (BGRA).
   return recovering || measuredMode > 0 || (height && width <= 65536u / height);
}
