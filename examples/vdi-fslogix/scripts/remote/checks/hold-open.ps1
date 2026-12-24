# Helper for A-6 and A-13. Runs on a client. Starts a detached process that keeps one file open on each
# namespace folder (win-home, ontap-home) for HOLD_SECONDS (default 180), so the server-side session and
# open-file lists can be read from Mgmt01 meanwhile. Prints the process ID.
$sec = 180
$root = "\\$($Cfg.Domain)\dfs"
$cmd = @"
`$a = [IO.File]::Open('$root\win-home\hold-$env:COMPUTERNAME.txt', 'OpenOrCreate', 'ReadWrite', 'Read')
`$b = [IO.File]::Open('$root\ontap-home\hold-$env:COMPUTERNAME.txt', 'OpenOrCreate', 'ReadWrite', 'Read')
Start-Sleep -Seconds $sec
`$a.Close(); `$b.Close()
"@
$job = Join-Path $env:ProgramData "$($Cfg.Prefix)-hold.ps1"; Set-Content -Path $job -Value $cmd -Encoding UTF8
$p = Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $job -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 5
"holding files for $sec s, pid=$($p.Id) alive=$(-not $p.HasExited)"
