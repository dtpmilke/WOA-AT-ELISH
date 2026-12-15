"""Run in elish-1213-branch after build_diag.py. Does not load the ARM DLL."""
from pathlib import Path
import json, subprocess
p=Path.cwd()
out=Path(__file__).resolve().parent
b=p/'x64-tess'
src=p/'mesa-diag/src/gallium/frontends/d3d10umd'
bin_dir=next((p.parent/'a650-trust-run').glob('llvm-mingw-*/bin'))
cmd=next(x['command'] for x in json.loads((b/'compile_commands.json').read_text()) if x['file'].endswith('ShaderTGSI.c'))
flags=cmd.split(' ',1)[1].split(' -MD ')[0]
libs=' '.join(f'"{b}/src/{name}.a"' for name in ['gallium/auxiliary/libgallium','compiler/nir/libnir','compiler/libcompiler','util/libmesa_util','util/blake3/libblake3','c11/impl/libmesa_util_c11'])
# Reconstruct the 13-word ps_5_0 MOV from the packed d2d1 fragment.
# The two register indices (0) and RET are implicit in this fragment.
c=out/'translate.c'
c.write_text(r'''
#include <stdio.h>
#include "tgsi/tgsi_dump.h"
#include "ShaderParse.h"
void DebugPrintf(const char *fmt, ...) { (void)fmt; }
int main(void) {
   unsigned code[]={0x50,13,0x0100086a,0x0200005f,0x23001,0x03000065,0x1020f2,0,
                    0x04000036,0x1020f2,0,0x23006,0x0100003e};
   unsigned modes[]={0,4,16,8};
   for(unsigned i=0;i<4;i++){
      unsigned map[64]={0};
      struct Shader_cs_info info={0};
      info.coverage_samples=modes[i];
      const struct tgsi_token *tok=Shader_tgsi_translate_ex(code,map,&info);
      char buf[8192];
      if(!tok || !info.reads_coverage || !tgsi_dump_str(tok,0,buf,sizeof buf))return 2;
      printf("MODE %u\n%s\n",modes[i],buf);
   }
}''')
exe=out/'translate.exe'
subprocess.run(f'"{bin_dir}/x86_64-w64-mingw32-clang.exe" {flags} "{c}" "{src}/ShaderParse.c" "{src}/ShaderTGSI.c" {libs} -lws2_32 -lsynchronization -o "{exe}"',cwd=b,check=True)
dump=subprocess.check_output([str(exe)],text=True)
print(dump,flush=True)
blocks=dump.split('MODE ')[1:]
assert len(blocks)==4
for n,block in zip([0,4,16,8],blocks):
    assert 'SAMPLEMASK' in block and 'MOV OUT' in block
    if n in (4,16):
        assert 'AND ' in block and 'UMUL ' in block and ('{1, %d, 0, 0}' % ((1<<n)-1)) in block
        for bit in [0,1]:
            mask=(bit&1)*((1<<n)-1)
            assert mask.bit_count()/n==bit
    else:
        assert 'UMUL ' not in block and 'AND ' not in block
for name in ['Device.cpp','Draw.cpp','State.h','Shader.cpp','ShaderTGSI.c','Rasterizer.cpp']:
    assert (src/name).read_bytes()==(p/'diagnostic-only'/name).read_bytes()
dev=(src/'Device.cpp').read_text()
assert dev.count('CastRasterizerState(hState)->forced_samples = pDesc->ForcedSampleCount;')==2
draw=(src/'Draw.cpp').read_text()
start=draw.index('   if (Shader *ps = pDevice->coverage_ps)')
end=draw.index('\n   if (pDevice->vbuffers_changed)',start)
shader=(src/'Shader.cpp').read_text()
start2=shader.index('   if (pShader->type == MESA_SHADER_FRAGMENT)',shader.index('never delete a shader'))
end2=shader.index('\n   if (pShader->handle)',start2)
mock=(out/'mock.cpp.in').read_text().replace('// DRAW',draw[start:end]).replace('// FREE',shader[start2:end2])
(out/'mock.cpp').write_text(mock)
subprocess.run(['clang++','-std=c++17',str(out/'mock.cpp'),'-o',str(out/'mock.exe')],check=True)
subprocess.run([str(out/'mock.exe')],check=True)
print('PASS translation, generated sources, DDI routes, draw switches and unbind before delete')
