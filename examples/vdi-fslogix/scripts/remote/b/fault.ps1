# F-7, F-8. Runs on a session host. Injects a temporary fault on this host only, and takes it back by itself:
#   Kind=dc   F-7: Windows Firewall blocks all traffic from this host to one domain controller ($Arg.Ip),
#             so the host has to use the other one. The managed directory's own security group is not
#             touched: changing it would affect every client of the directory, not just this test host.
#   Kind=dns  F-8: points this host's DNS client at an address that answers nothing ($Arg.Ip, default
#             10.50.0.250, unused), then resets it to the DHCP-provided servers.
# SSM Run Command can lose the host while DNS is broken, so the fault runs in a SYSTEM scheduled task
# 20 s from now and is removed in a finally block; a startup task removes it as well, so an EC2 reboot
# recovers the host. Each step is written to C:\ProgramData\<prefix>-fault\fault.log (Read=1 prints it).
#   SCRIPT_ARGS="Kind=dc Ip=10.50.1.130 Seconds=300"
#   SCRIPT_ARGS="Kind=dns Seconds=180"
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:ProgramData "$($Cfg.Prefix)-fault"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
$log = Join-Path $dir 'fault.log'
if ($Arg['Read']) { if (Test-Path $log) { Get-Content $log } else { 'no record yet' }; return }
$kind = $Arg.Kind; $sec = if ($Arg['Seconds']) { [int]$Arg['Seconds'] } else { 180 }
$rule = "$($Cfg.Prefix)-fault-dc"
$nic = (Get-NetAdapter -Physical | Where-Object Status -eq 'Up' | Select-Object -First 1).ifIndex
$undo = "Remove-NetFirewallRule -DisplayName '$rule' -ErrorAction SilentlyContinue; Set-DnsClientServerAddress -InterfaceIndex $nic -ResetServerAddresses; Clear-DnsClientCache"
switch ($kind) {
    'dc'  { if (-not $Arg['Ip']) { throw 'Ip= (the domain controller to block) is required' }
            $do = "New-NetFirewallRule -DisplayName '$rule' -Direction Outbound -RemoteAddress $($Arg.Ip) -Action Block | Out-Null; klist purge -li 0x3e7 | Out-Null" }
    'dns' { $ip = if ($Arg['Ip']) { $Arg.Ip } else { '10.50.0.250' }
            $do = "Set-DnsClientServerAddress -InterfaceIndex $nic -ServerAddresses $ip; Clear-DnsClientCache" }
    default { throw 'Kind=dc|dns' }
}
$safety = "$($Cfg.Prefix)-fault-undo-at-startup"
if (-not (Get-ScheduledTask -TaskName $safety -ErrorAction SilentlyContinue)) {
    $a = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -Command `"$undo`""
    Register-ScheduledTask -TaskName $safety -Action $a -Trigger (New-ScheduledTaskTrigger -AtStartup) -User SYSTEM -RunLevel Highest | Out-Null
}
$job = Join-Path $dir 'fault.ps1'
@"
function W(`$m) { Add-Content -Path '$log' -Value ('{0:o} {1}' -f (Get-Date).ToUniversalTime(), `$m) }
try {
    W 'start $kind for $sec s'
    $do
    W ('applied; dns=' + ((Get-DnsClientServerAddress -InterfaceIndex $nic -AddressFamily IPv4).ServerAddresses -join ','))
    Start-Sleep -Seconds $sec
} finally {
    $undo
    W ('removed; dns=' + ((Get-DnsClientServerAddress -InterfaceIndex $nic -AddressFamily IPv4).ServerAddresses -join ',') + ' rule=' + [bool](Get-NetFirewallRule -DisplayName '$rule' -ErrorAction SilentlyContinue))
}
"@ | Set-Content -Path $job -Encoding UTF8
$task = "$($Cfg.Prefix)-fault"
Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
$act = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$job`""
$at = (Get-Date).AddSeconds(20)
Register-ScheduledTask -TaskName $task -Action $act -Trigger (New-ScheduledTaskTrigger -Once -At $at) -User SYSTEM -RunLevel Highest | Out-Null
"scheduled: $kind for $sec s at $($at.ToUniversalTime().ToString('HH:mm:ss')) UTC (record: $log)"
