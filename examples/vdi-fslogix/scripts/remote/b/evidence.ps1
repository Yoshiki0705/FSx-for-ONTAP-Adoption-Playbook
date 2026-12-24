# B series. Runs on a session host while (or after) a test user is signed in, and prints what the B tests
# judge on, so one log per step is the record for B-13/B-14/B-15:
#   - the user's RDP session (quser) and whether the loaded profile is a normal or a temporary one
#     (Win32_UserProfile.Status bit 1 = temporary; LocalPath under C:\Users\TEMP is also temporary)
#   - where the profile disk comes from (Get-Disk: the VHDX path on the file server)
#   - logon timing from the session host's own event logs (B-16):
#       RemoteConnectionManager 1149 "user authentication succeeded" -> LocalSessionManager 21
#       "session logon succeeded" -> LocalSessionManager 22 "shell start notification received"
#   - FSLogix operational events and the FSLogix profile log lines since -Since (B-14)
#   - SMB client state: Get-SmbConnection, Get-SmbMultichannelConnection (B-15)
#   - optional marker file in the user's profile (B-5/B-6): $Arg.Marker = write | read
#     write puts a random token in C:\Users\<user>\Documents\b-marker.txt (inside the mounted container)
#     and prints it; read prints the file so the two logs can be compared.
#   SCRIPT_ARGS="User=val-u001 SinceMinutes=30 Marker=write"
$ErrorActionPreference = 'Continue'
$u = $Arg.User; if (-not $u) { throw 'User= is required' }
$sinceMin = if ($Arg['SinceMinutes']) { [int]$Arg['SinceMinutes'] } else { 30 }
$since = (Get-Date).AddMinutes(-$sinceMin)
"host=$env:COMPUTERNAME user=$u now_utc=$((Get-Date).ToUniversalTime().ToString('o'))"

'=== session'; quser 2>&1 | Select-String -SimpleMatch $u
$sid = try { (New-Object System.Security.Principal.NTAccount("$($Cfg.NetBios)\$u")).Translate([System.Security.Principal.SecurityIdentifier]).Value } catch { $null }
"sid=$sid"

'=== profile'
$p = Get-CimInstance Win32_UserProfile | Where-Object SID -eq $sid
if ($p) {
    $temp = (($p.Status -band 1) -ne 0) -or ($p.LocalPath -like 'C:\Users\TEMP*')
    'LocalPath={0} Loaded={1} Status={2} Temporary={3}' -f $p.LocalPath, $p.Loaded, $p.Status, $temp
} else { 'no Win32_UserProfile for this SID' }

'=== profile disk'
Get-Disk | Where-Object { $_.BusType -eq 'File Backed Virtual' -or $_.Location -like '*.vhd*' } |
    ForEach-Object { 'disk {0} {1} MB bus={2} offline={3} location={4}' -f $_.Number, [math]::Round($_.Size / 1MB), $_.BusType, $_.IsOffline, $_.Location }
# A failed attach (B-8) leaves a normal local profile, so Temporary=False alone does not mean the profile is
# on the container; this line does.
'container_attached={0}' -f [bool](Get-Disk | Where-Object { $_.Location -like "*_$u\Profile_$u.vhd*" })

'=== logon timing (UTC)'
$rcm = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-TerminalServices-RemoteConnectionManager/Operational'; Id = 1149; StartTime = $since } -ErrorAction SilentlyContinue |
    Where-Object { $_.Properties[0].Value -eq $u }
$lsm = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-TerminalServices-LocalSessionManager/Operational'; Id = 21, 22, 23, 24, 25; StartTime = $since } -ErrorAction SilentlyContinue |
    Where-Object { $_.Properties[0].Value -like "*\$u" }
$ev = @($rcm) + @($lsm) | Where-Object { $_ } | Sort-Object TimeCreated
foreach ($e in $ev) { '{0:HH:mm:ss.fff} {1} {2}' -f $e.TimeCreated.ToUniversalTime(), $e.ProviderName.Split('-')[-1], $e.Id }
# One measurement per logon: the last 1149 and the first 22 after it.
$a = $rcm | Sort-Object TimeCreated | Select-Object -Last 1
if ($a) {
    $s = $lsm | Where-Object { $_.Id -eq 22 -and $_.TimeCreated -ge $a.TimeCreated } | Sort-Object TimeCreated | Select-Object -First 1
    if ($s) { 'logon_seconds(1149->22)={0:N3}' -f ($s.TimeCreated - $a.TimeCreated).TotalSeconds } else { 'logon_seconds(1149->22)=n/a (no shell start yet)' }
}

'=== FSLogix events'
Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-FSLogix-Apps/Operational'; StartTime = $since } -ErrorAction SilentlyContinue |
    Sort-Object TimeCreated | ForEach-Object { '{0:HH:mm:ss} {1} {2}' -f $_.TimeCreated.ToUniversalTime(), $_.Id, ($_.Message -split "`n")[0].Trim() }

# FSLogix writes one log file per day and stamps each line with the local time of day only, so lines are
# kept when their stamp is at or after the window start (the whole of today's file if the window starts
# on an earlier day).
$cut = if ($since.Date -lt (Get-Date).Date) { '00:00:00' } else { $since.ToString('HH:mm:ss') }
$fslog = Get-ChildItem 'C:\ProgramData\FSLogix\Logs\Profile\*.log', 'C:\ProgramData\FSLogix\Logs\ODFC\*.log' -ErrorAction SilentlyContinue | Where-Object LastWriteTime -ge (Get-Date).Date |
    ForEach-Object { Get-Content $_.FullName } | Where-Object { $_ -match '^\[(\d\d:\d\d:\d\d)' -and $Matches[1] -ge $cut }
'=== FSLogix profile log: errors and warnings since the window start'
$fslog | Where-Object { $_ -match '\[(ERROR|WARN)' }
'(end of errors and warnings)'
'=== FSLogix profile log: load and unload summary lines'
$fslog | Where-Object { $_ -match '===== (Begin|End) Session|LoadProfile|UnloadProfile|loadProfile time|unloadProfile time|[Ll]ock' } | Select-Object -Last 40

'=== domain controller in use (secure channel, F-7)'
nltest /sc_query:$($Cfg.Domain) 2>&1 | Select-String 'Trusted DC'
'=== SMB client connectivity events (disconnects and reconnects, B-9/B-10)'
Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-SmbClient/Connectivity'; StartTime = $since } -ErrorAction SilentlyContinue |
    Sort-Object TimeCreated | Select-Object -Last 30 |
    ForEach-Object { '{0:HH:mm:ss.fff} {1} {2}' -f $_.TimeCreated.ToUniversalTime(), $_.Id, ($_.Message -split "`n")[0].Trim() }
'=== SMB client'
Get-SmbConnection | Format-Table ServerName, ShareName, UserName, Dialect, Encrypted, Signed, NumOpens -AutoSize | Out-String -Width 200
Get-SmbMultichannelConnection | Format-Table ServerName, ClientIpAddress, ServerIpAddress, ClientRSSCapable -AutoSize | Out-String -Width 200

if ($Arg['Marker'] -and $p) {
    $f = Join-Path $p.LocalPath 'Documents\b-marker.txt'
    '=== marker ' + $Arg['Marker']
    if ($Arg['Marker'] -eq 'write') {
        $tok = [guid]::NewGuid().ToString(); New-Item -ItemType Directory -Force -Path (Split-Path $f) | Out-Null
        Set-Content -LiteralPath $f -Value "$tok $env:COMPUTERNAME $((Get-Date).ToUniversalTime().ToString('o'))"
    }
    if (Test-Path -LiteralPath $f) { 'marker: ' + (Get-Content -LiteralPath $f) } else { 'marker: (none)' }
}
