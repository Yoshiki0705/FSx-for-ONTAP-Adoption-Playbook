# requires: ontap-rest
# requires: secure-string
# B-11. Runs on Mgmt01. Breaks a test user's profile container and restores it from the file server's own
# point-in-time copy, the same way on both services: the restore reads the copy through the SMB "previous
# versions" path (\\server\share\@GMT-yyyy.MM.dd-HH.mm.ss\...), which ONTAP Snapshot copies and FSx for
# Windows shadow copies both expose.
#   SCRIPT_ARGS="Target=ontap|windows User=val-u001 Action=snapshot|corrupt|restore|cleanup [Gmt=@GMT-...]"
#   snapshot  ONTAP: a Snapshot copy of the profiles_ca volume. FSx for Windows: shadow copy storage with
#             the defaults (Set-FsxShadowStorage -Default, 10 % of the file system) and one shadow copy.
#             Prints the @GMT token to pass to restore.
#   corrupt   overwrites the first 1 MiB of Profile_<user>.vhdx with zeros (the VHDX header), with the
#             user signed out. The next sign-in cannot attach the container.
#   restore   copies Profile_<user>.vhdx from the @GMT path over the broken file and prints the time taken.
#   cleanup   ONTAP: deletes the Snapshot copies this script made (names b11-*). FSx for Windows:
#             Remove-FsxShadowStorage, which deletes the storage, the schedule and all shadow copies. Run it
#             before the F series: shadow copies lengthen the FSx for Windows failover consistency check.
# Nothing here locks data: an ONTAP Snapshot copy without SnapLock and a Windows shadow copy are both
# deletable at any time.
$ErrorActionPreference = 'Stop'
$t = $Arg.Target; $u = $Arg.User; $act = $Arg.Action
$share = 'profiles_ca'
$server = if ($t -eq 'ontap') { $Cfg.SvmSmb } elseif ($t -eq 'windows') { $Cfg.WinDns } else { throw 'Target=ontap|windows' }
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
function WinFsx([scriptblock]$sb) { Invoke-Command -ComputerName $Cfg.WinPs -ConfigurationName FSxRemoteAdmin -Credential $cred -ScriptBlock $sb }
function VolUuid { (Ontap GET "/api/storage/volumes?svm.name=$($Cfg.SvmName)&nas.path=/v_prof_ca&fields=uuid").records[0].uuid }

switch ($act) {
    'snapshot' {
        if ($t -eq 'ontap') {
            $v = VolUuid; $name = 'b11-' + (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
            Ontap POST "/api/storage/volumes/${v}/snapshots" @{ name = $name } | Out-Null
            Start-Sleep 5
            $s = (Ontap GET "/api/storage/volumes/${v}/snapshots?name=$name&fields=create_time").records[0]
            $ct = ([datetimeoffset]$s.create_time).UtcDateTime
            "snapshot $name create_time=$($s.create_time)"
        } else {
            # Get-FsxShadowStorage writes "No Fsx Shadow Storage Configured" to the host, not to the output,
            # so its result cannot tell whether storage exists. Set the defaults when no storage object comes back.
            $st = @(WinFsx { Get-FsxShadowStorage } 2>$null)
            if (-not ($st | Where-Object { $_.PSObject.Properties.Name -contains 'MaxSpace' })) { WinFsx { Set-FsxShadowStorage -Default } | Out-String }
            WinFsx { New-FsxShadowCopy } | Out-String
            # The endpoint runs in restricted language mode and offers only the FSx cmdlets, so the time is
            # read from Get-FsxShadowCopies. Which property carries it is printed, not assumed.
            $sc = @(WinFsx { Get-FsxShadowCopies })
            $sc | Format-List * | Out-String
            $last = $sc | Where-Object { $_.PSObject.Properties.Name -match 'Creat|Install' } | Select-Object -Last 1
            $prop = $last.PSObject.Properties | Where-Object Name -match 'Creat|Install' | Select-Object -First 1
            if (-not $prop) { 'no creation-time property found: build the @GMT token by hand from the list above (UTC)'; return }
            $ct = ([datetime]$prop.Value).ToUniversalTime()
            "newest shadow copy $($prop.Name)=$($prop.Value) (converted to UTC assuming the value is local to Mgmt01)"
        }
        'gmt=@GMT-' + $ct.ToString('yyyy.MM.dd-HH.mm.ss')
    }
    'corrupt' {
        New-PSDrive -Name Z -PSProvider FileSystem -Root "\\$server\$share" -Credential $cred -Persist | Out-Null
        try {
            $f = Get-ChildItem Z:\ -Directory | Where-Object Name -like "*_$u" | ForEach-Object { Join-Path $_.FullName "Profile_$u.vhdx" } | Select-Object -First 1
            $fs = [IO.File]::Open($f, 'Open', 'Write', 'None')
            try { $z = New-Object byte[] (1MB); $fs.Write($z, 0, $z.Length) } finally { $fs.Close() }
            "zeroed the first 1 MiB of $f"
        } finally { Remove-PSDrive Z -Force -ErrorAction SilentlyContinue }
    }
    'restore' {
        if (-not $Arg['Gmt']) { throw 'Gmt=@GMT-yyyy.MM.dd-HH.mm.ss from the snapshot step' }
        New-PSDrive -Name Z -PSProvider FileSystem -Root "\\$server\$share" -Credential $cred -Persist | Out-Null
        try {
            $d = (Get-ChildItem Z:\ -Directory | Where-Object Name -like "*_$u" | Select-Object -First 1).Name
            $src = "Z:\$($Arg['Gmt'])\$d\Profile_$u.vhdx"; $dst = "Z:\$d\Profile_$u.vhdx"
            if (-not (Test-Path -LiteralPath $src)) { throw "no previous version at $src" }
            $sw = [Diagnostics.Stopwatch]::StartNew()
            Copy-Item -LiteralPath $src -Destination $dst -Force
            $sw.Stop()
            'restored {0} from {1} in {2:N1} s ({3:N0} bytes)' -f $dst, $Arg['Gmt'], $sw.Elapsed.TotalSeconds, (Get-Item -LiteralPath $dst).Length
        } finally { Remove-PSDrive Z -Force -ErrorAction SilentlyContinue }
    }
    'cleanup' {
        if ($t -eq 'ontap') {
            $v = VolUuid
            (Ontap GET "/api/storage/volumes/${v}/snapshots?name=b11-*").records | ForEach-Object {
                Ontap DELETE "/api/storage/volumes/${v}/snapshots/$($_.uuid)" | Out-Null; "deleted snapshot $($_.name)" }
        } else {
            WinFsx { Remove-FsxShadowStorage -Confirm:$false } | Out-String
            WinFsx { Get-FsxShadowStorage } | Out-String
        }
    }
    default { throw 'Action=snapshot|corrupt|restore|cleanup' }
}
