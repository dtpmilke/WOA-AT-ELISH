# Windows-only overlay. Apply after prepare_wddm.py to a disposable tree.
from pathlib import Path
import hashlib
import runpy
import shutil

root = Path("mesa-26.2.7")
fd = root / "src/freedreno"
tu = fd / "vulkan"
ir = fd / "ir3"


def patch(path, *edits):
    text = path.read_text(encoding="utf8")
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError((path, old))
        text = text.replace(old, new)
    path.write_text(text, encoding="utf8", newline="\n")


# WDDM uses direct KMT mappings for the entire lifetime of each BO.
patch(tu/"tu_knl.h", ("TU_BO_ALLOC_IMPLICIT_SYNC = 1 << 6,", """TU_BO_ALLOC_IMPLICIT_SYNC = 1 << 6,
   TU_BO_ALLOC_WIN32_SHARED = 1 << 7,
   TU_BO_ALLOC_WIN32_NT = 1 << 8,"""))
knl = tu/"tu_knl.cc"
source = knl.read_text()
patch(knl, ("#include <sys/mman.h>", ""), ('#include "util/libdrm.h"', ""),
      (source[source.index("   if (reserve) {"):source.index("\n}\n", source.index("   if (reserve) {"))],
       "   return vk_error(dev, VK_ERROR_MEMORY_MAP_FAILED);"),
      (source[source.index("/**\n * Enumeration entrypoint for drm"):], ""))
patch(root/"include/drm-uapi/drm_fourcc.h",
      ('#include "drm.h"', '#include <stdint.h>\ntypedef uint32_t __u32;\ntypedef uint64_t __u64;'))

# Exclude Linux device-tree tooling, socket breadcrumbs and compressed RD captures.
patch(fd/"perfcntrs/meson.build", ("  'freedreno_dt.c',", ""))
patch(fd/"common/meson.build", ("    'freedreno_rd_output.c',", ""))
patch(fd/"common/freedreno_rd_output.h",
      ("unlikely(fd_rd_dump_env.flags & FD_RD_DUMP_##name)", "false"))
patch(tu/"tu_util.cc", ("   fd_rd_dump_env_init();", ""),
      ("      fd_rd_dump_env.flags |= FD_RD_DUMP_ENABLE;", '      mesa_logw("RD capture disabled on WDDM");'))
patch(tu/"meson.build", ("  'tu_cs_breadcrumbs.cc',", ""),
      ("if tu_wsi\n", "if tu_wsi or freedreno_kmds.contains('wddm')\n"),
      ("link_args : [vulkan_icd_link_args,", "link_args : ['-Wl,--kill-at', vulkan_icd_link_args,"))
patch(tu/"tu_wsi.h", ("defined(VK_USE_PLATFORM_DISPLAY_KHR)",
                      "defined(VK_USE_PLATFORM_DISPLAY_KHR) || defined(VK_USE_PLATFORM_WIN32_KHR)"))
patch(tu/"tu_wsi.cc", ('#include "wsi_common_drm.h"', ""),
      ("supports_modifiers = true", "supports_modifiers = false"))
# No external fd, dmabuf or DRM modifiers on this target.
device = tu/"tu_device.cc"
edits = [(f".{name} = true,", f".{name} = false,") for name in (
    "KHR_external_fence_fd", "KHR_external_memory_fd", "KHR_external_semaphore_fd",
    "EXT_external_memory_dma_buf", "EXT_image_drm_format_modifier")]
patch(device, *edits,
      ("   tu_breadcrumbs_init(device);", ""), ("   tu_breadcrumbs_finish(device);", ""),
      ("   close(device->local_fd);", "   if (device->local_fd >= 0)\n      close(device->local_fd);"),
      ("   instance->vk.physical_devices.try_create_for_drm =\n      tu_physical_device_try_create;", ""),
      (".EXT_physical_device_drm = !is_kgsl(device->instance)", ".EXT_physical_device_drm = false"),
      ("   .KHR_surface                         = true,", "   .KHR_surface = true,\n   .KHR_win32_surface = true,"),
      ("         alloc_flags |= TU_BO_ALLOC_SHAREABLE;", """         alloc_flags |= TU_BO_ALLOC_SHAREABLE;
      if (export_info && (export_info->handleTypes &
          (VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_WIN32_BIT |
           VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_WIN32_KMT_BIT))) {
         alloc_flags |= TU_BO_ALLOC_WIN32_SHARED;
         if (export_info->handleTypes & VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_WIN32_BIT)
            alloc_flags |= TU_BO_ALLOC_WIN32_NT;
      }"""))

# IR3 uses Mesa's portable streams. The disk cache is disabled by Meson.
patch(ir/"ir3_parser_support.c", ("static pthread_mutex_t ir3_parse_mtx", "#include <pthread.h>\nstatic pthread_mutex_t ir3_parse_mtx"))
cache = ir/"ir3_disk_cache.c"
s = cache.read_text()
start = s.index("{", s.index("ir3_disk_cache_init("))
patch(cache, (s[start:s.index("\n}", start)], "{\n   compiler->disk_cache = NULL;"))
shader = ir/"ir3_shader.c"
edits = [("static char *\ndisasm_collect", '#include "util/memstream.h"\nstatic char *\ndisasm_collect')]
for indent, name, prefix, fail in [(3, "stream", "stream", "return NULL;"),
                                   (3, "disasm_stream", "disasm", "goto fail;"),
                                   (9, "stream", "stream", "return;")]:
    pad = "\n" + " " * indent
    edits.append((pad + f"FILE *{name} = open_memstream(&{prefix}_data, &{prefix}_size);",
                  pad + "struct u_memstream mem;" + pad +
                  f"if (!u_memstream_open(&mem, &{prefix}_data, &{prefix}_size)) {fail}" +
                  pad + f"FILE *{name} = u_memstream_get(&mem);"))
    edits.append((pad + f"fclose({name});", pad + "u_memstream_close(&mem);"))
patch(shader, *edits)
patch(ir/"ir3_lexer.l", ("static size_t yy_input(char *buf, size_t max_size)", """
static int read_line(char **line, size_t *capacity, FILE *in)
{
   size_t n = 0;
   if (!*line) return -1;
   for (;;) {
      int c = fgetc(in);
      if (c == EOF) break;
      if (n + 1 >= *capacity) {
         if (*capacity > SIZE_MAX / 2) return -1;
         char *buf = realloc(*line, *capacity * 2);
         if (!buf) return -1;
         *line = buf;
         *capacity *= 2;
      }
      (*line)[n++] = (char)c;
      if (c == '\\n') break;
   }
   (*line)[n] = 0;
   return n ? 0 : -1;
}
static size_t yy_input(char *buf, size_t max_size)"""),
      ("if (getline(&current_line", "if (read_line(&current_line"),
      ("if (ferror(ir3_yyin))", 'input_buffer = "";\n      if (ferror(ir3_yyin))'))
patch(device, ("PUBLIC\nVKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL\nvk_icdGetInstanceProcAddr",
               'extern "C" __declspec(dllexport)\nVKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL\nvk_icdGetInstanceProcAddr'))
patch(root/"src/vulkan/runtime/vk_instance.c", *[
    (f"PUBLIC VKAPI_ATTR {typ} VKAPI_CALL\n{name}", f"__declspec(dllexport) VKAPI_ATTR {typ} VKAPI_CALL\n{name}")
    for typ, name in [("VkResult", "vk_icdNegotiateLoaderICDInterfaceVersion"),
                      ("PFN_vkVoidFunction", "vk_icdGetPhysicalDeviceProcAddr")]])
identity = hashlib.sha256(Path(__file__).read_bytes() + (tu/"tu_knl_wddm.cc").read_bytes()).hexdigest()
patch(device, ("#ifdef TU_BUILD_ID_OVERRIDE", f'#define TU_BUILD_ID_OVERRIDE "{identity}"\n#ifdef TU_BUILD_ID_OVERRIDE'))

# Pull only the counter layouts. No DRM ioctl calls or Linux headers.
msm = (root/"include/drm-uapi/msm_drm.h").read_text()
layouts = []
for name in ("group", "config"):
    pos = msm.index("struct drm_msm_perfcntr_" + name + " {")
    layouts.append(msm[pos:msm.index("};", pos)+2].replace("__u32", "uint32_t").replace("__u64", "uint64_t"))
patch(fd/"perfcntrs/freedreno_perfcntr.c",
      ('#include "drm-uapi/msm_drm.h"', "\n".join(layouts)),
      ('#include "util/libdrm.h"', "#include <stdint.h>"))

# MinGW requires the export attribute on the initial declaration.
patch(root/"include/vulkan/vk_icd.h", *[
    (f"    VKAPI_ATTR {typ} VKAPI_CALL {name}(", f"    __declspec(dllexport) VKAPI_ATTR {typ} VKAPI_CALL {name}(")
    for typ, name in [("VkResult", "vk_icdNegotiateLoaderICDInterfaceVersion"),
                      ("PFN_vkVoidFunction", "vk_icdGetInstanceProcAddr"),
                      ("PFN_vkVoidFunction", "vk_icdGetPhysicalDeviceProcAddr")]])
shader = tu/"tu_shader.cc"
text = shader.read_text()
for op in ("lock", "unlock"):
    old = f"pthread_mutex_{op}(&dev->pipeline_mutex)"
    if text.count(old) != 4:
        raise ValueError(old)
    text = text.replace(old, f"mtx_{op}(&dev->pipeline_mutex)")
shader.write_text(text, newline="\n")
patch(device, ("getpagesize(), TU_BO_ALLOC_INTERNAL_RESOURCE", "os_page_size, TU_BO_ALLOC_INTERNAL_RESOURCE"),
      ("getpagesize(),\n      (enum tu_bo_alloc_flags)", "os_page_size,\n      (enum tu_bo_alloc_flags)"),
      ("device->level1_dcache_size > 0 && !DETECT_ARCH_ARM;", "false; /* WDDM maps coherent aperture memory */"),
      ("   memset(p->deviceLUID, 0, VK_LUID_SIZE);\n   p->deviceNodeMask = 0;\n   p->deviceLUIDValid = false;",
       """   memcpy(p->deviceLUID, &pdevice->adapter_luid, VK_LUID_SIZE);
   p->deviceNodeMask = 1;
   p->deviceLUIDValid = true;"""),
      ("   tu_physical_device_finish((struct tu_physical_device *) device);",
       """   tu_physical_device_finish((struct tu_physical_device *) device);
   tu_wddm_release_adapter((struct tu_physical_device *) device);"""))
patch(tu/"tu_device.h", ("struct tu_wddm_physical_device *wddm;", "struct tu_wddm_physical_device *wddm;\n   LUID adapter_luid;"))
patch(tu/"tu_knl.h", ("VkResult tu_knl_wddm_load(", "void tu_wddm_release_adapter(struct tu_physical_device *device);\nVkResult tu_knl_wddm_load("))
patch(tu/"tu_knl_wddm.cc",
      ("if (!found && WDDM_OK(st) && info.magic == 0x454c4750u) {",
       """if (!found && st == STATUS_SUCCESS && info.magic == 0x454c4750u &&
          info.version == ELISH_ABI_VERSION && info.chip_id == 0x06050002u &&
          info.va_min == ELISH_GPU_VA_MIN && info.va_max == ELISH_GPU_VA_MAX) {"""),
      ("VkResult\ntu_knl_wddm_load(", """static void
close_wddm_adapter(struct tu_wddm_physical_device *pw)
{
   D3DKMT_CLOSEADAPTER c = {};
   c.hAdapter = pw->adapter;
   if (D3DKMTCloseAdapter(&c) != STATUS_SUCCESS)
      el_trace("CloseAdapter failed");
}

void
tu_wddm_release_adapter(struct tu_physical_device *device)
{
   close_wddm_adapter(device->wddm);
   vk_free(&device->instance->vk.alloc, device->wddm);
}

VkResult
tu_knl_wddm_load("""),
      ("if (device == NULL) {\n      vk_free(&instance->vk.alloc, pw);",
       "if (device == NULL) {\n      close_wddm_adapter(pw);\n      vk_free(&instance->vk.alloc, pw);"),
      ("   device->wddm = pw;", "   device->wddm = pw;\n   device->adapter_luid = pw->luid;"),
      ("      vk_free(&instance->vk.alloc, device);\n      vk_free(&instance->vk.alloc, pw);",
       "      tu_wddm_release_adapter(device);\n      vk_free(&instance->vk.alloc, device);"))

# The i686 MinGW runtime implements both POSIX condvars and clock_gettime64.
patch(tu/"meson.build", ("'-Wl,--kill-at', vulkan_icd_link_args",
                         "'-Wl,--kill-at', '-lwinpthread', vulkan_icd_link_args"))
# WDDM has no UBWC bank setup. Keep LRZ isolated from the GMEM trial.
# Linux a6xx_gpu.c skips UCHE_GMEM_RANGE for A650, and adreno_gpu.c
# reports GMEM_BASE=0 for ADRENO_6XX_GEN3.
shutil.copyfile(Path(__file__).with_name("gmem_plan.h"), tu / "gmem_plan.h")
patch(tu/"tu_knl_wddm.cc",
      ('#include "elish_abi.h"', '#include "elish_abi.h"\n#include "gmem_plan.h"'),
      ("""   /* First version: no GMEM (the KMD/PEP does not program UCHE_GMEM_RANGE) and no UBWC
    * (the NC_MODE bank registers are not set); ELISH_TU_FULL=1 lifts both. */
   if (!debug_get_bool_option("ELISH_TU_FULL", false)) {
      tu_env.start_debug |= TU_DEBUG_SYSMEM | TU_DEBUG_NOUBWC;
      tu_env.debug.fetch_or(TU_DEBUG_SYSMEM | TU_DEBUG_NOUBWC, std::memory_order_acq_rel);
   }""", """   const auto plan = elish_gmem(pw->info, os_get_option("ELISH_TU_GMEM"),
                                TU_DEBUG_START(SYSMEM));
   uint64_t disabled = TU_DEBUG_NOUBWC | TU_DEBUG_NOLRZ;
   if (!plan.allow_tiles)
      disabled |= TU_DEBUG_SYSMEM;
   tu_env.start_debug |= disabled;
   tu_env.debug.fetch_or(disabled, std::memory_order_acq_rel);
   el_trace("GMEM policy=%s bytes=%u base=%u UBWC=off LRZ=off",
            plan.allow_tiles ? "eligible" : "sysmem", plan.bytes, plan.base);"""),
      ("""   device->gmem_size = debug_get_num_option("TU_GMEM", pw->info.gmem_size ? pw->info.gmem_size
                                                                           : 0x100000);
   device->gmem_base = 0x100000;""", """   device->gmem_size = plan.bytes;
   device->gmem_base = plan.base;"""))
# Log actual choices, once per class of render pass. Device enumeration
# alone cannot show whether the autotuner selected a tiled path.
patch(tu/"tu_cmd_buffer.cc",
      ("   if (use_sysmem_rendering(cmd_buffer, &rp_ctx, rp_key))",
       """   const bool sysmem = use_sysmem_rendering(cmd_buffer, &rp_ctx, rp_key);
   if (!TU_DEBUG_START(SYSMEM)) {
      static std::atomic<unsigned> seen{0};
      const unsigned draws = cmd_buffer->state.rp.drawcall_count;
      const unsigned bit = 1u << ((sysmem ? 0 : 3) + (draws >= 100 ? 2 : draws >= 10 ? 1 : 0));
      if (!(seen.load(std::memory_order_relaxed) & bit) &&
          !(seen.fetch_or(bit, std::memory_order_relaxed) & bit))
         fprintf(stderr, "tu_wddm: render=%s draws=%u\\n", sysmem ? "SYSMEM" : "GMEM", draws);
   }
   if (sysmem)"""))

# Keep WDDM changes local to this i686 port.
backend = tu / "tu_knl_wddm.cc"
shutil.copyfile(Path(__file__).with_name("wddm_guard.h"), tu / "wddm_guard.h")
s = backend.read_text()
wait_start = s.index("static void\nwddm_wait_paging(")
wait_end = s.index("\n/* ---- sync objects", wait_start)
finish_start = s.index("   if (w->fence && w->fence_cpu && w->fence_value)")
finish_end = s.index("   util_dynarray_fini(&w->pending_frees);", finish_start)
patch(backend,
      ('#include "elish_abi.h"', '#include "elish_abi.h"\n#include "wddm_guard.h"'),
      ("   UINT64 fence_value;", "   UINT64 fence_value;\n   volatile LONG quarantine;"),
      ("static void\nwddm_free_now(", """static bool
wddm_uncertain(struct tu_wddm_device *w)
{
   return InterlockedCompareExchange(&w->quarantine, 0, 0) != 0;
}

static void
wddm_free_now("""),
      ("   if (p->mapped) {", "   if (wddm_uncertain(w)) return;\n   if (p->mapped) {"),
      ("/* frees every pending BO whose fence has passed (all of them with force, after an idle wait) */",
       "/* Never force a release on timeout. */"),
      ("D3DKMT_HANDLE adapter, bool force)", "D3DKMT_HANDLE adapter)"),
      ("if (force || a[i].fence <= done)", "if (elish_can_release(wddm_uncertain(w), a[i].fence, done))"),
      ("wddm_drain_frees(w, adapter, false);", "wddm_drain_frees(w, adapter);"),
      ("wddm_drain_frees(w, dev->physical_device->wddm->adapter, false);",
       "wddm_drain_frees(w, dev->physical_device->wddm->adapter);"),
      (s[wait_start:wait_end], """static bool
wddm_wait_paging(struct tu_wddm_device *w, NTSTATUS status, UINT64 value)
{
   const uint64_t start = os_time_get_nano();
   return elish_wait_paging(status == STATUS_PENDING, w->paging_fence != NULL, value,
      [w] { return *w->paging_fence; },
      [start] { return os_time_get_nano() - start >= (uint64_t)WDDM_PAGING_TIMEOUT_MS * 1000000ull; },
      [] { Sleep(1); });
}

static VkResult
wddm_paging_lost(struct tu_device *dev)
{
   InterlockedExchange(&dev->wddm->quarantine, 1);
   return vk_device_set_lost(&dev->vk, "tu_wddm: paging completion unknown");
}
"""),
      ("   if (st == STATUS_PENDING)\n      wddm_wait_paging(w, mr.PagingFenceValue);",
       """   if (st == STATUS_PENDING && !wddm_wait_paging(w, st, mr.PagingFenceValue))
      return wddm_paging_lost(dev);"""),
      ("   wddm_wait_paging(w, map.PagingFenceValue);",
       """   if (!wddm_wait_paging(w, st, map.PagingFenceValue))
      return wddm_paging_lost(dev);"""),
      ("   mr.hPagingQueue = w->paging_queue;", """   *out_bo = NULL;
   if (wddm_uncertain(w)) return VK_ERROR_DEVICE_LOST;
   mr.hPagingQueue = w->paging_queue;"""),
      ("   w->fence_event = CreateEventW", """   if (!w->fence_cpu || !w->paging_fence)
      goto fail;
   w->fence_event = CreateEventW"""),
      (s[finish_start:finish_end], """   if (!wddm_uncertain(w) && w->fence_value &&
       (!w->fence || !w->fence_cpu ||
        wddm_fence_wait(w, w->fence_value, (uint64_t)WDDM_SUBMIT_TIMEOUT_MS * 1000000ull) != VK_SUCCESS))
      InterlockedExchange(&w->quarantine, 1);
   if (!wddm_uncertain(w) && w->fence_cpu && w->pending_frees.data)
      wddm_drain_frees(w, dev->physical_device->wddm->adapter);
   // On uncertain completion leave allocations and VA ownership with WDDM.
"""),
      ("   if (w->fence) {\n      D3DKMT_DESTROYSYNCHRONIZATIONOBJECT",
       "   if (w->fence && !wddm_uncertain(w)) {\n      D3DKMT_DESTROYSYNCHRONIZATIONOBJECT"),
      ("   if (p.fence == 0 || *w->fence_cpu >= p.fence) {",
       """   if (wddm_uncertain(w)) return;
   if (elish_can_release(false, p.fence, *w->fence_cpu)) {"""),
      ("      for (unsigned first = 0; first < n && result == VK_SUCCESS;",
       """      if (wddm_uncertain(w)) result = VK_ERROR_DEVICE_LOST;
      for (unsigned first = 0; first < n && result == VK_SUCCESS;"""),
      ("      mtx_unlock(&w->submit_mtx);\n      free(priv);",
       """      // Mark partial submission or a missing signal before any BO can
      // sample the previous fence under submit_mtx.
      if (result != VK_SUCCESS)
         InterlockedExchange(&w->quarantine, 1);
      mtx_unlock(&w->submit_mtx);
      free(priv);"""),
      ('         if (result != VK_SUCCESS)\n            result = vk_device_set_lost(&dev->vk, "tu_wddm: GPU did not finish',
       '''         if (result != VK_SUCCESS)
            InterlockedExchange(&w->quarantine, 1);
         if (result != VK_SUCCESS)
            result = vk_device_set_lost(&dev->vk, "tu_wddm: GPU did not finish'''),
      ("wddm_device_check_status(struct tu_device *dev)\n{\n   return VK_SUCCESS;",
       "wddm_device_check_status(struct tu_device *dev)\n{\n   return wddm_uncertain(dev->wddm) ? VK_ERROR_DEVICE_LOST : VK_SUCCESS;"))

# Only KGSL waits on timeline_cond with a monotonic deadline. The WDDM
# backend uses monitored fences and only broadcasts on this condition.
if "pthread_cond_timedwait" in (tu/"tu_knl_wddm.cc").read_text():
    raise ValueError("revisit the clock used by WDDM timed waits")
patch(device, ("""   if (pthread_condattr_setclock(&condattr, CLOCK_MONOTONIC) != 0) {
      pthread_condattr_destroy(&condattr);
      result = vk_startup_errorf(physical_device->instance,
                                 VK_ERROR_INITIALIZATION_FAILED,
                                 "pthread condattr clock setup");
      goto fail_timeline_cond;
   }
""", ""))

# The Win32 backend presents through a 32-bit GDI DIB.
runpy.run_path(str(Path(__file__).with_name("wsi_bgra.py")))["apply"](root)
