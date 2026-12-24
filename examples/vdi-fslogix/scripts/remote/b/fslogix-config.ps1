# runs-on: Rdsh01 Rdsh02
# B series. Sets the FSLogix profile container settings on the session hosts (HKLM\SOFTWARE\FSLogix\Profiles,
# names and defaults per learn.microsoft.com/fslogix/reference-configuration-settings):
#   Enabled=1, VHDLocations=$Arg.Location (UNC), VolumeType=vhdx, SizeInMBs=30000 (the default, set
#   explicitly), DeleteLocalProfileWhenVHDShouldApply=1 (test users only)
# B-12: $Arg['Odfc'] = 1 also enables the ODFC (Office data) container on the same location
#   (HKLM\SOFTWARE\Policies\FSLogix\ODFC: Enabled=1, VHDLocations, VolumeType=vhdx); Odfc=0 disables it.
#   Without Office installed only the container's create/attach/lock/release can be checked.
# $Arg.Location examples: \\<SVM SMB name>\profiles_ca, \\<FSx for Windows DNS name>\profiles_ca.
$ErrorActionPreference = 'Stop'
if (-not $Arg.Location) { throw 'set SCRIPT_ARGS=Location=\\server\share' }
$k = 'HKLM:\SOFTWARE\FSLogix\Profiles'
if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }  # -Force on an existing key would drop its values and subkeys
Set-ItemProperty $k -Name Enabled -Value 1 -Type DWord
Set-ItemProperty $k -Name VHDLocations -Value $Arg.Location -Type String
Set-ItemProperty $k -Name VolumeType -Value 'vhdx' -Type String
Set-ItemProperty $k -Name SizeInMBs -Value 30000 -Type DWord
Set-ItemProperty $k -Name DeleteLocalProfileWhenVHDShouldApply -Value 1 -Type DWord
$p = Get-ItemProperty $k
"{0}: Enabled={1} VHDLocations={2} VolumeType={3} SizeInMBs={4}" -f $env:COMPUTERNAME, $p.Enabled, $p.VHDLocations, $p.VolumeType, $p.SizeInMBs
if ($null -ne $Arg['Odfc']) {
    $o = 'HKLM:\SOFTWARE\Policies\FSLogix\ODFC'
    if (-not (Test-Path $o)) { New-Item -Path $o -Force | Out-Null }  # -Force on an existing key would drop its values and subkeys
    Set-ItemProperty $o -Name Enabled -Value ([int]$Arg['Odfc']) -Type DWord
    Set-ItemProperty $o -Name VHDLocations -Value $Arg.Location -Type String
    Set-ItemProperty $o -Name VolumeType -Value 'vhdx' -Type String
    $q = Get-ItemProperty $o
    "{0}: ODFC Enabled={1} VHDLocations={2}" -f $env:COMPUTERNAME, $q.Enabled, $q.VHDLocations
}
