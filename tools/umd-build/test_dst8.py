from pathlib import Path
import json, subprocess
p=Path(__file__).resolve().parent
b=p/'arm64-diag'
bin=next((p.parent/'a650-trust-run').glob('llvm-mingw-*/bin'))
cmd=next(x['command'] for x in json.loads((b/'compile_commands.json').read_text()) if x['file'].endswith('ShaderParse.c'))
flags=cmd.split(' ',1)[1].split(' -MD ')[0]
subprocess.run(f'"{bin}/x86_64-w64-mingw32-clang.exe" {flags} ../test_dst8.c -o ../test_dst8.exe',cwd=b,check=True)
raise SystemExit(subprocess.call([str(p/'test_dst8.exe')]))
