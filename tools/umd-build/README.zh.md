# UMD 图形驱动的构建与测试

[Русский](README.md) · [English](README.en.md) · [中文](README.zh.md)

脚本依赖本地工作目录 `C:\elish-pc\work\tasks\elish-1213-branch`、基础 Mesa 源码、工具和相邻目录中的文件。仅克隆此仓库无法完成构建。

- `build_diag.py` 将选定的文件复制到基础源码树，生成 ARM64 elishumd.dll。请检查复制清单和 mesa-diag。此前清单遗漏 ShaderTGSI.c，导致 clip distance 修复未进入 DLL。
- 将 `lower9.py` 放在 `build_diag.py` 旁边。`tess12.py` 为 HS/DS、clip distance 和 SAMPLEMASK 修改 tgsi_to_nir.c。
- `test_*.py` 和 `check-arm.py` 在电脑上运行。请将 `test_fsc.py` 和 `mock.cpp.in` 复制到临时目录，运行 build_diag.py 后从构建目录按路径执行测试。需要 x64-tess、clang++ 和 llvm-mingw。`dump_d2d_tgsi.py` 和 `scan_d2d.py` 用于分析 d2d1.dll 的着色器。

## elish 实机验证

第 23 次启动（c2d90a4）修复了六个图标过淡的问题。在单个 R16_UINT 目标、无深度缓冲和 MSAA 且着色器读取覆盖率的情况下，将中心采样扩展到 4 或 16 位。DWM 在 512×512 目标上记录了 `R16 coverage forced=16 expanded=1`。4× 尚未单独实测，此近似方法无法恢复亚像素边缘。

第 24 次启动（2c7840d）在已知屏幕尺寸时禁止把 1024×1024 中间表面直接写到屏幕上。开启透明效果时，实机确认黑方块消失。屏幕尺寸未知时仍使用原 CPU 路径。参见[第 25 次启动测试与限制](../../BUGS.zh.md#gpu-20261215)。


构建验证 · SHA-256

- №23 `AFEB5025538B234E442CCE8EA6811B127204C2F309F6F12A96D7DCFCCFB053F9`
- №24 `D1C11E8D61CF8C37E620665173283A8484DB588DEAE8ECD762987EE96D10FB5F`
- №25 `CD40E32D22EC8AC32B0217BCEE8F3596B6EDED352CC99E3E5FA3A4E50F5F5C1B`
- №27 `D83731E96CFC8B032392173C036552AB5B2057A1F7BF4EFA756ABD1395B54862`

[c3c4970 · GDI](../../BUGS.zh.md#gpu-20261215)
