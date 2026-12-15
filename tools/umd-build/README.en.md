# UMD build/test helpers (copied from work/tasks/elish-1213-branch)

[Русский](README.md) · [English](README.en.md) · [中文](README.zh.md)

- build_diag.py: builds ARM64 elishumd.dll; copies fork files (incl. ShaderTGSI.c, Shader.cpp) over the base tree. A file missing from its copy list silently stays unpatched (this hid the clip-distance fix once).
- tess12.py: patches tgsi_to_nir.c (HS/DS, clip dist, SAMPLEMASK input).

For Quick Settings coverage, keep build_diag.py and lower9.py together in the build workspace. Copy test_fsc.py and mock.cpp.in to a scratch directory. Invoke the test by path from the build workspace after build_diag.py. It requires the existing x64-tess build, clang++ and llvm-mingw.

The shader variant expands the center sample to 4 or 16 bits for a single R16_UINT target without depth or MSAA when the pixel shader reads coverage and the rasterizer forces that count. It approximates solid fill and cannot recover subpixel edges. Check the runtime log for R16 coverage forced=4 or 16 with expanded=1. A mock trace alone does not demonstrate runtime selection.

### Acrylic resize validation on elish

On Boot 23, DWM sent a 1024×1024 surface to CPU scanout during resize. The physical display showed a transient black square containing a smaller noise texture. A desktop capture between resizes did not show the flash.

On Boot 24 with 2c7840d (ARM64 UMD SHA-256 `D1C11E8D61CF8C37E620665173283A8484DB588DEAE8ECD762987EE96D10FB5F`), Windows reported advanced effects enabled. Six sampled log entries showed the 1024×1024 surface skipping scanout, with no corresponding CPU copy logged. The user confirmed the square and other visible artifacts disappeared during resize. This covers a known 1600×2560 framebuffer. The driver retains CPU fallback when panel geometry is unavailable. Resize throughput remains a separate issue.

### Quick Settings validation on elish

Boot 23 on 2026-12-15 used the ARM64 UMD from c2d90a4 (SHA-256 `AFEB5025538B234E442CCE8EA6811B127204C2F309F6F12A96D7DCFCCFB053F9`). DWM logged `R16 coverage forced=16 expanded=1 size=512x512` and the adapter reported 120 Hz with error code 0. The user confirmed normal brightness and edges on the six Quick Settings icons that appeared faint on Boot 22. Windows transparency was disabled during the comparison. Acrylic was tested on Boot 24. The 4-sample variant still needs a hardware check.

- test_*.py, check-arm.py: offline checks. dump_d2d_tgsi.py / scan_d2d.py: translate real d2d1.dll shaders and list unsupported operands.
Paths inside are workspace-relative to C:\elish-pc\work\tasks\elish-1213-branch.


Build verification · SHA-256

- №23 `AFEB5025538B234E442CCE8EA6811B127204C2F309F6F12A96D7DCFCCFB053F9`
- №24 `D1C11E8D61CF8C37E620665173283A8484DB588DEAE8ECD762987EE96D10FB5F`
- №25 `CD40E32D22EC8AC32B0217BCEE8F3596B6EDED352CC99E3E5FA3A4E50F5F5C1B`
- №27 `D83731E96CFC8B032392173C036552AB5B2057A1F7BF4EFA756ABD1395B54862`

[c3c4970 · GDI](../../BUGS.en.md#gpu-20261215)
