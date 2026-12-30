#!/usr/bin/env bash
# Re-measurement M4: the same 8 DiskSpd tests on both services under four SMB protection conditions, in the order
# enc -> sign -> none -> enc2 (enc2 repeats enc as a control for drift over the run).
#   ENV_FILE=config/env.existing-vpc scripts/remeasure-m4.sh            all four conditions
#   ENV_FILE=config/env.existing-vpc scripts/remeasure-m4.sh sign none  only the named ones
# For each condition it applies the server settings (post-deploy steps 25 and 35) and the client setting
# (checks/e7-client-signing.ps1), restarts Load01 so new SMB sessions are negotiated, reads Get-SmbConnection
# from Load01, and measures ONLY when both servers show the expected Signed/Encrypted pair. Any mismatch or
# failed step stops the run (exit 1). After each DiskSpd job it reads the job's own smb-connection lines from
# progress.log and checks them again, so the recorded state is the state the tests ran under.
# Results: results/perf/<run-id>/ and results/logs/m4r/m4.log (one line per step).
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"
exec </dev/null
set -u
LOG="$ROOT/results/logs/m4r/m4.log"; mkdir -p "$(dirname "$LOG")"
say() { echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }
die() { say "STOP: $*"; exit 1; }
ONLY="rw4k,rr8k,sw64k,sr1m,sw1m,mix70,mix70-cached,multi20"
SVM_DNS="$(stack_param 03b-ontap-svm SvmNetBiosName).$(out 02-directory DomainName)"
WIN_FS=$(out 04-fsx-windows FileSystemId)
WIN_DNS=$(aws fsx describe-file-systems --file-system-ids "$WIN_FS" --query 'FileSystems[0].DNSName' --output text)
[ -n "$WIN_DNS" ] && [ "$SVM_DNS" != "." ] || die "could not read the server names"
LOAD_ID=$(instance_id Load01)

# condition -> ONTAP encryption, Windows EncryptData, client RequireSecuritySignature, expected "signed/encrypted"
spec() {
  case "$1" in
    enc|enc2) echo "true true 1 False/True" ;;
    sign)     echo "false false 1 True/False" ;;
    none)     echo "false false 0 False/False" ;;
    *) die "unknown condition $1" ;;
  esac
}
restart_load() {
  aws ec2 reboot-instances --instance-ids "$LOAD_ID" || die "reboot failed"
  sleep 90
  for _ in $(seq 1 40); do
    [ "$(aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$LOAD_ID" --query 'InstanceInformationList[0].PingStatus' --output text)" = Online ] && { sleep 45; return 0; }
    sleep 15
  done
  die "Load01 did not come back to SSM"
}
check_conn() { # check_conn <condition> <expected signed/encrypted>
  local f="$ROOT/results/logs/m4r/conn-$1.log" s got
  SCRIPT_ARGS="Servers=$SVM_DNS,$WIN_DNS" ssm_run Load01 "$ROOT/scripts/remote/checks/m1-smb-connection.ps1" "$f" >/dev/null || die "connection check failed ($f)"
  for s in "$SVM_DNS" "$WIN_DNS"; do
    got=$(grep -iE "^${s%%.*}[^ ]* +IPC\\$" "$f" | head -1 | tr -d '\r' | awk '{print $(NF-1)"/"$NF}')
    say "$1: $s IPC$ signed/encrypted=$got (expected $2)"
    [ "$got" = "$2" ] || die "$1: $s negotiated $got, expected $2"
  done
}
run_perf() { # run_perf <condition> <service> <rep>
  local out rid st
  out=$("$ROOT/scripts/perf.sh" start "$2" "$3" 120 30 "$ONLY" 2>&1) || die "$1 $2: start failed: $out"
  rid=$(echo "$out" | sed -n 's/^run-id: //p'); [ -n "$rid" ] || die "$1 $2: no run id"
  say "$1 $2: started $rid"
  for _ in $(seq 1 120); do sleep 30; st=$("$ROOT/scripts/perf.sh" status "$rid" 2>/dev/null); echo "$st" | grep -q " done" && break; done
  echo "$st" | grep -q " done" || die "$1 $2: did not finish"
  "$ROOT/scripts/perf.sh" fetch "$rid" >/dev/null
  grep -h "smb-connection" "$ROOT/results/perf/$rid/progress.log" | sed "s/^/  /" | tee -a "$LOG"
  local want; want=$(spec "$1" | awk '{print $4}')
  grep -h "smb-connection" "$ROOT/results/perf/$rid/progress.log" | tr -d '\r' | grep -q "signed=${want%/*} encrypted=${want#*/}" \
    || die "$1 $2: the job's own session was not $want"
  say "$1 $2: done $rid"
}
conds=("$@"); [ "${#conds[@]}" -gt 0 ] || conds=(enc sign none enc2)
rep=60
for c in "${conds[@]}"; do
  read -r onc winc csign want <<<"$(spec "$c")"
  rep=$((rep + 1))
  say "== $c: ONTAP smb_encryption=$onc, Windows EncryptData=$winc, client RequireSecuritySignature=$csign"
  ONTAP_SMB_ENCRYPTION=$onc "$ROOT/scripts/post-deploy.sh" 25 >>"$LOG" 2>&1 || die "$c: step 25 failed"
  WINDOWS_ENCRYPT_DATA=$winc "$ROOT/scripts/post-deploy.sh" 35 >>"$LOG" 2>&1 || die "$c: step 35 failed"
  grep -q "skipped" <(tail -4 "$LOG") && die "$c: a settings step was skipped"
  if [ "$csign" = 1 ]; then args="Restore=1"; else args=""; fi
  SCRIPT_ARGS="$args" ssm_run Load01 "$ROOT/scripts/remote/checks/e7-client-signing.ps1" "$ROOT/results/logs/m4r/e7-$c.log" >/dev/null || die "$c: client setting failed"
  say "$c: client $(grep -h RequireSecuritySignature "$ROOT/results/logs/m4r/e7-$c.log" | head -1)"
  restart_load
  check_conn "$c" "$want"
  run_perf "$c" ontap "$rep"
  run_perf "$c" windows "$rep"
done
say "M4-DONE"
