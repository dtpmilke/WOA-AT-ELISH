#pragma once
#include <windows.h>
#include "ElishRowHash.h"

// Only CPU access to disjoint rows of locked and mapped surfaces. No DDI or pipe calls
// are allowed on pool threads. Each job belongs to one synchronous refresh.
struct ElishGdiScan {
   const uint8_t *base;
   unsigned width, height, pitch;
   uint32_t *hashes;
   uint8_t *dst;
   unsigned stride;
   uint16_t *changed;
   volatile LONG next;
};

static inline bool ElishLargeGdiScan(unsigned w, unsigned h)
{
   return h >= 128 && h <= 65536 && w <= 65536 && uint64_t(w) * h >= 256u * 1024u;
}

// Include the caller in the two/four-reader budget per surface. Six
// readers helped the simple GDI test but slowed Task Manager on elish.
static inline unsigned ElishGdiHelpers(unsigned w, unsigned h)
{
   if (!ElishLargeGdiScan(w, h))
      return 0;
   return uint64_t(w) * h >= 512u * 1024u ? 3u : 1u;
}

static inline void ElishScanBlocks(ElishGdiScan *job)
{
   const LONG rows = 16;
   for (;;) {
      const unsigned start = (unsigned)InterlockedExchangeAdd(&job->next, rows);
      if (start >= job->height)
         break;
      const unsigned end = start + rows < job->height ? start + rows : job->height;
      uint16_t mask = 0;
      for (unsigned y = start; y < end; ++y) {
         auto dst = job->dst ? job->dst + (size_t)y * job->stride : nullptr;
         const uint32_t hash = ElishRowHash(job->base + (size_t)y * job->pitch, job->width, dst);
         if (job->changed && job->hashes[y] != hash)
            mask |= 1u << (y - start);
         job->hashes[y] = hash;
      }
      if (job->changed)
         job->changed[start / rows] = mask;
   }
}

static void CALLBACK ElishScanCallback(PTP_CALLBACK_INSTANCE, void *ctx, PTP_WORK)
{
   ElishScanBlocks(static_cast<ElishGdiScan *>(ctx));
}

// The submitting thread can finish every block even if the pool is busy.
// Once it exhausts the queue only already-running callbacks can own rows.
static inline bool ElishScanRows(const uint8_t *base, unsigned w, unsigned h,
                                 unsigned pitch, uint32_t *hashes, bool usePool,
                                 uint8_t *dst = nullptr, unsigned stride = 0,
                                 uint16_t *changed = nullptr)
{
   ElishGdiScan job = {base, w, h, pitch, hashes, dst, stride, changed, 0};
   const unsigned helpers = usePool ? ElishGdiHelpers(w, h) : 0;
   PTP_WORK work = helpers
      ? CreateThreadpoolWork(ElishScanCallback, &job, nullptr) : nullptr;
   if (!work) {
      ElishScanBlocks(&job);
      return false;
   }
   for (unsigned i = 0; i < helpers; ++i)
      SubmitThreadpoolWork(work);
   ElishScanBlocks(&job);
   WaitForThreadpoolWorkCallbacks(work, TRUE);
   CloseThreadpoolWork(work);
   return true;
}
