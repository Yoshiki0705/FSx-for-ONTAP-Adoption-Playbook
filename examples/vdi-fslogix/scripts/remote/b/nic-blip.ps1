# B-9. Runs on a session host. Takes the host's network adapter down for $Arg.Seconds (default 30) and
# brings it back, to see how FSLogix and the SMB client ride out a short network loss on CA and non-CA
# shares. SSM Run Command loses the instance during the outage, so the outage runs in a SYSTEM scheduled
# task and this script returns at once. Two safety nets keep the host reachable:
#   - the task enables the adapter in a finally block, and records each step in C:\ProgramData\<prefix>-nic\
#   - a startup task enables every adapter, so an EC2 reboot recovers the host if the outage task dies
#     (a disabled adapter stays disabled across a normal Windows restart)
# Read the record afterwards with: SCRIPT_ARGS="Read=1" scripts/run-on.sh <host> scripts/remote/b/nic-blip.ps1
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:ProgramData "$($Cfg.Prefix)-nic"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
$log = Join-Path $dir 'nic-blip.log'
if ($Arg['Read']) { if (Test-Path $log) { Get-Content $log } else { 'no record yet' }; return }
$sec = if ($Arg['Seconds']) { [int]$Arg['Seconds'] } else { 30 }
$nic = (Get-NetAdapter -Physical | Where-Object Status -eq 'Up' | Select-Object -First 1).Name
if (-not $nic) { throw 'no adapter is up' }

$safety = "$($Cfg.Prefix)-nic-enable-at-startup"
if (-not (Get-ScheduledTask -TaskName $safety -ErrorAction SilentlyContinue)) {
    $a = New-ScheduledTaskAction -Execute powershell.exe -Argument '-NoProfile -Command "Get-NetAdapter | Where-Object Status -eq Disabled | Enable-NetAdapter -Confirm:$false"'
    Register-ScheduledTask -TaskName $safety -Action $a -Trigger (New-ScheduledTaskTrigger -AtStartup) -User SYSTEM -RunLevel Highest | Out-Null
}

$job = Join-Path $dir 'blip.ps1'
@"
function W(`$m) { Add-Content -Path '$log' -Value ('{0:o} {1}' -f (Get-Date).ToUniversalTime(), `$m) }
try {
    W 'disable $nic for $sec s'
    Disable-NetAdapter -Name '$nic' -Confirm:`$false
    W 'disabled'
    Start-Sleep -Seconds $sec
} finally {
    Enable-NetAdapter -Name '$nic' -Confirm:`$false
    W 'enabled'
    for (`$i = 0; `$i -lt 60; `$i++) { if ((Get-NetAdapter -Name '$nic').Status -eq 'Up') { break }; Start-Sleep 1 }
    W ('status ' + (Get-NetAdapter -Name '$nic').Status)
}
"@ | Set-Content -Path $job -Encoding UTF8
$task = "$($Cfg.Prefix)-nic-blip"
Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
$act = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$job`""
# Start 20 s from now so this Run Command reports back before the adapter goes down. A time trigger is
# used instead of a child process, which the SSM agent may end with the command.
$at = (Get-Date).AddSeconds(20)
Register-ScheduledTask -TaskName $task -Action $act -Trigger (New-ScheduledTaskTrigger -Once -At $at) -User SYSTEM -RunLevel Highest | Out-Null
"scheduled: $nic down for $sec s at $($at.ToUniversalTime().ToString('HH:mm:ss')) UTC (record: $log)"
