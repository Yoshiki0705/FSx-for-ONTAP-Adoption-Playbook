# runs-on: Load02
# B series. Turns load02 into the RDP "user PC": signs val-u010 in at the console automatically, so tasks
# that start mstsc run on a desktop (mstsc started in session 0 by a non-interactive task never connected).
# val-u010 is not subscribed to RDS SAL and must never sign in to a session host: License Manager
# subscribes (and bills) any user who signs in to a host that uses its license server.
# The password is written to the Winlogon registry values in clear text; this is acceptable on this
# disposable test client only. $Arg['Disable'] = 1 removes the automatic sign-in.
$ErrorActionPreference = 'Stop'
$k = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
if ($Arg['Disable']) { Set-ItemProperty $k AutoAdminLogon '0'; Remove-ItemProperty $k DefaultPassword -ErrorAction SilentlyContinue; 'automatic sign-in disabled'; return }
$test = (Get-SECSecretValue -SecretId $Cfg.SecretTestUsers -Region $Cfg.Region).SecretString | ConvertFrom-Json
Set-ItemProperty $k AutoAdminLogon '1'
Set-ItemProperty $k DefaultUserName 'val-u010'
Set-ItemProperty $k DefaultDomainName $Cfg.NetBios
Set-ItemProperty $k DefaultPassword $test.password
$cur = (Get-CimInstance Win32_ComputerSystem).UserName
if ($cur -ne "$($Cfg.NetBios)\val-u010") { 'automatic sign-in set for val-u010; rebooting in 15 s'; shutdown.exe /r /t 15 /c 'B-series driver sign-in' | Out-Null }
else { 'val-u010 is signed in at the console' }
