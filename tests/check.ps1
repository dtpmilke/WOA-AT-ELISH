# Offline only. Extract function definitions, never run the flash or post-install scripts.
$ErrorActionPreference = 'Stop'
foreach ($script in 'flash.ps1','elish-post.ps1') {
    $file = Join-Path $PSScriptRoot "../flashpack-26300/$script"
    $errors = $null
    $ast = [Management.Automation.Language.Parser]::ParseInput([IO.File]::ReadAllText($file),[ref]$null,[ref]$errors)
    if ($errors) { throw ($errors | Out-String) }
    foreach ($fn in $ast.FindAll({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst]},$false)) {
        if ($fn.Name -in 'Get-ElishUmdAllow','Enable-ElishDisplay','Get-ElishTouchFiles','Assert-ElishLetter') {
            . ([scriptblock]::Create($fn.Extent.Text))
        }
    }
}
function Assert-Result($ok, $name) { if (!$ok) { throw $name } }
function Assert-Rejected([scriptblock]$test) {
    try { & $test } catch { return }
    throw "Missing rejection: $test"
}
$default = 'dwm.exe;dxgiadaptercache.exe;SystemSettings.exe;Taskmgr.exe'
Assert-Result ((Get-ElishUmdAllow '') -ceq $default) 'default list'
Assert-Result ((Get-ElishUmdAllow 'DWM.EXE;custom.exe;-x64;custom.exe') -ceq "$default;custom.exe;-x64") 'merge'
Assert-Rejected { Get-ElishUmdAllow ('a' * 255) }
function Get-Partition($DriveLetter) { $script:actual }
$actual = [pscustomobject]@{DiskNumber=7;PartitionNumber=36;Guid='win';IsBoot=$false;IsSystem=$false}
Assert-ElishLetter W $actual
Assert-Rejected { Assert-ElishLetter W ([pscustomobject]@{DiskNumber=7;PartitionNumber=35;Guid='esp'}) }
$actual.IsBoot=$true
Assert-Rejected { Assert-ElishLetter W $actual }
function Test-Path($LiteralPath,$PathType) { $LiteralPath -ne $script:missing }
function Get-Item($LiteralPath) { @{Length=1} }
$files=Get-ElishTouchFiles 'mock'
Assert-Result ($files.Count -eq 5) 'touch files'
foreach ($missing in $files) { Assert-Rejected { Get-ElishTouchFiles 'mock' } }
$missing=$null
function New-Item { throw 'Existing key recreated' }
function Get-ItemProperty($Path,$Name) { if($Name -and $script:bad){return @{}}; $script:values }
function New-ItemProperty($Path,$Name,$Value,$PropertyType,[switch]$Force) { $script:values[$Name]=$Value }
function Set-ItemProperty($Path,$Name,$Value) { $script:basic=$Value }
$values=@{Other=123; UmdAllow='custom.exe'}
$basic=1
$bad=$true
Assert-Rejected { Enable-ElishDisplay 'mock' }
Assert-Result ($basic -eq 1 -and !$values.DisplayEnable) 'premature display switch'
$bad=$false
Enable-ElishDisplay 'mock'
Enable-ElishDisplay 'mock'
Assert-Result ($values.UmdAllow -ceq "$default;custom.exe" -and $values.Other -eq 123 -and $basic -eq 4 -and $values.RefreshHz -eq 120 -and $values.DisplayEnable -eq 1) 'repeat'
'PASS: installer and display mocks'
