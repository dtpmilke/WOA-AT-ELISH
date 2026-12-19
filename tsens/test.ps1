param([string]$Out = "$PSScriptRoot\out")
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force $Out | Out-Null
clang -std=c11 -Wall -Wextra -Werror "$PSScriptRoot\test.c" -o "$Out\test.exe"
if ($LASTEXITCODE) { throw 'Compile failed' }
& "$Out\test.exe" "$Out\sample.bin"
if ($LASTEXITCODE) { throw 'Register test failed' }
. "$PSScriptRoot\read.ps1"
Initialize-ElishTsensReader
$data = [IO.File]::ReadAllBytes((Resolve-Path "$Out\sample.bin").Path)
$s = ConvertFrom-ElishTsens $data
if ($s.CpuMaxC -ne 48.4 -or $s.Gpu0C -ne 37.6 -or $s.Gpu1C -ne 40.5 -or
    $s.DdrC -ne 40.1 -or $s.ValidMask -ne 33554431) { throw 'Reference sample' }
[BitConverter]::GetBytes([int]0x8002).CopyTo($data,12)
[BitConverter]::GetBytes([int]-100).CopyTo($data,20)
$s = ConvertFrom-ElishTsens $data
if ($s.CpuMaxC -ne -0.1 -or $null -ne $s.Gpu1C -or $null -ne $s.DdrC) { throw 'Partial sample' }
function Assert-BadFrame([byte[]]$Frame) {
    try { ConvertFrom-ElishTsens $Frame | Out-Null } catch { return }
    throw 'Bad frame accepted'
}
Assert-BadFrame $data[0..114]
$data[8] = 0
Assert-BadFrame $data
$data[8] = 3
$data[0] = 2
Assert-BadFrame $data
'TSENS decoder PASS'
& "$PSScriptRoot\monitor.ps1" -SelfTest -TwoPhases
