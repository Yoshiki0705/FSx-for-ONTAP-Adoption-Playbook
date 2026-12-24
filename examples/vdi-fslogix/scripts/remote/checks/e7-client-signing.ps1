# E-7. Runs on the load client (Load01). Windows Server 2025 requires SMB signing on outbound
# connections by default, so a connection is signed even when neither server requires it. For the
# "no signing" case this sets the client back to not requiring it (Set-SmbClientConfiguration
# -RequireSecuritySignature $false); $Arg['Restore'] = 1 sets the Windows Server 2025 default ($true).
# Applies to new connections only: restart the client afterwards. Whether a connection is then signed
# also depends on the server (FSx for Windows exposes no server-side signing setting).
$ErrorActionPreference = 'Stop'
$restore = [bool]$Arg['Restore']
Set-SmbClientConfiguration -RequireSecuritySignature $restore -Confirm:$false
$c = Get-SmbClientConfiguration
"$env:COMPUTERNAME RequireSecuritySignature=$($c.RequireSecuritySignature) EnableSecuritySignature=$($c.EnableSecuritySignature)"
