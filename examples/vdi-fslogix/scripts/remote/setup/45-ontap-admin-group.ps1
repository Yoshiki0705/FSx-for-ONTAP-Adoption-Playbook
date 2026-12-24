# requires: ontap-rest
# Step 45. Runs on Mgmt01. Adds "<NetBIOS>\AWS Delegated FSx Administrators" to the SVM's
# BUILTIN\Administrators, so the same directory group administers both services.
# Why: AWS DataSync requires the location user to be in AWS Delegated FSx Administrators when the
# directory is AWS Managed Microsoft AD, and it needs SeTcbPrivilege (owner, DACL) and SeSecurityPrivilege
# (SACL) on the file server. On the SVM those privileges belong to BUILTIN\Administrators. The 03b stack
# names Domain Admins as the SVM's administrators group, which AWS Managed AD users cannot join.
# Idempotent. In production, add your own file-server administrators group instead.
$ErrorActionPreference = 'Stop'
$uuid = SvmUuid
$grp  = "$($Cfg.NetBios)\AWS Delegated FSx Administrators"
$path = "/api/protocols/cifs/local-groups/$uuid/S-1-5-32-544/members"
$members = (Ontap GET "${path}?fields=name").records | ForEach-Object name
if ($members -notcontains $grp) {
    Ontap POST $path @{ name = $grp } | Out-Null
    "added to BUILTIN\Administrators: $grp"
}
'BUILTIN\Administrators members: ' + (((Ontap GET "${path}?fields=name").records | ForEach-Object name) -join ', ')
