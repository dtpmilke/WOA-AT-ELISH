import pathlib, subprocess, shlex, shutil, json, concurrent.futures, hashlib, pefile
P=pathlib.Path(__file__).resolve().parent
T=P.parent/'a650-trust-run'
B=T/'arm-umd'
D=P/'diagnostic-only'
D.mkdir(exist_ok=True)
tool=next(T.glob('llvm-mingw-*/bin'))
rel='mesa-26.2.7/src/gallium/frontends/d3d10umd'
src=T/rel
fork=P/'WOA-AT-ELISH/gpu-mesa'/rel
for file in src.iterdir():
    if file.is_file(): shutil.copyfile(file,D/file.name)
for name in ('Resource.cpp','Shader.cpp','ShaderTGSI.c','ElishGdiPolicy.h','ElishRowHash.h','ElishFlipRecovery.h',
             'Device.cpp','Draw.cpp','Rasterizer.cpp','ElishGdiScan.h'):
    shutil.copyfile(fork/name,D/name)
# Keep the local non-bridge implementation outside the shared display path.
dx=D/'DxgiFns.cpp'
base=dx.read_text(encoding='utf-8')
patched=(fork/dx.name).read_text(encoding='utf-8')
marker='/* the frame fits the framebuffer as it is, or rotated on the GPU */'
end='/* sparse sample: 32 x 48 points'
assert all(s.count(marker)==1 and s.count(end)==1 for s in (base,patched))
dx.write_text(base[:base.index(marker)]+patched[patched.index(marker):patched.index(end)]+base[base.index(end):],encoding='utf-8')
state=(fork/'State.h').read_text()
assert state.count('#include "Bridge.h"')==1
(D/'State.h').write_text(state.replace('#include "Bridge.h"', '/* Bridge absent in diagnostic build */'))
def edit(name,key,value):
    file=D/name
    s=file.read_text()
    assert s.count(key)==1,(name,key)
    file.write_text(s.replace(key,value))
edit('Device.cpp','#include "State.h"', '#include "State.h"\n#include "ElishDecls.h"')
edit('Draw.cpp','#include "State.h"', '#include "State.h"\nvoid UpdateTessellation(Device *pDevice);')
# CSO_NO_VBUF passes buffers directly to Zink. A user pointer would be
# interpreted as a pipe_resource. Zink binds VK_NULL_HANDLE for empty slots.
ia='InputAssembly.cpp'
edit(ia,'''   default:
      assert(0);
      primitive = MESA_PRIM_COUNT;
      break;''','''   default:
      if ((UINT)PrimitiveTopology >= 33 && (UINT)PrimitiveTopology <= 64) {
         /* D3D11_DDI_PRIMITIVE_TOPOLOGY_1..32_CONTROL_POINT_PATCHLIST */
         unsigned n = (unsigned)PrimitiveTopology - 32;
         primitive = MESA_PRIM_PATCHES;
         if (pDevice->patch_vertices != n) {
            pDevice->patch_vertices = n;
            if (pDevice->pipe->set_patch_vertices)
               pDevice->pipe->set_patch_vertices(pDevice->pipe, (uint8_t)n);
         }
      } else {
         assert(0);
         primitive = MESA_PRIM_COUNT;
      }
      break;''')
edit(ia,'   static const float dummy[4] = {0.0f, 0.0f, 0.0f, 0.0f};','')
original=(D/ia).read_text()
start=original.index('         if (!vb->is_user_buffer)',original.index('\nIaSetVertexBuffers('))
end=original.index('   /* Resubmit old and new vertex buffers.',start)
assert original[start:end].count('vb->buffer.user = dummy;')==2
edit(ia,original[start:end],'''         if (vb->is_user_buffer) {
            vb->buffer.resource = NULL;
            vb->is_user_buffer = false;
         } else {
            pipe_resource_reference(&vb->buffer.resource, NULL);
         }
      }
   }

''')
edit('ShaderParse.h','struct Shader_opcode {','''struct pipe_context;
struct Shader_cs_info {
   unsigned coverage_samples, reads_coverage;
   unsigned block[3], shared_size, in_pos_mask, in_clip_mask, hs_out_mask;
   unsigned tess_partitioning, tess_output_primitive, tess_domain;
};
const struct tgsi_token *Shader_tgsi_translate_ex(const unsigned *, unsigned *, struct Shader_cs_info *);
void *Shader_create_compute(struct pipe_context *, const unsigned *, unsigned [3], const struct tgsi_token **);
struct Shader_opcode {
   unsigned not_done, dcl_thread_group[3], dcl_count, dcl_stride, sync_flags;''')
decl='void ElishCreateBlendStateLogicOp(D3D10DDI_HDEVICE hDevice, const D3D10_1_DDI_BLEND_DESC *pBlendDesc, D3D10DDI_HBLENDSTATE hBlendState, BOOL enable, UINT op)'
with (D/'ElishDecls.h').open('a') as f:
    f.write('\n'+decl+';\nvoid ElishSetConstantBuffers1(mesa_shader_stage, D3D10DDI_HDEVICE, UINT, UINT, const D3D10DDI_HRESOURCE *, const UINT *, const UINT *);\n')
s=(D/'OutputMerger.cpp').read_text()
a=s.index('{',s.index('\nCreateBlendState1('))
body=s[a:s.index('\n}',a)+2]
ops='CLEAR SET COPY COPY_INVERTED NOOP INVERT AND NAND OR NOR XOR EQUIV AND_REVERSE AND_INVERTED OR_REVERSE OR_INVERTED'.split()
logic='''static const unsigned map[] = {'''+', '.join('PIPE_LOGICOP_'+op for op in ops)+'''};
   state.logicop_enable = enable && op < 16;
   if (state.logicop_enable) state.logicop_func = map[op];
   state.independent_blend_enable'''
edit('OutputMerger.cpp',body,'{\n   ElishCreateBlendStateLogicOp(hDevice,pBlendDesc,hBlendState,FALSE,0);\n}\n'+decl+'\n'+body.replace('state.independent_blend_enable',logic))
edit('OutputMerger.cpp','#include "OutputMerger.h"','#include "OutputMerger.h"\n'+decl+';')
gdi='d3d10_gdi.c'
shutil.copyfile(T/'mesa-26.2.7/src/gallium/targets/d3d10umd'/gdi,D/gdi)
edit(gdi,'d3d10_create_screen(void);','d3d10_create_screen(void);\nstruct pipe_screen *d3d10_create_screen_named(const char *);')
parse='ShaderParse.c'
edit(parse,'      assert(!DECODE_IS_D3D10_SB_OPERAND_EXTENDED(*curr));', '''      const unsigned *end = parser->curr + length;
      if (curr >= end) return false;
      bool dst_extended = DECODE_IS_D3D10_SB_OPERAND_EXTENDED(*curr);''')
edit(parse,'      parse_operand_index(&curr, &opcode->dst[i].base);','''      /* Destination min precision can use full precision. Its extra
       * token precedes the register indices and is not an index. */
      if (dst_extended) {
         if (curr >= end || (*curr & D3D10_SB_OPERAND_DOUBLE_EXTENDED_MASK))
            return false;
         unsigned kind = DECODE_D3D10_SB_EXTENDED_OPERAND_TYPE(*curr);
         if (kind != D3D10_SB_EXTENDED_OPERAND_EMPTY &&
             kind != D3D10_SB_EXTENDED_OPERAND_MODIFIER) return false;
         curr++;
      }
      if (end - curr < opcode->dst[i].base.index_dim) return false;
      parse_operand_index(&curr, &opcode->dst[i].base);''')
edit('ShaderTGSI.c','      case D3D10_SB_OPCODE_DCL_OUTPUT:\n         if (parser.header.type', '''      case D3D10_SB_OPCODE_DCL_OUTPUT:
         if (opcode.dst[0].base.type != D3D10_SB_OPERAND_TYPE_OUTPUT_DEPTH &&
             (opcode.dst[0].base.index_dim != 1 ||
              opcode.dst[0].base.index[0].imm >= SHADER_MAX_OUTPUTS)) {
            ureg_destroy(ureg);
            return NULL;
         }
         if (parser.header.type''')
groups={
(0,0):'HS_DECLS HS_CONTROL_POINT_PHASE HS_FORK_PHASE HS_JOIN_PHASE SYNC ABORT DEBUG_BREAK DCL_THREAD_GROUP DCL_HS_FORK_PHASE_INSTANCE_COUNT DCL_HS_JOIN_PHASE_INSTANCE_COUNT DCL_HS_MAX_TESSFACTOR DCL_INPUT_CONTROL_POINT_COUNT DCL_OUTPUT_CONTROL_POINT_COUNT DCL_TESS_DOMAIN DCL_TESS_PARTITIONING DCL_TESS_OUTPUT_PRIMITIVE',
(1,0):'DCL_RESOURCE_RAW DCL_RESOURCE_STRUCTURED DCL_THREAD_GROUP_SHARED_MEMORY_RAW DCL_THREAD_GROUP_SHARED_MEMORY_STRUCTURED DCL_UNORDERED_ACCESS_VIEW_RAW DCL_UNORDERED_ACCESS_VIEW_STRUCTURED DCL_UNORDERED_ACCESS_VIEW_TYPED DCL_STREAM',
(1,1):'BUFINFO RCP F16TOF32 F32TOF16 FIRSTBIT_HI FIRSTBIT_SHI FIRSTBIT_LO BFREV COUNTBITS DERIV_RTX_COARSE DERIV_RTX_FINE DERIV_RTY_COARSE DERIV_RTY_FINE',
(1,2):'LD_RAW LD_UAV_TYPED STORE_RAW STORE_UAV_TYPED',
(1,3):'LD_STRUCTURED STORE_STRUCTURED IBFE UBFE ATOMIC_CMP_STORE',
(1,4):'BFI',
(2,2):'UADDC USUBB IMM_ATOMIC_EXCH',
(2,3):'SWAPC IMM_ATOMIC_CMP_EXCH'}
for op in 'AND OR XOR IADD IMAX IMIN UMAX UMIN'.split():
    groups[1,2]+=' ATOMIC_'+op
    groups[2,2]+=' IMM_ATOMIC_'+op
entries=[]
for (dst,sources),names in groups.items():
    for op in names.split():
        token='D3D11_SB_OPCODE_'+op
        entries.append(f'   [{token}] = {{_({token}), {dst}, {sources}, 0}}')
key='{_(D3D10_1_SB_OPCODE_SAMPLE_INFO),                    0, 0, OP_NOT_DONE}'
edit(parse,key,key+',\n'+',\n'.join(entries))
edit(parse,'if (info->flags & OP_NOT_DONE) {','if (!info->name || (info->flags & OP_NOT_DONE)) {\n      opcode->not_done = 1;')
edit(parse,'info = &opcode_info[opcode->type];','''if ((unsigned)opcode->type >= D3D10_SB_NUM_OPCODES) return false;
   info = &opcode_info[opcode->type];
   if (!DECODE_D3D10_SB_TOKENIZED_INSTRUCTION_LENGTH(*curr) ||
       DECODE_D3D10_SB_TOKENIZED_INSTRUCTION_LENGTH(*curr) > parser->code + parser->header.size - curr)
      return false;''')
edit(parse,'case D3D10_SB_OPCODE_DCL_RESOURCE:\n      opcode->specific', '''case D3D11_SB_OPCODE_SYNC:
      opcode->sync_flags = DECODE_D3D11_SB_SYNC_FLAGS(*curr); break;
'''+''.join(f'   case D3D11_SB_OPCODE_DCL_{name}: opcode->dcl_count = DECODE_D3D11_SB_{name}(*curr); break;\n' for name in 'INPUT_CONTROL_POINT_COUNT OUTPUT_CONTROL_POINT_COUNT TESS_DOMAIN TESS_PARTITIONING TESS_OUTPUT_PRIMITIVE'.split())+'''   case D3D11_SB_OPCODE_DCL_UNORDERED_ACCESS_VIEW_TYPED:
   case D3D10_SB_OPCODE_DCL_RESOURCE:
      opcode->specific''')
edit(parse,'case D3D10_SB_OPCODE_DCL_RESOURCE:\n      opcode->dcl_resource_ret_type[0]', '''case D3D11_SB_OPCODE_DCL_THREAD_GROUP:
      if (parser->curr + length - curr != 3) return false;
      for (unsigned j=0;j<3;j++) opcode->dcl_thread_group[j] = *curr++;
      break;
   case D3D11_SB_OPCODE_DCL_RESOURCE_STRUCTURED:
   case D3D11_SB_OPCODE_DCL_UNORDERED_ACCESS_VIEW_STRUCTURED:
      if (parser->curr + length - curr != 1) return false;
      opcode->dcl_stride = *curr++; break;
   case D3D11_SB_OPCODE_DCL_THREAD_GROUP_SHARED_MEMORY_STRUCTURED:
      if (parser->curr + length - curr != 2) return false;
      opcode->dcl_stride = *curr++;
      opcode->dcl_count = *curr++; break;
   case D3D11_SB_OPCODE_DCL_THREAD_GROUP_SHARED_MEMORY_RAW:
   case D3D11_SB_OPCODE_DCL_HS_FORK_PHASE_INSTANCE_COUNT:
   case D3D11_SB_OPCODE_DCL_HS_JOIN_PHASE_INSTANCE_COUNT:
      if (parser->curr + length - curr != 1) return false;
      opcode->dcl_count = *curr++; break;
   case D3D11_SB_OPCODE_DCL_UNORDERED_ACCESS_VIEW_TYPED:
   case D3D10_SB_OPCODE_DCL_RESOURCE:
      opcode->dcl_resource_ret_type[0]''')
# No video processor implementation in the published source. Do not advertise it.
edit('Device.cpp','*pCreateData->ppfnRetrieveSubObject = ElishRetrieveSubObject;', '*pCreateData->ppfnRetrieveSubObject = nullptr;')
edit('Device.cpp','video: RetrieveSubObject installed','video: unsupported in diagnostic build')
edit('Device.cpp','ElishVideoDestroyDevice(pDevice);','/* No video device created. */')
edit('Device.cpp','*pFormatCaps = ElishVideoFormatCaps(Format);','*pFormatCaps = D3D10_DDI_FORMAT_SUPPORT_NOT_SUPPORTED;')
edit('Device.cpp','*pFormatCaps |= ElishVideoFormatCaps(Format);','/* No video flags. */')
from lower9 import apply
apply(edit)
tree=P/'mesa-diag'
if not tree.exists():
    shutil.copytree(T/'mesa-26.2.7',tree)
from kmt import apply_kmt
apply_kmt(T/'mesa-26.2.7', tree)
meson=tree/'meson.build'
meson.write_text((T/'mesa-26.2.7/meson.build').read_text().replace('with_gfx_compute = [','with_gfx_compute = [\n  with_gallium_st_d3d10umd,'))
target_file='src/gallium/targets/d3d10umd/meson.build'
(tree/target_file).write_text((T/'mesa-26.2.7'/target_file).read_text().replace('driver_zink, idep_mesautil','driver_zink, idep_mesautil, idep_xmlconfig'))
nir_file='src/gallium/auxiliary/nir/tgsi_to_nir.c'
from tess12 import apply_tess
nir_src=apply_tess((T/'mesa-26.2.7'/nir_file).read_text())+'''
void elish_nir_set_shared_size(struct nir_shader *nir, unsigned size);
void elish_nir_set_shared_size(struct nir_shader *nir, unsigned size)
{
   nir->info.shared_size = size;
}
'''
if not (tree/nir_file).exists() or (tree/nir_file).read_text()!=nir_src:
    (tree/nir_file).write_text(nir_src)
for file in D.iterdir():
    if file.suffix in ('.cpp','.h','.c'):
        target=tree/'src/gallium'/('targets' if file.name==gdi else 'frontends')/'d3d10umd'/file.name
        if not target.exists() or target.read_bytes()!=file.read_bytes(): shutil.copyfile(file,target)
out=P/'arm64-diag'
cmd=(T/'build-mesa.cmd').read_text().replace('cd /d "%~dp0"',f'cd /d "{T}"').replace('arm-%1',f'"{out}"').replace('mesa-26.2.7',f'"{tree}"').replace('-j 8 -k 0','-j 8 -k 0 src/gallium/targets/d3d10umd/elishumd.dll')
(P/'compile-diag.cmd').write_text(cmd)
subprocess.run([str(P/'compile-diag.cmd'),'umd'],cwd=P,check=True)
dll=out/'src/gallium/targets/d3d10umd/elishumd.dll'
def inspect(path):
    pe=pefile.PE(str(path),fast_load=True)
    pe.parse_data_directories(directories=[0,1])
    print(path.name,hex(pe.FILE_HEADER.Machine),path.stat().st_size,hashlib.sha256(path.read_bytes()).hexdigest())
    exports={s.name:s.ordinal for s in pe.DIRECTORY_ENTRY_EXPORT.symbols}
    imports={s.dll.lower() for s in pe.DIRECTORY_ENTRY_IMPORT}
    print('exports',len(exports),'imports',sorted(imports))
    return exports,imports
base,imp=inspect(T/'release-1213/umd/elishumd_arm64.dll')
new,deps=inspect(dll)
print('missing',base.keys()-new.keys(),'added',new.keys()-base.keys(),'changed ordinals',sum(base[k]!=new[k] for k in base.keys()&new.keys()),'new dependencies',deps-imp)
assert pefile.PE(str(dll),fast_load=True).FILE_HEADER.Machine==0xaa64
