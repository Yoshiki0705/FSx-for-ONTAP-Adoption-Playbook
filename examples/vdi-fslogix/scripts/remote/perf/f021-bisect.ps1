# F-021 bisect. Runs on a load client as SYSTEM, in the foreground (SSM Run Command waits for it).
#   SCRIPT_ARGS="Phase=probe Count=16 Seconds=30 Gap=10"
#       every iteration: DiskSpd 8 KiB random, 30% write, 4 threads x 8 outstanding, -Sh, on the 20 GiB perf file
#   SCRIPT_ARGS="Phase=prime Seconds=60"
#       DiskSpd 64 KiB sequential write on the same file WITHOUT -Sh (write-back caching on)
#   File=<name> picks the probe target (default big.dat); the prime always writes big.dat when File is not set.
#   SCRIPT_ARGS="Phase=primeprobe PrimeSeconds=60 Count=8 Seconds=30 Gap=10"   prime, then probe on the same host
# Prints one line per iteration: UTC start, label, total IOPS.
$ErrorActionPreference = 'Stop'
$ds = 'C:\Tools\DiskSpd\amd64\diskspd.exe'
$file = if ($Arg.File) { $Arg.File } else { 'big.dat' }
$t = "\\$($Cfg.WinDns)\perf\diskspd\$file"
if (-not (Test-Path $t)) { throw "missing $t" }
function Run([string]$label, [string]$a) {
    $o = Join-Path $env:TEMP ("ds-{0}.xml" -f [guid]::NewGuid())
    $start = (Get-Date).ToUniversalTime().ToString('HH:mm:ss')
    Start-Process -FilePath $ds -ArgumentList "$a -L -Z1M -Rxml `"$t`"" -RedirectStandardOutput $o -NoNewWindow -Wait
    $x = [xml](Get-Content $o -Raw); Remove-Item $o -Force
    $ts = $x.Results.TimeSpan
    $io = 0; foreach ($th in $ts.Thread) { $io += [long]$th.Target.IOCount }
    '{0}Z {1,-8} {2,8:N0} IOPS' -f $start, $label, ($io / [double]$ts.TestTimeSeconds)
}
function Probe([int]$n, [int]$sec, [int]$gap) {
    for ($i = 1; $i -le $n; $i++) { Run "probe$i" "-b8K -r -w30 -o8 -t4 -Sh -d$sec -W0"; if ($gap -gt 0) { Start-Sleep -Seconds $gap } }
}
$phase = $Arg.Phase
$sec = if ($Arg.Seconds) { [int]$Arg.Seconds } else { 30 }
$gap = if ($Arg.Gap) { [int]$Arg.Gap } else { 10 }
$cnt = if ($Arg.Count) { [int]$Arg.Count } else { 8 }
switch ($phase) {
    'probe' { Probe $cnt $sec $gap }
    'prime' { Run 'prime' "-b64K -si -w100 -o4 -t2 -d$sec -W0" }
    'primeprobe' {
        $ps = if ($Arg.PrimeSeconds) { [int]$Arg.PrimeSeconds } else { 60 }
        Run 'prime' "-b64K -si -w100 -o4 -t2 -d$ps -W0"
        Probe $cnt $sec $gap
    }
    default { throw "unknown Phase: $phase" }
}
