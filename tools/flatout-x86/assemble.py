"""Fresh source assembly only. No system registration or downloads."""
import hashlib
from pathlib import Path
import runpy
import shutil
import sys
import tarfile

here = Path(__file__).resolve().parent
src = Path("mesa-26.2.7")
archive = Path(sys.argv[1])
dx = Path(sys.argv[2])
if src.exists() or Path("out").exists():
    raise SystemExit("Use a new output directory")
if hashlib.file_digest(archive.open("rb"), "sha256").hexdigest() != "04294f75d22e9f61cd1e050206bc48b3d39366e788f1803a3368e3d5a872ce18":
    raise SystemExit("Wrong Mesa archive")
if not (dx/"meson.build").is_file():
    raise SystemExit("Missing DirectX-Headers")
with tarfile.open(archive) as tar:
    for member in tar:
        if not (member.name == src.name or member.name.startswith(src.name + "/")):
            raise ValueError(member.name)
        tar.extract(member, filter="data")
shutil.copytree(here.parents[1]/"gpu-mesa"/src, src, dirs_exist_ok=True)
shutil.copytree(dx, src/"subprojects/DirectX-Headers-1.0")
for name in ("prepare_wddm.py", "port_x86.py"):
    runpy.run_path(str(here/name))
