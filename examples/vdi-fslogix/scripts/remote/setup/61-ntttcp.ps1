# runs-on: Load01 Load02
# Step 61. Installs Microsoft NTttcp (pinned release; the SHA-256 below was computed from the release
# binary because GitHub publishes no digest for it) to C:\Tools\ntttcp, for the E-2 network test.
$ErrorActionPreference = 'Stop'
$url = 'https://github.com/microsoft/ntttcp/releases/download/v5.40/ntttcp.exe'
$sha = 'F66561D09AF91305412FD60CA4B28D57C7B650035D3C1EDCC00A57B079E2247E'
$exe = 'C:\Tools\ntttcp\ntttcp.exe'
if (-not (Test-Path $exe)) {
    New-Item -ItemType Directory -Force -Path (Split-Path $exe) | Out-Null
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $url -OutFile "$exe.tmp" -UseBasicParsing
    $got = (Get-FileHash "$exe.tmp" -Algorithm SHA256).Hash
    if ($got -ne $sha) { Remove-Item "$exe.tmp"; throw "SHA-256 mismatch: $got" }
    Move-Item "$exe.tmp" $exe
}
"{0}: ntttcp {1}" -f $env:COMPUTERNAME, (Get-Item $exe).VersionInfo.FileVersion
