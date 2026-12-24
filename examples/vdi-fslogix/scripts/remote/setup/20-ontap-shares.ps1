# requires: ontap-rest
# Step 20. Runs on Mgmt01. Creates the SMB shares on the SVM ($Cfg.SvmName) through the ONTAP REST API
# and prints the ONTAP version, the shares and the CIFS service settings. Idempotent.
# The volumes come from the 03b stack (junction paths /v_*). New ONTAP shares get Everyone:Full Control
# at share level, so access is governed by the NTFS ACLs (step 40).
$ErrorActionPreference = 'Stop'
"ONTAP version: " + (Ontap GET '/api/cluster?fields=version').version.full
$shares = @(
    @{ name = 'profiles';    path = '/v_prof';    ca = $false },
    @{ name = 'profiles_ca'; path = '/v_prof_ca'; ca = $true  },
    @{ name = 'odfc';        path = '/v_odfc';    ca = $false },
    @{ name = 'home1';       path = '/v_home1';   ca = $false },
    @{ name = 'home2';       path = '/v_home2';   ca = $false },
    @{ name = 'perf';        path = '/v_perf';    ca = $false }
)
$existing = (Ontap GET "/api/protocols/cifs/shares?svm.name=$($Cfg.SvmName)&fields=name").records.name
foreach ($s in $shares) {
    if ($existing -contains $s.name) { "exists: " + $s.name; continue }
    Ontap POST '/api/protocols/cifs/shares' @{ svm = @{ name = $Cfg.SvmName }; name = $s.name; path = $s.path; continuously_available = $s.ca } | Out-Null
    "created: " + $s.name + " ca=" + $s.ca
}
(Ontap GET "/api/protocols/cifs/shares?svm.name=$($Cfg.SvmName)&fields=name,path,continuously_available,oplocks,encryption,access_based_enumeration,offline_files").records |
    ForEach-Object { "{0} {1} ca={2} oplocks={3} enc={4} abe={5} offline={6}" -f $_.name, $_.path, $_.continuously_available, $_.oplocks, $_.encryption, $_.access_based_enumeration, $_.offline_files }
