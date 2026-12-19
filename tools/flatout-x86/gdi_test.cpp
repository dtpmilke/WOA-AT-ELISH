// Memory DC only. No display changes or game access.
#include <windows.h>
#include "direct_dib.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <algorithm>
static_assert(sizeof(void*) == 4);

#define REQUIRE(c) do { if (!(c)) { std::printf("failed line %d\n", __LINE__); std::exit(1); } } while(0)

static void run(int w, int h, int pad) {
    BITMAPINFO info = {};
    info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = 32;
    info.bmiHeader.biCompression = BI_RGB;
    info.bmiHeader.biWidth = w;
    info.bmiHeader.biHeight = -h;
    const int pitch = w + pad;
    std::vector<DWORD> src(pitch*h, 0xff236fba);
    HDC dc[2];
    HBITMAP bmp[2];
    HGDIOBJ old[2];
    void *bits[2];
    for(int i=0; i<2; i++){
        dc[i]=CreateCompatibleDC(nullptr);
        bmp[i]=CreateDIBSection(dc[i], &info, DIB_RGB_COLORS, &bits[i], nullptr, 0);
        REQUIRE(dc[i] && bmp[i] && bits[i]);
        old[i]=SelectObject(dc[i], bmp[i]);
        REQUIRE(old[i]);
    }
    auto present = [&](bool direct) {
        if (direct && elish_direct_dib(dc[1],src.data(),w,h,pitch*4))
            return true;
        for(int y=0;y<h;y++)
            std::memcpy(static_cast<DWORD*>(bits[0])+y*w,src.data()+y*pitch,w*4);
        REQUIRE(StretchBlt(dc[1],0,0,w,h,dc[0],0,0,w,h,SRCCOPY));
        return false;
    };
    src[0]=0xff0000ff; // RGBA bytes for red, misread as BGRX
    present(false);
    REQUIRE(GetPixel(dc[1],0,0)==RGB(0,0,255));
    src[0]=0xffff0000;
    src[w-1]=0xff00ff00;
    src[(h-1)*pitch]=0xff0000ff;
    LARGE_INTEGER f,t,u;
    QueryPerformanceFrequency(&f);
    std::printf("%dx%d pitch=%d RGBA-red->blue", w,h,pitch*4);
    for(bool direct : {false,true}) {
        std::vector<double> ms;
        for(int i=0;i<25;i++){
            src[pitch+1]=0xff000000 | (i+direct*50);
            QueryPerformanceCounter(&t);
            REQUIRE(present(direct)==(direct && !pad));
            GdiFlush();
            QueryPerformanceCounter(&u);
            REQUIRE(GetPixel(dc[1],0,0)==RGB(255,0,0));
            REQUIRE(GetPixel(dc[1],w-1,0)==RGB(0,255,0));
            REQUIRE(GetPixel(dc[1],0,h-1)==RGB(0,0,255));
            REQUIRE(GetPixel(dc[1],1,1)==RGB(0,0,i+direct*50));
            REQUIRE(GetPixel(dc[1],w-1,h-1)==RGB(35,111,186));
            if(i>=4) ms.push_back(1000.0*(u.QuadPart-t.QuadPart)/f.QuadPart);
        }
        std::sort(ms.begin(),ms.end());
        std::printf(" %s=%.3fms", direct?(pad?"fallback":"direct"):"copy", ms[ms.size()/2]);
    }
    std::puts(" BGRA OK");
    for(int i=0;i<2;i++){
        SelectObject(dc[i], old[i]); DeleteObject(bmp[i]); DeleteDC(dc[i]);
    }
}
int main(){run(64,64,0);run(314,50,6);run(1280,800,0);run(2560,1600,0);}
