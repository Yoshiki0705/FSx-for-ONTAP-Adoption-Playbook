# requires: ontap-rest
# requires: secure-string
# requires: run-as-user
# A-4. Runs on Mgmt01. Gives each service a second name, the way a migration keeps an old server name:
#   FSx for Windows: DNS alias fswin-alias.<domain> (associate it first with
#     aws fsx associate-file-system-aliases), plus a CNAME to the file system's DNS name
#   FSx for ONTAP:   NetBIOS alias FSONTAP-ALIAS on the SMB server, plus a CNAME to the SVM's DNS name
# $Arg.Spn = 'add' also registers HOST/<alias> and HOST/<alias>.<domain> on each computer object, which
# Kerberos needs for a name that is not the computer's own (AWS: "Configure SPNs for Kerberos").
# $Arg.Spn = 'remove' removes them. Without $Arg.Spn the SPNs are left as they are. Idempotent.
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
$dc    = (Get-ADDomainController -Discover -DomainName $Cfg.Domain).HostName[0]
$aliases = @(
    @{ short = 'fswin-alias';   target = $Cfg.WinDns; computer = $Cfg.WinDns.Split('.')[0] },
    @{ short = 'fsontap-alias'; target = $Cfg.SvmSmb; computer = $Cfg.SvmSmb.Split('.')[0] }
)
# DNS: the AWS Managed AD domain controllers do not accept WinRM (CIM), so the records are added with
# dnscmd (RPC), run as the directory Admin through a one-shot scheduled task. Admin must be a local
# administrator of this host for that, which SYSTEM grants here.
if (-not (Get-LocalGroupMember -Group Administrators | Where-Object Name -eq "$($Cfg.NetBios)\Admin")) {
    Add-LocalGroupMember -Group Administrators -Member "$($Cfg.NetBios)\Admin"; 'local administrator added: Admin'
}
$dns = ($aliases | ForEach-Object {
    "if (-not (dnscmd '$dc' /enumrecords '$($Cfg.Domain)' '$($_.short)' 2>`$null | Select-String 'CNAME')) { dnscmd '$dc' /recordadd '$($Cfg.Domain)' '$($_.short)' CNAME '$($_.target).' | Select-Object -Last 1 }"
    "dnscmd '$dc' /enumrecords '$($Cfg.Domain)' '$($_.short)' | Select-String 'CNAME' | ForEach-Object { '$($_.short): ' + `$_.Line.Trim() }"
}) -join "`n"
# dnscmd writes "record not found" to stderr; with Stop, PowerShell 5.1 turns that into a terminating error.
$dns = "`$ErrorActionPreference = 'Continue'`n" + $dns
Invoke-AsUser -User "$($Cfg.NetBios)\Admin" -Password $admin.password -Script $dns
# ONTAP NetBIOS alias (CLI: vserver cifs add-netbios-aliases), through the REST private CLI path.
$cur = (Ontap GET "/api/private/cli/vserver/cifs?vserver=$($Cfg.SvmName)&fields=netbios-aliases").records[0].netbios_aliases
if ($cur -notcontains 'FSONTAP-ALIAS') {
    Ontap POST '/api/private/cli/vserver/cifs/add-netbios-aliases' @{ vserver = $Cfg.SvmName; 'netbios-aliases' = @('FSONTAP-ALIAS') } | Out-Null
    'NetBIOS alias added: FSONTAP-ALIAS'
}
'ONTAP netbios aliases: ' + ((Ontap GET "/api/private/cli/vserver/cifs?vserver=$($Cfg.SvmName)&fields=netbios-aliases").records[0].netbios_aliases -join ',')
foreach ($a in $aliases) {
    $spns = "HOST/$($a.short)", "HOST/$($a.short).$($Cfg.Domain)"
    $obj = Get-ADComputer -Identity $a.computer -Server $dc -Credential $cred -Properties servicePrincipalName
    if ($Arg.Spn -eq 'add') {
        $missing = $spns | Where-Object { $obj.servicePrincipalName -notcontains $_ }
        if ($missing) { Set-ADComputer -Identity $a.computer -ServicePrincipalNames @{ Add = $missing } -Server $dc -Credential $cred; "SPN added on $($a.computer): $($missing -join ',')" }
    } elseif ($Arg.Spn -eq 'remove') {
        $present = $spns | Where-Object { $obj.servicePrincipalName -contains $_ }
        if ($present) { Set-ADComputer -Identity $a.computer -ServicePrincipalNames @{ Remove = $present } -Server $dc -Credential $cred; "SPN removed on $($a.computer): $($present -join ',')" }
    }
    $now = (Get-ADComputer -Identity $a.computer -Server $dc -Credential $cred -Properties servicePrincipalName).servicePrincipalName | Where-Object { $_ -like "HOST/$($a.short)*" }
    "{0}: alias SPNs now = {1}" -f $a.computer, ($(if ($now) { $now -join ',' } else { 'none' }))
}
