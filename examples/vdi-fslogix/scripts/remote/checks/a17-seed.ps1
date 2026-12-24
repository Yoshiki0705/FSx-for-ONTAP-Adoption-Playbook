# A-17 / A-18 preparation. Runs on Mgmt01 as SYSTEM, with the FSx for Windows share mapped as the
# directory Admin (member of AWS Delegated FSx Administrators). Creates \\<FSx for Windows>\home1\a17src
# with 100 folders x 10 files and five ACL patterns:
#   d000-d059 inherited only            d060-d069 explicit deny (val-u003, read) inherited to children
#   d070-d079 inheritance disabled, explicit grants (FSLogix-Users modify, Admin full)
#   d080-d089 CREATOR OWNER pattern; file owner set to val-u002
#   d090-d099 SACL: audit Everyone (success and failure) inherited to children
# Every 7th file is Hidden, every 11th ReadOnly; creation and last-write times are fixed past values.
# Idempotent: an existing a17src is removed first.
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$nb = $Cfg.NetBios
$share = "\\$($Cfg.WinDns)\home1"
net use $share $admin.password "/user:$nb\Admin" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "net use failed: $share" }
$root = "$share\a17src"
if (Test-Path $root) { Remove-Item -Recurse -Force $root }
New-Item -ItemType Directory -Path $root | Out-Null
$u2 = New-Object Security.Principal.NTAccount("$nb\val-u002")
$u3 = New-Object Security.Principal.NTAccount("$nb\val-u003")
$fl = New-Object Security.Principal.NTAccount("$nb\FSLogix-Users")
$ad = New-Object Security.Principal.NTAccount("$nb\Admin")
$co = New-Object Security.Principal.NTAccount('CREATOR OWNER')
$ev = New-Object Security.Principal.NTAccount('Everyone')
$inh = [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
$none = [Security.AccessControl.PropagationFlags]::None
$io = [Security.AccessControl.PropagationFlags]::InheritOnly
$created = 0
for ($d = 0; $d -lt 100; $d++) {
    $dir = '{0}\d{1:d3}' -f $root, $d
    New-Item -ItemType Directory -Path $dir | Out-Null
    if ($d -ge 60 -and $d -lt 70) {
        $acl = Get-Acl $dir
        $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($u3, 'Read', $inh, $none, 'Deny')))
        Set-Acl -Path $dir -AclObject $acl
    } elseif ($d -ge 70 -and $d -lt 80) {
        $acl = Get-Acl $dir
        $acl.SetAccessRuleProtection($true, $false)
        $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($ad, 'FullControl', $inh, $none, 'Allow')))
        $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($fl, 'Modify', $inh, $none, 'Allow')))
        Set-Acl -Path $dir -AclObject $acl
    } elseif ($d -ge 80 -and $d -lt 90) {
        $acl = Get-Acl $dir
        $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($co, 'Modify', $inh, $io, 'Allow')))
        Set-Acl -Path $dir -AclObject $acl
    } elseif ($d -ge 90) {
        $acl = Get-Acl $dir -Audit
        $acl.AddAuditRule((New-Object Security.AccessControl.FileSystemAuditRule($ev, 'Modify', $inh, $none, 'Success, Failure')))
        Set-Acl -Path $dir -AclObject $acl
    }
    for ($f = 0; $f -lt 10; $f++) {
        $n = $d * 10 + $f
        $file = '{0}\f{1:d4}.txt' -f $dir, $n
        Set-Content -Path $file -Value ("a17 file {0} " -f $n + ('x' * ($n % 50)))
        $item = Get-Item $file
        $item.CreationTimeUtc  = [datetime]::SpecifyKind((Get-Date '2020-01-01').AddHours($n), 'Utc')
        $item.LastWriteTimeUtc = [datetime]::SpecifyKind((Get-Date '2021-06-01').AddMinutes($n), 'Utc')
        if ($d -ge 80 -and $d -lt 90) {
            $acl = Get-Acl $file; $acl.SetOwner($u2); Set-Acl -Path $file -AclObject $acl
        }
        $attr = [IO.FileAttributes]::Archive
        if ($n % 7 -eq 0)  { $attr = $attr -bor [IO.FileAttributes]::Hidden }
        if ($n % 11 -eq 0) { $attr = $attr -bor [IO.FileAttributes]::ReadOnly }
        $item.Attributes = $attr
        $created++
    }
}
"created files: $created folders: 100 in $root"
net use $share /delete /y | Out-Null
