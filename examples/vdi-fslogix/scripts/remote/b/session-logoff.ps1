# B series. Runs on a session host. Signs out the RDP session of $Arg.User (FSLogix detaches the container
# at sign-out). Prints the sessions before and after.
$ErrorActionPreference = 'Continue'
$lines = quser 2>$null
$lines
$row = $lines | Where-Object { $_ -match "^\s*>?$($Arg.User)\s" }
if ($row) { $id = ($row -split '\s+' | Where-Object { $_ -match '^\d+$' } | Select-Object -First 1); logoff $id; "signed out $($Arg.User) (session $id)"; Start-Sleep -Seconds 10 }
else { "no session for $($Arg.User)" }
quser 2>$null
