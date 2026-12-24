# E-2. Runs on the receiver (Load02). Opens TCP 5000-5010 (data ports and the sender/receiver sync port) in Windows Firewall for this test, starts a
# detached NTttcp receiver for $Arg.Seconds (default 40) and prints its IP; e2-ntttcp-sender.ps1 on
# Load01 connects to it. Both sides use -ns (no sync): with the default sync the sender waited forever. The firewall rule is removed by the sender script's second run (Cleanup=1).
$ErrorActionPreference = 'Stop'
$sec = if ($Arg.Seconds) { [int]$Arg.Seconds } else { 40 }
$ip = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -like '10.*' } | Select-Object -First 1).IPAddress
Get-Process ntttcp -ErrorAction SilentlyContinue | Stop-Process -Force
if ($Arg.Cleanup) { Remove-NetFirewallRule -DisplayName 'e2-ntttcp' -ErrorAction SilentlyContinue; 'firewall rule removed'; return }
if (-not (Get-NetFirewallRule -DisplayName 'e2-ntttcp' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName 'e2-ntttcp' -Direction Inbound -Protocol TCP -LocalPort 5000-5010 -Action Allow | Out-Null
}
$out = 'C:\Tools\ntttcp\receiver.xml'
Start-Process -FilePath 'C:\Tools\ntttcp\ntttcp.exe' -ArgumentList '-r', '-m', "8,*,$ip", '-t', "$sec", '-ns', '-xml', $out -WindowStyle Hidden
Start-Sleep -Seconds 3
"receiver started ip=$ip seconds=$sec"
