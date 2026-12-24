# runs-on: Rdsh01 Rdsh02
# Step 70. Makes rdsh01/rdsh02 Remote Desktop Session Hosts licensed by the AWS-managed RD Licensing server
# that License Manager provisions for the "Win Remote Desktop Services SAL" subscription
# (see docs/rds-sal-setup.md). Run it twice: the first run installs the RD Session Host role and
# reboots in 30 s; the second run sets the policy and prints the result.
#   - "Use the specified Remote Desktop license servers" = $Cfg.RdsLicenseServer
#   - "Set the Remote Desktop licensing mode" = Per User (4); RDS SALs support Per User only
# Both are the local-policy registry values under HKLM\SOFTWARE\Policies\Microsoft\Windows NT\Terminal
# Services; with a domain, a GPO with the same two settings does the same for many hosts.
$ErrorActionPreference = 'Stop'
if (-not $Cfg.RdsLicenseServer) { throw 'No RD Licensing server endpoint yet: configure it in License Manager first' }
$f = Get-WindowsFeature RDS-RD-Server
if (-not $f.Installed) {
    Install-WindowsFeature RDS-RD-Server -IncludeManagementTools | Out-Null
    "installed RDS-RD-Server on $env:COMPUTERNAME; rebooting in 30 s, run this step again afterwards"
    shutdown.exe /r /t 30 /c "RD Session Host role installed" | Out-Null
    return
}
$k = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows NT\Terminal Services'
if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }  # -Force on an existing key would drop its values and subkeys
Set-ItemProperty -Path $k -Name LicenseServers -Value $Cfg.RdsLicenseServer -Type String
Set-ItemProperty -Path $k -Name LicensingMode -Value 4 -Type DWord
gpupdate /target:computer /force | Out-Null
$ts = Get-CimInstance -Namespace root\cimv2\TerminalServices -ClassName Win32_TerminalServiceSetting
"{0}: RDS-RD-Server installed, LicensingType={1} (4 = Per User), license server={2}" -f $env:COMPUTERNAME, $ts.LicensingType, ((Get-ItemProperty $k).LicenseServers)
try {
    $ls = Invoke-CimMethod -InputObject $ts -MethodName GetSpecifiedLicenseServerList
    'specified license servers: ' + ($ls.SpecifiedLSList -join ',')
} catch { 'GetSpecifiedLicenseServerList: ' + $_.Exception.Message }
