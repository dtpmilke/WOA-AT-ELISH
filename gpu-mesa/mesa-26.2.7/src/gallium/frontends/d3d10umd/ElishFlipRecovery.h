#pragma once

// front is the programmed target, not necessarily the latched buffer.
template<class Reply>
static bool ElishLatched(const Reply &r)
{
   return r.front <= 1u && !r.pending && r.waited_us != ~0u;
}

template<class Reply, class Escape>
static bool ElishRecoverFront0(unsigned waitCommand, Escape escape)
{
   Reply r = {};
   if (escape(waitCommand, 20000u, &r) || !ElishLatched(r))
      return false;
   if (r.front == 0)
      return true;
   if (escape(0, 0, &r) || r.waited_us == ~0u)
      return false;
   return !escape(waitCommand, 20000u, &r) && ElishLatched(r) && r.front == 0;
}

// Check frame dimensions against framebuffer dimensions without locking a screen.
static inline bool ElishFbDimsFit(unsigned srcW, unsigned srcH,
                                  unsigned fbW, unsigned fbH,
                                  unsigned rotEff, int rotState,
                                  unsigned *outRotEff)
{
   if (fbW == 0 || fbH == 0)
      return false;
   if (srcW == fbW && srcH == fbH) {
      if (outRotEff)
         *outRotEff = 1u;
      return true;
   }
   if ((rotEff == 2u || rotEff == 4u) && rotState >= 0 && srcW == fbH && srcH == fbW) {
      if (outRotEff)
         *outRotEff = rotEff;
      return true;
   }
   return false;
}

// A full output may still need CPU rotation when GPU rotation is unavailable.
// Inspect the resource dimensions, never the clipped dirty-row interval.
static inline bool ElishAuxiliaryPresent(unsigned w, unsigned h, unsigned fbW, unsigned fbH)
{
   return fbW && fbH && !(w == fbW && h == fbH) && !(w == fbH && h == fbW);
}

static inline bool ElishFwIdleOk(bool stuck, long err)
{
   return !stuck && err == 0;
}

enum ElishDbResult {
   ELISH_DB_OK = 0,
   ELISH_DB_TRANSIENT = 1,
   ELISH_DB_DISABLE = 2,
};

static inline ElishDbResult ElishDbClassify(bool fwOk, long querySt, bool latched, long flipSt)
{
   if (!fwOk || querySt != 0 || flipSt != 0)
      return ELISH_DB_DISABLE;
   if (!latched)
      return ELISH_DB_TRANSIENT;
   return ELISH_DB_OK;
}
