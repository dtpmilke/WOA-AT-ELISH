/* SMBIOS values observed together on the Wi-Fi K81A board. */
#pragma once
#include <stddef.h>

typedef int (*TsMatch)(void *context, const wchar_t *name, const wchar_t *expected,
                       size_t bytes);

static inline int TsBoardMatches(void *context, TsMatch matches)
{
    static const wchar_t model[] = L"Xiaomi Pad 5 Pro";
    static const wchar_t sku[] = L"M2105K81AC";
    static const wchar_t board[] = L"K81A";
    return matches(context, L"SystemProductName", model, sizeof(model)) &&
           matches(context, L"SystemSKU", sku, sizeof(sku)) &&
           matches(context, L"BaseBoardProduct", board, sizeof(board));
}
