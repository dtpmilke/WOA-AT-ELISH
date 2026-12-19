from pathlib import Path
root = Path('mesa-26.2.7')
tu = root / 'src/freedreno/vulkan'
def edit(path, before, after):
    data = path.read_text(encoding='utf8')
    if after in data: return
    if data.count(before) != 1: raise ValueError(path)
    path.write_text(data.replace(before,after), encoding='utf8', newline='\n')
edit(root/'meson.options', "'virtio', 'wsl']", "'virtio', 'wsl', 'wddm']")
kgsl = "if freedreno_kmds.contains('kgsl')"
edit(tu/'meson.build',kgsl,"""if freedreno_kmds.contains('wddm')
  tu_flags += '-DTU_HAS_WDDM'
  libtu_files += files('tu_knl_wddm.cc')
  tu_deps += cpp.find_library('gdi32')
endif

"""+kgsl)
decl='VkResult tu_knl_kgsl_load(struct tu_instance *instance, int fd);'
edit(tu/'tu_knl.h',decl,'VkResult tu_knl_wddm_load(struct tu_instance *instance);\n'+decl)
edit(tu/'tu_knl.cc','#ifdef TU_HAS_KGSL','''#ifdef TU_HAS_WDDM
   return tu_knl_wddm_load(container_of(vk_instance, struct tu_instance, vk));
#elif defined(TU_HAS_KGSL)''')
import shutil
wdk = Path(r'C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0')
dest = root/'include/winddk'
for line in (dest/'README.txt').read_text().splitlines():
    name = line.strip()
    if name.endswith(('.h','.hpp')):
        path = next((wdk/d/name for d in ('shared','um','km') if (wdk/d/name).is_file()),None)
        if path: shutil.copyfile(path,dest/name)
        else: print('No SDK header:',name)
edit(tu/'meson.build', 'libtu_includes = [','libtu_includes = [\n    inc_winddk,')
for kind in ('device','physical_device'):
    field=f'   struct vk_{kind} vk;'
    edit(tu/'tu_device.h', field,field+f'\n   struct tu_wddm_{kind} *wddm;')
base='   struct vk_object_base *base;'
edit(tu/'tu_knl.h',base,base+'\n   uint32_t wddm_resource, wddm_global_share;')
field='   int (*bo_export_dmabuf)(struct tu_device *dev, struct tu_bo *bo);'
edit(tu/'tu_knl.h',field,field+'''
   VkResult (*bo_init_win32)(struct tu_device *, struct tu_bo **, uint64_t, void *, bool);
   VkResult (*bo_export_win32)(struct tu_device *, struct tu_bo *, bool, void **);''')
# Only the dump writer uses zlib. Keep the gzFile type opaque in clients.
common = tu.parent / 'common'
edit(common/'freedreno_rd_output.h', '#include <zlib.h>', 'struct gzFile_s;')
edit(common/'freedreno_rd_output.h', 'gzFile file;', 'struct gzFile_s *file;')
edit(common/'freedreno_rd_output.c', '#include "freedreno_rd_output.h"', '#include <zlib.h>\n#include "freedreno_rd_output.h"')
edit(common/'freedreno_common.h', '#include <tuple>', '#include <tuple>\n#include <type_traits>')
