from pathlib import Path
import subprocess
p=Path(__file__).resolve().parent
s=(p/'diagnostic-only/InputAssembly.cpp').read_text()
body=s[s.index('{',s.index('\nIaSetVertexBuffers(')):]
body=body[:body.index('\n}')+2]
cpp=p/'test_vb10.cpp'
cpp.write_text('''
#include <cstdio>
#define PIPE_MAX_ATTRIBS 32
#define LOG_ENTRYPOINT()
struct pipe_stream_output_target {};
struct pipe_resource {int refs;};
struct Resource {pipe_resource* resource; pipe_stream_output_target *so_target;};
struct pipe_vertex_buffer {unsigned buffer_offset;bool is_user_buffer;union {pipe_resource *resource; const void *user;} buffer;};
struct Device {pipe_vertex_buffer vertex_buffers[32]; unsigned vertex_strides[32]; pipe_stream_output_target *draw_so_target;bool velems_changed,vbuffers_changed;};
#define CastDevice(x) (x)
#define CastResource(x) (x)
#define CastPipeResource(x) ((x)?(x)->resource:nullptr)
void pipe_so_target_reference(pipe_stream_output_target **,pipe_stream_output_target*){}
void pipe_resource_reference(pipe_resource **a,pipe_resource *b){if(b)b->refs++;if(*a)(*a)->refs--;*a=b;}
void bind(Device *hDevice,unsigned StartBuffer,unsigned NumBuffers,Resource **phBuffers,unsigned *pStrides,unsigned *pOffsets)
'''+body+'''
int main(){
 Device d={};pipe_resource a={}; Resource r={&a};Resource *slots[]={&r,nullptr};
 unsigned stride[]={32,12},off[]={4,4};
 bind(&d,0,2,slots,stride,off);
 for(int i=1;i<32;i++)if(d.vertex_buffers[i].is_user_buffer||d.vertex_buffers[i].buffer.resource){puts("FAIL empty slot has CPU pointer");return 1;}
 bind(&d,31,1,slots,stride,off);
 if(a.refs!=2||d.vertex_buffers[0].buffer.resource!=&a||d.vertex_strides[31]!=32)return 2;
 for(int i:{0,31})bind(&d,i,1,slots+1,stride,off);
 if(a.refs||d.vertex_buffers[31].buffer.resource||d.vertex_strides[0]||d.vertex_buffers[0].buffer_offset)return 3;
 puts("PASS sparse 0/31, repeated unbind, resource refs");
}
'''.replace('for(int i:{0,31})','for(int i=0;i<=31;i+=31)'))
tool=next((p.parent/'a650-trust-run').glob('llvm-mingw-*/bin/x86_64-w64-mingw32-clang++.exe'))
subprocess.run([tool,cpp,'-o',cpp.with_suffix('.exe')],check=True)
raise SystemExit(subprocess.call([cpp.with_suffix('.exe')]))
