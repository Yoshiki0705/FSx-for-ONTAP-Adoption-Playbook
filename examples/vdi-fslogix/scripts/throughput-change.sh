#!/usr/bin/env bash
# Changes the throughput capacity of both file systems to the same value while the I/O probes run, and
# records how each service behaved (F-1 / F-2 I/O-level observation, and the E-4 / E-5 prerequisite).
#   scripts/throughput-change.sh <MBps>
# Steps: start the probes on Load02 -> update-file-system on both (at the same time) -> poll the
# administrative actions until both finish -> wait 5 minutes -> stop the probes -> fetch the probe logs.
# Charges change to the new throughput from the moment AWS applies it. AWS documents the throughput
# change as the way to test failover on both services (FSx for ONTAP and FSx for Windows user guides).
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"
# Run from nohup/background with stdin detached: the AWS CLI aborted with "init_sys_streams: Bad file
# descriptor" when the background job had no stdin.
exec </dev/null
mbps="${1:?usage: throughput-change.sh <MBps>}"
ontap_fs=$(out 03-fsx-ontap FileSystemId); win_fs=$(out 04-fsx-windows FileSystemId)
dir="$ROOT/results/logs/f/throughput-$mbps-$(date -u +%Y%m%dT%H%M%SZ)"; mkdir -p "$dir"
echo "before: ontap=$(aws fsx describe-file-systems --file-system-ids "$ontap_fs" --query 'FileSystems[0].OntapConfiguration.ThroughputCapacity' --output text) windows=$(aws fsx describe-file-systems --file-system-ids "$win_fs" --query 'FileSystems[0].WindowsConfiguration.ThroughputCapacity' --output text)" | tee "$dir/summary.txt"
SCRIPT_ARGS="Seconds=7200" ssm_run Load02 "$ROOT/scripts/remote/checks/f-io-probe.ps1" "$dir/probe-start.log" >/dev/null
grep started "$dir/probe-start.log"
sleep 60   # one minute of baseline before the change
echo "request at $(date -u +%FT%TZ)" | tee -a "$dir/summary.txt"
aws fsx update-file-system --file-system-id "$ontap_fs" --ontap-configuration "ThroughputCapacity=$mbps" --query 'FileSystem.AdministrativeActions[0].[AdministrativeActionType,Status]' --output text | tee -a "$dir/summary.txt"
aws fsx update-file-system --file-system-id "$win_fs" --windows-configuration "ThroughputCapacity=$mbps" --query 'FileSystem.AdministrativeActions[0].[AdministrativeActionType,Status]' --output text | tee -a "$dir/summary.txt"
while :; do
  sleep 60
  o=$(aws fsx describe-file-systems --file-system-ids "$ontap_fs" --query "FileSystems[0].AdministrativeActions[?AdministrativeActionType=='FILE_SYSTEM_UPDATE'] | [-1].Status" --output text)
  w=$(aws fsx describe-file-systems --file-system-ids "$win_fs" --query "FileSystems[0].AdministrativeActions[?AdministrativeActionType=='FILE_SYSTEM_UPDATE'] | [-1].Status" --output text)
  echo "$(date -u +%T) ontap=$o windows=$w" | tee -a "$dir/progress.txt"
  case "$o$w" in *PENDING*|*IN_PROGRESS*|*UPDATED_OPTIMIZING*) ;; *) break ;; esac
done
for fs in "$ontap_fs" "$win_fs"; do
  aws fsx describe-file-systems --file-system-ids "$fs" --output json \
    --query 'FileSystems[0].{type:FileSystemType,actions:AdministrativeActions[].{type:AdministrativeActionType,status:Status,requested:RequestTime,target:TargetFileSystemValues.OntapConfiguration.ThroughputCapacity || TargetFileSystemValues.WindowsConfiguration.ThroughputCapacity}}' \
    >> "$dir/actions.json"
done
sleep 300
SCRIPT_ARGS="Stop=1" ssm_run Load02 "$ROOT/scripts/remote/checks/f-io-probe.ps1" "$dir/probe-stop.log" >/dev/null
tmp=$(mktemp); cat > "$tmp.ps1" <<'EOF'
Get-ChildItem "C:\ProgramData\$($Cfg.Prefix)-probe\*.log" | ForEach-Object { "=== $($_.Name)"; Get-Content $_.FullName }
EOF
ssm_run Load02 "$tmp.ps1" "$dir/probe-logs.txt" >/dev/null; rm -f "$tmp" "$tmp.ps1"
python3 "$ROOT/scripts/probe_gaps.py" "$dir/probe-logs.txt" | tee -a "$dir/summary.txt"
echo "logs: ${dir#"$ROOT"/}"
