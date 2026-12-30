# E-4 / E-5 / D1. Runs on a load client (Load01) as SYSTEM. Starts a detached process that runs the
# DiskSpd load matrix of docs/test-plan.md chapter 5 against one service, then uploads the results to the
# artifact bucket under perf/<RunId>/. Returns at once; scripts/perf.sh status|fetch follows it.
#   SCRIPT_ARGS="Service=ontap|windows Rep=1 Duration=300 Warmup=60 RunId=<id> [Only=pattern,...]"
#   Reconnect=1   before each write-through test that follows a write-back test on the same file: close the SMB connection to
#                 the share (net use /delete), wait 30 s, and let the next DiskSpd process reconnect
#   SplitCached=1 the write-back tests (-cached) use big-cached.dat, the write-through tests use big.dat
#   SmbLog=1      enable the SMBClient Connectivity and Operational logs and export both (evtx) into the results folder
#   or Sequence=ontap:1,windows:1,windows:2,ontap:2,ontap:3,windows:3 (ABBA order in one unattended job)
# Each test writes <service>-r<rep>-<test>.xml (DiskSpd -Rxml) and <...>.counters.csv (client CPU and
# NIC throughput every 5 s). The working files live on the perf share of the service:
#   one 20 GiB file for single-file tests, and u001..u080 (1 GiB each) for the multi-user tests.
$ErrorActionPreference = 'Stop'
if (-not $Arg.RunId) { throw 'SCRIPT_ARGS needs RunId' }
$seqText = if ($Arg.Sequence) { $Arg.Sequence } else { "$($Arg.Service):$(if ($Arg.Rep) { $Arg.Rep } else { 1 })" }
$sequence = @($seqText -split ',' | ForEach-Object {
    $sv, $rp = $_ -split ':'
    if ($sv -notin 'ontap', 'windows') { throw "unknown service in sequence: $sv" }
    [pscustomobject]@{ Service = $sv; Rep = [int]$rp; Target = "\\$(if ($sv -eq 'ontap') { $Cfg.SvmSmb } else { $Cfg.WinDns })\perf\diskspd" }
})
$dur = if ($Arg.Duration) { [int]$Arg.Duration } else { 300 }
$wu  = if ($Arg.Warmup) { [int]$Arg.Warmup } else { 60 }
$out = "C:\perf\$($Arg.RunId)"; New-Item -ItemType Directory -Force -Path $out | Out-Null

# name, DiskSpd arguments (without target/duration), process count. -Z1M: random write source buffer
# (non-compressible). -Sh: no software or hardware write caching; "-cached" variants leave caching on.
$tests = @(
    [pscustomobject]@{ n = 'rw4k'; a = '-b4K -r -w100 -o8 -t4 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'rw4k-cached'; a = '-b4K -r -w100 -o8 -t4'; c = 1 },
    [pscustomobject]@{ n = 'rr8k'; a = '-b8K -r -w0 -o8 -t4 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'sw64k'; a = '-b64K -si -w100 -o4 -t2 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'sw64k-cached'; a = '-b64K -si -w100 -o4 -t2'; c = 1 },
    [pscustomobject]@{ n = 'mix70'; a = '-b8K -r -w30 -o8 -t4 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'mix70-cached'; a = '-b8K -r -w30 -o8 -t4'; c = 1 },
    [pscustomobject]@{ n = 'mix30'; a = '-b8K -r -w70 -o8 -t4 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'mix30-cached'; a = '-b8K -r -w70 -o8 -t4'; c = 1 },
    [pscustomobject]@{ n = 'sr1m'; a = '-b1M -si -w0 -o4 -t2 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'sw1m'; a = '-b1M -si -w100 -o4 -t2 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'sw1m-cached'; a = '-b1M -si -w100 -o4 -t2'; c = 1 },
    [pscustomobject]@{ n = 'multi20'; a = '-b8K -r -w30 -o1 -t1 -Sh'; c = 20 },
    [pscustomobject]@{ n = 'multi40'; a = '-b8K -r -w30 -o1 -t1 -Sh'; c = 40 },
    [pscustomobject]@{ n = 'multi80'; a = '-b8K -r -w30 -o1 -t1 -Sh'; c = 80 },
    [pscustomobject]@{ n = 'logon20'; a = 'LOGON'; c = 20 },
    [pscustomobject]@{ n = 'logon40'; a = 'LOGON'; c = 40 },
    [pscustomobject]@{ n = 'qd1'; a = '-b8K -r -w30 -o1 -t4 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'qd4'; a = '-b8K -r -w30 -o4 -t4 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'qd8'; a = '-b8K -r -w30 -o8 -t4 -Sh'; c = 1 },
    [pscustomobject]@{ n = 'qd32'; a = '-b8K -r -w30 -o32 -t4 -Sh'; c = 1 }
)
if ($Arg.Only) { $only = $Arg.Only -split ','; $tests = @($tests | Where-Object { $only -contains $_.n }) }

$settle = if ($Arg.Settle) { [int]$Arg.Settle } else { 600 }
$plan = @{ Sequence = $sequence; Duration = $dur; Warmup = $wu; Settle = $settle; Out = $out
           Bucket = $Arg.Bucket; RunId = $Arg.RunId; Tests = $tests; Region = $Cfg.Region
           Reconnect = [bool]$Arg.Reconnect; SplitCached = [bool]$Arg.SplitCached; SmbLog = [bool]$Arg.SmbLog }
$plan | ConvertTo-Json -Depth 4 | Set-Content "$out\plan.json"
$job = @'
$ErrorActionPreference = 'Continue'
$p = Get-Content (Join-Path $args[0] 'plan.json') -Raw | ConvertFrom-Json
$ds = 'C:\Tools\DiskSpd\amd64\diskspd.exe'
$prog = Join-Path $p.Out 'progress.log'
function Log($m) { Add-Content -Path $prog -Value ((Get-Date).ToUniversalTime().ToString('o') + ' ' + $m) }
if ($p.SmbLog) { foreach ($ch in 'Microsoft-Windows-SMBClient/Connectivity', 'Microsoft-Windows-SMBClient/Operational') { wevtutil sl $ch /e:true /ms:268435456 | Out-Null }; Log 'smb client logs enabled' }
foreach ($entry in $p.Sequence) {
$p | Add-Member -NotePropertyName Service -NotePropertyValue $entry.Service -Force
$p | Add-Member -NotePropertyName Rep -NotePropertyValue $entry.Rep -Force
$p | Add-Member -NotePropertyName Target -NotePropertyValue $entry.Target -Force
New-Item -ItemType Directory -Force -Path $p.Target | Out-Null
Log "prepare files in $($p.Target)"
# Write every byte with random data: a file that is only allocated (DiskSpd -c) can read back faster
# than real data, because unwritten blocks need no media read.
function Fill($path, [long]$bytes) {
    if ((Test-Path $path) -and (Get-Item $path).Length -eq $bytes -and (Test-Path "$path.filled")) { return }
    $buf = New-Object byte[] (1MB); (New-Object Random 42).NextBytes($buf)
    $fs = [IO.File]::Open($path, 'Create', 'Write', 'None')
    try { for ([long]$w = 0; $w -lt $bytes; $w += $buf.Length) { $fs.Write($buf, 0, $buf.Length) } } finally { $fs.Close() }
    Set-Content "$path.filled" 'ok'
    $script:created = $true
}
Fill "$($p.Target)\big.dat" 20GB
if ($p.SplitCached) { Fill "$($p.Target)\big-cached.dat" 20GB }
$need = ($p.Tests | ForEach-Object { [int]$_.c } | Measure-Object -Maximum).Maximum
for ($i = 1; $i -le [int]$need; $i++) { Fill ('{0}\u{1:d3}.dat' -f $p.Target, $i) 1GB }
Log 'files ready'
# The negotiated protection of the session the tests use (this job's own context), so a run whose SMB settings did
# not apply shows it in progress.log rather than only in a separate check.
$srv = ($p.Target -split '\\')[2]
Get-SmbConnection -ErrorAction SilentlyContinue | Where-Object { $_.ServerName -like "$($srv.Split('.')[0])*" } |
    ForEach-Object { Log ("smb-connection server={0} share={1} dialect={2} signed={3} encrypted={4}" -f $_.ServerName, $_.ShareName, $_.Dialect, $_.Signed, $_.Encrypted) }
# Writing the work files leaves the file server flushing data to its disks for a while (FSx for Windows
# showed FileServerDiskThroughputUtilization at 100% right after a 20 GiB fill). Wait before measuring.
if ($script:created) { Log "settle $($p.Settle) s"; Start-Sleep -Seconds ([int]$p.Settle); $script:created = $false }
$script:cachedSeen = $false
foreach ($t in $p.Tests) {
    $isCached = $t.n -like '*-cached'
    if ($p.Reconnect -and -not $isCached -and $script:cachedSeen -and [int]$t.c -eq 1) {
        $share = ($p.Target -split '\\')[0..3] -join '\'
        $before = @(Get-SmbConnection -ErrorAction SilentlyContinue | Where-Object { $p.Target -like "\\$($_.ServerName)\*" }).Count
        net use $share /delete /y | Out-Null; Start-Sleep -Seconds 30
        $after = @(Get-SmbConnection -ErrorAction SilentlyContinue | Where-Object { $p.Target -like "\\$($_.ServerName)\*" }).Count
        Log "reconnect before $($t.n): connections to the server $before -> $after, waited 30 s"
    }
    if ($isCached) { $script:cachedSeen = $true }
    $name = '{0}-r{1}-{2}' -f $p.Service, $p.Rep, $t.n
    Log "start $name"
    $cnt = Start-Job -ArgumentList (Join-Path $p.Out "$name.counters.csv"), ($p.Warmup + $p.Duration + 10) -ScriptBlock {
        param($csv, $sec)
        Get-Counter -Counter '\Processor(_Total)\% Processor Time', '\Network Interface(*)\Bytes Received/sec', '\Network Interface(*)\Bytes Sent/sec' -SampleInterval 5 -MaxSamples ([int]($sec / 5)) |
            ForEach-Object { $ts = $_.Timestamp.ToUniversalTime().ToString('o'); $_.CounterSamples | ForEach-Object { '{0},{1},{2}' -f $ts, $_.Path, [math]::Round($_.CookedValue, 1) } } |
            Set-Content $csv
    }
    $common = "-d$($p.Duration) -W$($p.Warmup) -L -Z1M -Rxml"
    if ([int]$t.c -eq 1) {
        $bigName = if ($p.SplitCached -and $isCached) { 'big-cached.dat' } else { 'big.dat' }
        $a = "$($t.a) $common `"$($p.Target)\$bigName`""
        Start-Process -FilePath $ds -ArgumentList $a -RedirectStandardOutput (Join-Path $p.Out "$name.xml") -NoNewWindow -Wait
    } else {
        # One DiskSpd process per simulated user, each on its own 1 GiB file, all started together.
        $procs = for ($i = 1; $i -le [int]$t.c; $i++) {
            $f = '{0}\u{1:d3}.dat' -f $p.Target, $i
            $args2 = if ($t.a -eq 'LOGON') {
                # Logon approximation: half the users read 64 KiB sequentially, half do 8 KiB random at 90% read.
                if ($i % 2) { "-b64K -si -w0 -o1 -t1 -Sh $common `"$f`"" } else { "-b8K -r -w10 -o1 -t1 -Sh $common `"$f`"" }
            } else { "$($t.a) $common `"$f`"" }
            Start-Process -FilePath $ds -ArgumentList $args2 -RedirectStandardOutput (Join-Path $p.Out ("{0}.p{1:d3}.xml" -f $name, $i)) -NoNewWindow -PassThru
        }
        $procs | Wait-Process
    }
    Wait-Job $cnt -Timeout 30 | Out-Null; Remove-Job $cnt -Force
    Log "end $name"
}
}
if ($p.SmbLog) { foreach ($x in @(@('Connectivity','smbclient-connectivity'), @('Operational','smbclient-operational'))) { wevtutil epl "Microsoft-Windows-SMBClient/$($x[0])" (Join-Path $p.Out "$($x[1]).evtx") /ow:true }; Log 'smb client logs exported' }
Log 'upload'
if ($p.Bucket) { Write-S3Object -BucketName $p.Bucket -KeyPrefix "perf/$($p.RunId)/" -Folder $p.Out -Region $p.Region | Out-Null }
Log 'done'
'@
$jobFile = "$out\job.ps1"; Set-Content -Path $jobFile -Value $job -Encoding UTF8
$proc = Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $jobFile, $out -WindowStyle Hidden -PassThru
"started pid=$($proc.Id) sequence=$seqText tests=$($tests.Count) duration=$dur warmup=$wu out=$out"
