# requires: run-as-user
# runs-on: Dfsn01
# A-3 / A-14. Switches the namespace folder \\<domain>\dfs\home between the two services: adds the new
# target (if missing), brings it online, then sets the old target offline. Leaving the old target in
# place (offline) is what makes a rollback a single state change.
#   SCRIPT_ARGS="To=ontap"    Windows home2 -> ONTAP home2   (A-3)
#   SCRIPT_ARGS="To=windows"  ONTAP home2  -> Windows home2  (A-14)
# Runs as val-u001 (DFS-Admins). Prints the UTC time of the change.
$ErrorActionPreference = 'Stop'
if ($Arg.To -notin 'ontap', 'windows') { throw "set SCRIPT_ARGS=To=ontap or To=windows" }
$test = (Get-SECSecretValue -SecretId $Cfg.SecretTestUsers -Region $Cfg.Region).SecretString | ConvertFrom-Json
$body = @"
Import-Module DFSN
`$p = "\\`$(`$Cfg.Domain)\dfs\home"
`$win = "\\`$(`$Cfg.WinDns)\home2"; `$ont = "\\`$(`$Cfg.SvmSmb)\home2"
if ('$($Arg.To)' -eq 'ontap') { `$new = `$ont; `$old = `$win } else { `$new = `$win; `$old = `$ont }
if (-not (Get-DfsnFolderTarget -Path `$p | Where-Object TargetPath -eq `$new)) { New-DfsnFolderTarget -Path `$p -TargetPath `$new -State Offline | Out-Null; "target added: `$new" }
Set-DfsnFolderTarget -Path `$p -TargetPath `$new -State Online | Out-Null
Set-DfsnFolderTarget -Path `$p -TargetPath `$old -State Offline | Out-Null
"switched at " + (Get-Date).ToUniversalTime().ToString('o') + " to `$new"
Get-DfsnFolderTarget -Path `$p | ForEach-Object { "  {0} {1}" -f `$_.TargetPath, `$_.State }
"@
Invoke-AsUser -User "$($Cfg.NetBios)\val-u001" -Password $test.password -Script $body
