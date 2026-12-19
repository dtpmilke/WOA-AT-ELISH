# TSENS temperatures

[Русский](README.md) · [English](README.en.md) · [中文](README.zh.md)

Experimental monitor for Xiaomi Pad 5 Pro Wi-Fi (elish) on Windows 11 ARM64.

On 15 December 2026, one `elishtmon` request on the awake tablet in boot 31 returned 25 valid readings (`ValidMask=0x1FFFFFF`). CPU peaked across channels at 62 °C, GPU0 read 44.6 °C, GPU1 read 47.8 °C and DDR read 48.6 °C. Clock settings were unchanged. Sustained load and resume remain untested.

From the repository root in PowerShell with VS 2022 ARM64 Build Tools, WDK 26100 and clang, run

```powershell
./tsens/build.ps1
./tsens/test.ps1
```

The build produces SYS and INF in `tsens/out` without a catalog, signing or installation. Host tests feed simulated registers through the sampling code and decoder. The historical example gives a CPU maximum of 48.4 °C, GPU0 and GPU1 at 37.6 and 40.5 °C, and DDR at 40.1 °C. These readings were unavailable on boot 29.

Only after separate hardware validation and installation of `ROOT\ELISHTMON`, run `./tsens/read.ps1` as administrator for one sample. `CpuMaxC` covers channels 1–4 and 7–14. `Gpu0C`, `Gpu1C` and `DdrC` correspond to 15, 24 and 19. Missing readings are null. Bit i of `ValidMask` corresponds to `ChannelsC[i]`.

`elishtmon` reads four fixed pages on demand in D0. No timer, register writes or clock control. The older `elishtsens` is unnecessary.

At startup the driver requires BIOS model `Xiaomi Pad 5 Pro`, SKU `M2105K81AC` and board `K81A`. Missing or mismatched values prevent startup. BIOS 4.2 reported this combination on boot 29. None of the 47 memory ranges reported by Windows overlapped TSENS. The root device has no assigned MMIO resources. Register access and TSENS power after Modern Standby (S0) remain unverified.

## Two-minute monitor

On boot 31, all 25 channels returned valid readings in each of 60 samples over two minutes. The mean interval was 2.007 s. CPU busy time averaged 4.44% in the first minute and 4.01% in the second. With no sustained increase in load, this run cannot establish the thermal impact of intensive resizing.

On the unlocked tablet with `elishtmon` installed, run `./tsens/monitor.ps1` from the repository root in elevated PowerShell. The window displays CPU, both GPU channels and DDR temperatures, CPU busy time and available RAM about every two seconds. Missing readings show `--`. Close the window to stop early.

To compare two intervals, run `./tsens/monitor.ps1 -TwoPhases -Log ./sample.jsonl` with a new file name. Leave the desktop idle during `IDLE` and manually resize a window during `RESIZE`. These labels mark time intervals only. The monitor does not record touches. Task Manager does not receive these readings. The [graphics driver](../gpu-kmd/elishgpu.c) currently returns zeros for `ADAPTERPERFDATA`.
