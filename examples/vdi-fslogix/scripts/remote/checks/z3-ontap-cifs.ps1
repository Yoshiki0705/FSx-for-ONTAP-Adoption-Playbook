# requires: ontap-rest
# Z-3 (read only). Runs on Mgmt01. Prints the SVM's CIFS service settings and its current SMB sessions.
$ErrorActionPreference = 'Stop'
"=== cifs service"
Ontap GET "/api/protocols/cifs/services?svm.name=$($Cfg.SvmName)&fields=options,security,name" | ConvertTo-Json -Depth 6
"=== cifs sessions"
Ontap GET "/api/protocols/cifs/sessions?svm.name=$($Cfg.SvmName)&fields=client_ip,user,protocol,authentication,smb_signing,smb_encryption,continuously_available,connection_count,large_mtu,volumes" | ConvertTo-Json -Depth 6
