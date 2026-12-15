import json, pathlib, subprocess, shlex
p=pathlib.Path(__file__).resolve().parent
t=p.parent/'a650-trust-run'
b=t/'arm-umd'
src=p/'WOA-AT-ELISH'/'gpu-mesa/mesa-26.2.7/src/gallium/frontends/d3d10umd'/'Resource.cpp'
item=next(i for i in json.loads((b/'compile_commands.json').read_text()) if i['file'].replace(chr(92),'/').endswith('/d3d10umd/Resource.cpp'))
import shutil
for name in ('Resource.cpp','ElishGdiPolicy.h'):
    shutil.copyfile(src.with_name(name),p/name)
src=p/'Resource.cpp'
args=shlex.split(item['command'],posix=True)
compiler=next(t.glob('llvm-mingw-*/bin/aarch64-w64-mingw32-clang++.exe'))
subprocess.run([compiler,*args[1:args.index('-MD')],'-c',src,'-o',p/'Resource.arm64.obj'],cwd=b,check=True)
assert (p/'Resource.arm64.obj').read_bytes()[:2]==bytes.fromhex('64aa')
print('PASS ARM64 Resource.cpp')
