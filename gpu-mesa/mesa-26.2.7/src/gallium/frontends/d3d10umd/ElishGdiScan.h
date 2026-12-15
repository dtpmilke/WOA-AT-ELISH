#pragma once
#include <windows.h>
#include "ElishRowHash.h"

// Only CPU reads of a locked, pitched surface. No device, DDI or pipe calls
// are allowed on pool threads. Each job belongs to one synchronous refresh.
struct ElishGdiScan {
   const uint8_t *base;
   unsigned width, height, pitch;
   uint32_t *hashes;
   volatile LONG next;
};

static inline bool ElishLargeGdiScan(unsigned w, unsigned h)
{
   return h >= 128 && h <= 65536 && w <= 65536 && uint64_t(w) * h >= 512u * 1024u;
}

static inline void ElishScanBlocks(ElishGdiScan *job)
{
   const LONG rows = 16;
   for (;;) {
      const unsigned start = (unsigned)InterlockedExchangeAdd(&job->next, rows);
      if (start >= job->height)
         break;
      const unsigned end = start + rows < job->height ? start + rows : job->height;
      for (unsigned y = start; y < end; ++y)
         job->hashes[y] = ElishRowHash(job->base + (size_t)y * job->pitch, job->width);
   }
}

static void CALLBACK ElishScanCallback(PTP_CALLBACK_INSTANCE, void *ctx, PTP_WORK)
{
   ElishScanBlocks(static_cast<ElishGdiScan *>(ctx));
}

// The submitting thread can finish every block even if the pool is busy.
// Once it exhausts the queue only already-running callbacks can own rows.
static inline bool ElishScanRows(const uint8_t *base, unsigned w, unsigned h,
                                 unsigned pitch, uint32_t *hashes, bool usePool)
{
   ElishGdiScan job = {base, w, h, pitch, hashes, 0};
   PTP_WORK work = usePool && ElishLargeGdiScan(w, h)
      ? CreateThreadpoolWork(ElishScanCallback, &job, nullptr) : nullptr;
   if (!work) {
      for (unsigned y = 0; y < h; ++y)
         hashes[y] = ElishRowHash(base + (size_t)y * pitch, w);
      return false;
   }
   const unsigned helpers = uint64_t(w) * h >= 1024u * 1024u ? 3u : 1u;
   for (unsigned i = 0; i < helpers; ++i)
      SubmitThreadpoolWork(work);
   ElishScanBlocks(&job);
   WaitForThreadpoolWorkCallbacks(work, TRUE);
   CloseThreadpoolWork(work);
   return true;
}
