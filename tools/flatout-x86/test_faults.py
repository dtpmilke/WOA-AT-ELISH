"""Compile the actual i686 submit and teardown branches against fault injection."""
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
mesa = Path(sys.argv[1]).resolve()
tu = mesa / "src/freedreno/vulkan"
source = (tu/"tu_knl_wddm.cc").read_text()
if (tu/"wddm_guard.h").read_bytes() != (here/"wddm_guard.h").read_bytes():
    raise ValueError("stale guard")


def section(first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


batch = section("      if (wddm_uncertain(w)) result =", "      mtx_unlock(&w->submit_mtx);")
finish = section("   if (!wddm_uncertain(w) && w->fence_value", "   util_dynarray_fini(&w->pending_frees);")
assert "D3DKMT" not in finish
assert batch.count("D3DKMTSubmitCommand(") == batch.count("D3DKMTSignalSynchronizationObjectFromGpu2(") == 1
assert source.count("return wddm_paging_lost(dev);") == 2
assert "if (wddm_uncertain(w)) return;" in source
test = r'''
#include <windows.h>
#include <winternl.h>
#include <d3dkmthk.h>
#include <cassert>
#include <cstdio>
#include "elish_abi.h"
#include "wddm_guard.h"
static_assert(sizeof(void*)==4);
struct Device {
    LONG quarantine = 0;
    UINT64 fence_value = 7;
    UINT context = 1, fence = 2;
    UINT64 done = 7, *fence_cpu = &done;
    struct { bool data = true; } pending_frees;
    int vk = 0, adapter = 0;
    Device *physical_device = this, *wddm = this;
};
static int calls, signals, failBatch, failSignal, drains, timeout;
static bool wddm_uncertain(Device *w) {return !!w->quarantine;}
#define VK_SUCCESS 0
#define VK_ERROR_DEVICE_LOST -4
#define WDDM_SUBMIT_TIMEOUT_MS 4000
#define MIN2(a,b) ((a)<(b)?(a):(b))
#define WDDM_OK(st) ((st)==0)
#define el_trace(...) ((void)0)
#define vk_device_set_lost(...) VK_ERROR_DEVICE_LOST
#define D3DKMTSubmitCommand(sc) fake_submit(sc)
#define D3DKMTSignalSynchronizationObjectFromGpu2(sig) fake_signal(sig)
static NTSTATUS fake_submit(D3DKMT_SUBMITCOMMAND *sc) {
    ++calls;
    auto p = (elish_submit*)sc->pPrivateDriverData;
    assert(p->count == (calls == 1 ? 255u : 1u));
    return calls == failBatch ? -1 : 0;
}
static NTSTATUS fake_signal(D3DKMT_SIGNALSYNCHRONIZATIONOBJECTFROMGPU2 *sig) {
    ++signals;
    assert(*sig->MonitoredFenceValueArray == 8);
    return failSignal ? -1 : 0;
}
static int wddm_fence_wait(Device *w, UINT64 value, uint64_t) {
    if (timeout) return 2;
    w->done = value;
    return 0;
}
static void wddm_drain_frees(Device *w, int) {
    assert(elish_can_release(w->quarantine, w->fence_value, w->done));
    ++drains;
}
static void run(int batchError, int signalError, int waitError) {
    Device state, *dev = &state, *w = dev;
    int result = VK_SUCCESS;
    elish_submit packet{}, *priv = &packet;
    const unsigned n = 256;
    elish_ib ibs[n]{};
    calls = signals = drains = 0;
    failBatch = batchError;
    failSignal = signalError;
    timeout = waitError;
''' + batch + r'''
    assert(calls == (batchError == 1 ? 1 : 2));
    assert(signals == !batchError);
    assert((result != VK_SUCCESS) == !!(batchError || signalError));
    assert(wddm_uncertain(w) == !!(batchError || signalError));
''' + finish + r'''
    assert(wddm_uncertain(w) == !!(batchError || signalError || waitError));
    assert(drains == !wddm_uncertain(w));
}
int main() {
    run(0,0,0);
    run(1,0,0);
    run(2,0,0);
    run(0,1,0);
    run(0,0,1);
    puts("x86 256 IBs: success, first/second batch failure, signal failure, timeout OK");
}
'''
Path("fault.cpp").write_text(test)
subprocess.run(["i686-w64-mingw32-clang++", "-std=c++17", "-static", "-O2", "-DWIN32_LEAN_AND_MEAN",
                "-I"+str(mesa/"include/winddk"), "-I"+str(tu), "fault.cpp", "-o", "fault.exe"], check=True)
subprocess.run([str(Path("fault.exe").resolve())], check=True)
