# Run from a separate staging directory. No registry changes or game writes.
param([switch]$Frame)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
$previous = @{}
foreach ($key in 'VK_DRIVER_FILES','VK_ICD_FILENAMES','VK_ADD_DRIVER_FILES','VK_LOADER_DEBUG','DXVK_LOG_PATH') {
    $previous[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
}
try {
    $env:VK_DRIVER_FILES = (Resolve-Path ./turnip-x86.json).Path
    $env:VK_ICD_FILENAMES = $env:VK_DRIVER_FILES
    $env:VK_ADD_DRIVER_FILES = $null
    $env:VK_LOADER_DEBUG = 'error,warn,driver'
    $env:DXVK_LOG_PATH = $PSScriptRoot
    & ./icd.exe
    if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
    & ./icd.exe --loader
    if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
    if ($Frame) {
        if ((Get-FileHash ./d3d9.dll).Hash -ne 'B6CFA2CD62AF73B80D461085D126004B0E22DD3944C9246C58E3A68E747B56B6') {
            throw 'Expected DXVK 1.10.3 x32'
        }
        & ./frame.exe
        if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
        if (!(Select-String -Quiet -Path ./frame_d3d9.log -Pattern 'Turnip.*650')) {
            throw 'Missing Turnip 650 in DXVK log'
        }
    }
} finally {
    foreach ($key in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($key,$previous[$key],'Process')
    }
    Pop-Location
}
