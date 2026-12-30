# Q-012 check. Runs on Mgmt01 (Windows Server 2025) as SYSTEM, connecting to an FSx for Windows share as the
# requires: secure-string
# directory Admin. Asks the file server for its shadow copies with FSCTL_SRV_ENUMERATE_SNAPSHOTS (0x00144064)
# in every combination of three conditions, then opens the @GMT path of the token the server returned:
#   access: 0x00100080 (FILE_READ_ATTRIBUTES | SYNCHRONIZE) or 0x00100081 (adds FILE_READ_DATA / FILE_LIST_DIRECTORY)
#   call:   DeviceIoControl (kernel32) or NtFsControlFile (ntdll)
#   size:   a 65,536-byte output buffer alone, or a 16-byte request first and then 65,536 bytes
# Order matters, because a 16-byte request makes a Windows-based server refresh its list ([MS-SMB2] product
# behavior note for section 3.3.5.15.1): after a new shadow copy is created, every "65,536 alone" combination
# runs first, then every "16 then 65,536" combination.
#   SCRIPT_ARGS="Share=home1 Run=1"      creates one new shadow copy (shadow storage is set to the default if absent)
#   SCRIPT_ARGS="Share=home1 Cleanup=1"  removes the shadow storage, its schedule and every shadow copy
# Each line is "<phase> access=<hex> call=<api> size=<bytes> -> <result>", so two runs can be diffed.
$ErrorActionPreference = 'Stop'
$server = $Cfg.WinDns
$share = if ($Arg['Share']) { $Arg['Share'] } else { 'home1' }
$run = if ($Arg['Run']) { $Arg['Run'] } else { '1' }
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
function WinFsx([scriptblock]$sb) { Invoke-Command -ComputerName $Cfg.WinPs -ConfigurationName FSxRemoteAdmin -Credential $cred -ScriptBlock $sb }
$unc = "\\$server\$share"
& net use $unc $admin.password /user:"$($Cfg.NetBios)\Admin" 2>&1 | Out-Null
if ($Arg['Cleanup']) {
    WinFsx { Remove-FsxShadowStorage -Confirm:$false } | Out-String
    & net use $unc /delete /y 2>&1 | Out-Null
    'shadow storage removed'; return
}
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices; using Microsoft.Win32.SafeHandles;
public static class Q012 {
    [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
    static extern SafeFileHandle CreateFile(string n, uint acc, uint share, IntPtr sa, uint disp, uint flags, IntPtr t);
    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool DeviceIoControl(SafeFileHandle h, uint code, IntPtr inb, uint insz, byte[] outb, uint outsz, out uint ret, IntPtr ov);
    [StructLayout(LayoutKind.Sequential)] public struct IOSB { public IntPtr Status; public UIntPtr Info; }
    [DllImport("ntdll.dll")]
    static extern int NtFsControlFile(SafeFileHandle h, IntPtr ev, IntPtr apc, IntPtr ctx, out IOSB io, uint code, IntPtr inb, uint insz, byte[] outb, uint outsz);
    static string Parse(byte[] b) {
        uint n = BitConverter.ToUInt32(b, 0), nr = BitConverter.ToUInt32(b, 4), sz = BitConverter.ToUInt32(b, 8);
        string tok = (nr > 0 && b.Length >= 12 + sz) ? System.Text.Encoding.Unicode.GetString(b, 12, (int)sz).TrimEnd('\0').Replace("\0", ",") : "";
        return "OK NumberOfSnapShots=" + n + " Returned=" + nr + " ArraySize=" + sz + " Tokens=" + tok;
    }
    public static string Run(string path, uint access, string call, uint size) {
        SafeFileHandle h = CreateFile(path, access, 7, IntPtr.Zero, 3, 0x02000000, IntPtr.Zero);
        if (h.IsInvalid) return "CreateFile win32=" + Marshal.GetLastWin32Error();
        try {
            byte[] b = new byte[size];
            if (call == "DeviceIoControl") {
                uint ret;
                if (!DeviceIoControl(h, 0x00144064, IntPtr.Zero, 0, b, size, out ret, IntPtr.Zero)) return "FAIL win32=" + Marshal.GetLastWin32Error();
            } else {
                IOSB io; int st = NtFsControlFile(h, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, out io, 0x00144064, IntPtr.Zero, 0, b, size);
                if (st != 0) return "FAIL ntstatus=0x" + st.ToString("x8");
            }
            return Parse(b);
        } finally { h.Close(); }
    }
}
"@
"=== q012 run=$run share=$share host=$env:COMPUTERNAME os=$((Get-CimInstance Win32_OperatingSystem).Caption) now_utc=$((Get-Date).ToUniversalTime().ToString('o'))"
# A file that exists before the shadow copy, to open through the @GMT path afterwards.
$dir = Join-Path $unc "q012"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
$marker = "marker-run$run.txt"; Set-Content -Path (Join-Path $dir $marker) -Value "q012 run $run $((Get-Date).ToUniversalTime().ToString('o'))"
$st = @(WinFsx { Get-FsxShadowStorage } 2>$null)
if (-not ($st | Where-Object { $_.PSObject.Properties.Name -contains 'MaxSpace' })) { WinFsx { Set-FsxShadowStorage -Default } | Out-Null; 'shadow storage set to the default' }
WinFsx { New-FsxShadowCopy } | Out-Null
# The creation-time property name is read from the object, not assumed (it is not "CreationTime").
$all = @(WinFsx { Get-FsxShadowCopies })
$prop = ($all[0].PSObject.Properties | Where-Object Name -match 'Creat' | Select-Object -First 1).Name
"Get-FsxShadowCopies properties: $(($all[0].PSObject.Properties.Name) -join ', ')"
$sc = $all | Sort-Object { [datetime]$_.$prop } | Select-Object -Last 1
$created = [datetime]$sc.$prop
"newest shadow copy: $prop=$($sc.$prop) (as reported by Get-FsxShadowCopies, $($all.Count) in total)"
$combos = foreach ($a in 0x00100080, 0x00100081) { foreach ($c in 'DeviceIoControl', 'NtFsControlFile') { [pscustomobject]@{ a = [uint32]$a; c = $c } } }
foreach ($x in $combos) { "65536-alone access=0x{0:x8} call={1} size=65536 -> {2}" -f $x.a, $x.c, [Q012]::Run($unc, $x.a, $x.c, 65536) }
$token = $null
foreach ($x in $combos) {
    $r16 = [Q012]::Run($unc, $x.a, $x.c, 16)
    $r64 = [Q012]::Run($unc, $x.a, $x.c, 65536)
    "16-then-65536 access=0x{0:x8} call={1} size=16 -> {2}" -f $x.a, $x.c, $r16
    "16-then-65536 access=0x{0:x8} call={1} size=65536 -> {2}" -f $x.a, $x.c, $r64
    if (-not $token -and $r64 -match 'Tokens=@GMT') { $token = ($r64 -replace '.*Tokens=', '').Split(',') }
}
if ($token) {
    foreach ($tk in $token) { "open by token $tk : $(Test-Path -LiteralPath (Join-Path $unc "$tk\q012\$marker"))" }
} else { 'no token returned by any combination' }
# The path built from the creation time, the way the 2026-12-13 test built it, as a control.
$utc = $created.ToUniversalTime()
$built = '@GMT-' + $utc.ToString('yyyy.MM.dd-HH.mm.ss')
"open by creation time ($built, UTC): $(Test-Path -LiteralPath (Join-Path $unc "$built\q012\$marker"))"
& net use $unc /delete /y 2>&1 | Out-Null
