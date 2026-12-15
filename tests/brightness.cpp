#include <cstdio>
#include <cstdlib>
#include "../gpu-kmd/elish_brightness.h"

int main() {
    int fails = 0;

    if (EgBrightnessPctToLevel(0) != 0) {
        std::printf("FAIL: pct 0 -> %lu (expected 0)\n", EgBrightnessPctToLevel(0));
        fails++;
    }
    if (EgBrightnessPctToLevel(1) != ELISH_BL_MIN_LIT) {
        std::printf("FAIL: pct 1 -> %lu (expected %u)\n", EgBrightnessPctToLevel(1), ELISH_BL_MIN_LIT);
        fails++;
    }
    if (EgBrightnessPctToLevel(100) != ELISH_BL_MAX) {
        std::printf("FAIL: pct 100 -> %lu (expected %u)\n", EgBrightnessPctToLevel(100), ELISH_BL_MAX);
        fails++;
    }
    if (EgBrightnessPctToLevel(255) != ELISH_BL_MAX) {
        std::printf("FAIL: pct 255 clamp -> %lu (expected %u)\n", EgBrightnessPctToLevel(255), ELISH_BL_MAX);
        fails++;
    }
    if (EgBrightnessLevelToPct(0) != 0 || EgBrightnessLevelToPct(ELISH_BL_MAX) != 100 ||
        EgBrightnessLevelToPct(99999) != 100) {
        std::printf("FAIL: boundary inverse mapping\n");
        fails++;
    }

    unsigned long prev = 0;
    for (unsigned p = 0; p <= 100; p++) {
        unsigned long lvl = EgBrightnessPctToLevel((unsigned char)p);
        if (lvl < prev || lvl > ELISH_BL_MAX) {
            std::printf("FAIL: non-monotonic at pct %u: %lu < %lu\n", p, lvl, prev);
            fails++;
        }
        unsigned char back = EgBrightnessLevelToPct(lvl);
        int diff = (int)back - (int)p;
        if (diff < -1 || diff > 1) {
            std::printf("FAIL: round-trip at pct %u -> lvl %lu -> pct %u\n", p, lvl, (unsigned)back);
            fails++;
        }
        prev = lvl;
    }

    unsigned char prevPct = 0;
    for (unsigned long lvl = 0; lvl <= ELISH_BL_MAX; lvl++) {
        unsigned char pct = EgBrightnessLevelToPct(lvl);
        if (pct < prevPct || pct > 100) {
            std::printf("FAIL: inverse non-monotonic at lvl %lu: %u < %u\n", lvl, (unsigned)pct, (unsigned)prevPct);
            fails++;
        }
        prevPct = pct;
    }

    if (fails) {
        std::printf("brightness test FAILED (%d)\n", fails);
        return 1;
    }
    std::printf("brightness test OK (101 pct steps, 2048 levels)\n");
    return 0;
}
