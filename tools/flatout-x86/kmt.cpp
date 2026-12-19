// SPDX-License-Identifier: MIT
// Read-only check of the x86 gdi32 exports and elish KMD identity.
#include <windows.h>
#include <winternl.h>
#include <d3dkmthk.h>
#include <cstdio>
#include "elish_abi.h"
static_assert(sizeof(void*) == 4);

static bool matches(const elish_adapter_info &i) {
    return i.magic == 0x454c4750 && i.version == ELISH_ABI_VERSION &&
           i.chip_id == 0x06050002 && i.va_min == ELISH_GPU_VA_MIN &&
           i.va_max == ELISH_GPU_VA_MAX;
}

int main() {
    elish_adapter_info sample = {0x454c4750, 1, 0x06050002, 0x100000, 0x40000000ULL, 0x100000000ULL};
    if (!matches(sample)) return 1;
    sample.va_max = static_cast<UINT32>(sample.va_max);
    if (matches(sample)) return 1;
    HMODULE gdi = LoadLibraryExW(L"gdi32.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!gdi) return 2;
    const char *required[] = {
#include "imports.inc"
    };
    unsigned missing = 0;
    for (auto name : required) {
        if (!GetProcAddress(gdi, name)) {
            ++missing;
            printf("missing %s\n", name);
        }
    }
    printf("x86 exports=%u missing=%u\n", unsigned(ARRAYSIZE(required)), missing);
    if (missing) return 3;
#define RESOLVE(f) auto p##f = reinterpret_cast<decltype(&f)>(GetProcAddress(gdi, #f))
    RESOLVE(D3DKMTEnumAdapters2);
    RESOLVE(D3DKMTQueryAdapterInfo);
    RESOLVE(D3DKMTCloseAdapter);
    if (!pD3DKMTEnumAdapters2 || !pD3DKMTQueryAdapterInfo || !pD3DKMTCloseAdapter) return 3;
    D3DKMT_ADAPTERINFO adapters[16] = {};
    D3DKMT_ENUMADAPTERS2 en = {};
    en.NumAdapters = ARRAYSIZE(adapters);
    en.pAdapters = adapters;
    NTSTATUS status = pD3DKMTEnumAdapters2(&en);
    printf("enum=%08lx count=%lu\n", (ULONG)status, en.NumAdapters);
    if (status || !en.NumAdapters || en.NumAdapters > ARRAYSIZE(adapters)) return 4;
    bool found = false, close_error = false;
    for (ULONG n = 0; n < en.NumAdapters; ++n) {
        elish_adapter_info info = {};
        D3DKMT_QUERYADAPTERINFO q = {};
        q.hAdapter = adapters[n].hAdapter;
        q.Type = KMTQAITYPE_UMDRIVERPRIVATE;
        q.pPrivateDriverData = &info;
        q.PrivateDriverDataSize = sizeof(info);
        status = pD3DKMTQueryAdapterInfo(&q);
        bool ok = !status && matches(info);
        printf("adapter=%lu query=%08lx elish=%d\n", n, (ULONG)status, ok);
        found |= ok;
        D3DKMT_CLOSEADAPTER c = {};
        c.hAdapter = q.hAdapter;
        close_error |= pD3DKMTCloseAdapter(&c) != 0;
    }
    return close_error ? 5 : found ? 0 : 10;
}
