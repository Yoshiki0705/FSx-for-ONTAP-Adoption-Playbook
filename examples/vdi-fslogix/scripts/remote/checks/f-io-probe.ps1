# F-1 / F-2 (I/O-level observation). Runs on a load client (Load02). Starts one scheduled task per path,
# running as val-u002 (a member of FSLogix-Users, like a real profile user; the computer account has no
# rights on the profile shares), for $Arg.Seconds (default 5400). The paths are the profiles (no continuous availability) and profiles_ca
# (continuously available) shares of both services. Every second each process
#   - appends 4 KiB to one file it keeps open, and flushes (FileOptions.WriteThrough)
#   - creates, writes and closes a new small file
# and logs the UTC time, the duration of each operation in ms, and any error, to
# C:\ProgramData\<prefix>-probe\<label>.log. A failover shows up as a long duration or as errors.
# $Arg.Stop = 1 stops all probe processes instead.
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:ProgramData "$($Cfg.Prefix)-probe"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
if ($Arg.Stop) {
    Get-ScheduledTask -TaskName "$($Cfg.Prefix)-probe-*" -ErrorAction SilentlyContinue | ForEach-Object {
        Stop-ScheduledTask -TaskName $_.TaskName; Unregister-ScheduledTask -TaskName $_.TaskName -Confirm:$false; "stopped $($_.TaskName)" }
    return
}
$test = (Get-SECSecretValue -SecretId $Cfg.SecretTestUsers -Region $Cfg.Region).SecretString | ConvertFrom-Json
$user = "$($Cfg.NetBios)\val-u002"
# The task runs with RunLevel Highest, which needs the user in the local Administrators group (test client only).
if (-not (Get-LocalGroupMember -Group Administrators | Where-Object Name -eq $user)) { Add-LocalGroupMember -Group Administrators -Member $user }
$sec = if ($Arg.Seconds) { [int]$Arg.Seconds } else { 5400 }
$paths = @(
    @{ label = 'ontap-profiles';     p = "\\$($Cfg.SvmSmb)\profiles\probe" },
    @{ label = 'ontap-profiles_ca';  p = "\\$($Cfg.SvmSmb)\profiles_ca\probe" },
    @{ label = 'windows-profiles';   p = "\\$($Cfg.WinDns)\profiles\probe" },
    @{ label = 'windows-profiles_ca'; p = "\\$($Cfg.WinDns)\profiles_ca\probe" }
)
foreach ($x in $paths) {
    $log = Join-Path $dir "$($x.label).log"
    $job = @"
`$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force -Path '$($x.p)' | Out-Null
`$buf = New-Object byte[] 4096
`$fs = `$null
`$end = (Get-Date).AddSeconds($sec)
while ((Get-Date) -lt `$end) {
    `$t = (Get-Date).ToUniversalTime().ToString('o'); `$e = ''
    `$sw = [Diagnostics.Stopwatch]::StartNew()
    try {
        if (-not `$fs) { `$fs = New-Object IO.FileStream('$($x.p)\open-$env:COMPUTERNAME.dat', [IO.FileMode]::Append, [IO.FileAccess]::Write, [IO.FileShare]::Read, 4096, [IO.FileOptions]::WriteThrough) }
        `$fs.Write(`$buf, 0, `$buf.Length); `$fs.Flush()
    } catch { `$e = 'append: ' + `$_.Exception.Message; try { `$fs.Dispose() } catch {}; `$fs = `$null }
    `$a = `$sw.ElapsedMilliseconds; `$sw.Restart()
    try { [IO.File]::WriteAllBytes(('$($x.p)\n-{0}.dat' -f [guid]::NewGuid().ToString('N').Substring(0,8)), `$buf) } catch { `$e += ' new: ' + `$_.Exception.Message }
    `$n = `$sw.ElapsedMilliseconds
    Add-Content -Path '$log' -Value ('{0},{1},{2},{3}' -f `$t, `$a, `$n, (`$e -replace ',', ';'))
    `$rest = 1000 - `$a - `$n; if (`$rest -gt 0) { Start-Sleep -Milliseconds `$rest }
}
if (`$fs) { `$fs.Dispose() }
"@
    $file = Join-Path $dir "probe-$($x.label).ps1"; Set-Content -Path $file -Value $job -Encoding UTF8
    Set-Content -Path $log -Value 'utc,append_ms,new_file_ms,error'
    $task = "$($Cfg.Prefix)-probe-$($x.label)"
    Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$file`""
    Register-ScheduledTask -TaskName $task -Action $action -User $user -Password $test.password -RunLevel Highest | Out-Null
    Start-ScheduledTask -TaskName $task
    "started $($x.label) as $user for $sec s"
}
