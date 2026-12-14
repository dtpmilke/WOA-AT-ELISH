// GDI mirror policy. No Windows dependencies so host tests can cover it.
#pragma once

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
