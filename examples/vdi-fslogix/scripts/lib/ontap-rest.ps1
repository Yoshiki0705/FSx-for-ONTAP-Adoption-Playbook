# ---- scripts/lib/ontap-rest.ps1: prepended by ssm_run when a script has "# requires: ontap-rest" ----
# Calls the ONTAP REST API on the file system management endpoint ($Cfg.OntapMgmt) as fsxadmin.
# The SVM management LIF rejects fsxadmin, so the file system endpoint is used.
# The endpoint presents a certificate the Windows trust store does not chain, so certificate checks are
# skipped for this session only (Windows PowerShell 5.1 has no -SkipCertificateCheck). The traffic stays
# inside the VPC. Replace this with a trusted certificate before using the pattern in production.
Add-Type @"
using System.Net; using System.Security.Cryptography.X509Certificates;
public class TrustAll : ICertificatePolicy { public bool CheckValidationResult(ServicePoint s, X509Certificate c, WebRequest r, int p) { return true; } }
"@
[System.Net.ServicePointManager]::CertificatePolicy = New-Object TrustAll
[System.Net.ServicePointManager]::SecurityProtocol = [System.Net.SecurityProtocolType]::Tls12
$OntapPw  = ((Get-SECSecretValue -SecretId $Cfg.SecretFsxAdmin -Region $Cfg.Region).SecretString | ConvertFrom-Json).password
$OntapHdr = @{ Authorization = 'Basic ' + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("fsxadmin:$OntapPw")); 'Content-Type' = 'application/json' }
Remove-Variable OntapPw
function Ontap($method, $path, $body) {
    $uri = "https://$($Cfg.OntapMgmt)$path"
    if ($body) { Invoke-RestMethod -Method $method -Uri $uri -Headers $OntapHdr -Body ($body | ConvertTo-Json -Depth 6) -TimeoutSec 60 }
    else       { Invoke-RestMethod -Method $method -Uri $uri -Headers $OntapHdr -TimeoutSec 60 }
}
function SvmUuid { (Ontap GET "/api/svm/svms?name=$($Cfg.SvmName)").records[0].uuid }
# ---- end of ontap-rest.ps1 ----
