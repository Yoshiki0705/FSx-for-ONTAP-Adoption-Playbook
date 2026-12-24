# requires: ontap-rest
# requires: secure-string
# A-6. Runs on Mgmt01. Records how clients authenticate to both services:
#   - SPNs registered for the SVM and the FSx for Windows computer objects (setspn -Q)
#   - the session list on both servers (ONTAP: authentication field; FSx for Windows: Get-FSxSmbSession)
# Run a1-a2-dfs-access.ps1 on a client just before this, so the sessions exist.
$ErrorActionPreference = 'Continue'
$svmCn = $Cfg.SvmSmb.Split('.')[0]; $winCn = $Cfg.WinDns.Split('.')[0]
foreach ($spn in "cifs/$($Cfg.SvmSmb)", "HOST/$($Cfg.SvmSmb)", "cifs/$($Cfg.WinDns)", "HOST/$($Cfg.WinDns)") {
    "=== setspn -Q $spn"; setspn -Q $spn 2>&1 | Select-Object -First 4
}
'=== ONTAP sessions'
(Ontap GET "/api/protocols/cifs/sessions?svm.name=$($Cfg.SvmName)&fields=client_ip,user,authentication,protocol,smb_encryption,smb_signing").records |
    ForEach-Object { "{0} user={1} auth={2} proto={3} enc={4} signed={5}" -f $_.client_ip, $_.user, $_.authentication, $_.protocol, $_.smb_encryption, $_.smb_signing }
'=== FSx for Windows sessions'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
Invoke-Command -ComputerName $Cfg.WinPs -ConfigurationName FSxRemoteAdmin -Credential $cred -ScriptBlock { Get-FSxSmbSession } |
    ForEach-Object { "{0} user={1} dialect={2} signed={3} encrypted={4} opens={5}" -f $_.ClientComputerName, $_.ClientUserName, $_.Dialect, $_.Signed, $_.Encrypted, $_.NumOpens }
"svm cn=$svmCn win cn=$winCn"
