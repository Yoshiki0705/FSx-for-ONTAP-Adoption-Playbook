# C-1, C-2, C-4. Runs on a session host while a test user is signed in over RDP. Starts a simple office-like
# workload inside the user's own session (an Interactive scheduled task for that user, which runs only on
# the desktop the user already has, so no password is stored), so every file operation goes through the
# user's FSLogix profile container on the file server:
#   each cycle: start notepad.exe and wait for its window (app start time), close it; write a 2 MiB file
#   to Documents with write-through (save), read it back (open), delete the oldest when more than 20 exist
# Office is not installed in this validation, so Word is replaced by these file operations; the record says so.
# Per-operation times go to C:\ProgramData\<prefix>-wl\<user>.csv.
#   SCRIPT_ARGS="User=val-u001 Minutes=60 Interval=5"   start
#   SCRIPT_ARGS="User=val-u001 Read=1"                  print the summary (count, mean, p95, max, errors)
$ErrorActionPreference = 'Stop'
$u = $Arg.User; if (-not $u) { throw 'User= is required' }
$dir = Join-Path $env:ProgramData "$($Cfg.Prefix)-wl"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
$csv = Join-Path $dir "$u.csv"
if ($Arg['Read']) {
    if (-not (Test-Path $csv)) { 'no record yet'; return }
    $rows = Import-Csv $csv
    # Records written before the F1 fix used N1, which put a thousands separator into times of 1 s or
    # more ("1,724.1"), so the CSV split them into ms=1 and error=724.1. Join them back.
    foreach ($r in $rows) { if ($r.error -match '^\d{3}\.\d$') { $r.ms = [string]([double]$r.ms * 1000 + [double]$r.error); $r.error = '' } }
    "rows=$($rows.Count) first=$($rows[0].utc) last=$($rows[-1].utc)"
    foreach ($g in $rows | Group-Object op) {
        $ok = $g.Group | Where-Object error -eq ''
        $ms = @($ok | ForEach-Object { [double]$_.ms } | Sort-Object)
        $p95 = if ($ms.Count) { $ms[[math]::Max(0, [math]::Ceiling($ms.Count * 0.95) - 1)] } else { 0 }
        '{0,-8} n={1,5} mean={2,8:N1} ms p95={3,8:N1} ms max={4,8:N1} ms errors={5}' -f $g.Name, $ms.Count, ($ms | Measure-Object -Average).Average, $p95, ($ms | Select-Object -Last 1), ($g.Count - $ok.Count)
    }
    $rows | Where-Object error -ne '' | Select-Object -First 5 | ForEach-Object { 'error: {0} {1} {2}' -f $_.utc, $_.op, $_.error }
    return
}
if ($Arg['Reset']) { Remove-Item -LiteralPath $csv -ErrorAction SilentlyContinue }  # Reset=1 starts a new record
$min = if ($Arg['Minutes']) { [int]$Arg['Minutes'] } else { 60 }
$int = if ($Arg['Interval']) { [int]$Arg['Interval'] } else { 5 }
icacls $dir /grant "$($Cfg.NetBios)\${u}:(OI)(CI)(M)" | Out-Null
$job = Join-Path $dir "wl-$u.ps1"
@"
`$csv = '$csv'
if (-not (Test-Path `$csv)) { 'utc,op,ms,error' | Set-Content `$csv }
`$docs = Join-Path `$env:USERPROFILE 'Documents\wl'; New-Item -ItemType Directory -Force -Path `$docs | Out-Null
`$buf = New-Object byte[] (2MB); (New-Object Random).NextBytes(`$buf)
`$end = (Get-Date).AddMinutes($min)
function Rec(`$op, `$sw, `$err) { Add-Content `$csv ('{0:o},{1},{2:F1},{3}' -f (Get-Date).ToUniversalTime(), `$op, `$sw.Elapsed.TotalMilliseconds, (`$err -replace '[,\r\n]', ' ')) }
while ((Get-Date) -lt `$end) {
    `$sw = [Diagnostics.Stopwatch]::StartNew(); `$e = ''
    try { `$p = Start-Process notepad.exe -PassThru; `$null = `$p.WaitForInputIdle(30000); `$sw.Stop(); Stop-Process -Id `$p.Id -Force } catch { `$e = `$_.Exception.Message }
    Rec 'appstart' `$sw `$e
    `$f = Join-Path `$docs ('doc-{0:yyyyMMddHHmmssfff}.bin' -f (Get-Date))
    `$sw = [Diagnostics.Stopwatch]::StartNew(); `$e = ''
    try { `$fs = [IO.FileStream]::new(`$f, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None, [int]65536, [IO.FileOptions]::WriteThrough); `$fs.Write(`$buf, 0, `$buf.Length); `$fs.Close() } catch { `$e = `$_.Exception.Message }
    `$sw.Stop(); Rec 'save' `$sw `$e
    `$sw = [Diagnostics.Stopwatch]::StartNew(); `$e = ''
    try { `$null = [IO.File]::ReadAllBytes(`$f) } catch { `$e = `$_.Exception.Message }
    `$sw.Stop(); Rec 'open' `$sw `$e
    Get-ChildItem `$docs -Filter 'doc-*.bin' | Sort-Object Name | Select-Object -SkipLast 20 | Remove-Item -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds $int
}
"@ | Set-Content -Path $job -Encoding UTF8
$task = "$($Cfg.Prefix)-wl-$u"
Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
$principal = New-ScheduledTaskPrincipal -UserId "$($Cfg.NetBios)\$u" -LogonType Interactive -RunLevel Limited
$action = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$job`""
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes ($min + 10))
Register-ScheduledTask -TaskName $task -Action $action -Principal $principal -Settings $settings | Out-Null
Start-ScheduledTask -TaskName $task
"started workload for $u for $min min every $int s (task $task, record $csv)"
