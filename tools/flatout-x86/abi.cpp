// SPDX-License-Identifier: MIT
#include <stddef.h>
#include "elish_abi.h"

static_assert(sizeof(void *) == EXPECT_PTR);
static_assert(ELISH_ABI_VERSION == 1);
static_assert(sizeof(elish_adapter_info) == 32);
static_assert(offsetof(elish_adapter_info, chip_id) == 8);
static_assert(offsetof(elish_adapter_info, va_min) == 16);
static_assert(offsetof(elish_adapter_info, va_max) == 24);
static_assert(ELISH_GPU_VA_MAX == 0x100000000ULL);
static_assert(ELISH_GPU_VA_MIN == 0x40000000ULL);
static_assert(ELISH_SUBMIT_MAGIC == 0x31425345u);
static_assert(sizeof(elish_ib) == 16);
static_assert(offsetof(elish_ib, dwords) == 8);
static_assert(offsetof(elish_ib, flags) == 12);
static_assert(offsetof(elish_submit, ibs) == 16);
static_assert(sizeof(elish_submit) == 4096);
static_assert(offsetof(elish_submit, ibs[254]) == 4080);
