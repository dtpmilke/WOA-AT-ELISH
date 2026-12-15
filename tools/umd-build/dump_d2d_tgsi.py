import json, pathlib, struct, subprocess

data = pathlib.Path(r'C:\elish-pc\work\tasks\elish-gpu-stabilize\d2d1-tablet.dll').read_bytes()
hs_code = None
ds_code = None
pos = 0
while True:
    i = data.find(b'DXBC', pos)
    if i < 0:
        break
    pos = i + 4
    if i + 32 > len(data):
        break
    tsz, cc = struct.unpack_from('<II', data, i + 24)
    if tsz < 32 or tsz > 200000 or cc > 16 or i + tsz > len(data):
        continue
    for c in range(cc):
        off = struct.unpack_from('<I', data, i + 32 + 4 * c)[0]
        if off + 12 > tsz:
            continue
        if data[i + off:i + off + 4] in (b'SHDR', b'SHEX'):
            clen = struct.unpack_from('<I', data, i + off + 4)[0]
            ver = struct.unpack_from('<I', data, i + off + 8)[0]
            st = ver >> 16
            if st == 3 and hs_code is None:
                hs_code = struct.unpack_from(f'<{clen // 4}I', data, i + off + 8)
            elif st == 4 and ds_code is None:
                ds_code = struct.unpack_from(f'<{clen // 4}I', data, i + off + 8)

assert hs_code and ds_code, (bool(hs_code), bool(ds_code))
hs_w = ','.join(f'0x{w:08x}u' for w in hs_code)
ds_w = ','.join(f'0x{w:08x}u' for w in ds_code)

c_src = f"""
#include <stdio.h>
#include <string.h>
#include "tgsi/tgsi_dump.h"
#include "ShaderParse.h"
void DebugPrintf(const char *fmt, ...) {{ (void)fmt; }}
static const unsigned hs_code[] = {{{hs_w}}};
static const unsigned ds_code[] = {{{ds_w}}};
int main(void) {{
   struct Shader_cs_info info;
   memset(&info, 0, sizeof info);
   info.in_pos_mask = 0x1;
   info.in_clip_mask = 0x2;
   info.hs_out_mask = 0x3;
   static char buf[65536];
   const struct tgsi_token *t_hs = Shader_tgsi_translate_ex(hs_code, NULL, &info);
   printf("=== HS TGSI (domain=%u part=%u prim=%u) ===\\n", info.tess_domain, info.tess_partitioning, info.tess_output_primitive);
   if (t_hs && tgsi_dump_str(t_hs, 0, buf, sizeof buf)) printf("%s\\n", buf);
   unsigned out_map[32] = {{0}};
   const struct tgsi_token *t_ds = Shader_tgsi_translate_ex(ds_code, out_map, &info);
   printf("=== DS TGSI ===\\n");
   if (t_ds && tgsi_dump_str(t_ds, 0, buf, sizeof buf)) printf("%s\\n", buf);
   return 0;
}}
"""
p = pathlib.Path(r'C:\elish-pc\work\tasks\elish-1213-branch')
b = p / 'x64-tess'
tmp = p / 'dump_d2d_tgsi.c'
exe = p / 'dump_d2d_tgsi.exe'
tmp.write_text(c_src)
llvm_bin = next((p.parent / 'a650-trust-run').glob('llvm-mingw-*/bin'))
cmd = next(x['command'] for x in json.loads((b / 'compile_commands.json').read_text()) if x['file'].endswith('ShaderTGSI.c'))
flags = cmd.split(' ', 1)[1].split(' -MD ')[0]
# Compile ShaderTGSI.c + ShaderParse.c from mesa-diag and link with x64-tess libgallium.a + libmesa_util.a
libs = ' '.join(f'"{x}"' for x in [
    b / 'src/gallium/auxiliary/libgallium.a',
    b / 'src/compiler/nir/libnir.a',
    b / 'src/compiler/libcompiler.a',
    b / 'src/util/libmesa_util.a',
    b / 'src/util/blake3/libblake3.a',
    b / 'src/c11/impl/libmesa_util_c11.a',
] if x.exists()) + ' -lws2_32 -lsynchronization'
sp = p / 'mesa-diag/src/gallium/frontends/d3d10umd/ShaderParse.c'
st = p / 'mesa-diag/src/gallium/frontends/d3d10umd/ShaderTGSI.c'
subprocess.run(
    f'"{llvm_bin}/x86_64-w64-mingw32-clang.exe" {flags} ../dump_d2d_tgsi.c "{sp}" "{st}" {libs} -o ../dump_d2d_tgsi.exe',
    cwd=b, check=True
)
r = subprocess.run([str(exe)], capture_output=True, text=True)
print(r.stdout)
print(r.stderr)
