#include <assert.h>
#include <stdint.h>
#include <stdio.h>

struct Bank { uint32_t ctrl, ready, status[16], reads[16], polls; };
static uint32_t fake(struct Bank *b, unsigned off)
{
    if (off == 4) return b->ctrl;
    if (off == 0xe4) { b->polls++; return b->ready; }
    assert(off >= 0xa0 && off <= 0xdc && !(off % 4));
    unsigned ch = (off - 0xa0) / 4;
    b->reads[ch]++;
    if (ch == 1 && b->reads[ch] < 3) return 0;
    return b->status[ch];
}
#define TS_READ(base, off) fake(base, off)
#include "sample.h"

int main(int argc, char **argv)
{
    assert(argc == 2 && sizeof(TS_SAMPLE) == 116);
    struct Bank a = {0}, b = {0};
    void *banks[] = {&a, &b};
    TS_SAMPLE s;
    a.ctrl = 0xffff << 3;
    b.ctrl = UINT32_MAX;
    TsSample(&s, banks, banks);
    assert(!s.enabled && !s.ready && !s.valid && !a.polls && !b.polls);
    a.ctrl |= 1;
    b.ctrl = a.ctrl;
    b.ready = UINT32_MAX;
    TsSample(&s, banks, banks);
    assert(s.enabled == 0x1ffffff && !s.ready && !s.valid && !a.reads[0] && !b.reads[0]);
    a.ready = b.ready = 8;
    const unsigned temp[] = {384,442,434,418,438,465,477,484,477,473,477,484,480,
                             473,473,376,405,386,413,401,405,401,405,393,405};
    for (unsigned i = 0; i < ELISH_CHANNELS; ++i)
        (i < 16 ? &a : &b)->status[i % 16] = (1u << 21) | temp[i];
    TsSample(&s, banks, banks);
    assert(s.ready == 3 && s.valid == s.enabled && s.valid == 0x1ffffff);
    assert(a.reads[1] == 3 && !b.reads[9]);
    for (unsigned i = 0; i < ELISH_CHANNELS; ++i) assert(s.milli[i] == (LONG)temp[i]*100);
    FILE *file = NULL;
    assert(fopen_s(&file, argv[1], "wb") == 0);
    assert(file && fwrite(&s, sizeof(s), 1, file) == 1 && fclose(file) == 0);
    a.ctrl = (7 << 3) | 1;
    a.status[0] = UINT32_MAX;
    a.status[1] = (1 << 21) | 0xfff;
    a.status[2] = 123;
    b.ctrl = 0;
    TsSample(&s, banks, banks);
    assert(s.enabled == 7 && s.ready == 1 && s.valid == 2 && s.milli[1] == -100);
    assert(!s.milli[0] && !s.milli[24] && a.reads[0] == 4 && a.reads[2] == 4);
    assert(TsMilli(2048) == -204800 && TsMilli(2047) == 204700);
    puts("TSENS register fixtures PASS");
}
