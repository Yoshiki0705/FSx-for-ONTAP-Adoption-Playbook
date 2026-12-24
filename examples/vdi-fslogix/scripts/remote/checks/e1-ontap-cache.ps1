# requires: ontap-rest
# E-1 (read only). Runs on Mgmt01. Records the ONTAP-side state that affects read caching: nodes and
# their model, aggregates (block storage, hybrid/cache fields), and the Flash Cache view of the CLI.
# Nothing is changed (the plan does not re-measure with the cache disabled).
$ErrorActionPreference = 'Continue'
function Get-OntapOrError($p) { try { Ontap GET $p } catch { "ERR $p : " + $_.ErrorDetails.Message.Split("`n")[2] } }
'=== nodes'
$n = Get-OntapOrError '/api/cluster/nodes?fields=name,model,controller'
if ($n -is [string]) { $n } else { $n.records | ForEach-Object { 'node {0} model={1} memory={2} flash_cache={3}' -f $_.name, $_.model, $_.controller.memory_size, ($_.controller.flash_cache | ConvertTo-Json -Compress) } }
'=== aggregates'
(Get-OntapOrError '/api/storage/aggregates?fields=name,block_storage.primary,block_storage.hybrid_cache,space.block_storage.size').records | ConvertTo-Json -Depth 5
'=== CLI: system controller flash-cache'
$fc = Get-OntapOrError '/api/private/cli/system/controller/flash-cache'
if ($fc -is [string]) { $fc } else { $fc.records | ConvertTo-Json -Depth 4 -Compress; 'num_records=' + $fc.num_records }
