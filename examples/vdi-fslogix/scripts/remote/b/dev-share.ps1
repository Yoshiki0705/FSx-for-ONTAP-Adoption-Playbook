# runs-on: Dfsn02
# B-series development target (not FSx): a share on dfsn02's local disk with the FSLogix recommended NTFS
# ACLs, used to build and check the logon automation while the E-4 performance series runs on the file
# systems. $Arg.Remove = 1 removes the share and its folder.
$ErrorActionPreference = 'Stop'
$path = 'C:\fslogix-dev'; $nb = $Cfg.NetBios
if ($Arg['Remove']) { Remove-SmbShare -Name fslogix-dev -Force -ErrorAction SilentlyContinue; Remove-Item -Recurse -Force $path -ErrorAction SilentlyContinue; 'removed'; return }
New-Item -ItemType Directory -Force -Path $path | Out-Null
icacls $path /inheritance:r /grant:r 'BUILTIN\Administrators:(OI)(CI)(F)' 'NT AUTHORITY\SYSTEM:(OI)(CI)(F)' 'CREATOR OWNER:(OI)(CI)(IO)(M)' "${nb}\FSLogix-Users:(M)" | Out-Null
if (-not (Get-SmbShare -Name fslogix-dev -ErrorAction SilentlyContinue)) { New-SmbShare -Name fslogix-dev -Path $path -FullAccess 'Everyone' | Out-Null }
"share \\$env:COMPUTERNAME.$($Cfg.Domain)\fslogix-dev ready"
