# Dot-source to decode offline fixtures without opening the device.
function ConvertFrom-ElishTsens {
    param([byte[]]$Data)
    if ($Data.Length -ne 116 -or [BitConverter]::ToUInt32($Data,0) -ne 1) {
        throw 'Unsupported TSENS frame'
    }
    $enabled = [BitConverter]::ToUInt32($Data,4)
    $ready = [BitConverter]::ToUInt32($Data,8)
    $valid = [BitConverter]::ToUInt32($Data,12)
    $allowed = 0
    if ($ready -band 1) { $allowed += 0xffff }
    if ($ready -band 2) { $allowed += 0x1ff0000 }
    if ($enabled -gt 0x1ffffff -or $ready -gt 3 -or ($valid -band $enabled -band $allowed) -ne $valid) {
        throw 'Invalid TSENS masks'
    }
    $cpu = $null
    $values = [object[]]::new(25)
    for ($i = 0; $i -lt 25; $i++) {
        if (!($valid -band (1 -shl $i))) { continue }
        $m = [BitConverter]::ToInt32($Data,16+4*$i)
        if ($m -lt -204800 -or $m -gt 204700 -or $m % 100) { throw 'Invalid TSENS value' }
        $values[$i] = $m / 1000.0
        if ((0x7f9e -band (1 -shl $i)) -and ($null -eq $cpu -or $values[$i] -gt $cpu)) {
            $cpu = $values[$i]
        }
    }
    [pscustomobject]@{
        EnabledMask = $enabled
        ReadyMask = $ready
        ValidMask = $valid
        CpuMaxC = $cpu
        Gpu0C = $values[15]
        Gpu1C = $values[24]
        DdrC = $values[19]
        ChannelsC = $values
    }
}

function Initialize-ElishTsensReader {
    if (!('Elish.Tsens' -as [type])) {
        Add-Type -ErrorAction Stop -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
namespace Elish {
    public static class Tsens {
        [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
        static extern SafeFileHandle CreateFile(string path, uint access, uint share,
            IntPtr security, uint mode, uint flags, IntPtr template);
        [DllImport("kernel32.dll", SetLastError=true)]
        static extern bool ReadFile(SafeFileHandle file, [Out] byte[] data,
            uint length, out uint read, IntPtr overlapped);
        public static byte[] Read() {
            using (var file = CreateFile(@"\\.\ElishTsensMonitor", 0x80000000, 3,
                                          IntPtr.Zero, 3, 0, IntPtr.Zero)) {
                if (file.IsInvalid) throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
                byte[] data = new byte[116];
                uint read;
                if (!ReadFile(file, data, (uint)data.Length, out read, IntPtr.Zero))
                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
                if (read != data.Length) throw new System.IO.InvalidDataException("Short TSENS read");
                return data;
            }
        }
    }
}
'@
    }
}

function Get-ElishTsens {
    $ErrorActionPreference = 'Stop'
    Initialize-ElishTsensReader
    ConvertFrom-ElishTsens -Data ([Elish.Tsens]::Read())
}
if ($MyInvocation.InvocationName -ne '.') { Get-ElishTsens }
