# runs-on: Rdsh01 Rdsh02
# Step 80. Installs FSLogix (pinned release, SHA-256 and Authenticode signature checked) on the session
# hosts and adds the RDS SAL users val-u001..val-u004 to the local Remote Desktop Users group, so they can
# sign in over RDP for the B series. Profile settings (VHDLocations) are applied per test by
# scripts/remote/b/fslogix-config.ps1, not here. Idempotent.
# To move to another release, update both values from https://aka.ms/fslogix_download (it redirects to
# the versioned zip) and the release notes.
$ErrorActionPreference = 'Stop'
$url = 'https://download.microsoft.com/download/ae6d2014-e692-45fa-a88b-ee552567cdc1/FSLogix_26.08.zip'
$sha = '129E111D4ACF8502B9351E1CEC0C92212DCE8222AE5B8223163FBBEA518E857C'
$svc = Get-Service frxsvc -ErrorAction SilentlyContinue
if (-not $svc) {
    $dir = 'C:\Tools\FSLogix'; New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $zip = "$dir\FSLogix.zip"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
    $got = (Get-FileHash $zip -Algorithm SHA256).Hash
    if ($got -ne $sha) { Remove-Item $zip; throw "SHA-256 mismatch: $got" }
    Expand-Archive -Path $zip -DestinationPath $dir -Force
    $exe = "$dir\x64\Release\FSLogixAppsSetup.exe"
    $sig = Get-AuthenticodeSignature $exe
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Microsoft Corporation') { throw "signature check failed: $($sig.Status) $($sig.SignerCertificate.Subject)" }
    $p = Start-Process -FilePath $exe -ArgumentList '/install', '/quiet', '/norestart' -Wait -PassThru
    "FSLogixAppsSetup exit code: $($p.ExitCode) (0 = success, 3010 = success, restart needed)"
    if ($p.ExitCode -notin 0, 3010) { throw "FSLogix install failed: $($p.ExitCode)" }
}
foreach ($u in 'val-u001', 'val-u002', 'val-u003', 'val-u004') {
    $m = "$($Cfg.NetBios)\$u"
    if (-not (Get-LocalGroupMember -Group 'Remote Desktop Users' | Where-Object Name -eq $m)) { Add-LocalGroupMember -Group 'Remote Desktop Users' -Member $m }
}
$v = (Get-ItemProperty 'HKLM:\SOFTWARE\FSLogix\Apps' -ErrorAction SilentlyContinue).InstallVersion
"{0}: FSLogix {1}, service {2}, Remote Desktop Users: {3}" -f $env:COMPUTERNAME, $v, (Get-Service frxsvc).Status, ((Get-LocalGroupMember 'Remote Desktop Users' | ForEach-Object Name) -join ',')
