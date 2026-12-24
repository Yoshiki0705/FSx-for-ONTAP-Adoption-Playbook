# A-17 / A-18. Runs on Mgmt01 as SYSTEM with the shares mapped as the directory Admin. Reads every item
# under the source (\\<FSx for Windows>\home1\a17src) and each destination named in $Arg.Dest
# (comma-separated paths relative to \\<SVM>\home1, e.g. "a17-none,a17-owner_dacl"), and reports, per
# destination, how many items differ from the source in: presence, owner, DACL (SDDL), SACL (SDDL),
# inheritance protection, attributes, creation time, last-write time. Prints up to 3 examples per field.
# A SACL is read with Get-Acl -Audit, which needs SeSecurityPrivilege on the file server.
# PowerShell variable names ignore case, so the snapshots are $srcSnap and $dstSnap, not $S and $D.
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$nb = $Cfg.NetBios
$src = "\\$($Cfg.WinDns)\home1\a17src"
foreach ($s in "\\$($Cfg.WinDns)\home1", "\\$($Cfg.SvmSmb)\home1") {
    net use $s $admin.password "/user:$nb\Admin" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "net use failed: $s" }
}
function Snap($base) {
    $h = @{}
    $items = @(Get-Item -LiteralPath $base -Force) + @(Get-ChildItem -LiteralPath $base -Recurse -Force)
    foreach ($i in $items) {
        $rel = $i.FullName.Substring($base.Length); if ($rel -eq '') { $rel = '\' }
        $a = Get-Acl -LiteralPath $i.FullName -Audit
        $h[$rel] = [pscustomobject]@{
            Owner = $a.Owner
            Dacl  = $a.GetSecurityDescriptorSddlForm('Access')
            Sacl  = $a.GetSecurityDescriptorSddlForm('Audit')
            Prot  = $a.AreAccessRulesProtected
            Attr  = [int]$i.Attributes
            Ctime = $i.CreationTimeUtc.ToString('o')
            Mtime = $i.LastWriteTimeUtc.ToString('o')
        }
    }
    $h
}
$srcSnap = Snap $src
"source items: $($srcSnap.Count)"
$sample = $srcSnap['\d085\f0850.txt']; if ($sample) { "source sample d085\f0850.txt owner=$($sample.Owner) dacl=$($sample.Dacl)" }
$sample = $srcSnap['\d095'];           if ($sample) { "source sample d095 sacl=$($sample.Sacl)" }
foreach ($destName in ($Arg.Dest -split ',')) {
    $base = "\\$($Cfg.SvmSmb)\home1\$destName"
    if (-not (Test-Path $base)) { "=== $destName : missing"; continue }
    $dstSnap = Snap $base
    $fields = 'Owner', 'Dacl', 'Sacl', 'Prot', 'Attr', 'Ctime', 'Mtime'
    $diff = @{}; $ex = @{}; foreach ($f in $fields + 'Missing') { $diff[$f] = 0; $ex[$f] = @() }
    foreach ($k in $srcSnap.Keys) {
        if (-not $dstSnap.ContainsKey($k)) { $diff.Missing++; if ($ex.Missing.Count -lt 3) { $ex.Missing += $k }; continue }
        foreach ($f in $fields) {
            if ($srcSnap[$k].$f -ne $dstSnap[$k].$f) {
                $diff[$f]++
                if ($ex[$f].Count -lt 3) { $ex[$f] += "$k src=[$($srcSnap[$k].$f)] dst=[$($dstSnap[$k].$f)]" }
            }
        }
    }
    "=== $destName : items=$($dstSnap.Count) " + (($fields + 'Missing' | ForEach-Object { "$_=$($diff[$_])" }) -join ' ')
    foreach ($f in $fields + 'Missing') { foreach ($e in $ex[$f]) { "  $f : $e" } }
    $extra = $dstSnap.Keys | Where-Object { -not $srcSnap.ContainsKey($_) }
    if ($extra) { '  only in destination: ' + ($extra -join ', ') }
}
foreach ($s in "\\$($Cfg.WinDns)\home1", "\\$($Cfg.SvmSmb)\home1") { net use $s /delete /y | Out-Null }
