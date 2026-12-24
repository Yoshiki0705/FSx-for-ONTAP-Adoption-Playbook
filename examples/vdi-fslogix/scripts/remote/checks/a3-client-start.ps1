# A-3 / A-5 / A-10 / A-11 / A-12. Runs on a client (Rdsh02) as SYSTEM. Clears the DFS referral cache,
# maps H: to \\<domain>\dfs\home, and starts a detached process that for $Arg.Seconds (default 900):
#   - every 5 s creates a new file H:\hb\<host>-<n>.txt (a new open, so it follows the referral cache)
#   - every 5 s appends a line to H:\open-<host>.txt through one handle kept open the whole time
#   - logs time, which servers have a home2 connection, and any error to C:\ProgramData\<prefix>-a3\hb.log
# a3-collect.ps1 reads the log and both file systems afterwards.
$ErrorActionPreference = 'Stop'
$sec = if ($Arg.Seconds) { [int]$Arg.Seconds } else { 900 }
$dir = Join-Path $env:ProgramData "$($Cfg.Prefix)-a3"; New-Item -ItemType Directory -Force -Path $dir | Out-Null
$log = Join-Path $dir 'hb.log'; Remove-Item $log -ErrorAction SilentlyContinue
if (-not (Get-WindowsFeature RSAT-DFS-Mgmt-Con).Installed) { Install-WindowsFeature RSAT-DFS-Mgmt-Con | Out-Null; 'installed: RSAT-DFS-Mgmt-Con' }
dfsutil cache referral flush | Out-Null
$path = "\\$($Cfg.Domain)\dfs\home"
Get-SmbMapping -LocalPath 'H:' -ErrorAction SilentlyContinue | Remove-SmbMapping -Force
New-SmbMapping -LocalPath 'H:' -RemotePath $path | Out-Null
$cmd = @"
`$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force -Path 'H:\hb' | Out-Null
`$h = [IO.File]::Open('H:\open-$env:COMPUTERNAME.txt', 'Append', 'Write', 'Read')
`$w = New-Object IO.StreamWriter(`$h)
`$end = (Get-Date).AddSeconds($sec); `$n = 0
while ((Get-Date) -lt `$end) {
    `$n++; `$t = (Get-Date).ToUniversalTime().ToString('o')
    `$err = ''
    try { Set-Content -Path ('H:\hb\$env:COMPUTERNAME-{0:d4}.txt' -f `$n) -Value `$t -ErrorAction Stop } catch { `$err = "new-file: `$_" }
    try { `$w.WriteLine("`$n `$t"); `$w.Flush() } catch { `$err += " open-handle: `$_" }
    `$srv = ((Get-SmbConnection | Where-Object ShareName -eq 'home2' | ForEach-Object { `$_.ServerName.Split('.')[0] }) -join ',')
    Add-Content -Path '$log' -Value ("{0} n={1} servers={2} err={3}" -f `$t, `$n, `$srv, `$err)
    Start-Sleep -Seconds 5
}
`$w.Close()
"@
# Written to a file and started with -File: quotes inside a -Command argument do not survive Start-Process.
$job = Join-Path $dir 'hb.ps1'; Set-Content -Path $job -Value $cmd -Encoding UTF8
$p = Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $job -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 12
"started pid=$($p.Id) for $sec s; H: -> $path"
Get-Content $log
dfsutil cache referral | Select-String -Pattern 'Entry|home2|Expires' | ForEach-Object { $_.Line.Trim() }
