# requires: ontap-rest
# requires: secure-string
# A-13. Runs on Mgmt01. Lists the open files on both servers while hold-open.ps1 runs on a client.
$ErrorActionPreference = 'Continue'
'=== ONTAP open files'
(Ontap GET "/api/protocols/cifs/session/files?svm.name=$($Cfg.SvmName)&fields=*").records |
    ForEach-Object { "{0} path={1} type={2} open_mode={3} continuously_available={4} range_locks={5}" -f $_.connection.client_ip, $_.path, $_.type, $_.open_mode, $_.continuously_available, $_.range_locks_count }
'=== FSx for Windows open files'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
Invoke-Command -ComputerName $Cfg.WinPs -ConfigurationName FSxRemoteAdmin -Credential $cred -ScriptBlock { Get-FSxSmbOpenFile } |
    ForEach-Object { "{0} path={1} user={2} locks={3} permissions={4}" -f $_.ClientComputerName, $_.Path, $_.ClientUserName, $_.Locks, $_.Permissions }
