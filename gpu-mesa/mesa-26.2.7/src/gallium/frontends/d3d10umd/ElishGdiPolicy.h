// GDI mirror policy. No Windows dependencies so host tests can cover it.
#pragma once
#include <stdint.h>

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
