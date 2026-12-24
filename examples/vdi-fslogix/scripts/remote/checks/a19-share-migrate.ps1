# requires: ontap-rest
# requires: secure-string
# A-8 / A-19. Runs on Mgmt01. Share names, share ACLs and share properties are not part of a file copy
# (DataSync, robocopy), so this script moves them as a separate step and shows the mapping:
#   1. creates an FSx for Windows share a19src whose properties and ACL all differ from the defaults
#   2. reads it back (Get-FSxSmbShare, Get-FSxSmbShareAccess)
#   3. creates a19dst on the SVM with the mapped properties and ACL (ONTAP REST), and prints both sides
# Mapping used (FSx for Windows -> ONTAP REST):
#   FolderEnumerationMode AccessBased(0) -> access_based_enumeration
#   ContinuouslyAvailable               -> continuously_available
#   EncryptData                         -> encryption
#   CachingMode 0-3                     -> offline_files (none, manual, documents, programs)
#   Access Full / Change / Read         -> full_control / change / read
#   Access Deny (any right)             -> no_access
#   ConcurrentUserLimit (users)         -> max_connections_per_share (connections; not the same unit)
# Idempotent: both shares are removed and recreated.
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$nb = $Cfg.NetBios
$cred = New-Object System.Management.Automation.PSCredential("$nb\Admin", (ConvertTo-SecureValue $admin.password))
$remote = @{ ComputerName = $Cfg.WinPs; ConfigurationName = 'FSxRemoteAdmin'; Credential = $cred }

# --- 1. source share on FSx for Windows
New-PSDrive -Name W -PSProvider FileSystem -Root "\\$($Cfg.WinDns)\D$" -Credential $cred | Out-Null
New-Item -ItemType Directory -Force -Path 'W:\share\a19src' | Out-Null
Remove-PSDrive W
$exists = Invoke-Command @remote -ScriptBlock { Get-FSxSmbShare } | Where-Object Name -eq 'a19src'
if ($exists) { Invoke-Command @remote -ScriptBlock { Remove-FSxSmbShare -Name 'a19src' -Force } | Out-Null }
Invoke-Command @remote -ScriptBlock {
    New-FSxSmbShare -Name 'a19src' -Path 'D:\share\a19src' -Description 'a19 source' -ContinuouslyAvailable $true `
        -FolderEnumerationMode AccessBased -EncryptData $true -CachingMode None -ConcurrentUserLimit 50 -Credential $Using:cred
} | Out-Null
$g1 = "$nb\Val-Admins"; $g2 = "$nb\FSLogix-Users"; $u3 = "$nb\val-u003"
Invoke-Command @remote -ScriptBlock { Grant-FSxSmbShareAccess -Name 'a19src' -AccountName $Using:g1 -AccessRight Full -Force } | Out-Null
Invoke-Command @remote -ScriptBlock { Grant-FSxSmbShareAccess -Name 'a19src' -AccountName $Using:g2 -AccessRight Change -Force } | Out-Null
Invoke-Command @remote -ScriptBlock { Block-FSxSmbShareAccess -Name 'a19src' -AccountName $Using:u3 -Force } | Out-Null
Invoke-Command @remote -ScriptBlock { Revoke-FSxSmbShareAccess -Name 'a19src' -AccountName 'Everyone' -Force } | Out-Null

# --- 2. read it back
$sh  = Invoke-Command @remote -ScriptBlock { Get-FSxSmbShare -Name 'a19src' }
$acl = Invoke-Command @remote -ScriptBlock { Get-FSxSmbShareAccess -Name 'a19src' }
'=== source (FSx for Windows)'
"a19src ca={0} abe={1} enc={2} caching={3} userlimit={4}" -f $sh.ContinuouslyAvailable, $sh.FolderEnumerationMode, $sh.EncryptData, $sh.CachingMode, $sh.ConcurrentUserLimit
$acl | ForEach-Object { "  acl {0} type={1} right={2}" -f $_.AccountName, $_.AccessControlType, $_.AccessRight }

# --- 3. recreate on the SVM
# CachingMode values per MSFT_SmbShare: 0 None, 1 Manual, 2 Documents, 3 Programs, 4 BranchCache (no
# offline_files equivalent; ONTAP configures BranchCache separately). Values arrive as strings, so keys are strings.
$caching = @{ '0' = 'none'; '1' = 'manual'; '2' = 'documents'; '3' = 'programs'; 'None' = 'none'; 'Manual' = 'manual'; 'Documents' = 'documents'; 'Programs' = 'programs' }
$right = @{ '0' = 'full_control'; '1' = 'change'; '2' = 'read'; 'Full' = 'full_control'; 'Change' = 'change'; 'Read' = 'read' }
net use "\\$($Cfg.SvmSmb)\home1" $admin.password "/user:$nb\Admin" | Out-Null
New-Item -ItemType Directory -Force -Path "\\$($Cfg.SvmSmb)\home1\a19dst" | Out-Null
net use "\\$($Cfg.SvmSmb)\home1" /delete /y | Out-Null
$uuid = SvmUuid
if ((Ontap GET "/api/protocols/cifs/shares?svm.uuid=$uuid&name=a19dst").num_records -gt 0) { Ontap DELETE "/api/protocols/cifs/shares/$uuid/a19dst" | Out-Null }
$acls = @($acl | ForEach-Object {
    $perm = if ("$($_.AccessControlType)" -in '1', 'Deny') { 'no_access' } else { $right["$($_.AccessRight)"] }
    @{ user_or_group = $_.AccountName; type = 'windows'; permission = $perm }
})
$body = @{
    svm = @{ uuid = $uuid }; name = 'a19dst'; path = '/v_home1/a19dst'; comment = 'a19 destination'
    continuously_available = [bool]$sh.ContinuouslyAvailable
    access_based_enumeration = ("$($sh.FolderEnumerationMode)" -in '0', 'AccessBased')
    encryption = [bool]$sh.EncryptData
    offline_files = $(if ($caching.ContainsKey("$($sh.CachingMode)")) { $caching["$($sh.CachingMode)"] } else { throw "CachingMode $($sh.CachingMode) has no offline_files equivalent" })
    acls = $acls
}
# ConcurrentUserLimit counts users; ONTAP max_connections_per_share counts connections. 0 means no limit on Windows.
if ([int]$sh.ConcurrentUserLimit -gt 0) { $body.max_connections_per_share = [int]$sh.ConcurrentUserLimit }
Ontap POST '/api/protocols/cifs/shares' $body | Out-Null
'=== destination (FSx for ONTAP)'
$d = Ontap GET "/api/protocols/cifs/shares/$uuid/a19dst?fields=continuously_available,access_based_enumeration,encryption,offline_files,acls,max_connections_per_share"
"a19dst ca={0} abe={1} enc={2} offline_files={3} max_connections_per_share={4}" -f $d.continuously_available, $d.access_based_enumeration, $d.encryption, $d.offline_files, $d.max_connections_per_share
$d.acls | ForEach-Object { "  acl {0} permission={1}" -f $_.user_or_group, $_.permission }
'Description -> comment; ConcurrentUserLimit (users) -> max_connections_per_share (connections), which is not the same unit'
