# ---- scripts/lib/run-as-user.ps1: prepended by ssm_run when a script has "# requires: run-as-user" ----
# SSM Run Command runs as SYSTEM, which acts on the network as the computer account. Operations that
# need a domain user's own rights over the network (creating a domain-based DFS namespace writes to AD
# and to the other namespace server) cannot use a WinRM loopback session, because its credentials do
# not pass a second hop. Invoke-AsUser runs a script once as a scheduled task with the user's password
# (a full logon), waits for it, returns its output, and removes the task and its files.
# The user must be a local administrator of this instance (RunLevel Highest) so it may log on as a batch job.
# In production, run such changes from an administration host as the administrator instead.
function Invoke-AsUser {
    [Diagnostics.CodeAnalysis.SuppressMessageAttribute('PSAvoidUsingUsernameAndPasswordParams', '',
        Justification = 'A scheduled task must be registered with the user name and password; there is no other way to run it as that user.')]
    [Diagnostics.CodeAnalysis.SuppressMessageAttribute('PSAvoidUsingPlainTextForPassword', '',
        Justification = 'The password is read from Secrets Manager at run time and passed straight to Register-ScheduledTask.')]
    param([string]$User, [string]$Password, [string]$Script, [int]$TimeoutSec = 600)
    $dir  = Join-Path $env:ProgramData ("$($Cfg.Prefix)-jobs")
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $id   = [guid]::NewGuid().ToString('N').Substring(0, 12)
    $job  = Join-Path $dir "job-$id.ps1"; $log = Join-Path $dir "job-$id.log"; $done = Join-Path $dir "job-$id.done"
    $cfgJson = ($Cfg | ConvertTo-Json -Compress).Replace("'", "''")
    @"
`$ErrorActionPreference = 'Stop'
`$Cfg = '$cfgJson' | ConvertFrom-Json
try {
$Script
} catch { "ERROR: `$_" } finally { Set-Content -Path '$done' -Value 'done' }
"@ | Set-Content -Path $job -Encoding UTF8
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -Command `"& '$job' *> '$log'`""
    $task = "$($Cfg.Prefix)-job-$id"
    Register-ScheduledTask -TaskName $task -Action $action -User $User -Password $Password -RunLevel Highest | Out-Null
    try {
        Start-ScheduledTask -TaskName $task
        $deadline = (Get-Date).AddSeconds($TimeoutSec)
        $timedOut = $false
        while (-not (Test-Path $done)) {
            if ((Get-Date) -gt $deadline) { $timedOut = $true; break }
            Start-Sleep -Seconds 3
        }
        Start-Sleep -Seconds 2
        # Print what the job wrote so far even when it timed out, so the step that hung is visible.
        Get-Content -Path $log -ErrorAction SilentlyContinue
        if ($timedOut) {
            Stop-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
            throw "Invoke-AsUser: timed out after $TimeoutSec s ($task); output so far is above"
        }
    } finally {
        Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
        Remove-Item -Path $job, $log, $done -Force -ErrorAction SilentlyContinue
    }
}
# ---- end of run-as-user.ps1 ----
