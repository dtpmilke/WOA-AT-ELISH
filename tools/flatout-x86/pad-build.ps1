param([Parameter(Mandatory)][string]$Out)
$ErrorActionPreference='Stop'
$pf=[Environment]::GetFolderPath('ProgramFilesX86')
$vs=& "$pf/Microsoft Visual Studio/Installer/vswhere.exe" -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
$vc=Get-ChildItem "$vs/VC/Tools/MSVC" -Directory|Sort-Object Name -Descending|Select-Object -First 1
$kit="$pf/Windows Kits/10"
$sdk=Get-ChildItem "$kit/Include" -Directory|Where-Object {Test-Path "$kit/Lib/$($_.Name)/um/arm64/user32.lib"}|Sort-Object Name -Descending|Select-Object -First 1
$src="$PSScriptRoot/pad.c"
Push-Location $Out
try{
 foreach($arch in 'x64','arm64'){
    [string[]]$opts=if($arch -eq 'x64'){'--target=x86_64-pc-windows-msvc','/DPAD_TEST'}else{'--target=aarch64-pc-windows-msvc'}
    & clang-cl @opts /nologo /c /O2 /GS- /Zl /W3 "/I$vc/include" "/I$sdk/um" "/I$sdk/shared" "/I$sdk/ucrt" "/Fopad-$arch.obj" $src
    if($LASTEXITCODE){throw 'compile'}
    & lld-link /entry:entry /subsystem:windows /nodefaultlib /Brepro "/libpath:$kit/Lib/$($sdk.Name)/um/$arch" user32.lib gdi32.lib kernel32.lib "pad-$arch.obj" "/out:pad-$arch.exe"
    if($LASTEXITCODE){throw 'link'}
    Get-FileHash "pad-$arch.exe"
 }
}finally{Pop-Location}
