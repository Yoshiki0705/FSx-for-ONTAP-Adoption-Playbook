# A-18. Runs on Mgmt01 as SYSTEM with both shares mapped as the directory Admin. Copies the A-17 source
# (\\<FSx for Windows>\home1\a17src) to \\<SVM>\home1\a18-robocopy with
#   robocopy /COPYALL /DCOPY:DAT /MIR /B /R:1 /W:1
# /COPYALL = data, attributes, timestamps, security (DACL), owner, auditing (SACL). /B = backup mode, which
# needs SeBackupPrivilege and SeRestorePrivilege locally (SYSTEM has them) and on the file server (the
# mapped user's group membership). Compare afterwards with a17-compare.ps1 (Dest=a18-robocopy).
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$nb = $Cfg.NetBios
$shares = "\\$($Cfg.WinDns)\home1", "\\$($Cfg.SvmSmb)\home1"
foreach ($s in $shares) { net use $s $admin.password "/user:$nb\Admin" | Out-Null; if ($LASTEXITCODE -ne 0) { throw "net use failed: $s" } }
$src = "$($shares[0])\a17src"; $dst = "$($shares[1])\a18-robocopy"
$sw = [Diagnostics.Stopwatch]::StartNew()
$out = robocopy $src $dst /COPYALL /DCOPY:DAT /MIR /B /R:1 /W:1 /NP /NFL /NDL 2>&1
$rc = $LASTEXITCODE
"robocopy exit code: $rc (0-7 = success, 8 or more = at least one failure) elapsed ms: $($sw.ElapsedMilliseconds)"
$out | Select-Object -Last 14
foreach ($s in $shares) { net use $s /delete /y | Out-Null }
if ($rc -ge 8) { throw "robocopy reported failures ($rc)" }
