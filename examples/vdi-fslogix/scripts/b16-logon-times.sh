#!/usr/bin/env bash
# B-16. Signs one test user in to a session host N times over RDP (from load02, see
# scripts/remote/b/rdp-logon.ps1), and records per sign-in, from the session host's own logs:
#   logon_s     RemoteConnectionManager 1149 (authentication succeeded) -> LocalSessionManager 22 (shell
#               start), i.e. from the credentials being accepted to the desktop shell starting
#   fslogix_ms  FSLogix "loadProfile time" for that sign-in
#   status      FSLogix event 25 status (0 = existing container attached, 100 = container created)
# The VHDLocations the hosts use at the time is what is measured; set it first with fslogix-config.ps1.
#   scripts/b16-logon-times.sh <label> <user> <host> [count]
#   scripts/b16-logon-times.sh ontap-ca val-u001 rdsh01 10
# The first sign-in of a user creates the container (status 100); run it once as a warm-up and keep only
# status 0 rows for the statistics.
# Output: results/b/b16-<label>.csv and one evidence log per sign-in under results/logs/b/.
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"
label=${1:?label}; user=${2:?user}; host=${3:?host}; count=${4:-10}
case "$host" in rdsh01) logical=Rdsh01 ;; rdsh02) logical=Rdsh02 ;; *) echo "host must be rdsh01 or rdsh02" >&2; exit 2 ;; esac
mkdir -p "$ROOT/results/b" "$ROOT/results/logs/b"
csv="$ROOT/results/b/b16-$label.csv"
[ -f "$csv" ] || echo "label,run,utc,user,host,logon_s,fslogix_ms,status,container_attached" > "$csv"
for i in $(seq 1 "$count"); do
  ts=$(date -u +%Y%m%dT%H%M%SZ)
  SCRIPT_ARGS="User=$user Host=$host Seconds=120" ssm_run Load02 "$ROOT/scripts/remote/b/rdp-logon.ps1" "$ROOT/results/logs/b/b16-$label-$i-logon.log" >/dev/null || { echo "run $i: rdp-logon failed" >&2; exit 1; }
  sleep 75
  ev="$ROOT/results/logs/b/b16-$label-$i-evidence.log"
  SCRIPT_ARGS="User=$user SinceMinutes=2" ssm_run "$logical" "$ROOT/scripts/remote/b/evidence.ps1" "$ev" >/dev/null || { echo "run $i: evidence failed" >&2; exit 1; }
  logon=$(sed -n 's/^logon_seconds(1149->22)=//p' "$ev" | tail -1)
  ms=$(grep -o 'loadProfile time: [0-9]*' "$ev" | tail -1 | grep -o '[0-9]*$')
  st=$(grep -oE '^[0-9:]+ 25 Profile load: Status: [0-9]+' "$ev" | tail -1 | grep -oE '[0-9]+$')
  att=$(sed -n 's/^container_attached=//p' "$ev" | tail -1)
  logon=${logon%$'\r'}; ms=${ms%$'\r'}; st=${st%$'\r'}; att=${att%$'\r'}
  echo "$label,$i,$ts,$user,$host,${logon:-n/a},${ms:-n/a},${st:-n/a},${att:-n/a}" | tee -a "$csv"
  SCRIPT_ARGS="User=$user" ssm_run "$logical" "$ROOT/scripts/remote/b/session-logoff.ps1" "$ROOT/results/logs/b/b16-$label-$i-logoff.log" >/dev/null || { echo "run $i: logoff failed" >&2; exit 1; }
  sleep 30
done
echo "wrote $csv"
