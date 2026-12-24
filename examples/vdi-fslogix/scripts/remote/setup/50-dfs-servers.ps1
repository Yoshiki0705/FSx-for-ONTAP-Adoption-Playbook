# runs-on: Dfsn01 Dfsn02
# Step 50. Prepares both DFS namespace servers (as SYSTEM): makes sure the DFS Namespaces role is
# installed (the 05 stack's UserData installs it), makes DFS-Admins a local administrator, and creates
# the folder and share that hold the namespace root. Idempotent.
$ErrorActionPreference = 'Stop'
$f = Get-WindowsFeature FS-DFS-Namespace, RSAT-DFS-Mgmt-Con
$missing = $f | Where-Object { -not $_.Installed } | ForEach-Object Name
if ($missing) { Install-WindowsFeature -Name $missing -IncludeManagementTools | Out-Null; "installed: $($missing -join ',')" }
$grp = "$($Cfg.NetBios)\DFS-Admins"
if (-not (Get-LocalGroupMember -Group Administrators | Where-Object Name -eq $grp)) {
    Add-LocalGroupMember -Group Administrators -Member $grp
    "local administrator added: $grp"
}
$path = 'C:\DFSRoots\dfs'
New-Item -ItemType Directory -Force -Path $path | Out-Null
if (-not (Get-SmbShare -Name dfs -ErrorAction SilentlyContinue)) {
    # The root share only holds referrals; users get read, administrators full.
    New-SmbShare -Name dfs -Path $path -ReadAccess 'Everyone' -FullAccess 'BUILTIN\Administrators', $grp | Out-Null
    "share created: \\$env:COMPUTERNAME\dfs"
}
"{0}: dfsn={1} admins={2}" -f $env:COMPUTERNAME, (Get-WindowsFeature FS-DFS-Namespace).Installed, ((Get-LocalGroupMember Administrators | ForEach-Object Name) -join ',')
Get-SmbShare -Name dfs | ForEach-Object { "share {0} {1}" -f $_.Name, $_.Path }
