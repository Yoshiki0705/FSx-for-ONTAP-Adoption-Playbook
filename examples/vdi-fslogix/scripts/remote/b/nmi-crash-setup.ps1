# F-5. Runs on a session host. Makes Windows stop with a bug check when EC2 sends a diagnostic interrupt
# (aws ec2 send-diagnostic-interrupt), so F-5 can stop the host the way a crash does: no sign-out, no
# FSLogix detach, no SMB close. "aws ec2 stop-instances --force" was tried first and the OS still shut
# down cleanly (System events 1074 and 6006), which is not the case F-5 asks about.
# Sets HKLM\SYSTEM\CurrentControlSet\Control\CrashControl NMICrashDump=1 and AutoReboot=1 (the host
# restarts by itself after the bug check). NMICrashDump takes effect after a restart; this script
# restarts the host in 30 s when it changed the value. $Arg['Remove'] = 1 sets NMICrashDump back to 0.
$ErrorActionPreference = 'Stop'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl'
$want = if ($Arg['Remove']) { 0 } else { 1 }
$now = (Get-ItemProperty $k -Name NMICrashDump -ErrorAction SilentlyContinue).NMICrashDump
Set-ItemProperty $k -Name AutoReboot -Value 1 -Type DWord
if ($now -ne $want) {
    Set-ItemProperty $k -Name NMICrashDump -Value $want -Type DWord
    shutdown.exe /r /t 30 /c "NMICrashDump changed" | Out-Null
    "$env:COMPUTERNAME NMICrashDump $now -> $want; restarting in 30 s"
} else { "$env:COMPUTERNAME NMICrashDump=$want already" }
