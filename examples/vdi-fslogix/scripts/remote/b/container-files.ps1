# B series. Runs on Mgmt01. Lists the files in a test user's FSLogix container folder on a share, so B-1
# requires: secure-string
# (VHDX created), B-4 (no lock or temporary file left after sign-out) and B-11 (restore) read the server
# side the same way on every share. Connects as the directory Admin, which the FSLogix ACLs (step 40)
# give full control.   SCRIPT_ARGS="Location=\\SVMVAL01.corp.fsxval.local\profiles_ca User=val-u001"
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
New-PSDrive -Name BC -PSProvider FileSystem -Root $Arg.Location -Credential $cred | Out-Null
try {
    $dirs = Get-ChildItem BC:\ -Directory | Where-Object Name -like "*_$($Arg.User)"
    if (-not $dirs) { "no container folder for $($Arg.User) under $($Arg.Location)" }
    foreach ($d in $dirs) {
        "folder $($d.Name) owner=$((Get-Acl $d.FullName).Owner)"
        Get-ChildItem $d.FullName -Force | ForEach-Object { '  {0,-40} {1,14:N0} bytes  modified_utc={2:o}' -f $_.Name, $_.Length, $_.LastWriteTimeUtc }
    }
} finally { Remove-PSDrive BC -ErrorAction SilentlyContinue }
