# UMD build/test helpers (copied from work/tasks/elish-1213-branch)
- build_diag.py: builds ARM64 elishumd.dll; copies fork files (incl. ShaderTGSI.c, Shader.cpp) over the base tree. A file missing from its copy list silently stays unpatched (this hid the clip-distance fix once).
- tess12.py: patches tgsi_to_nir.c (HS/DS, clip dist, SAMPLEMASK input).

For Quick Settings coverage, keep build_diag.py and lower9.py together in the build workspace. Copy test_fsc.py and mock.cpp.in to a scratch directory. Invoke the test by path from the build workspace after build_diag.py. It requires the existing x64-tess build, clang++ and llvm-mingw.

The shader variant expands the center sample to 4 or 16 bits for a single R16_UINT target without depth or MSAA when the pixel shader reads coverage and the rasterizer forces that count. It approximates solid fill and cannot recover subpixel edges. Check the runtime log for R16 coverage forced=4 or 16 with expanded=1. A mock trace alone does not demonstrate runtime selection.

### Quick Settings validation on elish

Boot 23 on 2026-12-15 used the ARM64 UMD from c2d90a4 (SHA-256 `AFEB5025538B234E442CCE8EA6811B127204C2F309F6F12A96D7DCFCCFB053F9`). DWM logged `R16 coverage forced=16 expanded=1 size=512x512` and the adapter reported 120 Hz with error code 0. The user confirmed normal brightness and edges on the six Quick Settings icons that appeared faint on Boot 22. Windows transparency was disabled during the comparison. Acrylic and the 4-sample variant still need separate hardware checks.

- test_*.py, check-arm.py: offline checks. dump_d2d_tgsi.py / scan_d2d.py: translate real d2d1.dll shaders and list unsupported operands.
Paths inside are workspace-relative to C:\elish-pc\work\tasks\elish-1213-branch.
