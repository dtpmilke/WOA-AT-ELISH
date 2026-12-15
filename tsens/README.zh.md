# TSENS 温度监控

[Русский](README.md) · [English](README.en.md) · [中文](README.zh.md)

适用于运行 Windows 11 ARM64 的小米平板 5 Pro Wi-Fi（elish）。此实验版本仅在电脑上验证，尚未在平板上运行。

安装 VS 2022 ARM64 生成工具、WDK 26100 和 clang 后，在仓库根目录的 PowerShell 中运行以下命令。

```powershell
./tsens/build.ps1
./tsens/test.ps1
```

构建会在 `tsens/out` 中生成 SYS 和 INF，不生成目录文件，也不签名或安装。主机测试通过模拟寄存器验证采样和解码。历史样本中的 CPU 最高温度为 48.4 °C，GPU0 和 GPU1 分别为 37.6 和 40.5 °C，DDR 为 40.1 °C。第 29 次启动时无法读取这些温度。

只有在单独完成硬件验证并安装 `ROOT\ELISHTMON` 后，才能以管理员身份运行 `./tsens/read.ps1` 读取一次。`CpuMaxC` 取通道 1–4 和 7–14 的最大值。`Gpu0C`、`Gpu1C` 和 `DdrC` 分别对应通道 15、24 和 19。无效读数为空。`ValidMask` 的第 i 位对应 `ChannelsC[i]`。

`elishtmon` 仅在 D0 状态下按需读取四个固定页面。无定时器，不写寄存器，不控制频率，无需旧版 `elishtsens`。检查 `SystemProductName` 无法确认主板变体、MMIO 归属或唤醒后的 TSENS 供电。ROOT 设备没有分配的 MMIO 资源。使用前须根据固件核对地址并验证电源状态转换。
