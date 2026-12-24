# B series logon driver. Runs on load02 after driver-autologon.ps1 (val-u010 signed in at the console).
# Signs a test user in to a session host over RDP, the way a VDI user would, so FSLogix attaches the
# profile container:   SCRIPT_ARGS="User=val-u003 Host=rdsh01 Seconds=600"
# A one-shot task on val-u010's desktop stores the test user's credential with cmdkey, sets the
# server-certificate check to "connect without warning" for this client (AuthenticationLevelOverride=0),
# starts "mstsc /v:<host>", and closes mstsc after $Arg.Seconds, which disconnects the session (the
# session stays on the host until it is signed out with session-logoff.ps1). The script file holding the
# password deletes itself.
$ErrorActionPreference = 'Stop'
$test = (Get-SECSecretValue -SecretId $Cfg.SecretTestUsers -Region $Cfg.Region).SecretString | ConvertFrom-Json
if ($Arg.User -notin 'val-u001', 'val-u002', 'val-u003', 'val-u004') { throw 'User must be one of the RDS SAL users val-u001..val-u004' }
$console = (Get-CimInstance Win32_ComputerSystem).UserName
if ($console -ne "$($Cfg.NetBios)\val-u010") { throw "val-u010 is not signed in at the console ($console); run driver-autologon.ps1" }
$user = "$($Cfg.NetBios)\$($Arg.User)"; $target = "$($Arg.Host).$($Cfg.Domain)"
$sec = if ($Arg.Seconds) { [int]$Arg.Seconds } else { 600 }
$dir = Join-Path $env:ProgramData "$($Cfg.Prefix)-rdp"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
icacls $dir /inheritance:r /grant:r 'SYSTEM:(OI)(CI)(F)' 'BUILTIN\Administrators:(OI)(CI)(F)' "$($Cfg.NetBios)\val-u010:(OI)(CI)(M)" | Out-Null
$job = Join-Path $dir "run-$($Arg.User)-$($Arg.Host).ps1"
@"
if (-not (Test-Path 'HKCU:\Software\Microsoft\Terminal Server Client')) { New-Item -Path 'HKCU:\Software\Microsoft\Terminal Server Client' -Force | Out-Null }
Set-ItemProperty 'HKCU:\Software\Microsoft\Terminal Server Client' -Name AuthenticationLevelOverride -Value 0 -Type DWord
cmdkey /generic:TERMSRV/$target /user:$user /pass:'$($test.password.Replace("'", "''"))' | Out-Null
Remove-Item -LiteralPath `$PSCommandPath -Force
`$p = Start-Process mstsc.exe -ArgumentList '/v:$target', '/w:1280', '/h:800' -PassThru
Start-Sleep -Seconds $sec
Stop-Process -Id `$p.Id -Force -ErrorAction SilentlyContinue
cmdkey /delete:TERMSRV/$target | Out-Null
"@ | Set-Content -Path $job -Encoding UTF8
$task = "$($Cfg.Prefix)-rdp-$($Arg.User)-$($Arg.Host)"
Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
$principal = New-ScheduledTaskPrincipal -UserId "$($Cfg.NetBios)\val-u010" -LogonType Interactive -RunLevel Limited
$action = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$job`""
Register-ScheduledTask -TaskName $task -Action $action -Principal $principal | Out-Null
Start-ScheduledTask -TaskName $task
"started RDP for $user to $target for $sec s from val-u010's desktop (task $task)"
