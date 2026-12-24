# E-2. Runs on the sender (Load01) right after e2-ntttcp-receiver.ps1 on Load02. $Arg.Ip is the receiver.
# Sends with 8 threads for 30 s and prints throughput and CPU from the NTttcp summary.
$ErrorActionPreference = 'Stop'
Get-Process ntttcp -ErrorAction SilentlyContinue | Stop-Process -Force
$log = 'C:\Tools\ntttcp\sender.txt'
$p = Start-Process -FilePath 'C:\Tools\ntttcp\ntttcp.exe' -ArgumentList '-s', '-m', "8,*,$($Arg.Ip)", '-t', '30', '-ns' -RedirectStandardOutput $log -WindowStyle Hidden -PassThru
if (-not $p.WaitForExit(90000)) { $p.Kill(); 'sender: no result within 90 s (receiver unreachable?)' }
Get-Content $log | Select-Object -Last 16
