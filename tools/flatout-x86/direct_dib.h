#pragma once
// Windows declarations must already be visible. BI_RGB accepts top-down
// BGRX rows. Fall back to the original pitch-aware path for padded input.
static inline bool
elish_direct_dib(HDC dc, const void *pixels, unsigned width, unsigned height,
                 size_t pitch)
{
    if (!width || !height || width > 0x1fffffff || height > 0x7fffffff ||
        pitch != width * 4u)
        return false;
    BITMAPINFO info = {};
    info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biWidth = (LONG)width;
    info.bmiHeader.biHeight = -(LONG)height;
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = 32;
    info.bmiHeader.biCompression = BI_RGB;
    return SetDIBitsToDevice(dc, 0, 0, width, height, 0, 0, 0, height,
                             pixels, &info, DIB_RGB_COLORS) == (int)height;
}
