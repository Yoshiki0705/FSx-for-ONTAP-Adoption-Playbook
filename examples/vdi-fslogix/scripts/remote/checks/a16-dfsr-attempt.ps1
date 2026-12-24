# requires: run-as-user
# runs-on: Dfsn01
# A-16. Tries to make a file server a DFS Replication member next to dfsn01 and records each step's
# result. SCRIPT_ARGS="Target=windows" (default) uses FSx for Windows: AWS documents that Multi-AZ file
# systems do not support DFS Replication (AW9). "Target=ontap" uses the FSx for ONTAP SVM's computer
# account in AD: the FSx for ONTAP user guide does not mention DFS-R, so this records what the same
# steps do there. The replication group is removed at the end, whatever happened.
# Each step is a separate one-shot task as val-u001 (DFS-Admins) with a 120 s limit, so a step that waits
# on the file server shows up as a timeout with its name, and the earlier steps' output is kept.
$ErrorActionPreference = 'Stop'
$test = (Get-SECSecretValue -SecretId $Cfg.SecretTestUsers -Region $Cfg.Region).SecretString | ConvertFrom-Json
$dom = $Cfg.Domain
if ($Arg['Target'] -eq 'ontap') { $winCn = $Cfg.SvmSmb.Split('.')[0]; $fqdn = $Cfg.SvmSmb; $content = 'C:\a16' }
else { $winCn = $Cfg.WinDns.Split('.')[0]; $fqdn = $Cfg.WinDns; $content = 'D:\share\home1\a16' }
"target=$winCn ($fqdn)"
$steps = [ordered]@{
    'New-DfsReplicationGroup'      = "New-DfsReplicationGroup -GroupName 'a16-rg' -DomainName '$dom' | Out-Null; 'ok'"
    'New-DfsReplicatedFolder'      = "New-DfsReplicatedFolder -GroupName 'a16-rg' -FolderName 'f1' -DomainName '$dom' | Out-Null; 'ok'"
    'Add-DfsrMember dfsn01'        = "Add-DfsrMember -GroupName 'a16-rg' -ComputerName 'dfsn01' -DomainName '$dom' | Out-Null; 'ok'"
    'Add-DfsrMember file server'   = "Add-DfsrMember -GroupName 'a16-rg' -ComputerName '$winCn' -DomainName '$dom' | Out-Null; 'ok'"
    'Add-DfsrConnection'           = "Add-DfsrConnection -GroupName 'a16-rg' -SourceComputerName 'dfsn01' -DestinationComputerName '$winCn' -DomainName '$dom' | Out-Null; 'ok'"
    'Set-DfsrMembership path'      = "Set-DfsrMembership -GroupName 'a16-rg' -FolderName 'f1' -ComputerName '$winCn' -ContentPath '$content' -DomainName '$dom' -Force | Out-Null; 'ok'"
    'DFSR service on file server'  = "(Get-Service -Name DFSR -ComputerName '$fqdn').Status"
    'Members'                      = "(Get-DfsrMember -GroupName 'a16-rg' -DomainName '$dom' | ForEach-Object ComputerName) -join ','"
    'Remove-DfsReplicationGroup'   = "Remove-DfsReplicationGroup -GroupName 'a16-rg' -DomainName '$dom' -RemoveReplicatedFolders -Force; 'ok'"
    'Group after removal'          = "if (Get-DfsReplicationGroup -GroupName 'a16-rg' -DomainName '$dom' -ErrorAction SilentlyContinue) { 'still exists' } else { 'removed' }"
}
foreach ($k in $steps.Keys) {
    try {
        $o = Invoke-AsUser -User "$($Cfg.NetBios)\val-u001" -Password $test.password -Script $steps[$k] -TimeoutSec 120
        "{0} : {1}" -f $k, (($o | ForEach-Object { "$_" }) -join ' | ')
    } catch { "{0} : {1}" -f $k, $_.Exception.Message }
}
