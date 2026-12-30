# M1 (read only). Runs on Mgmt01 (Windows Server 2025; the client requires signing by default). Connects to the
# requires: secure-string
# IPC$ share of each server named in SCRIPT_ARGS and prints Get-SmbConnection (Dialect, Signed, Encrypted) so that
# the server's default signing and encryption show as the session that was actually negotiated.
#   SCRIPT_ARGS="Servers=host1,host2"   DNS names; the domain Admin account is used.
$ErrorActionPreference = 'Continue'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
foreach ($s in ($Arg['Servers'] -split ',')) {
    "=== $s"
    try {
        New-PSDrive -Name Q -PSProvider FileSystem -Root "\\$s\IPC$" -Credential $cred -ErrorAction Stop | Out-Null
        Get-SmbConnection -ServerName $s.Split('.')[0] -ErrorAction SilentlyContinue | Select-Object ServerName, ShareName, Dialect, Signed, Encrypted | Format-Table -AutoSize | Out-String -Width 200
        Remove-PSDrive Q -ErrorAction SilentlyContinue
    } catch { "connect failed: $($_.Exception.Message)" }
    Get-SmbConnection | Where-Object { $_.ServerName -like "$($s.Split('.')[0])*" } | Select-Object ServerName, ShareName, Dialect, Signed, Encrypted | Format-Table -AutoSize | Out-String -Width 200
}
