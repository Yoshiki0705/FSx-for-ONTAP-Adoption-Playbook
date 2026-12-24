# requires: ontap-rest
# Step 25. Runs on Mgmt01. Sets SMB encryption and SMB Multichannel on the SVM from config/env
# (ONTAP_SMB_ENCRYPTION, ONTAP_MULTICHANNEL) and reads the values back.
# smb_encryption=true makes the SVM require encryption on every session (ONTAP CLI:
# vserver cifs security modify -is-smb-encryption-required true). Both settings apply to new sessions
# only, so reconnect clients (sign out, or reboot) after changing them.
$ErrorActionPreference = 'Stop'
$uuid = SvmUuid
Ontap PATCH "/api/protocols/cifs/services/${uuid}" @{ security = @{ smb_encryption = $Cfg.OntapSmbEncryption }; options = @{ multichannel = $Cfg.OntapMultichannel } } | Out-Null
Start-Sleep -Seconds 5
$svc = Ontap GET "/api/protocols/cifs/services/${uuid}?fields=security,options"
"smb_encryption={0} smb_signing={1} multichannel={2}" -f $svc.security.smb_encryption, $svc.security.smb_signing, $svc.options.multichannel
"advertised_kdc_encryptions=" + ($svc.security.advertised_kdc_encryptions -join ',')
