# requires: run-as-user
# runs-on: Dfsn01
# Step 55. Creates the domain-based namespace \\<domain>\dfs with root targets on dfsn01 and dfsn02, and
# the folders the A-series tests use. Runs as val-u001 (member of DFS-Admins, which step 10 put into
# "AWS Delegated Distributed File System Administrators" and step 50 made a local administrator of both
# servers). Idempotent: existing roots, targets and folders are kept.
#   win-home    -> FSx for Windows  \home1   (A-1)
#   ontap-home  -> FSx for ONTAP    \home1   (A-2)
#   home        -> FSx for Windows  \home2   (A-3 moves it to FSx for ONTAP \home2)
$ErrorActionPreference = 'Stop'
$test = (Get-SECSecretValue -SecretId $Cfg.SecretTestUsers -Region $Cfg.Region).SecretString | ConvertFrom-Json
$body = @'
Import-Module DFSN
$root = "\\$($Cfg.Domain)\dfs"
$t1 = "\\dfsn01.$($Cfg.Domain)\dfs"; $t2 = "\\dfsn02.$($Cfg.Domain)\dfs"
if (-not (Get-DfsnRoot -Path $root -ErrorAction SilentlyContinue)) {
    New-DfsnRoot -Path $root -TargetPath $t1 -Type DomainV2 | Out-Null; "root created: $root"
}
if (-not (Get-DfsnRootTarget -Path $root | Where-Object TargetPath -eq $t2)) {
    New-DfsnRootTarget -Path $root -TargetPath $t2 | Out-Null; "root target added: $t2"
}
$folders = @(
    @{ n = 'win-home';   t = "\\$($Cfg.WinDns)\home1" },
    @{ n = 'ontap-home'; t = "\\$($Cfg.SvmSmb)\home1" },
    @{ n = 'home';       t = "\\$($Cfg.WinDns)\home2" }
)
foreach ($f in $folders) {
    $p = "$root\$($f.n)"
    if (-not (Get-DfsnFolder -Path $p -ErrorAction SilentlyContinue)) {
        New-DfsnFolder -Path $p -TargetPath $f.t | Out-Null; "folder created: $p -> $($f.t)"
    }
}
'--- root'
Get-DfsnRoot -Path $root | ForEach-Object { "{0} type={1} state={2} ttl={3}" -f $_.Path, $_.Type, $_.State, $_.TimeToLiveSec }
Get-DfsnRootTarget -Path $root | ForEach-Object { "  target {0} state={1}" -f $_.TargetPath, $_.State }
'--- folders'
Get-DfsnFolder -Path "$root\*" | ForEach-Object {
    $ft = Get-DfsnFolderTarget -Path $_.Path
    "{0} ttl={1} -> {2}" -f $_.Path, $_.TimeToLiveSec, (($ft | ForEach-Object { "$($_.TargetPath)[$($_.State)]" }) -join ', ')
}
'@
Invoke-AsUser -User "$($Cfg.NetBios)\val-u001" -Password $test.password -Script $body
