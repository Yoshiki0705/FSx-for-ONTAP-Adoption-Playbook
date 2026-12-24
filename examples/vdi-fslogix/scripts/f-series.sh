#!/usr/bin/env bash
# F series with FSLogix sessions signed in. Same rules as b-series.sh: users val-u001..val-u004 only, at
# most 2 sessions, RDP from load02. Every fault here is taken back by the script itself.
#   scripts/f-series.sh <phase> [ontap|windows]
#   f1f2     F-1/F-2/F-9: rdsh01 uses FSx for ONTAP, rdsh02 FSx for Windows (profiles_ca); one user on
#            each runs the in-session workload while scripts/throughput-change.sh <MBps> (default 256)
#            changes both file systems; then both sign out and back in (F-9)
#   f4 <svc> F-4: the user PC (load02) restarts while the user's session stays on rdsh01; reconnects
#   f5 <svc> F-5: rdsh01 is stopped hard (EC2 stop --force) with the user signed in; how long until the
#            same user can attach the container on rdsh02; rdsh01 is started again
#   f5crash <svc> F-5 as a crash: the same, but rdsh01 is stopped by a bug check from
#            aws ec2 send-diagnostic-interrupt (b/nmi-crash-setup.ps1 first); "stop --force" shut the OS
#            down cleanly, so f5 measures a clean stop
#   f6       F-6: dfsn01 (a namespace server) is stopped for 5 minutes while load01 probes the namespace
#   f7 <svc> F-7: rdsh02 cannot reach one domain controller for 5 minutes (b/fault.ps1 Kind=dc); a signed-in
#            user keeps working and a second user signs in during the fault
#   f8 <svc> F-8: the same with DNS broken on rdsh02 for 3 minutes (Kind=dns)
#   f10      F-10: read-only check of every container on both services (all users signed out)
# Logs: results/logs/f/<phase>-<svc>/; summary lines in results/f/summary.txt.
# shellcheck disable=SC2086 # intentional: `set -- $x` splits a "host user service" string into positional parameters
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"
exec </dev/null
ph=${1:?phase}; svc=${2:-both}
domain=$(out 02-directory DomainName)
ontap_ca="\\\\$(stack_param 03b-ontap-svm SvmNetBiosName).$domain\\profiles_ca"
win_ca="\\\\$(aws fsx describe-file-systems --file-system-ids "$(out 04-fsx-windows FileSystemId)" --query 'FileSystems[0].DNSName' --output text)\\profiles_ca"
case "$svc" in ontap) CA=$ontap_ca ;; windows) CA=$win_ca ;; both) CA="" ;; dev) CA="\\\\dfsn02.$domain\\fslogix-dev" ;; *) echo "ontap|windows" >&2; exit 2 ;; esac
L="$ROOT/results/logs/f/$ph-$svc"; mkdir -p "$L" "$ROOT/results/f"; S="$ROOT/results/f/summary.txt"
say() { echo "$(date -u +%FT%TZ) [$ph $svc] $*" | tee -a "$S"; }
run() { local lg="$L/$3.log"; if ! SCRIPT_ARGS="${4:-}" ssm_run "$1" "$ROOT/scripts/remote/$2" "$lg" >/dev/null 2>&1; then say "FAILED $3 (see $lg)"; return 1; fi; }
pick() { grep -E "$2" "$L/$1.log" | head -"${3:-20}"; }
logon()  { run Load02 b/rdp-logon.ps1 "$1" "User=$2 Host=$3 Seconds=${4:-3600}"; }
logoff() { run "$2" b/session-logoff.ps1 "$1" "User=$3"; }
ev()     { run "$2" b/evidence.ps1 "$1" "User=$3 SinceMinutes=${4:-3} ${5:-}"; }
cfg1()   { run "$1" b/fslogix-config.ps1 "$2" "Location=$3 Odfc=0"; }
key='container_attached|Temporary=|logon_seconds|loadProfile time|^marker|ERROR|Trusted DC|^[0-9:]+ (25|26|31|41|57) | (rdp-tcp|Disc)'
wait_ssm() { # wait_ssm <logical>: running, and an SSM ping newer than this call (PingStatus alone can
  # still say Online for a while after the instance stopped)
  local id since; id=$(instance_id "$1"); since=$(date -u +%s)
  aws ec2 wait instance-running --instance-ids "$id"
  for _ in $(seq 1 60); do
    local p; p=$(aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$id" --query 'InstanceInformationList[0].LastPingDateTime' --output text 2>/dev/null)
    if [ -n "$p" ] && [ "$p" != None ] && [ "$(python3 -c "import sys,datetime;print(int(datetime.datetime.fromisoformat(sys.argv[1]).timestamp()))" "$p")" -gt "$since" ]; then return 0; fi
    sleep 15
  done; say "$1 did not come back to SSM in 15 min"; return 1
}
say "start"
case "$ph" in
f1f2)
  cfg1 Rdsh01 cfg-h1 "$ontap_ca"; cfg1 Rdsh02 cfg-h2 "$win_ca"
  logon logon-u001 val-u001 rdsh01 9000; logon logon-u002 val-u002 rdsh02 9000; sleep 80
  run Rdsh01 b/user-workload.ps1 wl-u001 "User=val-u001 Minutes=120 Interval=2 Reset=1"
  run Rdsh02 b/user-workload.ps1 wl-u002 "User=val-u002 Minutes=120 Interval=2 Reset=1"
  sleep 60
  bash "$ROOT/scripts/throughput-change.sh" "${3:-256}" > "$L/throughput-change.log" 2>&1; tail -12 "$L/throughput-change.log" | tee -a "$S"
  for x in "Rdsh01 val-u001 ontap" "Rdsh02 val-u002 windows"; do set -- $x
    ev "after-$2" "$1" "$2" 150; pick "after-$2" "$key|lost|re-established" 40 | sed "s/^/$3 /" | tee -a "$S"
    run "$1" b/user-workload.ps1 "wlread-$2" "User=$2 Read=1"; pick "wlread-$2" . 10 | sed "s/^/$3 /" | tee -a "$S"
    logoff "logoff-$2" "$1" "$2"
  done
  sleep 30; say "F-9: sign in again after the failover"
  logon f9-logon-u001 val-u001 rdsh01 300; logon f9-logon-u002 val-u002 rdsh02 300; sleep 80
  ev f9-u001 Rdsh01 val-u001 2; pick f9-u001 "$key" | sed 's/^/ontap /' | tee -a "$S"
  ev f9-u002 Rdsh02 val-u002 2; pick f9-u002 "$key" | sed 's/^/windows /' | tee -a "$S"
  logoff f9-logoff-u001 Rdsh01 val-u001; logoff f9-logoff-u002 Rdsh02 val-u002
  ;;
f4)
  cfg1 Rdsh01 cfg-h1 "$CA"
  logon logon val-u001 rdsh01 7200; sleep 80
  ev before Rdsh01 val-u001 2 "Marker=write"; pick before "$key" | tee -a "$S"
  t0=$(date -u +%s); say "reboot load02"
  aws ec2 reboot-instances --instance-ids "$(instance_id Load02)"
  sleep 60; wait_ssm Load02; sleep 120   # the automatic sign-in of val-u010 follows the restart
  ev during Rdsh01 val-u001 5; pick during "rdp-tcp|Disc|container_attached" | tee -a "$S"
  logon reconnect val-u001 rdsh01 600; sleep 60
  say "reconnected $(( $(date -u +%s) - t0 )) s after the restart request"
  ev after Rdsh01 val-u001 3 "Marker=read"; pick after "$key" | tee -a "$S"
  logoff logoff Rdsh01 val-u001
  ;;
f5)
  cfg1 Rdsh01 cfg-h1 "$CA"; cfg1 Rdsh02 cfg-h2 "$CA"
  logon logon-h1 val-u001 rdsh01 7200; sleep 80
  ev before Rdsh01 val-u001 2 "Marker=write"; pick before "$key" | tee -a "$S"
  run Rdsh01 b/user-workload.ps1 wl "User=val-u001 Minutes=30 Interval=2 Reset=1"; sleep 30
  t0=$(date -u +%s); say "stop rdsh01 --force"
  aws ec2 stop-instances --force --instance-ids "$(instance_id Rdsh01)" --query 'StoppingInstances[0].CurrentState.Name' --output text | tee -a "$S"
  ok=""
  for i in $(seq 1 8); do
    logon "try$i-logon" val-u001 rdsh02 200; sleep 100
    ev "try$i" Rdsh02 val-u001 2; a=$(sed -n 's/^container_attached=//p' "$L/try$i.log" | tail -1 | tr -d '\r')
    say "try $i at +$(( $(date -u +%s) - t0 )) s: container_attached=$a"; pick "try$i" '^[0-9:]+ (25|26) |logon_seconds' 6 | tee -a "$S"
    if [ "$a" = True ]; then ok=1; ev "after" Rdsh02 val-u001 2 "Marker=read"; pick after '^marker' | tee -a "$S"; fi
    logoff "try$i-logoff" Rdsh02 val-u001; sleep 20
    [ -n "$ok" ] && break
  done
  [ -z "$ok" ] && say "the container was still locked after 8 tries"
  aws ec2 start-instances --instance-ids "$(instance_id Rdsh01)" --query 'StartingInstances[0].CurrentState.Name' --output text | tee -a "$S"
  wait_ssm Rdsh01 && say "rdsh01 back on SSM"
  ;;
f5crash)
  cfg1 Rdsh01 cfg-h1 "$CA"; cfg1 Rdsh02 cfg-h2 "$CA"
  run Rdsh01 b/nmi-crash-setup.ps1 nmi-setup; pick nmi-setup NMICrashDump | tee -a "$S"
  if grep -q restarting "$L/nmi-setup.log"; then sleep 60; wait_ssm Rdsh01; sleep 60; fi
  logon logon-h1 val-u001 rdsh01 7200; sleep 80
  ev before Rdsh01 val-u001 2 "Marker=write"; pick before "$key" | tee -a "$S"
  run Rdsh01 b/user-workload.ps1 wl "User=val-u001 Minutes=30 Interval=2 Reset=1"; sleep 30
  t0=$(date -u +%s); say "send-diagnostic-interrupt to rdsh01"
  aws ec2 send-diagnostic-interrupt --instance-id "$(instance_id Rdsh01)" && say "interrupt sent"
  ok=""
  for i in $(seq 1 10); do
    logon "try$i-logon" val-u001 rdsh02 200; sleep 100
    ev "try$i" Rdsh02 val-u001 2; a=$(sed -n 's/^container_attached=//p' "$L/try$i.log" | tail -1 | tr -d '\r')
    say "try $i at +$(( $(date -u +%s) - t0 )) s: container_attached=$a"; pick "try$i" '^[0-9:]+ (25|26) |logon_seconds' 6 | tee -a "$S"
    if [ "$a" = True ]; then ok=1; ev "after" Rdsh02 val-u001 2 "Marker=read"; pick after '^marker' | tee -a "$S"; fi
    logoff "try$i-logoff" Rdsh02 val-u001; sleep 20
    [ -n "$ok" ] && break
  done
  [ -z "$ok" ] && say "the container was still locked after 10 tries"
  wait_ssm Rdsh01 && say "rdsh01 back on SSM after the bug check"
  logoff cleanup-h1 Rdsh01 val-u001 || true
  ;;
f6)
  run Load01 checks/f6-dfs-probe.ps1 probe-start "Seconds=900"; sleep 90
  id=$(instance_id Dfsn01); say "stop dfsn01"
  aws ec2 stop-instances --instance-ids "$id" --query 'StoppingInstances[0].CurrentState.Name' --output text | tee -a "$S"
  sleep 300; say "start dfsn01"
  aws ec2 start-instances --instance-ids "$id" --query 'StartingInstances[0].CurrentState.Name' --output text | tee -a "$S"
  wait_ssm Dfsn01; sleep 240
  run Load01 checks/f6-dfs-probe.ps1 probe-stop "Stop=1"
  run Load01 checks/f6-dfs-probe.ps1 probe-read "Read=1"
  grep -c ' ok ' "$L/probe-read.log" | sed 's/^/ok lines: /' | tee -a "$S"
  grep -E 'ERROR|root referral' "$L/probe-read.log" | awk '{print}' | head -40 | tee -a "$S"
  ;;
f7|f8)
  dc1=$(aws ds describe-directories --directory-ids "$(out 02-directory DirectoryId)" --query 'DirectoryDescriptions[0].DnsIpAddrs[0]' --output text)
  cfg1 Rdsh02 cfg-h2 "$CA"
  logon logon-u001 val-u001 rdsh02 3600; sleep 80
  run Rdsh02 b/user-workload.ps1 wl "User=val-u001 Minutes=12 Interval=2 Reset=1"
  if [ "$ph" = f7 ]; then run Rdsh02 b/fault.ps1 fault "Kind=dc Ip=$dc1 Seconds=300"
  else run Rdsh02 b/fault.ps1 fault "Kind=dns Seconds=180"; fi
  pick fault scheduled | tee -a "$S"
  sleep 50; say "second user signs in during the fault"
  logon logon-u002 val-u002 rdsh02 300; sleep 110
  ev during-u002 Rdsh02 val-u002 3; pick during-u002 "$key" | tee -a "$S"
  sleep 200
  run Rdsh02 b/fault.ps1 fault-record "Read=1"; tail -4 "$L/fault-record.log" | head -3 | tee -a "$S"
  ev after-u001 Rdsh02 val-u001 10; pick after-u001 "$key|lost|re-established" 30 | tee -a "$S"
  sleep 200; run Rdsh02 b/user-workload.ps1 wlread "User=val-u001 Read=1"; pick wlread . 10 | tee -a "$S"
  logoff logoff-u001 Rdsh02 val-u001; logoff logoff-u002 Rdsh02 val-u002
  ;;
f10)
  run Mgmt01 checks/f10-vhdx-check.ps1 check; pick check '' 60 | tee -a "$S"
  ;;
*) say "unknown phase"; exit 2 ;;
esac
say "end"
