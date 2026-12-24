# Step 40. Runs on Mgmt01 through SSM Run Command (as SYSTEM). Applies the FSLogix recommended NTFS ACLs
# (learn.microsoft.com/fslogix/how-to-configure-storage-permissions) to the FSLogix shares on both file
# systems, with the same entries on both:
#   CREATOR OWNER                                    Modify, subfolders and files only
#   Domain Admins, AWS Delegated FSx Administrators,
#   Admin, SYSTEM                                    Full control
#   FSLogix-Users                                    Modify, this folder only
# Domain Admins is the ONTAP SVM's file system administrators group (03b stack); AWS Delegated FSx
# Administrators is the FSx for Windows one. In production, replace Admin and FSLogix-Users with your own
# administrators group and the group of users who get a profile.
# Prerequisites: step 10 (Admin in AWS Delegated FSx Administrators) and step 35 (share access Full).
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$nb = $Cfg.NetBios
# Drop cached SMB sessions and Kerberos tickets so a group membership added just before is in the token.
net use * /delete /y 2>$null | Out-Null
klist -li 0x3e7 purge | Out-Null
foreach ($srv in @($Cfg.SvmSmb, $Cfg.WinDns)) {
    foreach ($sh in 'profiles', 'profiles_ca', 'odfc') {
        $unc = "\\$srv\$sh"
        # SYSTEM has no rights on the shares, so the share is mapped as the directory Admin.
        net use $unc $admin.password "/user:$nb\Admin" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "net use failed: $unc" }
        "=== $unc before"; icacls $unc
        icacls $unc /grant "${nb}\Admin:(OI)(CI)(F)" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "icacls pre-grant failed: $unc" }
        icacls $unc /inheritance:r | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "icacls inheritance failed: $unc" }
        icacls $unc /grant:r "${nb}\Admin:(OI)(CI)(F)" "${nb}\Domain Admins:(OI)(CI)(F)" "${nb}\AWS Delegated FSx Administrators:(OI)(CI)(F)" 'NT AUTHORITY\SYSTEM:(OI)(CI)(F)' 'CREATOR OWNER:(OI)(CI)(IO)(M)' "${nb}\FSLogix-Users:(M)" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "icacls grant failed: $unc" }
        # Remove the default entries that /inheritance:r left as explicit ACEs.
        foreach ($t in 'Everyone', 'BUILTIN\Users', 'BUILTIN\Administrators', 'NT AUTHORITY\Authenticated Users') {
            icacls $unc /remove:g $t 2>$null | Out-Null
        }
        "=== $unc after"; icacls $unc
        net use $unc /delete /y | Out-Null
    }
}
