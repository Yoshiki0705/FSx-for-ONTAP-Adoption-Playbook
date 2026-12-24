# A-3 / A-10 / A-11 / A-12 / A-14. Runs on the client that ran a3-client-start.ps1 (Rdsh02). Prints the
# heartbeat log, then counts on each file system directly (not through DFS) which heartbeat files
# landed there, their first and last timestamps, and where the open-handle file grew.
$ErrorActionPreference = 'Continue'
$log = Join-Path $env:ProgramData "$($Cfg.Prefix)-a3\hb.log"
'=== heartbeat log (first 3, every 12th, last 3)'
$lines = Get-Content $log
$lines | Select-Object -First 3
for ($i = 12; $i -lt $lines.Count - 3; $i += 12) { $lines[$i] }
$lines | Select-Object -Last 3
'errors: ' + ($lines | Where-Object { $_ -notmatch 'err=$' }).Count
foreach ($d in @(@{ n = 'windows'; p = "\\$($Cfg.WinDns)\home2" }, @{ n = 'ontap'; p = "\\$($Cfg.SvmSmb)\home2" })) {
    $hb = Get-ChildItem -Path "$($d.p)\hb" -Filter "$env:COMPUTERNAME-*.txt" -ErrorAction SilentlyContinue | Sort-Object Name
    $first = if ($hb) { Get-Content $hb[0].FullName } else { '-' }
    $last  = if ($hb) { Get-Content $hb[-1].FullName } else { '-' }
    $open  = Get-Item "$($d.p)\open-$env:COMPUTERNAME.txt" -ErrorAction SilentlyContinue
    $openLines = if ($open) { (Get-Content $open.FullName).Count } else { 0 }
    "{0}: hb files={1} first={2} ({3}) last={4} ({5}); open-file lines={6}" -f $d.n, $hb.Count,
        ($(if ($hb) { $hb[0].Name } else { '-' })), $first, ($(if ($hb) { $hb[-1].Name } else { '-' })), $last, $openLines
}
'=== referral cache now'
dfsutil cache referral | Select-String -Pattern 'Entry|home2|Expires' | ForEach-Object { $_.Line.Trim() }
