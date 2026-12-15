#ifndef ELISH_BRIGHTNESS_H
#define ELISH_BRIGHTNESS_H

/*
 * Percent (0..100) <-> KTZ8866 backlight level (0..2047) conversion.
 * Matches backlight/brightness.c using pure integer arithmetic so it is safe
 * at any kernel-mode IRQL without touching floating-point state.
 * Level 0 turns the backlight off; 1% maps to level 8 (dimmest visibly lit).
 */
#define ELISH_BL_MAX      2047u
#define ELISH_BL_MIN_LIT  8u

static __inline unsigned long EgBrightnessPctToLevel(unsigned char pct)
{
    if (pct == 0u) {
        return 0u;
    }
    if (pct > 100u) {
        pct = 100u;
    }
    return ELISH_BL_MIN_LIT +
           ((ELISH_BL_MAX - ELISH_BL_MIN_LIT) * (unsigned long)pct * (unsigned long)pct) / 10000u;
}

static __inline unsigned char EgBrightnessLevelToPct(unsigned long level)
{
    unsigned char p = 0u;

    if (level >= ELISH_BL_MAX) {
        return 100u;
    }
    while (p < 100u && EgBrightnessPctToLevel((unsigned char)(p + 1u)) <= level) {
        p++;
    }
    return p;
}

#endif /* ELISH_BRIGHTNESS_H */
