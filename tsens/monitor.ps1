# Bounded, interactive diagnostic. Run from an elevated Windows PowerShell.
param([string]$Log, [switch]$TwoPhases, [switch]$SelfTest)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\read.ps1"
if (!('Elish.Metrics' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace Elish {
    public class Metrics {
        [StructLayout(LayoutKind.Sequential)]
        struct Memory {
            public uint size, load;
            public ulong total, available, page, freePage, virt, freeVirt, extended;
        }
        [DllImport("kernel32.dll")]
        static extern bool GlobalMemoryStatusEx(ref Memory m);
        [DllImport("kernel32.dll")]
        static extern bool GetSystemTimes(out long idle, out long kernel, out long user);
        long lastIdle, lastTotal;
        public double Busy() {
            long idle, k, u;
            if (!GetSystemTimes(out idle, out k, out u)) throw new InvalidOperationException("CPU");
            long span = k + u - lastTotal, rest = idle - lastIdle;
            lastIdle = idle;
            lastTotal = k + u;
            return span > 0 ? Math.Round(100.0 * (span - rest) / span, 1) : double.NaN;
        }
        public long Available() {
            Memory m = new Memory();
            m.size = (uint)Marshal.SizeOf(typeof(Memory));
            if (!GlobalMemoryStatusEx(ref m)) throw new InvalidOperationException("RAM");
            return (long)(m.available / 1048576);
        }
    }
}
'@
}
function Get-MonitorPhase([double]$Seconds) {
    if (!$TwoPhases) {return 'LIVE'}
    if ($Seconds -lt 60) {return 'IDLE'}
    return 'RESIZE'
}
function Format-Temperature($Value) {
    if ($null -eq $Value) {return '--'}
    return ([double]$Value).ToString('F1',[cultureinfo]::CurrentCulture) + ' ' + [char]176 + 'C'
}
Initialize-ElishTsensReader
$metrics = [Elish.Metrics]::new()
[void]$metrics.Busy()
if ($SelfTest) {
    Start-Sleep -Milliseconds 200
    $busy = $metrics.Busy()
    if (!($busy -ge 0 -and $busy -le 100) -or $metrics.Available() -le 0) {throw 'System metrics'}
    if ((Format-Temperature $null) -ne '--' -or (Format-Temperature 0) -eq '--') {throw 'Missing sensor'}
    if ($TwoPhases -and ((Get-MonitorPhase 59.99) -ne 'IDLE' -or (Get-MonitorPhase 60) -ne 'RESIZE')) {throw 'Phase'}
    'Monitor metrics and formatting PASS'
    return
}
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$form = [Windows.Forms.Form]::new()
$form.Text = 'elish   /   TSENS'
$form.AutoScaleMode = 'Dpi'
$form.ClientSize = [Drawing.Size]::new(342,294)
$form.FormBorderStyle = 'FixedSingle'
$form.MaximizeBox = $false
$form.StartPosition = 'Manual'
$form.Location = [Drawing.Point]::new(16,16)
$form.TopMost = $true
$form.BackColor = [Drawing.ColorTranslator]::FromHtml('#101B29')
function New-MetricLabel($Text,$X,$Y,$W,$Size,$Color) {
    $label = [Windows.Forms.Label]::new()
    $label.Location = [Drawing.Point]::new($X,$Y)
    $label.Size = [Drawing.Size]::new($W,34)
    $label.Font = [Drawing.Font]::new('Segoe UI',$Size)
    $label.Text = $Text
    $label.ForeColor = [Drawing.ColorTranslator]::FromHtml($Color)
    $form.Controls.Add($label)
    return $label
}
$heading = New-MetricLabel 'TSENS' 18 12 310 12 '#58E4CB'
$names = 'CPU max','GPU 0','GPU 1','DDR','CPU busy','RAM available'
$values = for($i=0;$i -lt $names.Count;$i++) {
    $y = 51 + 39*$i
    [void](New-MetricLabel $names[$i] 18 $y 156 13 '#B1C7DB')
    New-MetricLabel '--' 181 ($y-3) 155 16 '#F7FAFF'
}
$timer = [Windows.Forms.Timer]::new()
$timer.Interval = 100
$state = @{next=1.0; count=0; error=$null}
$watch = [Diagnostics.Stopwatch]::new()
$writer = $null
if ($Log) {
    $writer = [IO.StreamWriter]::new([IO.File]::Open($Log,'CreateNew','Write','Read'))
    $writer.AutoFlush = $true
}
$timer.Add_Tick({
    try {
        $t = $watch.Elapsed.TotalSeconds
        if ($t -ge 120) {$form.Close(); return}
        if ($t -lt $state.next -or $state.count -ge 60) {return}
        if ($t -gt $state.next+3 -or (Get-Process LogonUI -ErrorAction SilentlyContinue)) {throw 'Locked or late'}
        $state.next = [math]::Max($state.next + 2.0, $t + 1.95)
        $s = Get-ElishTsens
        $state.count++
        $phase = Get-MonitorPhase $t
        $cpu = $metrics.Busy()
        $ram = $metrics.Available()
        $heading.Text = '{0}    /    {1:000} s    /    {2} of 25' -f $phase,[int]$t,@($s.ChannelsC | Where-Object {$null -ne $_}).Count
        $heading.ForeColor = if ($phase -eq 'RESIZE') {[Drawing.Color]::Gold} else {[Drawing.Color]::Turquoise}
        $temps = $s.CpuMaxC,$s.Gpu0C,$s.Gpu1C,$s.DdrC
        for ($i=0;$i -lt 4;$i++) {$values[$i].Text = Format-Temperature $temps[$i]}
        $values[4].Text = '{0:F1} %' -f $cpu
        $values[5].Text = "$ram MiB"
        if ($writer) {
            $row = [ordered]@{sec=[math]::Round($t,3); phase=$phase; mask=$s.ValidMask
                cpu=$s.CpuMaxC; gpu0=$s.Gpu0C; gpu1=$s.Gpu1C; ddr=$s.DdrC; busy=$cpu; free=$ram}
            $writer.WriteLine(($row | ConvertTo-Json -Compress))
        }
        if ($s.ValidMask -eq 0) {throw 'No valid channels'}
    } catch {
        $state.error = $_.Exception.Message
        $form.Close()
    }
})
$form.Add_Shown({[void]$metrics.Busy(); $watch.Start(); $timer.Start()})
try {[void]$form.ShowDialog()} finally {
    $timer.Stop()
    $timer.Dispose()
    $form.Dispose()
    if ($writer) {$writer.Dispose()}
}
if ($state.error) {throw $state.error}
