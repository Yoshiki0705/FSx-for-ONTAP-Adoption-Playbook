# A-1 / A-2. Runs on a client (Rdsh01). Opens the namespace folders win-home (FSx for Windows) and
# ontap-home (FSx for ONTAP), creates, reads and deletes a file through the namespace path, and records
# which server the SMB connection actually went to and the client's DFS referral cache.
# Runs as SYSTEM, so the client authenticates as its computer account; user-level checks are in A-6.
# Installs the DFS management tools (dfsutil) on the client if they are missing.
$ErrorActionPreference = 'Continue'
if (-not (Get-WindowsFeature RSAT-DFS-Mgmt-Con).Installed) { Install-WindowsFeature RSAT-DFS-Mgmt-Con | Out-Null; 'installed: RSAT-DFS-Mgmt-Con' }
$root = "\\$($Cfg.Domain)\dfs"
dfsutil cache referral flush | Out-Null
foreach ($n in 'win-home', 'ontap-home') {
    $p = "$root\$n"
    $f = "$p\a-$env:COMPUTERNAME-$([guid]::NewGuid().ToString('N').Substring(0,6)).txt"
    $sw = [Diagnostics.Stopwatch]::StartNew()
    try {
        Set-Content -Path $f -Value "dfs check $n" -ErrorAction Stop
        $r = Get-Content -Path $f -ErrorAction Stop
        Remove-Item -Path $f -ErrorAction Stop
        "{0}: create/read/delete OK in {1} ms read='{2}'" -f $p, $sw.ElapsedMilliseconds, $r
    } catch { "{0}: ERROR {1}" -f $p, $_ }
}
'=== SMB connections (actual servers behind the namespace)'
Get-SmbConnection | Select-Object ServerName, ShareName, Dialect, Signed, Encrypted | Format-Table -AutoSize | Out-String -Width 200
'=== dfsutil cache referral'
dfsutil cache referral | Out-String -Width 200
