import json, pathlib, struct, subprocess

c_body = r"""
#include <stdio.h>
#include <stdlib.h>
#include "ShaderParse.c"
void DebugPrintf(const char *fmt, ...) { (void)fmt; }

static int is_src_handled(int t) {
   switch (t) {
   case D3D10_SB_OPERAND_TYPE_TEMP:
   case D3D10_SB_OPERAND_TYPE_OUTPUT:
   case D3D10_SB_OPERAND_TYPE_OUTPUT_DEPTH:
   case D3D10_SB_OPERAND_TYPE_INPUT_PRIMITIVEID:
   case D3D10_SB_OPERAND_TYPE_INPUT:
   case D3D10_SB_OPERAND_TYPE_INDEXABLE_TEMP:
   case D3D10_SB_OPERAND_TYPE_IMMEDIATE32:
   case D3D10_SB_OPERAND_TYPE_SAMPLER:
   case D3D10_SB_OPERAND_TYPE_RESOURCE:
   case D3D10_SB_OPERAND_TYPE_CONSTANT_BUFFER:
   case D3D10_SB_OPERAND_TYPE_IMMEDIATE_CONSTANT_BUFFER:
   case D3D11_SB_OPERAND_TYPE_INPUT_CONTROL_POINT:
   case D3D11_SB_OPERAND_TYPE_OUTPUT_CONTROL_POINT:
   case D3D11_SB_OPERAND_TYPE_INPUT_PATCH_CONSTANT:
   case D3D11_SB_OPERAND_TYPE_INPUT_DOMAIN_POINT:
   case D3D11_SB_OPERAND_TYPE_OUTPUT_CONTROL_POINT_ID:
   case D3D11_SB_OPERAND_TYPE_INPUT_FORK_INSTANCE_ID:
   case D3D11_SB_OPERAND_TYPE_INPUT_JOIN_INSTANCE_ID:
   case D3D11_SB_OPERAND_TYPE_INPUT_THREAD_ID:
   case D3D11_SB_OPERAND_TYPE_INPUT_THREAD_GROUP_ID:
   case D3D11_SB_OPERAND_TYPE_INPUT_THREAD_ID_IN_GROUP:
   case D3D11_SB_OPERAND_TYPE_INPUT_THREAD_ID_IN_GROUP_FLATTENED:
      return 1;
   default:
      return 0;
   }
}

static int is_dst_handled(int t) {
   switch (t) {
   case D3D10_SB_OPERAND_TYPE_TEMP:
   case D3D10_SB_OPERAND_TYPE_OUTPUT:
   case D3D10_SB_OPERAND_TYPE_OUTPUT_DEPTH:
   case D3D10_SB_OPERAND_TYPE_INPUT_PRIMITIVEID:
   case D3D10_SB_OPERAND_TYPE_INDEXABLE_TEMP:
      return 1;
   default:
      return 0;
   }
}

int main(int argc, char **argv) {
   for (int a = 1; a < argc; a++) {
      FILE *f = fopen(argv[a], "rb");
      if (!f) continue;
      fseek(f, 0, SEEK_END);
      long sz = ftell(f);
      fseek(f, 0, SEEK_SET);
      unsigned char *buf = malloc(sz);
      fread(buf, 1, sz, f);
      fclose(f);
      for (long i = 0; i + 36 < sz; i++) {
         if (buf[i]=='D' && buf[i+1]=='X' && buf[i+2]=='B' && buf[i+3]=='C') {
            unsigned tsz = *(unsigned *)(buf + i + 24);
            unsigned cc  = *(unsigned *)(buf + i + 28);
            if (tsz < 36 || tsz > 200000 || cc > 16 || i + tsz > sz) continue;
            for (unsigned c = 0; c < cc; c++) {
               unsigned off = *(unsigned *)(buf + i + 32 + 4*c);
               if (off + 16 > tsz) continue;
               if ((buf[i+off]=='S' && buf[i+off+1]=='H' && buf[i+off+2]=='D' && buf[i+off+3]=='R') ||
                   (buf[i+off]=='S' && buf[i+off+1]=='H' && buf[i+off+2]=='E' && buf[i+off+3]=='X')) {
                  unsigned *code = (unsigned *)(buf + i + off + 8);
                  struct Shader_parser p;
                  struct Shader_opcode op;
                  Shader_parse_init(&p, code);
                  while (Shader_parse_opcode(&p, &op)) {
                     if (!op.not_done && op.type != D3D10_SB_OPCODE_DCL_INPUT && op.type != D3D10_SB_OPCODE_DCL_INPUT_SIV &&
                         op.type != D3D10_SB_OPCODE_DCL_INPUT_SGV && op.type != D3D10_SB_OPCODE_DCL_OUTPUT &&
                         op.type != D3D10_SB_OPCODE_DCL_OUTPUT_SIV && op.type != D3D10_SB_OPCODE_DCL_OUTPUT_SGV &&
                         op.type != D3D10_SB_OPCODE_DCL_RESOURCE && op.type != D3D10_SB_OPCODE_DCL_SAMPLER &&
                         op.type != D3D10_SB_OPCODE_DCL_CONSTANT_BUFFER && op.type != D3D10_SB_OPCODE_DCL_INDEX_RANGE &&
                         op.type != D3D10_SB_OPCODE_DCL_INPUT_PS && op.type != D3D10_SB_OPCODE_DCL_INPUT_PS_SIV &&
                         op.type != D3D10_SB_OPCODE_DCL_INPUT_PS_SGV && op.type != D3D10_SB_OPCODE_SINCOS &&
                         op.type != D3D10_SB_OPCODE_IMUL && op.type != D3D10_SB_OPCODE_UMUL && op.type != D3D10_SB_OPCODE_UDIV) {
                        for (unsigned k = 0; k < op.num_dst; k++)
                           if (!is_dst_handled(op.dst[k].base.type))
                              printf("%s 0x%lx stype=%u op=%u DST[%u] type=%d\n", argv[a], i, p.header.type, op.type, k, op.dst[k].base.type);
                        for (unsigned k = 0; k < op.num_src; k++)
                           if (!is_src_handled(op.src[k].base.type))
                              printf("%s 0x%lx stype=%u op=%u SRC[%u] type=%d\n", argv[a], i, p.header.type, op.type, k, op.src[k].base.type);
                     }
                     Shader_opcode_free(&op);
                  }
               }
            }
         }
      }
      free(buf);
   }
   return 0;
}
"""
p = pathlib.Path(r'C:\elish-pc\work\tasks\elish-1213-branch')
b = p / 'arm64-diag'
tmp = p / 'scan_d2d.c'
exe = p / 'scan_d2d.exe'
tmp.write_text(c_body)
llvm_bin = next((p.parent / 'a650-trust-run').glob('llvm-mingw-*/bin'))
cmd = next(x['command'] for x in json.loads((b / 'compile_commands.json').read_text()) if x['file'].endswith('ShaderParse.c'))
flags = cmd.split(' ', 1)[1].split(' -MD ')[0]
subprocess.run(f'"{llvm_bin}/x86_64-w64-mingw32-clang.exe" {flags} ../scan_d2d.c -o ../scan_d2d.exe', cwd=b, check=True)
r = subprocess.run([str(exe), r'C:\Windows\System32\d2d1.dll', r'C:\Windows\System32\dwmcore.dll'], capture_output=True, text=True)
print(r.stdout[:6000])
