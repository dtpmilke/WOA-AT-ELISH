/* Fixed elish channel layout from the original elishtsens monitor.
 * Bit i corresponds to controller i/16, channel i%16. Temperatures in mC.
 * TS_READ(base, offset) reads one 32-bit register or a test fixture. */
#pragma once
#ifndef _KERNEL_MODE
#include <stdint.h>
typedef uint32_t ULONG;
typedef int32_t LONG;
#endif

#define ELISH_CHANNELS 25
#define ELISH_SILVER 0x001eu  /* cpu-0-0 .. cpu-0-3 */
#define ELISH_BIG    0x7f80u  /* cpu-1-0 .. cpu-1-7, excludes GPU */
#define ELISH_GPU0 15
#define ELISH_GPU1 24
#define ELISH_DDR  19

typedef struct {
    ULONG version;
    ULONG enabled;
    ULONG ready;
    ULONG valid;
    LONG milli[ELISH_CHANNELS];
} TS_SAMPLE;

static inline LONG TsMilli(ULONG status)
{
    LONG n = (LONG)(status & 0xfffu);
    return (n >= 2048 ? n - 4096 : n) * 100;
}

static inline void TsSample(TS_SAMPLE *out, void *ctrl[2], void *tm[2])
{
    TS_SAMPLE sample = {0};
    sample.version = 1;
    for (unsigned bank = 0; bank < 2; ++bank) {
        ULONG control = TS_READ(ctrl[bank], 4);
        if (!(control & 1u) || control == 0xffffffffu)
            continue;
        ULONG mask = (control >> 3) & (bank ? 0x1ffu : 0xffffu);
        sample.enabled |= mask << (bank * 16);
        if (!mask)
            continue;
        ULONG ready = TS_READ(tm[bank], 0xe4);
        if (!(ready & 8u) || ready == 0xffffffffu)
            continue;
        sample.ready |= 1u << bank;
        for (unsigned ch = 0; ch < 16; ++ch) {
            if (!(mask & (1u << ch)))
                continue;
            for (unsigned retry = 0; retry < 3; ++retry) {
                ULONG status = TS_READ(tm[bank], 0xa0 + 4 * ch);
                if (status == 0xffffffffu || !(status & (1u << 21)))
                    continue;
                unsigned i = bank * 16 + ch;
                sample.milli[i] = TsMilli(status);
                sample.valid |= 1u << i;
                break;
            }
        }
    }
    *out = sample;
}
