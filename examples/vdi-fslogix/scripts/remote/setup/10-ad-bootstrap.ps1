# Step 10. Runs on Mgmt01 (domain joined; the RSAT AD tools are installed by the instance UserData).
# requires: secure-string
# Creates the groups and the synthetic test users val-u001..val-u010 in the directory's Users OU, and
# adds the directory Admin to "AWS Delegated FSx Administrators" so it can change NTFS ACLs on
# FSx for Windows (step 40), and DFS-Admins to the DFS delegation group (step 50). Idempotent: existing objects are left as they are.
# Passwords come from Secrets Manager ($Cfg.SecretDirAdmin, $Cfg.SecretTestUsers) and are never printed.
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$test  = (Get-SECSecretValue -SecretId $Cfg.SecretTestUsers -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
$dc    = (Get-ADDomainController -Discover -DomainName $Cfg.Domain).HostName[0]
$ad    = @{ Server = $dc; Credential = $cred }

foreach ($g in 'FSLogix-Users', 'DFS-Admins', 'Val-Admins') {
    if (-not (Get-ADGroup -Filter "Name -eq '$g'" @ad -ErrorAction SilentlyContinue)) {
        New-ADGroup -Name $g -GroupScope Global -Path $Cfg.UsersOu @ad
        "group created: $g"
    }
}
$secure = ConvertTo-SecureValue $test.password
1..10 | ForEach-Object {
    $n = 'val-u{0:d3}' -f $_
    if (-not (Get-ADUser -Filter "SamAccountName -eq '$n'" @ad -ErrorAction SilentlyContinue)) {
        New-ADUser -Name $n -SamAccountName $n -UserPrincipalName ($n + '@' + $Cfg.Domain) -Path $Cfg.UsersOu `
            -AccountPassword $secure -Enabled $true -PasswordNeverExpires $true @ad
        "user created: $n"
    }
    Add-ADGroupMember -Identity 'FSLogix-Users' -Members $n @ad
}
Add-ADGroupMember -Identity 'Val-Admins' -Members 'val-u001' @ad
Add-ADGroupMember -Identity 'DFS-Admins' -Members 'val-u001' @ad
Add-ADGroupMember -Identity 'AWS Delegated FSx Administrators' -Members 'Admin' @ad
# DFS-Admins may create and change domain-based DFS namespaces (step 50).
Add-ADGroupMember -Identity 'AWS Delegated Distributed File System Administrators' -Members 'DFS-Admins' @ad
'users in FSLogix-Users: ' + (Get-ADGroupMember 'FSLogix-Users' @ad).Count
'AWS Delegated FSx Administrators: ' + ((Get-ADGroupMember 'AWS Delegated FSx Administrators' @ad | ForEach-Object SamAccountName) -join ',')
