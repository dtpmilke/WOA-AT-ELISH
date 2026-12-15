# TSENS temperatures

[Русский](README.md) · [English](README.en.md) · [中文](README.zh.md)

Experimental monitor for Xiaomi Pad 5 Pro Wi-Fi (elish) on Windows 11 ARM64. Tested on a PC. This build has not run on the tablet.

From the repository root in PowerShell with VS 2022 ARM64 Build Tools, WDK 26100 and clang, run

```powershell
./tsens/build.ps1
./tsens/test.ps1
```

The build produces SYS and INF in `tsens/out` without a catalog, signing or installation. Host tests feed simulated registers through the sampling code and decoder. The historical example gives a CPU maximum of 48.4 °C, GPU0 and GPU1 at 37.6 and 40.5 °C, and DDR at 40.1 °C. These readings were unavailable on boot 29.

Only after separate hardware validation and installation of `ROOT\ELISHTMON`, run `./tsens/read.ps1` as administrator for one sample. `CpuMaxC` covers channels 1–4 and 7–14. `Gpu0C`, `Gpu1C` and `DdrC` correspond to 15, 24 and 19. Missing readings are null. Bit i of `ValidMask` corresponds to `ChannelsC[i]`.

`elishtmon` reads four fixed pages on demand in D0. No timer, register writes or clock control. The older `elishtsens` is unnecessary. Checking `SystemProductName` cannot establish board variant, MMIO ownership or TSENS power after resume. The root device has no assigned MMIO resources. Verify addresses against firmware and validate power transitions before use.
