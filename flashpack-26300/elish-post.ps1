# elish post-install (called at the end of install-all.ps1, full install only; safe to run again by hand).
#   1. elishclk: DDR vote from the display RSC (max) + CPU clocks to max.  lgs3137's UEFI leaves gold/prime
#      at 710/844 MHz; without this the GPU desktop stutters.
#   2. GPU display (G2): our KMD drives the screen at 120 Hz, BasicDisplay off - only if elishrgpu is installed.
#   3. C:\elish\rot rotation helper, C:\elish\d3 DDR level switches.
# Log: C:\elish\elish-post.log.  Takes effect after the next reboot.
$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent $PSScriptRoot
$x = Join-Path $repo 'Platform\Extensions\elish-extra'
New-Item -ItemType Directory -Force 'C:\elish' | Out-Null
Start-Transcript -Path 'C:\elish\elish-post.log' -Append -Force | Out-Null
Write-Host "=== elish-post $(Get-Date -Format s) ===" -ForegroundColor Cyan

# 1. elishclk
$sys = Join-Path $x 'elishclk.sys'
if (Test-Path $sys) {
    Copy-Item $sys "$env:SystemRoot\System32\drivers\elishclk.sys" -Force
    $svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishclk'
    if (!(Test-Path "$svc\Parameters")) {
        New-Item -Path "$svc\Parameters" -Force -ErrorAction Stop | Out-Null
    }
    New-ItemProperty -Path $svc -Name Type -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path $svc -Name Start -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path $svc -Name ErrorControl -Value 0 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path $svc -Name ImagePath -Value '\SystemRoot\System32\drivers\elishclk.sys' -PropertyType ExpandString -Force | Out-Null
    New-ItemProperty -Path $svc -Name DisplayName -Value 'elish clocks / DDR vote' -PropertyType String -Force | Out-Null
    New-ItemProperty -Path "$svc\Parameters" -Name DdrVote -Value 2 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path "$svc\Parameters" -Name ClkCpu -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path "$svc\Parameters" -Name CpuPrimeMhz -Value 3187 -PropertyType DWord -Force | Out-Null
    Write-Host '[OK] elishclk: DdrVote 2 (max), ClkCpu 1, prime 3187 MHz' -ForegroundColor Green
} else { Write-Warning "elishclk.sys missing in $x" }

# 2. GPU display
function Get-ElishUmdAllow([string]$Existing) {
    # Keep local additions, including the optional -x64 switch. The UMD compares
    # each token literally and reads at most 255 ANSI bytes including the NUL.
    $names = @('dwm.exe','dxgiadaptercache.exe','SystemSettings.exe','Taskmgr.exe')
    foreach ($entry in ($Existing -split ';')) {
        $name = $entry.Trim()
        if ($name -and $name -notin $names) { $names += $name }
    }
    $value = $names -join ';'
    if ([Text.Encoding]::UTF8.GetByteCount($value) -gt 254) { throw 'UmdAllow too long for elishumd' }
    return $value
}

function Enable-ElishDisplay($rgpu) {
    $ErrorActionPreference = 'Stop'
    $key = "$rgpu\Parameters"
    if (!(Test-Path $key)) { New-Item -Path $key | Out-Null }
    $allow = Get-ElishUmdAllow (Get-ItemProperty $key).UmdAllow
    New-ItemProperty -Path $key -Name UmdAllow -Value $allow -PropertyType String -Force | Out-Null
    if ((Get-ItemProperty $key -Name UmdAllow).UmdAllow -cne $allow) { throw 'UmdAllow readback failed' }
    New-ItemProperty -Path $key -Name RefreshHz -Value 120 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path $key -Name DisplayEnable -Value 1 -PropertyType DWord -Force | Out-Null
    Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Services\BasicDisplay' -Name Start -Value 4
}

$rgpu = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishrgpu'
$img = (Get-ItemProperty $rgpu -Name ImagePath -ErrorAction SilentlyContinue).ImagePath
$devices = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue)
$pep = @($devices | Where-Object { $_.InstanceId -like 'ACPI\QCOM2519\*' -and $_.Service -eq 'qcpep_8480' -and $_.Status -eq 'OK' -and $_.ConfigManagerErrorCode -eq 0 })
$gpu = @($devices | Where-Object { $_.HardwareID -contains 'ROOT\ELISHGPU' -and $_.Service -eq 'elishrgpu' -and $_.Status -eq 'OK' -and $_.ConfigManagerErrorCode -eq 0 })
$missing = @('C:\Windows\System32\elishumd.dll','C:\Windows\System32\elishumd_arm64.dll','C:\elish\vk\vulkan_freedreno.dll','C:\elish\vk\libz-1.dll','C:\elish\vk\elish_icd.json' | Where-Object { !(Test-Path -LiteralPath $_ -PathType Leaf) })
if ($img -and $pep.Count -eq 1 -and $gpu.Count -eq 1 -and !$missing.Count) {
    try { Enable-ElishDisplay $rgpu } catch { Stop-Transcript | Out-Null; throw }
    Write-Host "[OK] GPU display on: DisplayEnable 1, 120 Hz, BasicDisplay off ($img)" -ForegroundColor Green
} else {
    Write-Warning "Display settings unchanged. PEP=$($pep.Count) GPU=$($gpu.Count) missing=$missing"
}

# 3. helpers
foreach ($d in 'rot', 'ddr') {
    $src = Join-Path $x $d
    $dst = if ($d -eq 'ddr') { 'C:\elish\d3' } else { 'C:\elish\rot' }
    if (Test-Path $src) { New-Item -ItemType Directory -Force $dst | Out-Null; Copy-Item "$src\*" $dst -Force; Write-Host "[OK] $dst" -ForegroundColor Green }
}
Write-Host '=== elish-post done (reboot to apply) ===' -ForegroundColor Cyan
Stop-Transcript | Out-Null
