# Run from a VS 2022 ARM64 cross tools prompt or supply the MSVC directory.
param(
    [string]$Out = "$PSScriptRoot\out",
    [string]$Kit = '10.0.26100.0',
    [string]$Kits = "$( [Environment]::GetFolderPath('ProgramFilesX86') )\Windows Kits\10",
    [string]$Msvc = $env:VCToolsInstallDir
)
$ErrorActionPreference = 'Stop'
if (!$Msvc) {
    $tools = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC'
    $Msvc = (Get-ChildItem $tools -Directory | Sort-Object Name | Select-Object -Last 1).FullName
}
$bin = "$Msvc\bin\Hostx64\arm64"
$lib = "$Kits\Lib\$Kit\km\arm64"
$inc = "$Kits\Include\$Kit"
$wdf = "$Kits\Lib\wdf\kmdf\arm64\1.15"
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$flags = @('/nologo','/c','/kernel','/W4','/WX','/O2','/GS','/Zp8',
    '/wd4201','/wd4214','/wd4324','/D_ARM64_','/DARM64','/D_WIN64','/D_WIN32_WINNT=0x0A00',
    '/DNTDDI_VERSION=0x0A00000C','/DKMDF_VERSION_MAJOR=1','/DKMDF_VERSION_MINOR=15',
    '/D_USE_DECLSPECS_FOR_SAL=1','/DDRIVER',"/I$inc\km","/I$inc\km\crt","/I$inc\shared",
    "/I$Kits\Include\wdf\kmdf\1.15")
& "$bin\cl.exe" @flags "/Fo$Out\monitor.obj" "$PSScriptRoot\monitor.c"
if ($LASTEXITCODE) { throw 'ARM64 compile failed' }
& "$bin\link.exe" /nologo /DRIVER /SUBSYSTEM:NATIVE,10.00 /ENTRY:FxDriverEntry /MACHINE:ARM64 /NODEFAULTLIB /INCREMENTAL:NO /RELEASE /OPT:REF /OPT:ICF "/LIBPATH:$lib" "/LIBPATH:$wdf" "/OUT:$Out\elishtmon.sys" "$Out\monitor.obj" BufferOverflowFastFailK.lib ntoskrnl.lib hal.lib WdfLdr.lib WdfDriverEntry.lib wdmsec.lib libcntpr.lib
if ($LASTEXITCODE) { throw 'ARM64 link failed' }
Copy-Item "$PSScriptRoot\elishtmon.inf" $Out -Force
& "$Kits\Tools\$Kit\x64\InfVerif.exe" /w "$Out\elishtmon.inf"
if ($LASTEXITCODE) { throw 'InfVerif failed' }
Get-FileHash "$Out\elishtmon.sys"
