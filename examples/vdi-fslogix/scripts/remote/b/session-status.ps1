# B series. Runs on a session host. Prints the RDP sessions (quser), the FSLogix profile state for each
# signed-in user (frx.exe list-redirects is not used; the FSLogix operational event log is read), and the
# last FSLogix events.
$ErrorActionPreference = 'Continue'
'=== sessions'; quser 2>&1
'=== FSLogix events (last 15)'
Get-WinEvent -LogName 'Microsoft-FSLogix-Apps/Operational' -MaxEvents 15 -ErrorAction SilentlyContinue |
    ForEach-Object { '{0:HH:mm:ss} {1} {2}' -f $_.TimeCreated.ToUniversalTime(), $_.Id, ($_.Message -split "`n")[0].Trim() }
'=== FSLogix profile log (last 20 lines)'
$log = Get-ChildItem 'C:\ProgramData\FSLogix\Logs\Profile\*.log' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
if ($log) { Get-Content $log.FullName -Tail 20 }
