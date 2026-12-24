# Z-2. Runs on a client. Creates, reads and deletes one file on the perf share of both services, then
# prints Dialect, Signed and Encrypted of each SMB connection.
$ErrorActionPreference = 'Continue'
foreach ($s in @($Cfg.SvmSmb, $Cfg.WinDns)) {
    $f = "\\$s\perf\z2-$env:COMPUTERNAME.txt"
    try {
        Set-Content -Path $f -Value 'z2 signing check' -ErrorAction Stop
        $r = Get-Content -Path $f -ErrorAction Stop
        Remove-Item -Path $f -ErrorAction Stop
        "$s create/read/delete OK read='$r'"
    } catch { "$s ERROR: $_" }
}
Get-SmbConnection | Select-Object ServerName, ShareName, Dialect, Signed, Encrypted | Format-Table -AutoSize | Out-String -Width 200
