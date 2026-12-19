// SPDX-License-Identifier: MIT
#pragma once
#include "elish_abi.h"

// A650 is A6xx Gen3. The GPU interprets GMEM addresses as offsets.
// Keep the KMD budget even though the Linux catalogue lists 1152 KiB.
struct elish_gmem_plan {
   bool allow_tiles;
   unsigned bytes;
   unsigned base;
};

static inline elish_gmem_plan
elish_gmem(const elish_adapter_info &i, const char *option, bool force_sysmem)
{
   const bool exact = i.magic == 0x454c4750u && i.version == ELISH_ABI_VERSION &&
      i.chip_id == 0x06050002u && i.va_min == ELISH_GPU_VA_MIN &&
      i.va_max == ELISH_GPU_VA_MAX &&
      (i.gmem_size == 0x100000u || i.gmem_size == 0x120000u);
   const bool requested = option && option[0] == '1' && option[1] == 0;
   if (exact && requested && !force_sysmem)
      return {true, i.gmem_size, 0u};
   return {false, 0x100000u, 0u};
}
