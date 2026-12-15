# UMD build/test helpers (copied from work/tasks/elish-1213-branch)
- build_diag.py: builds ARM64 elishumd.dll; copies fork files (incl. ShaderTGSI.c, Shader.cpp) over the base tree. A file missing from its copy list silently stays unpatched (this hid the clip-distance fix once).
- tess12.py: patches tgsi_to_nir.c (HS/DS, clip dist, SAMPLEMASK input).
- test_*.py, check-arm.py: offline checks. dump_d2d_tgsi.py / scan_d2d.py: translate real d2d1.dll shaders and list unsupported operands.
Paths inside are workspace-relative to C:\elish-pc\work\tasks\elish-1213-branch.
