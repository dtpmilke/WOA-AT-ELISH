param(
    [Parameter(Mandatory)][string]$Out,
    [Parameter(Mandatory)][string]$Archive,
    [Parameter(Mandatory)][string]$DirectXHeaders,
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
$Archive = (Resolve-Path $Archive).Path
$DirectXHeaders = (Resolve-Path $DirectXHeaders).Path
$r = (Resolve-Path "$PSScriptRoot/../..").Path
$null = New-Item -ItemType Directory -Force $Out
Push-Location $Out
try {
    python "$PSScriptRoot/assemble.py" $Archive $DirectXHeaders
    if ($LASTEXITCODE) {throw 'source assembly failed'}
    if ($PrepareOnly) {return}
    meson setup out mesa-26.2.7 --cross-file "$r/gpu-mesa/build/x86-mingw.ini" -Dcpp_std=c++17 -Dbuildtype=release -Db_ndebug=true -Dplatforms=windows -Dvulkan-drivers=freedreno -Dgallium-drivers= -Dfreedreno-kmds=wddm --wrap-mode=nodownload -Dzlib=disabled -Dllvm=disabled -Dopengl=false -Degl=disabled -Dgles1=disabled -Dgles2=disabled -Dglx=disabled -Dgbm=disabled -Dvideo-codecs= -Dshader-cache=disabled -Dzstd=disabled -Dexpat=disabled -Dbuild-tests=false -Dvalgrind=disabled -Dlibunwind=disabled -Dmicrosoft-clc=disabled -Dspirv-to-dxil=false *> setup.log
    if ($LASTEXITCODE) {throw 'see setup.log'}
    ninja -C out -j 12 src/freedreno/vulkan/libvulkan_freedreno.dll *> build.log
    if ($LASTEXITCODE) {throw 'see build.log'}
    $null = New-Item -ItemType Directory package
    Copy-Item out/src/freedreno/vulkan/libvulkan_freedreno.dll,"$PSScriptRoot/turnip-x86.json" package
    i686-w64-mingw32-clang++ -std=c++17 -static -O2 -Wall -Werror "-Imesa-26.2.7/include" "$PSScriptRoot/icd.cpp" -o package/icd.exe
    if ($LASTEXITCODE) {throw 'probe build failed'}
    Get-FileHash package/*
} finally {
    Pop-Location
}
