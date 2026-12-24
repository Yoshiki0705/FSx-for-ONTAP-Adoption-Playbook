# runs-on: Load01 Load02 Rdsh01 Rdsh02
# Step 60. Installs Microsoft DiskSpd (pinned release, SHA-256 checked) to C:\Tools\DiskSpd on the load
# clients and session hosts, for the D1 and E series. Downloads from GitHub through the NAT gateway.
# To move to another release, update both values from https://github.com/microsoft/diskspd/releases.
$ErrorActionPreference = 'Stop'
$url = 'https://github.com/microsoft/diskspd/releases/download/v2.3/DiskSpd.ZIP'
$sha = '18609981E8B04B4F645F1FD182AD0541615FE71722DE36A9A933C54F747218A3'
$dir = 'C:\Tools\DiskSpd'; $exe = "$dir\amd64\diskspd.exe"
if (-not (Test-Path $exe)) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $zip = "$dir\DiskSpd.zip"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
    $got = (Get-FileHash $zip -Algorithm SHA256).Hash
    if ($got -ne $sha) { Remove-Item $zip; throw "SHA-256 mismatch: $got" }
    Expand-Archive -Path $zip -DestinationPath $dir -Force
    Remove-Item $zip
}
"{0}: {1}" -f $env:COMPUTERNAME, ((& $exe 2>&1 | Select-String -Pattern 'version' | Select-Object -First 1).Line)
