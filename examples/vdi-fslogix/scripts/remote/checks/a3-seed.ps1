# A-3 preparation. Runs on a client (Rdsh02) as SYSTEM. Creates the same test data on the home2 share of
# both services: 40 normal files, 3 hidden, 3 system, 2 hidden+system, and one hidden folder with 5
# files, written on FSx for Windows and copied to FSx for ONTAP with robocopy (data, attributes and
# timestamps; ACLs are A-17/A-18). Then lists both sides with -Force so attribute loss (NetApp KB, NA6)
# would show up as a count difference. Idempotent: an existing data folder is replaced.
$ErrorActionPreference = 'Stop'
$win = "\\$($Cfg.WinDns)\home2\data"; $ont = "\\$($Cfg.SvmSmb)\home2\data"
foreach ($d in $win, $ont) { if (Test-Path $d) { Remove-Item -Recurse -Force $d } }
New-Item -ItemType Directory -Path $win | Out-Null
1..40 | ForEach-Object { Set-Content "$win\file$_.txt" "normal $_" }
1..3  | ForEach-Object { Set-Content "$win\hidden$_.txt" "hidden $_"; (Get-Item "$win\hidden$_.txt").Attributes = 'Hidden' }
1..3  | ForEach-Object { Set-Content "$win\system$_.txt" "system $_"; (Get-Item "$win\system$_.txt").Attributes = 'System' }
1..2  | ForEach-Object { Set-Content "$win\hs$_.txt" "hs $_"; (Get-Item "$win\hs$_.txt").Attributes = 'Hidden, System' }
New-Item -ItemType Directory -Path "$win\hiddendir" | Out-Null
1..5  | ForEach-Object { Set-Content "$win\hiddendir\f$_.txt" "in hidden dir $_" }
(Get-Item "$win\hiddendir").Attributes = 'Directory, Hidden'
robocopy $win $ont /E /COPY:DAT /DCOPY:DAT /R:1 /W:1 /NP /NFL /NDL | Select-Object -Last 12
if ($LASTEXITCODE -ge 8) { throw "robocopy failed with $LASTEXITCODE" }
foreach ($d in @(@{ n = 'windows'; p = $win }, @{ n = 'ontap'; p = $ont })) {
    $all = Get-ChildItem -Path $d.p -Recurse -Force
    "{0}: items={1} hidden={2} system={3} hidden+system={4}" -f $d.n, $all.Count,
        ($all | Where-Object { $_.Attributes -band [IO.FileAttributes]::Hidden }).Count,
        ($all | Where-Object { $_.Attributes -band [IO.FileAttributes]::System }).Count,
        ($all | Where-Object { ($_.Attributes -band [IO.FileAttributes]::Hidden) -and ($_.Attributes -band [IO.FileAttributes]::System) }).Count
}
