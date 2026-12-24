# A-11 / A-14. Runs on a second client (Rdsh01). Clears its DFS referral cache, opens
# \\<domain>\dfs\home\data, and prints which server answered and how many items it lists.
$ErrorActionPreference = 'Continue'
dfsutil cache referral flush | Out-Null
$t = (Get-Date).ToUniversalTime().ToString('o')
$n = (Get-ChildItem "\\$($Cfg.Domain)\dfs\home\data" -Recurse -Force -ErrorAction Continue).Count
"$t items=$n"
Get-SmbConnection | Where-Object ShareName -eq 'home2' | ForEach-Object { "connected to: $($_.ServerName)" }
dfsutil cache referral | Select-String -Pattern 'home2' | ForEach-Object { $_.Line.Trim() }
