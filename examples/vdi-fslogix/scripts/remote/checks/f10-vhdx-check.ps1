# F-10. Runs on Mgmt01 with every test user signed out. Checks every FSLogix container on the profile
# requires: secure-string
# shares of both services: copies each VHDX to the local disk (as the directory Admin; the share is
# never written), attaches the copy read-only (Mount-DiskImage -Access ReadOnly), and reports the
# volume's health and a read-only chkdsk scan (no /f, so nothing is repaired). The copy is then
# detached and deleted. Hyper-V's Get-VHD is not used because the Hyper-V module is not installed here.
$ErrorActionPreference = 'Continue'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
$work = Join-Path $env:TEMP 'f10'; New-Item -ItemType Directory -Force -Path $work | Out-Null
# SCRIPT_ARGS="Location=\\server\share" checks one share only (used to try the script on the dev share).
$roots = if ($Arg['Location']) { @($Arg['Location']) } else { foreach ($x in $Cfg.SvmSmb, $Cfg.WinDns) { "\\$x\profiles_ca"; "\\$x\profiles" } }
foreach ($root in $roots) {
    $server = $root.TrimStart('\').Split('\')[0]; $share = $root.TrimStart('\').Split('\')[1]
    & {
        New-PSDrive -Name F10 -PSProvider FileSystem -Root $root -Credential $cred -ErrorAction Stop | Out-Null
        try {
            foreach ($v in Get-ChildItem F10:\ -Recurse -Filter '*.vhdx' -ErrorAction SilentlyContinue) {
                $local = Join-Path $work $v.Name
                Copy-Item -LiteralPath $v.FullName -Destination $local -Force
                try {
                    $img = Mount-DiskImage -ImagePath $local -Access ReadOnly -StorageType VHDX -PassThru -ErrorAction Stop
                    $vol = $img | Get-Disk | Get-Partition | Get-Volume | Where-Object FileSystem
                    # A read-only attach gets no drive letter, so chkdsk is given the volume GUID path.
                    $target = if ($vol.DriveLetter) { "$($vol.DriveLetter):" } else { $vol.Path.TrimEnd('\') }
                    $scan = if ($target) { (chkdsk $target 2>&1 | Select-String -Pattern 'found no problems|found problems|errors|Windows has scanned' | ForEach-Object { $_.Line.Trim() }) -join ' / ' } else { 'no volume path' }
                    '{0} {1} {2} {3:N0} bytes fs={4} health={5} chkdsk: {6}' -f $server.Split('.')[0], $share, $v.Name, $v.Length, $vol.FileSystem, $vol.HealthStatus, $scan
                } catch { '{0} {1} {2} ERROR {3}' -f $server.Split('.')[0], $share, $v.Name, $_.Exception.Message }
                finally {
                    Dismount-DiskImage -ImagePath $local -ErrorAction SilentlyContinue | Out-Null
                    Remove-Item -LiteralPath $local -Force -ErrorAction SilentlyContinue
                }
            }
        } finally { Remove-PSDrive F10 -ErrorAction SilentlyContinue }
    }
}
