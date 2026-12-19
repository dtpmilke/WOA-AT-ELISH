# TSENS 温度监控

[Русский](README.md) · [English](README.en.md) · [中文](README.zh.md)

适用于运行 Windows 11 ARM64 的小米平板 5 Pro Wi-Fi（elish）的实验性温度监控驱动。

2026 年 12 月 15 日第 31 次启动时，平板处于唤醒状态。`elishtmon` 一次请求返回了 25 个有效读数（`ValidMask=0x1FFFFFF`）。CPU 各通道最高为 62 °C，GPU0 为 44.6 °C，GPU1 为 47.8 °C，DDR 为 48.6 °C。未更改频率设置。尚未测试持续负载和睡眠唤醒。

安装 VS 2022 ARM64 生成工具、WDK 26100 和 clang 后，在仓库根目录的 PowerShell 中运行以下命令。

```powershell
./tsens/build.ps1
./tsens/test.ps1
```

构建会在 `tsens/out` 中生成 SYS 和 INF，不生成目录文件，也不签名或安装。主机测试通过模拟寄存器验证采样和解码。历史样本中的 CPU 最高温度为 48.4 °C，GPU0 和 GPU1 分别为 37.6 和 40.5 °C，DDR 为 40.1 °C。第 29 次启动时无法读取这些温度。

只有在单独完成硬件验证并安装 `ROOT\ELISHTMON` 后，才能以管理员身份运行 `./tsens/read.ps1` 读取一次。`CpuMaxC` 取通道 1–4 和 7–14 的最大值。`Gpu0C`、`Gpu1C` 和 `DdrC` 分别对应通道 15、24 和 19。无效读数为空。`ValidMask` 的第 i 位对应 `ChannelsC[i]`。

`elishtmon` 仅在 D0 状态下按需读取四个固定页面。无定时器，不写寄存器，不控制频率，无需旧版 `elishtsens`。

驱动启动时检查 BIOS 中的型号 `Xiaomi Pad 5 Pro`、SKU `M2105K81AC` 和主板 `K81A`。任何一项缺失或不匹配都会阻止启动。第 29 次启动时 BIOS 4.2 报告了上述信息。Windows 报告的 47 个内存范围均未与 TSENS 重叠。ROOT 设备没有分配的 MMIO 资源。尚未验证寄存器访问和现代待机（S0）唤醒后的 TSENS 供电。

## 两分钟监控

第 31 次启动时，两分钟内共采样 60 次，每次 25 个通道的读数均有效，平均间隔为 2.007 秒。第一分钟和第二分钟的 CPU 平均忙碌时间占比分别为 4.44% 和 4.01%。第二阶段未观察到持续的负载上升，因此无法根据本次数据评估频繁调整窗口大小对温度的影响。

在已安装 `elishtmon` 且已解锁的平板上，以管理员身份打开 PowerShell，在仓库根目录运行 `./tsens/monitor.ps1`。窗口约每两秒显示一次 CPU、两个 GPU 通道和 DDR 的温度、CPU 忙碌时间占比及可用内存。缺失数据以 `--` 表示。关闭窗口可提前停止。

要比较两个时段，请使用新文件名运行 `./tsens/monitor.ps1 -TwoPhases -Log ./sample.jsonl`。在 `IDLE` 阶段保持桌面空闲，在 `RESIZE` 阶段手动调整窗口大小。程序仅标记时间段，不记录触摸操作。任务管理器不会接收这些读数。[图形驱动](../gpu-kmd/elishgpu.c) 目前对 `ADAPTERPERFDATA` 查询返回全零。
