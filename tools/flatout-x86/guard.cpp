// SPDX-License-Identifier: MIT
#include "wddm_guard.h"
#include <cassert>
#include <cstdio>
int main()
{
   static_assert(sizeof(void*) == 4);
   uint64_t completed = 0;
   unsigned polls = 0;
   bool advance = false;
   auto wait = [&](bool pending, bool mapped, uint64_t target) {
      polls = 0;
      return elish_wait_paging(pending, mapped, target,
          [&] { return completed; }, [&] { return polls >= 2; },
          [&] { ++polls; if (advance) ++completed; });
   };
   assert(wait(false, false, 0));
   assert(!wait(true, true, 0));
   assert(!wait(true, false, 1));
   assert(!wait(true, true, 1) && polls == 2);
   completed = 0xffffffffULL;
   advance = true;
   assert(wait(true, true, 0x100000000ULL) && polls == 1);
   assert(wait(false, true, completed) && polls == 0);
   assert(elish_can_release(false, 0, 0));
   assert(elish_can_release(false, 7, 7));
   assert(!elish_can_release(false, 8, 7));
   assert(!elish_can_release(true, 7, 7));
   assert(!elish_can_release(true, 0, UINT64_MAX));
   puts("x86 paging and release guards passed");
}
