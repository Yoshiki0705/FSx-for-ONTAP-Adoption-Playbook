# F-6. Runs on a client (Load01). While one DFS namespace server is stopped, records what a client sees
# through the domain namespace \\<domain>\dfs, every 2 seconds, in a SYSTEM scheduled task:
#   cached  create/read/delete a file through \\<domain>\dfs\ontap-home and \win-home with the referral
#           cache kept, as an already-working client would
#   fresh   the same after "dfsutil cache referral flush" every 5th cycle, as a client asking the namespace
#           servers again would
# and which namespace server answered the root referral (dfsutil cache referral). Runs as the computer
# account, like A-1/A-2. Log: C:\ProgramData\<prefix>-dfsprobe\probe.log
#   SCRIPT_ARGS="Seconds=900"   start      SCRIPT_ARGS="Stop=1"   stop      SCRIPT_ARGS="Read=1"   print
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:ProgramData "$($Cfg.Prefix)-dfsprobe"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
$log = Join-Path $dir 'probe.log'; $task = "$($Cfg.Prefix)-dfsprobe"
if ($Arg['Read']) { if (Test-Path $log) { Get-Content $log } else { 'no record yet' }; return }
if ($Arg['Stop']) { Stop-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue; Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue; 'stopped'; return }
if (-not (Get-WindowsFeature RSAT-DFS-Mgmt-Con).Installed) { Install-WindowsFeature RSAT-DFS-Mgmt-Con | Out-Null }
$sec = if ($Arg['Seconds']) { [int]$Arg['Seconds'] } else { 900 }
Remove-Item $log -ErrorAction SilentlyContinue
$job = Join-Path $dir 'probe.ps1'
@"
`$root = '\\$($Cfg.Domain)\dfs'; `$end = (Get-Date).AddSeconds($sec); `$i = 0
function W(`$m) { Add-Content -Path '$log' -Value ('{0:o} {1}' -f (Get-Date).ToUniversalTime(), `$m) }
while ((Get-Date) -lt `$end) {
    `$i++; `$mode = 'cached'
    if (`$i % 5 -eq 0) { dfsutil cache referral flush | Out-Null; `$mode = 'fresh' }
    foreach (`$n in 'ontap-home', 'win-home') {
        `$f = "`$root\`$n\f6-`$env:COMPUTERNAME-`$i.txt"; `$sw = [Diagnostics.Stopwatch]::StartNew()
        try { Set-Content -Path `$f -Value x -ErrorAction Stop; `$null = Get-Content `$f -ErrorAction Stop; Remove-Item `$f -ErrorAction Stop; W ("`$mode `$n ok {0} ms" -f `$sw.ElapsedMilliseconds) }
        catch { W ("`$mode `$n ERROR {0} ms {1}" -f `$sw.ElapsedMilliseconds, (`$_.Exception.Message -replace '\r?\n', ' ')) }
    }
    if (`$i % 5 -eq 0) { W ('root referral: ' + ((dfsutil cache referral | Select-String -Pattern 'ACTIVE' | Select-Object -First 2 | ForEach-Object { `$_.Line.Trim() }) -join ' | ')) }
    Start-Sleep -Seconds 2
}
W 'end'
"@ | Set-Content -Path $job -Encoding UTF8
Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
$act = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$job`""
Register-ScheduledTask -TaskName $task -Action $act -User SYSTEM -RunLevel Highest | Out-Null
Start-ScheduledTask -TaskName $task
"started DFS probe for $sec s (log $log)"
