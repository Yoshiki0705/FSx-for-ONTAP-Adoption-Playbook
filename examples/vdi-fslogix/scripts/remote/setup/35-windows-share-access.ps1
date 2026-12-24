# Step 35. Runs on Mgmt01. Aligns FSx for Windows with ONTAP before any test:
# requires: secure-string
#   - Share-level access: New-FSxSmbShare creates shares with Everyone:Read, which blocks writes and NTFS
#     ACL changes over SMB. ONTAP's new shares and the FSx for Windows default share "share" have
#     Everyone:Full, so the six shares are set to Everyone:Full and the NTFS ACLs (step 40) decide access.
#   - Server-level encryption: EncryptData from config/env (WINDOWS_ENCRYPT_DATA). True is the FSx for
#     Windows default; it is set explicitly so a changed default would show up in the log.
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
$remote = @{ ComputerName = $Cfg.WinPs; ConfigurationName = 'FSxRemoteAdmin'; Credential = $cred }
foreach ($n in 'profiles','profiles_ca','odfc','home1','home2','perf') {
    Invoke-Command @remote -ScriptBlock { Grant-FSxSmbShareAccess -Name $Using:n -AccountName 'Everyone' -AccessRight Full -Force } | Out-Null
    Invoke-Command @remote -ScriptBlock { Get-FSxSmbShareAccess -Name $Using:n } |
        ForEach-Object { "{0} {1} type={2} right={3} (0=Full 1=Change 2=Read)" -f $_.Name, $_.AccountName, $_.AccessControlType, $_.AccessRight }
}
$enc = $Cfg.WindowsEncryptData
Invoke-Command @remote -ScriptBlock { Set-FSxSmbServerConfiguration -EncryptData $Using:enc -Confirm:$false } | Out-Null
Invoke-Command @remote -ScriptBlock { Get-FSxSmbServerConfiguration } |
    ForEach-Object { "EncryptData={0} RejectUnencryptedAccess={1}" -f $_.EncryptData, $_.RejectUnencryptedAccess }
