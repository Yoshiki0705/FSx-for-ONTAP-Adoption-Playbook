# Z-1 / Z-2 / Z-3. Runs on a client (Rdsh01, Rdsh02, Load01 or Load02) as SYSTEM, so SMB uses the computer account and klist shows
# the computer account's service tickets. Reads only; changes nothing on the file systems.
$ErrorActionPreference = 'Continue'
$servers = @($Cfg.SvmSmb, $Cfg.WinDns)
"=== OS"; (Get-CimInstance Win32_OperatingSystem) | ForEach-Object { "$($_.Caption) $($_.Version)" }
"=== Z-2 SMB client configuration"
Get-SmbClientConfiguration | Select-Object RequireSecuritySignature, EnableSecuritySignature, EnableMultiChannel, EncryptionCiphers, SigningCiphers | Format-List | Out-String -Width 200
"=== Kerberos client policy (SupportedEncryptionTypes; empty = OS default)"
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System\Kerberos\Parameters' -ErrorAction SilentlyContinue | Select-Object SupportedEncryptionTypes | Format-List | Out-String
klist -li 0x3e7 purge | Out-Null
foreach ($s in $servers) {
    "=== access \\$s\perf"
    Get-ChildItem "\\$s\perf" -ErrorAction Continue | Measure-Object | ForEach-Object { "items=$($_.Count)" }
}
"=== Z-1 klist (computer account)"
klist -li 0x3e7 | Out-String -Width 200
"=== SMB connections"
Get-SmbConnection | Select-Object ServerName, ShareName, Dialect, Signed, Encrypted, NumOpens | Format-Table -AutoSize | Out-String -Width 200
"=== Z-3 multichannel connections"
Get-SmbMultichannelConnection | Format-Table -AutoSize | Out-String -Width 200
"=== Z-1 computer objects msDS-SupportedEncryptionTypes"
$root = [ADSI]'LDAP://RootDSE'
$searcher = New-Object DirectoryServices.DirectorySearcher([ADSI]"LDAP://$($root.defaultNamingContext)")
$svmCn = $Cfg.SvmSmb.Split('.')[0]
$searcher.Filter = "(&(objectClass=computer)(|(cn=$svmCn)(cn=AMZNFSX*)))"
foreach ($p in 'cn','msDS-SupportedEncryptionTypes','servicePrincipalName','operatingSystem') { [void]$searcher.PropertiesToLoad.Add($p) }
$searcher.FindAll() | ForEach-Object {
    "{0} encTypes={1} os={2} spn={3}" -f $_.Properties['cn'][0], ($_.Properties['msds-supportedencryptiontypes'] -join ''), ($_.Properties['operatingsystem'] -join ''), ($_.Properties['serviceprincipalname'] -join ';')
}
