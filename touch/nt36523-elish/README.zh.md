# Windows 下的 Novatek NT36523 触控驱动

[Русский](README.md) · [English](README.en.md) · [中文](README.zh.md)

此 KMDF 驱动仅适用于小米平板 5 的 NT36523 触控芯片，目前仅支持 1600×2560 分辨率。代码源自 [SynapticsTouch](https://github.com/theR4K/SynapticsTouch) 及其适配版本 [FocalTechTouch](https://github.com/gus33000/FocalTechTouch)。

驱动尚未完成，保留了调试代码，部分位置缺少注释。为了方便在不同 Windows 版本中调试，使用 KdPrintEx 代替跟踪。
