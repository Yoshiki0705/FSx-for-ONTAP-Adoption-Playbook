# Step 30. Runs on Mgmt01. Creates the same six shares on FSx for Windows File Server as step 20 does on
# requires: secure-string
# ONTAP. Folders are made through the D$ administrative share; shares through the FSx remote
# administration endpoint ($Cfg.WinPs, configuration FSxRemoteAdmin). Idempotent.
# Two behaviours of that endpoint shape this script:
#   - It runs in restricted language mode: one FSx cmdlet per script block, and values come in through
#     $Using: variables.
#   - New-FSxSmbShare asks for a credential when -Credential is missing. SSM Run Command is
#     non-interactive, so the prompt fails with "Windows PowerShell is in NonInteractive mode".
$ErrorActionPreference = 'Stop'
$admin = (Get-SECSecretValue -SecretId $Cfg.SecretDirAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json
$cred  = New-Object System.Management.Automation.PSCredential("$($Cfg.NetBios)\Admin", (ConvertTo-SecureValue $admin.password))
$remote = @{ ComputerName = $Cfg.WinPs; ConfigurationName = 'FSxRemoteAdmin'; Credential = $cred }
$shares = @(
    @{ n = 'profiles';    ca = $false }, @{ n = 'profiles_ca'; ca = $true  },
    @{ n = 'odfc';        ca = $false }, @{ n = 'home1';       ca = $false },
    @{ n = 'home2';       ca = $false }, @{ n = 'perf';        ca = $false }
)
New-PSDrive -Name W -PSProvider FileSystem -Root "\\$($Cfg.WinDns)\D$" -Credential $cred | Out-Null
foreach ($s in $shares) {
    $folder = "W:\share\$($s.n)"
    if (-not (Test-Path $folder)) { New-Item -ItemType Directory -Path $folder | Out-Null; "folder created: $($s.n)" }
}
Remove-PSDrive W
$existing = Invoke-Command @remote -ScriptBlock { Get-FSxSmbShare } | ForEach-Object { $_.Name }
foreach ($s in $shares) {
    if ($existing -contains $s.n) { "exists: $($s.n)"; continue }
    $n = $s.n; $p = "D:\share\$($s.n)"; $ca = $s.ca
    Invoke-Command @remote -ScriptBlock {
        New-FSxSmbShare -Name $Using:n -Path $Using:p -Description 'validation' -ContinuouslyAvailable $Using:ca -Credential $Using:cred
    } | Out-Null
    "created: $($s.n) ca=$($s.ca)"
}
Invoke-Command @remote -ScriptBlock { Get-FSxSmbShare } |
    Where-Object { $_.Name -in 'profiles','profiles_ca','odfc','home1','home2','perf' } |
    ForEach-Object { "{0} {1} ca={2} enc={3} abe={4}" -f $_.Name, $_.Path, $_.ContinuouslyAvailable, $_.EncryptData, $_.FolderEnumerationMode }
