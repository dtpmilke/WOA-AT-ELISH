// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>

// A pending operation requires a real fence. Never infer completion from
// a missing mapping or from a zero-initialized output on STATUS_PENDING.
template<typename Read, typename Expired, typename Pause>
static bool elish_wait_paging(bool pending, bool mapped, uint64_t target,
                              Read read, Expired expired, Pause pause)
{
   if (!target)
      return !pending;
   if (!mapped)
      return false;
   while (read() < target) {
      if (expired())
         return false;
      pause();
   }
   return true;
}

// A failed submit may follow a successful batch. A failed signal can leave
// all of them untracked. Only the OS may reclaim those allocations at teardown.
static bool elish_can_release(bool quarantined, uint64_t required, uint64_t done)
{
   return !quarantined && required <= done;
}
