"""Win32 GDI surface formats for the x86 Turnip-only build."""
from pathlib import Path


def apply(root: Path):
    path = root / "src/vulkan/wsi/wsi_common_win32.cpp"
    text = path.read_text(encoding="utf8")
    # Both surface queries share this table. DXVK requests RGBA before
    # BGRA even when the first advertised format is BGRA. BI_RGB needs BGRX.
    old = """} available_surface_formats[] = {
   { VK_FORMAT_B8G8R8A8_UNORM },
   { VK_FORMAT_R8G8B8A8_UNORM },
   { VK_FORMAT_B8G8R8A8_SRGB },
};"""
    if text.count(old) != 1 or "info.bmiHeader.biCompression = BI_RGB;" not in text:
        raise ValueError("review Win32 GDI layout")
    text = text.replace(old, old.replace("   { VK_FORMAT_R8G8B8A8_UNORM },\n", ""))
    path.write_text(text, encoding="utf8", newline="\n")


if __name__ == "__main__":
    apply(Path("mesa-26.2.7"))
