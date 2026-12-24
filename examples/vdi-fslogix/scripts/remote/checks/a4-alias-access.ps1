# A-4. Runs on a client (Rdsh01) as SYSTEM. Clears DNS and Kerberos caches, opens home1 through each
# alias, and records whether a Kerberos ticket for the alias was obtained (no ticket = NTLM).
$ErrorActionPreference = 'Continue'
ipconfig /flushdns | Out-Null
klist -li 0x3e7 purge | Out-Null
foreach ($a in 'fswin-alias', 'fsontap-alias') {
    $fq = "$a.$($Cfg.Domain)"
    $r = Resolve-DnsName $fq -ErrorAction SilentlyContinue | Where-Object Type -in 'CNAME', 'A' | ForEach-Object { "$($_.Type):$($_.NameHost)$($_.IPAddress)" }
    foreach ($unc in "\\$fq\home1", "\\$a\home1") {
        try { $n = (Get-ChildItem $unc -ErrorAction Stop).Count; "{0}: OK items={1} dns={2}" -f $unc, $n, ($r -join ' ') }
        catch { "{0}: ERROR {1}" -f $unc, $_.Exception.Message }
    }
}
'=== Kerberos tickets for the aliases (absent = NTLM was used)'
klist -li 0x3e7 | Select-String -Pattern 'Server: (cifs|HOST)/.*alias' | ForEach-Object { $_.Line.Trim() }
'=== SMB connections'
Get-SmbConnection | Where-Object ServerName -like '*alias*' | Select-Object ServerName, ShareName, Dialect, Signed, Encrypted | Format-Table -AutoSize | Out-String -Width 200
