param([Parameter(Mandatory)][string]$Bin,[Parameter(Mandatory)][string]$Out,[Parameter(Mandatory)][string]$DDK)
$ErrorActionPreference='Stop'
$tu=(Resolve-Path "$PSScriptRoot/../../gpu-mesa/mesa-26.2.7/src/freedreno/vulkan").Path
$null=New-Item -ItemType Directory -Force $Out
$names=[regex]::Matches((Get-Content "$tu/tu_knl_wddm.cc" -Raw),'\bD3DKMT\w+(?=\s*\()').Value | Sort-Object -Unique
if ($names.Count -lt 26) {throw 'incomplete KMT import list'}
$names | ForEach-Object {'"'+$_+'",'} | Set-Content "$Out/imports.inc" -Encoding ascii
& "$Bin/i686-w64-mingw32-clang++.exe" -std=c++17 -O2 -static -DWIN32_LEAN_AND_MEAN "-I$DDK" "-I$tu" "-I$Out" "$PSScriptRoot/kmt.cpp" -o "$Out/kmt.exe"
if ($LASTEXITCODE) {throw 'KMT build failed'}
& "$Out/kmt.exe"
exit $LASTEXITCODE
