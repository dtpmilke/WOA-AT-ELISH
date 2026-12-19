param([Parameter(Mandatory)][string]$Out,[Parameter(Mandatory)][string]$Bin,[Parameter(Mandatory)][string]$Dxvk,[Parameter(Mandatory)][string]$Game)
$ErrorActionPreference='Stop'
$r=(Resolve-Path "$PSScriptRoot/../..").Path
$tu="$r/gpu-mesa/mesa-26.2.7/src/freedreno/vulkan"
$cc="$Bin/i686-w64-mingw32-clang++.exe"
$dump="$Bin/llvm-objdump.exe"
$null=New-Item -ItemType Directory -Force "$Out/control","$Out/dxvk"
$imports=& $dump -p $Game
if ($LASTEXITCODE -or !($imports -match 'file format coff-i386') -or !($imports -match 'DLL Name: d3d9.dll') -or !($imports -match 'Direct3DCreate9')) {throw 'Unexpected game imports'}
$imports | Select-String 'file format|d3d9.dll|Direct3DCreate9|d3dx9_30.dll'
& $cc -std=c++17 -fsyntax-only "-I$tu" -DEXPECT_PTR=4 "$PSScriptRoot/abi.cpp"
if ($LASTEXITCODE) {throw 'x86 ABI'}
& "$Bin/aarch64-w64-mingw32-clang++.exe" -std=c++17 -fsyntax-only "-I$r/gpu-kmd" -DEXPECT_PTR=8 "$PSScriptRoot/abi.cpp"
if ($LASTEXITCODE) {throw 'ARM64 ABI'}
'ABI x86/ARM64 OK'
& $cc -std=c++17 -Wall -Werror -O2 -static "-I$r/gpu-kmd" "$PSScriptRoot/gmem_test.cpp" -o "$Out/control/gmem_test.exe"
if ($LASTEXITCODE) {throw 'GMEM test build'}
& "$Out/control/gmem_test.exe"
if ($LASTEXITCODE) {throw 'GMEM guard'}
& $cc -std=c++17 -Wall -Werror -O2 -static "$PSScriptRoot/frame.cpp" -o "$Out/control/frame.exe" -luser32 -lgdi32
if ($LASTEXITCODE) {throw 'frame build'}
& $cc -std=c++17 -Wall -Werror -O2 -static "$PSScriptRoot/gdi_test.cpp" -o "$Out/control/gdi_test.exe" -lgdi32
if ($LASTEXITCODE) {throw 'GDI test build'}
& "$Out/control/gdi_test.exe"
if ($LASTEXITCODE) {throw 'GDI color test'}
if (Test-Path "$Out/control/d3d9.dll") {throw 'contaminated control'}
& "$Out/control/frame.exe"
"control=$LASTEXITCODE"
if ($LASTEXITCODE -ne 2) {throw 'unexpected control'}
Copy-Item "$Out/control/frame.exe" "$Out/dxvk/frame.exe"
Copy-Item $Dxvk "$Out/dxvk/d3d9.dll"
Get-FileHash $Game,"$Out/dxvk/d3d9.dll","$Out/dxvk/frame.exe" | ForEach-Object {"$($_.Hash) $($_.Path)"} | Set-Content "$Out/hashes.txt"
Push-Location "$Out/dxvk"
try {
    & ./frame.exe
    "render=$LASTEXITCODE"
    if ($LASTEXITCODE) {throw 'render failed'}
    if (!(Select-String -Quiet -Path frame_d3d9.log -Pattern 'DXVK: v1\.10\.3')) {throw 'missing DXVK evidence'}
    & ./frame.exe --native-depth
    if ($LASTEXITCODE) {throw 'native depth test'}
} finally {Pop-Location}
