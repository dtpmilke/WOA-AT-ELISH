// SPDX-License-Identifier: MIT
// Offline DXVK smoke test. Never silently substitute system D3D9.
#include <windows.h>
#include <d3d9.h>
#include <cstdio>
#include <cstring>
static_assert(sizeof(void*) == 4);

template<class T> struct Com {
    T *p = nullptr;
    ~Com() { if (p) p->Release(); }
    T *operator->() const { return p; }
};
#define CHECK(expr) do { HRESULT hr = (expr); if (FAILED(hr)) { \
    printf("%s failed 0x%08lx\n", #expr, (unsigned long)hr); return 5; } } while (0)

static int render(HWND window, IDirect3D9 *api, bool visible) {
    D3DADAPTER_IDENTIFIER9 id = {};
    CHECK(api->GetAdapterIdentifier(0, 0, &id));
    printf("adapter=%s vendor=%04lx device=%04lx\n", id.Description, id.VendorId, id.DeviceId);
    D3DPRESENT_PARAMETERS pp = {};
    pp.BackBufferWidth = pp.BackBufferHeight = 64;
    pp.BackBufferFormat = D3DFMT_X8R8G8B8;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    pp.hDeviceWindow = window;
    pp.Windowed = TRUE;
    pp.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> dev;
    CHECK(api->CreateDevice(0, D3DDEVTYPE_HAL, window, D3DCREATE_HARDWARE_VERTEXPROCESSING, &pp, &dev.p));
    struct Vertex { float x, y, z, rhw; DWORD color; };
    const Vertex v[] = {{8,8,0,1,0xffff0000}, {56,8,0,1,0xffff0000}, {32,56,0,1,0xffff0000}};
    CHECK(dev->Clear(0, nullptr, D3DCLEAR_TARGET, 0xff0000ff, 1, 0));
    CHECK(dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE));
    CHECK(dev->SetRenderState(D3DRS_LIGHTING, FALSE));
    CHECK(dev->SetFVF(D3DFVF_XYZRHW | D3DFVF_DIFFUSE));
    CHECK(dev->BeginScene());
    HRESULT draw = dev->DrawPrimitiveUP(D3DPT_TRIANGLELIST, 1, v, sizeof(Vertex));
    CHECK(dev->EndScene());
    CHECK(draw);
    Com<IDirect3DSurface9> rt, cpu;
    CHECK(dev->GetRenderTarget(0, &rt.p));
    CHECK(dev->CreateOffscreenPlainSurface(64, 64, pp.BackBufferFormat, D3DPOOL_SYSTEMMEM, &cpu.p, nullptr));
    CHECK(dev->GetRenderTargetData(rt.p, cpu.p));
    D3DLOCKED_RECT lock = {};
    CHECK(cpu->LockRect(&lock, nullptr, D3DLOCK_READONLY));
    auto rgb = [&](int x, int y) {
        DWORD value;
        memcpy(&value, static_cast<const char*>(lock.pBits) + y * lock.Pitch + 4*x, 4);
        return value & 0xffffffUL;
    };
    auto center = rgb(32,32), corner = rgb(1,1);
    CHECK(cpu->UnlockRect());
    printf("center=%06lx corner=%06lx\n", center, corner);
    if (center != 0xff0000 || corner != 0x0000ff) return 6;
    HRESULT present = dev->Present(nullptr, nullptr, nullptr, nullptr);
    printf("Present=0x%08lx\n", (unsigned long)present);
    if (present != D3D_OK) return 7;
    if (!visible) return 0;
    // DXVK can queue the present. Read only our client DC, after GDI conversion.
    HDC dc = GetDC(window);
    if (!dc) return 9;
    COLORREF mid = CLR_INVALID, edge = CLR_INVALID;
    for (int i = 0; i < 100; ++i) {
        mid = GetPixel(dc, 32, 32);
        edge = GetPixel(dc, 1, 1);
        if (mid == RGB(255,0,0) && edge == RGB(0,0,255)) break;
        Sleep(10);
    }
    ReleaseDC(window, dc);
    printf("GDI center=%u,%u,%u corner=%u,%u,%u\n",
        GetRValue(mid), GetGValue(mid), GetBValue(mid),
        GetRValue(edge), GetGValue(edge), GetBValue(edge));
    return mid == RGB(255,0,0) && edge == RGB(0,0,255) ? 0 : 12;
}

// 160 screen-space cells. A far green pass must fail the depth test
// inside each cell and fill the one-pixel border around its near quad.
static int native_depth(HWND window, IDirect3D9 *api) {
    D3DADAPTER_IDENTIFIER9 id = {};
    CHECK(api->GetAdapterIdentifier(0, 0, &id));
    printf("adapter=%s vendor=%04lx device=%04lx\n", id.Description, id.VendorId, id.DeviceId);
    D3DPRESENT_PARAMETERS pp = {};
    pp.BackBufferWidth = 2560;
    pp.BackBufferHeight = 1600;
    pp.BackBufferFormat = D3DFMT_X8R8G8B8;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    pp.hDeviceWindow = window;
    pp.Windowed = TRUE;
    pp.EnableAutoDepthStencil = TRUE;
    pp.AutoDepthStencilFormat = D3DFMT_D24X8;
    pp.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
    Com<IDirect3DDevice9> dev;
    CHECK(api->CreateDevice(0, D3DDEVTYPE_HAL, window, D3DCREATE_HARDWARE_VERTEXPROCESSING, &pp, &dev.p));
    CHECK(dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE));
    CHECK(dev->SetRenderState(D3DRS_LIGHTING, FALSE));
    CHECK(dev->SetRenderState(D3DRS_ZENABLE, D3DZB_TRUE));
    CHECK(dev->SetRenderState(D3DRS_ZWRITEENABLE, TRUE));
    CHECK(dev->SetRenderState(D3DRS_ZFUNC, D3DCMP_LESS));
    CHECK(dev->SetFVF(D3DFVF_XYZRHW | D3DFVF_DIFFUSE));
    Com<IDirect3DSurface9> cpu;
    CHECK(dev->CreateOffscreenPlainSurface(2560,1600,pp.BackBufferFormat,D3DPOOL_SYSTEMMEM,&cpu.p,nullptr));
    struct Vertex { float x, y, z, rhw; DWORD color; };
    for (int frame = 0; frame < 2; frame++) {
        CHECK(dev->Clear(0,nullptr,D3DCLEAR_TARGET | D3DCLEAR_ZBUFFER,0xff000000,1,0));
        CHECK(dev->BeginScene());
        for (int pass = 0; pass < 2; pass++) {
            for (int y=0; y<10; y++) for (int x=0; x<16; x++) {
                float margin = pass ? 0.f : 1.f;
                float l=x*160.f+margin-0.5f, r=(x+1)*160.f-margin-0.5f;
                float t=y*160.f+margin-0.5f, b=(y+1)*160.f-margin-0.5f;
                float z=pass ? 0.75f : 0.25f;
                DWORD c=pass ? 0xff00ff00 : ((x+y+frame)&1 ? 0xffff0000 : 0xff0000ff);
                const Vertex q[]={{l,t,z,1,c},{r,t,z,1,c},{l,b,z,1,c},{r,b,z,1,c}};
                CHECK(dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,q,sizeof(Vertex)));
            }
        }
        CHECK(dev->EndScene());
        Com<IDirect3DSurface9> rt;
        CHECK(dev->GetRenderTarget(0, &rt.p));
        CHECK(dev->GetRenderTargetData(rt.p,cpu.p));
        D3DLOCKED_RECT lock = {};
        CHECK(cpu->LockRect(&lock,nullptr,D3DLOCK_READONLY));
        unsigned errors=0;
        for (int y=0; y<1600; y++) {
            auto row = reinterpret_cast<const DWORD*>(static_cast<const BYTE*>(lock.pBits)+y*lock.Pitch);
            for (int x=0; x<2560; x++) {
                bool border=x%160==0 || x%160==159 || y%160==0 || y%160==159;
                DWORD expected=border ? 0x00ff00 : ((x/160+y/160+frame)&1 ? 0xff0000 : 0x0000ff);
                if ((row[x]&0xffffff)!=expected) errors++;
            }
        }
        CHECK(cpu->UnlockRect());
        printf("native frame=%d D24X8 draws=320 pixels=4096000 errors=%u\n",frame,errors);
        if (errors) return 14;
        CHECK(dev->Present(nullptr,nullptr,nullptr,nullptr));
    }
    return 0;
}

int main(int argc, char **argv) {
    bool visible = argc == 2 && !strcmp(argv[1], "--check-gdi");
    bool depth = argc == 2 && !strcmp(argv[1], "--native-depth");
    if (argc != 1 && !visible && !depth) return 13;
    char path[MAX_PATH];
    DWORD n = GetModuleFileNameA(nullptr, path, MAX_PATH);
    if (!n || n >= MAX_PATH) return 1;
    char *base = strrchr(path, '\\');
    if (!base || base - path + sizeof("\\d3d9.dll") > MAX_PATH) return 1;
    strcpy(base, "\\d3d9.dll");
    HMODULE dll = LoadLibraryExA(path, nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!dll) { printf("local d3d9 unavailable %lu\n", GetLastError()); return 2; }
    auto create = reinterpret_cast<decltype(&Direct3DCreate9)>(GetProcAddress(dll, "Direct3DCreate9"));
    if (!create) return 3;
    Com<IDirect3D9> api{create(D3D_SDK_VERSION)};
    if (!api.p) return 4;
    if (visible || depth) SetProcessDPIAware();
    HWND window = CreateWindowExA(WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW, "STATIC",
        "DXVK x86", WS_POPUP, 0,0,depth ? 2560 : 64,depth ? 1600 : 64, nullptr,nullptr,nullptr,nullptr);
    if (!window) return 8;
    if (visible) {
        SetWindowPos(window, HWND_TOPMOST, 0,0,64,64, SWP_NOACTIVATE | SWP_SHOWWINDOW);
        UpdateWindow(window);
    }
    int status = depth ? native_depth(window, api.p) : render(window, api.p, visible);
    DestroyWindow(window);
    return status;
}
